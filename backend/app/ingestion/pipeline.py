"""End-to-end ingestion: clone + GitHub API -> chunk -> embed -> Qdrant + Postgres.

Designed to be idempotent: re-ingesting a repo wipes its prior vectors and child
rows first. Callable directly (used by tests and scripts) or from the Celery
task. Every failure flips the repo to FAILED with a human-readable message
rather than leaving it stuck mid-pipeline.
"""

from __future__ import annotations

import os
import uuid
from dataclasses import dataclass
from typing import Any

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.constants import ContentType, RepoStatus
from app.core.errors import DocuMindError, EmptyRepoError
from app.core.logging import get_logger
from app.db.models import (
    Chunk,
    Commit,
    Contributor,
    File,
    Issue,
    PullRequest,
    Release,
    Repository,
)
from app.db.session import SessionLocal
from app.ingestion import chunking, cleaners, loaders
from app.ingestion.embeddings import EmbeddingProvider, get_embeddings
from app.ingestion.git_clone import clone_repo, enforce_size_limit, walk_files
from app.ingestion.github_client import (
    GitHubClient,
    clone_url_for,
    parse_github_datetime,
    utcnow,
)
from app.retrieval.qdrant_client import UpsertPoint, VectorStore

logger = get_logger(__name__)

_EMBED_BATCH = 64
_GOOD_FIRST_LABELS = {"good first issue", "good-first-issue", "beginner", "easy", "starter"}
_HELP_WANTED_LABELS = {"help wanted", "help-wanted"}


@dataclass
class PendingChunk:
    """A chunk awaiting embedding, carrying everything needed for both stores."""

    text: str
    content_type: ContentType
    file_id: int | None = None
    file_path: str | None = None
    language: str | None = None
    chunk_index: int = 0
    start_line: int | None = None
    end_line: int | None = None
    number: int | None = None
    url: str | None = None


def run_ingestion(repo_id: str, settings: Settings | None = None) -> None:
    """Run the full ingestion pipeline for an already-created repository row."""
    settings = settings or get_settings()
    db = SessionLocal()
    try:
        repo = db.get(Repository, repo_id)
        if repo is None:
            logger.error("ingest_repo_missing", extra={"repo_id": repo_id})
            return
        _run(repo, db, settings)
    except DocuMindError as exc:
        _mark_failed(db, repo_id, exc.message)
        logger.warning("ingest_failed", extra={"repo_id": repo_id, "error": exc.message})
    except Exception as exc:  # noqa: BLE001 - last-resort guard, persist the reason
        _mark_failed(db, repo_id, f"Unexpected ingestion error: {exc}")
        logger.exception("ingest_crashed", extra={"repo_id": repo_id})
    finally:
        db.close()


def _run(repo: Repository, db: Session, settings: Settings) -> None:
    """Execute the pipeline stages for a loaded repository."""
    vector_store = VectorStore(settings)
    vector_store.ensure_collection()
    embeddings = get_embeddings(settings)

    # Fresh start so re-ingestion never leaves stale data behind.
    vector_store.delete_repo(repo.id)
    _purge_repo_rows(db, repo.id)

    gh = GitHubClient(repo.owner, repo.name, settings)
    try:
        _apply_metadata(repo, gh, db)

        repo.status = RepoStatus.CLONING.value
        db.commit()
        clone_path = os.path.join(settings.workdir, repo.id)
        clone_repo(clone_url_for(repo.owner, repo.name), clone_path, ref=None)
        enforce_size_limit(clone_path, settings)
        repo.clone_path = clone_path

        repo.status = RepoStatus.INDEXING.value
        db.commit()

        num_files, file_chunks = _ingest_files(
            repo, clone_path, db, vector_store, embeddings, settings
        )
        meta_chunks = _ingest_github_metadata(
            repo, gh, db, vector_store, embeddings, settings
        )

        if num_files == 0 and meta_chunks == 0:
            raise EmptyRepoError()

        repo.num_files = num_files
        repo.num_chunks = file_chunks + meta_chunks
        repo.status = RepoStatus.READY.value
        repo.error_message = None
        repo.ingested_at = utcnow()
        db.commit()
        logger.info(
            "ingest_complete",
            extra={"repo_id": repo.id, "files": num_files, "chunks": repo.num_chunks},
        )
    finally:
        gh.close()


# --------------------------------------------------------------------------- #
# Metadata
# --------------------------------------------------------------------------- #
def _apply_metadata(repo: Repository, gh: GitHubClient, db: Session) -> None:
    """Update the repository row from GitHub metadata (best-effort)."""
    try:
        meta = gh.get_repo_metadata()
    except DocuMindError as exc:
        # Cloning can still proceed without metadata; just note it.
        logger.warning("metadata_unavailable", extra={"repo_id": repo.id, "error": exc.message})
        return

    repo.description = meta.get("description")
    repo.default_branch = meta.get("default_branch") or repo.default_branch
    repo.primary_language = meta.get("language")
    repo.stars = meta.get("stargazers_count", 0)
    repo.forks = meta.get("forks_count", 0)
    repo.open_issues_count = meta.get("open_issues_count", 0)
    license_obj = meta.get("license") or {}
    repo.license_name = license_obj.get("name")
    repo.pushed_at = parse_github_datetime(meta.get("pushed_at"))
    repo.repo_created_at = parse_github_datetime(meta.get("created_at"))
    db.commit()


# --------------------------------------------------------------------------- #
# Source files
# --------------------------------------------------------------------------- #
def _ingest_files(
    repo: Repository,
    root: str,
    db: Session,
    vector_store: VectorStore,
    embeddings: EmbeddingProvider,
    settings: Settings,
) -> tuple[int, int]:
    """Chunk and embed every indexable file; return (file_count, chunk_count)."""
    pending: list[PendingChunk] = []
    num_files = 0
    num_chunks = 0

    for walked in walk_files(root, settings):
        raw = loaders.read_text(walked)
        if raw is None:
            continue
        text = cleaners.clean_text(raw, walked.content_type)
        if not cleaners.is_meaningful(text):
            continue

        file_row = File(
            repo_id=repo.id,
            path=walked.rel_path,
            language=walked.language,
            content_type=walked.content_type.value,
            size_bytes=walked.size_bytes,
            loc=text.count("\n") + 1,
        )
        db.add(file_row)
        db.flush()  # assign file_row.id for chunk FK
        num_files += 1

        file_chunk_count = 0
        for chunk in chunking.chunk_code_or_doc(
            text, walked.content_type, walked.language, settings
        ):
            pending.append(
                PendingChunk(
                    text=chunk.text,
                    content_type=walked.content_type,
                    file_id=file_row.id,
                    file_path=walked.rel_path,
                    language=walked.language,
                    chunk_index=chunk.chunk_index,
                    start_line=chunk.start_line,
                    end_line=chunk.end_line,
                )
            )
            file_chunk_count += 1
            if len(pending) >= _EMBED_BATCH:
                num_chunks += _flush(pending, repo.id, db, vector_store, embeddings)
                pending = []

        file_row.num_chunks = file_chunk_count

    num_chunks += _flush(pending, repo.id, db, vector_store, embeddings)
    db.commit()
    return num_files, num_chunks


# --------------------------------------------------------------------------- #
# GitHub metadata (issues / PRs / contributors / commits / releases)
# --------------------------------------------------------------------------- #
def _ingest_github_metadata(
    repo: Repository,
    gh: GitHubClient,
    db: Session,
    vector_store: VectorStore,
    embeddings: EmbeddingProvider,
    settings: Settings,
) -> int:
    """Persist issues/PRs/contributors/commits/releases and embed their text."""
    pending: list[PendingChunk] = []
    try:
        _ingest_issues(repo, gh, db, pending, settings)
        _ingest_pull_requests(repo, gh, db, pending, settings)
        _ingest_contributors(repo, gh, db)
        _ingest_commits(repo, gh, db, pending, settings)
        _ingest_releases(repo, gh, db, pending)
    except DocuMindError as exc:
        # Metadata is valuable but optional; never fail the whole ingest for it.
        logger.warning("github_metadata_partial", extra={"repo_id": repo.id, "error": exc.message})

    count = _flush(pending, repo.id, db, vector_store, embeddings)
    db.commit()
    return count


def _ingest_issues(
    repo: Repository, gh: GitHubClient, db: Session, pending: list[PendingChunk], settings: Settings
) -> None:
    """Store issues and queue their title+body for embedding."""
    for item in gh.list_issues(settings.max_issues):
        labels = _label_names(item.get("labels", []))
        db.add(
            Issue(
                repo_id=repo.id,
                number=item["number"],
                title=item.get("title", ""),
                body=item.get("body"),
                state=item.get("state", "open"),
                author_login=(item.get("user") or {}).get("login"),
                labels=labels,
                comments_count=item.get("comments", 0),
                reactions_count=(item.get("reactions") or {}).get("total_count", 0),
                is_good_first_issue=_is_good_first_issue(labels),
                url=item.get("html_url", ""),
                created_at=parse_github_datetime(item.get("created_at")),
                updated_at=parse_github_datetime(item.get("updated_at")),
                closed_at=parse_github_datetime(item.get("closed_at")),
            )
        )
        pending.append(
            PendingChunk(
                text=_join_title_body(item.get("title"), item.get("body")),
                content_type=ContentType.ISSUE,
                number=item["number"],
                url=item.get("html_url"),
            )
        )


def _ingest_pull_requests(
    repo: Repository, gh: GitHubClient, db: Session, pending: list[PendingChunk], settings: Settings
) -> None:
    """Store pull requests and queue their title+body for embedding."""
    for item in gh.list_pull_requests(settings.max_prs):
        labels = _label_names(item.get("labels", []))
        db.add(
            PullRequest(
                repo_id=repo.id,
                number=item["number"],
                title=item.get("title", ""),
                body=item.get("body"),
                state=item.get("state", "open"),
                merged=bool(item.get("merged_at")),
                author_login=(item.get("user") or {}).get("login"),
                labels=labels,
                additions=item.get("additions", 0),
                deletions=item.get("deletions", 0),
                changed_files=item.get("changed_files", 0),
                comments_count=item.get("comments", 0),
                url=item.get("html_url", ""),
                created_at=parse_github_datetime(item.get("created_at")),
                updated_at=parse_github_datetime(item.get("updated_at")),
                merged_at=parse_github_datetime(item.get("merged_at")),
                closed_at=parse_github_datetime(item.get("closed_at")),
            )
        )
        pending.append(
            PendingChunk(
                text=_join_title_body(item.get("title"), item.get("body")),
                content_type=ContentType.PR,
                number=item["number"],
                url=item.get("html_url"),
            )
        )


def _ingest_contributors(repo: Repository, gh: GitHubClient, db: Session) -> None:
    """Store the repository's contributors and commit counts."""
    for item in gh.list_contributors():
        if item.get("type") == "Bot":
            continue
        db.add(
            Contributor(
                repo_id=repo.id,
                login=item.get("login", "unknown"),
                contributions=item.get("contributions", 0),
                url=item.get("html_url"),
            )
        )


def _ingest_commits(
    repo: Repository, gh: GitHubClient, db: Session, pending: list[PendingChunk], settings: Settings
) -> None:
    """Store recent commits and queue their messages for embedding."""
    for item in gh.list_commits(settings.max_commits):
        commit = item.get("commit", {})
        author = commit.get("author", {}) or {}
        message = commit.get("message", "")
        db.add(
            Commit(
                repo_id=repo.id,
                sha=item.get("sha", ""),
                author_login=(item.get("author") or {}).get("login"),
                author_name=author.get("name"),
                message=message,
                authored_at=parse_github_datetime(author.get("date")),
                url=item.get("html_url"),
            )
        )
        # Only the first line of a commit carries the searchable summary.
        summary = message.split("\n", 1)[0]
        if summary.strip():
            pending.append(
                PendingChunk(
                    text=summary,
                    content_type=ContentType.COMMIT_MSG,
                    url=item.get("html_url"),
                )
            )


def _ingest_releases(
    repo: Repository, gh: GitHubClient, db: Session, pending: list[PendingChunk]
) -> None:
    """Store releases/changelog entries and queue their notes for embedding."""
    for item in gh.list_releases():
        body = item.get("body") or ""
        db.add(
            Release(
                repo_id=repo.id,
                tag_name=item.get("tag_name", ""),
                name=item.get("name"),
                body=body,
                published_at=parse_github_datetime(item.get("published_at")),
                url=item.get("html_url"),
            )
        )
        text = _join_title_body(item.get("name") or item.get("tag_name"), body)
        if text.strip():
            pending.append(
                PendingChunk(
                    text=text,
                    content_type=ContentType.RELEASE_NOTE,
                    url=item.get("html_url"),
                )
            )


# --------------------------------------------------------------------------- #
# Embedding + dual-write helpers
# --------------------------------------------------------------------------- #
def _flush(
    pending: list[PendingChunk],
    repo_id: str,
    db: Session,
    vector_store: VectorStore,
    embeddings: EmbeddingProvider,
) -> int:
    """Embed pending chunks, upsert to Qdrant, and write Chunk pointer rows."""
    if not pending:
        return 0
    vectors = embeddings.embed_documents([p.text for p in pending])
    points: list[UpsertPoint] = []
    for item, vector in zip(pending, vectors, strict=True):
        point_id = str(uuid.uuid4())
        points.append(
            UpsertPoint(
                point_id=point_id,
                vector=vector,
                payload=_payload(repo_id, item),
            )
        )
        db.add(
            Chunk(
                repo_id=repo_id,
                file_id=item.file_id,
                content_type=item.content_type.value,
                chunk_index=item.chunk_index,
                start_line=item.start_line,
                end_line=item.end_line,
                number=item.number,
                url=item.url,
                qdrant_point_id=point_id,
                text_preview=item.text[:280],
            )
        )
    vector_store.upsert(points)
    return len(points)


def _payload(repo_id: str, item: PendingChunk) -> dict[str, Any]:
    """Build the Qdrant payload stored alongside a chunk's vector."""
    return {
        "repo_id": repo_id,
        "content_type": item.content_type.value,
        "text": item.text,
        "file_path": item.file_path,
        "language": item.language,
        "chunk_index": item.chunk_index,
        "start_line": item.start_line,
        "end_line": item.end_line,
        "number": item.number,
        "url": item.url,
    }


def _purge_repo_rows(db: Session, repo_id: str) -> None:
    """Delete a repo's child rows so a re-ingest starts clean (vectors handled separately)."""
    for model in (Chunk, File, Issue, PullRequest, Contributor, Commit, Release):
        db.execute(delete(model).where(model.repo_id == repo_id))
    db.commit()


def _mark_failed(db: Session, repo_id: str, message: str) -> None:
    """Persist a FAILED status with a reason, tolerating a broken session."""
    try:
        db.rollback()
        repo = db.get(Repository, repo_id)
        if repo is not None:
            repo.status = RepoStatus.FAILED.value
            repo.error_message = message[:2000]
            db.commit()
    except Exception:  # noqa: BLE001 - never raise from the failure handler
        logger.exception("mark_failed_error", extra={"repo_id": repo_id})


def _label_names(labels: list[Any]) -> list[str]:
    """Extract label names from GitHub's label objects (or plain strings)."""
    names: list[str] = []
    for label in labels:
        if isinstance(label, dict):
            name = label.get("name")
            if name:
                names.append(name)
        elif isinstance(label, str):
            names.append(label)
    return names


def _is_good_first_issue(labels: list[str]) -> bool:
    """Return True if any label marks an issue as newcomer-friendly."""
    lowered = {label.lower() for label in labels}
    return bool(lowered & (_GOOD_FIRST_LABELS | _HELP_WANTED_LABELS))


def _join_title_body(title: str | None, body: str | None) -> str:
    """Combine a title and body into a single embeddable text block."""
    parts = [p for p in (title, body) if p]
    return "\n\n".join(parts).strip()
