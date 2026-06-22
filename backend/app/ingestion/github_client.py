"""Thin synchronous wrapper over the GitHub REST API.

Runs inside the (synchronous) Celery worker during ingestion. It paginates the
metadata we care about — issues, PRs, contributors, recent commits, releases —
honours an optional token, and surfaces rate-limit responses as typed errors so
callers can degrade gracefully instead of crashing mid-ingest.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Any

import httpx

from app.core.config import Settings, get_settings
from app.core.errors import (
    GitHubRateLimitError,
    NotFoundError,
    UpstreamServiceError,
    ValidationError,
)
from app.core.logging import get_logger

logger = get_logger(__name__)

# Accepts https/http/ssh/`owner/repo` forms; the `.git` suffix is optional.
_URL_PATTERNS = [
    re.compile(r"github\.com[/:]([^/]+)/([^/]+?)(?:\.git)?/?$"),
    re.compile(r"^([\w.-]+)/([\w.-]+?)(?:\.git)?/?$"),
]


def parse_repo_url(url: str) -> tuple[str, str]:
    """Parse a GitHub URL (or `owner/repo`) into an ``(owner, name)`` tuple."""
    candidate = url.strip()
    for pattern in _URL_PATTERNS:
        match = pattern.search(candidate)
        if match:
            owner, name = match.group(1), match.group(2)
            if owner and name:
                return owner, name
    raise ValidationError(f"'{url}' is not a recognizable GitHub repository URL.")


def parse_github_datetime(value: str | None) -> datetime | None:
    """Parse a GitHub ISO-8601 timestamp into a timezone-aware datetime."""
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def clone_url_for(owner: str, name: str) -> str:
    """Return the public HTTPS clone URL for a repository."""
    return f"https://github.com/{owner}/{name}.git"


class GitHubClient:
    """Synchronous GitHub REST client scoped to a single repository's data."""

    def __init__(self, owner: str, name: str, settings: Settings | None = None) -> None:
        """Create a client for ``owner/name`` using configured auth + base URL."""
        self.owner = owner
        self.name = name
        self.settings = settings or get_settings()
        headers = {"Accept": "application/vnd.github+json", "User-Agent": "documind-rag"}
        if self.settings.github_token:
            headers["Authorization"] = f"Bearer {self.settings.github_token}"
        self._client = httpx.Client(
            base_url=self.settings.github_api_url,
            headers=headers,
            timeout=30.0,
        )

    def __enter__(self) -> GitHubClient:
        """Enter the context manager, returning self."""
        return self

    def __exit__(self, *exc: object) -> None:
        """Close the underlying HTTP connection on context exit."""
        self.close()

    def close(self) -> None:
        """Release the underlying HTTP connection pool."""
        self._client.close()

    @property
    def _repo_path(self) -> str:
        """Return the `/repos/{owner}/{name}` path prefix."""
        return f"/repos/{self.owner}/{self.name}"

    def _get(self, path: str, params: dict[str, Any] | None = None) -> httpx.Response:
        """Perform a GET, translating HTTP failures into typed errors."""
        try:
            response = self._client.get(path, params=params)
        except httpx.HTTPError as exc:  # network-level failure
            raise UpstreamServiceError(f"GitHub request failed: {exc}") from exc

        if response.status_code == 404:
            raise NotFoundError(f"GitHub resource not found: {path}")
        if response.status_code == 403 and response.headers.get("X-RateLimit-Remaining") == "0":
            raise GitHubRateLimitError()
        if response.status_code >= 400:
            raise UpstreamServiceError(
                f"GitHub returned {response.status_code} for {path}: {response.text[:200]}"
            )
        return response

    def _paginate(
        self, path: str, params: dict[str, Any] | None = None, limit: int | None = None
    ) -> Iterator[dict[str, Any]]:
        """Yield items across paginated list endpoints up to an optional limit."""
        params = {"per_page": 100, **(params or {})}
        page = 1
        yielded = 0
        while True:
            params["page"] = page
            items = self._get(path, params).json()
            if not isinstance(items, list) or not items:
                return
            for item in items:
                yield item
                yielded += 1
                if limit is not None and yielded >= limit:
                    return
            if len(items) < params["per_page"]:
                return
            page += 1

    def get_repo_metadata(self) -> dict[str, Any]:
        """Return the repository's core metadata object."""
        return self._get(self._repo_path).json()

    def list_issues(self, limit: int) -> list[dict[str, Any]]:
        """Return up to `limit` issues (open + closed), excluding pull requests."""
        items = self._paginate(
            f"{self._repo_path}/issues",
            params={"state": "all", "sort": "updated", "direction": "desc"},
            limit=limit * 2,  # over-fetch because PRs share this endpoint
        )
        # GitHub returns PRs from the issues endpoint; the `pull_request` key
        # distinguishes them and we keep only true issues.
        issues = [i for i in items if "pull_request" not in i]
        return issues[:limit]

    def list_pull_requests(self, limit: int) -> list[dict[str, Any]]:
        """Return up to `limit` pull requests (open + closed)."""
        return list(
            self._paginate(
                f"{self._repo_path}/pulls",
                params={"state": "all", "sort": "updated", "direction": "desc"},
                limit=limit,
            )
        )

    def list_contributors(self, limit: int = 100) -> list[dict[str, Any]]:
        """Return contributors ordered by commit count."""
        try:
            return list(self._paginate(f"{self._repo_path}/contributors", limit=limit))
        except UpstreamServiceError:
            # Large repos can return 202 while GitHub computes stats; treat as empty.
            logger.warning("contributors_unavailable", extra={"repo": f"{self.owner}/{self.name}"})
            return []

    def list_commits(self, limit: int) -> list[dict[str, Any]]:
        """Return the most recent commits on the default branch."""
        return list(self._paginate(f"{self._repo_path}/commits", limit=limit))

    def list_releases(self, limit: int = 100) -> list[dict[str, Any]]:
        """Return published releases, newest first."""
        return list(self._paginate(f"{self._repo_path}/releases", limit=limit))

    def get_rate_limit_remaining(self) -> int | None:
        """Return remaining core-API requests, or None if unknown."""
        data = self._get("/rate_limit").json()
        return data.get("resources", {}).get("core", {}).get("remaining")


def utcnow() -> datetime:
    """Return the current time as a timezone-aware UTC datetime."""
    return datetime.now(UTC)
