"""Enumerations shared across ingestion, storage, retrieval, and the API."""

from __future__ import annotations

from enum import Enum


class ContentType(str, Enum):
    """The kind of source a chunk came from; stored on every Qdrant payload.

    Used both as a retrieval filter ("only search code") and as a hint to the
    answer builder about how to render a citation.
    """

    CODE = "code"
    DOC = "doc"
    CONFIG = "config"
    ISSUE = "issue"
    PR = "pr"
    COMMIT_MSG = "commit_msg"
    RELEASE_NOTE = "release_note"


class RepoStatus(str, Enum):
    """Lifecycle of a repository as it moves through the ingestion pipeline."""

    QUEUED = "queued"
    CLONING = "cloning"
    INDEXING = "indexing"
    READY = "ready"
    FAILED = "failed"


class IssueFilter(str, Enum):
    """The triage buckets exposed by the issue-analysis endpoint."""

    BEGINNER = "beginner"
    STALE = "stale"
    MEANINGFUL = "meaningful"
