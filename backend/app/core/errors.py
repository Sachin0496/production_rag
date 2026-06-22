"""Typed application errors that map to human-readable HTTP responses.

Every failure mode the blueprint calls out (empty repo, too large, upstream
service down, no relevant context, rate-limited, timeout) is a distinct class so
the API can answer with a clear message instead of a bare 500.
"""

from __future__ import annotations


class DocuMindError(Exception):
    """Base class for all expected, user-facing application errors."""

    status_code: int = 500
    # A safe, human-readable default; subclasses or callers override per case.
    message: str = "An unexpected error occurred."

    def __init__(self, message: str | None = None) -> None:
        """Create the error, optionally overriding the default message."""
        self.message = message or self.message
        super().__init__(self.message)


class NotFoundError(DocuMindError):
    """A requested resource (repo, issue, PR) does not exist."""

    status_code = 404
    message = "The requested resource was not found."


class ValidationError(DocuMindError):
    """The request was structurally valid but semantically rejected."""

    status_code = 400
    message = "The request could not be processed."


class RepoTooLargeError(ValidationError):
    """The target repository exceeds the configured size limit."""

    message = "The repository is too large to ingest."


class EmptyRepoError(ValidationError):
    """The repository contained no readable text to index."""

    message = "No readable text was found in the repository."


class UpstreamServiceError(DocuMindError):
    """A dependency (Qdrant, the LLM, the embedding model) failed."""

    status_code = 502
    message = "An upstream service is currently unavailable."


class GitHubRateLimitError(UpstreamServiceError):
    """The GitHub API rejected the request for exceeding the rate limit."""

    status_code = 429
    message = "GitHub API rate limit exceeded. Set GITHUB_TOKEN to raise the limit."


class NoRelevantContextError(DocuMindError):
    """Retrieval found nothing relevant, so no grounded answer is possible."""

    status_code = 200  # Not a failure: a legitimate "I don't know" outcome.
    message = "I could not find enough information in this repository to answer that."
