"""Chunk text into retrieval units while preserving exact line numbers.

Code is split with LangChain's language-aware recursive splitter for sensible
boundaries; every chunk is then located back in the original text so we can
record true `start_line`/`end_line` for citations. Issue/PR/commit/release
bodies are split with a plain recursive splitter (no line numbers apply).
"""

from __future__ import annotations

from dataclasses import dataclass

from langchain_text_splitters import Language, RecursiveCharacterTextSplitter

from app.core.config import Settings, get_settings
from app.core.constants import ContentType

# Map our language names to LangChain's supported Language enum members.
_LANG_TO_LC: dict[str, Language] = {
    "python": Language.PYTHON,
    "javascript": Language.JS,
    "typescript": Language.TS,
    "java": Language.JAVA,
    "go": Language.GO,
    "ruby": Language.RUBY,
    "rust": Language.RUST,
    "c": Language.C,
    "cpp": Language.CPP,
    "csharp": Language.CSHARP,
    "php": Language.PHP,
    "kotlin": Language.KOTLIN,
    "swift": Language.SWIFT,
    "scala": Language.SCALA,
    "html": Language.HTML,
}


@dataclass(frozen=True)
class TextChunk:
    """A unit of text ready for embedding, with 1-based line span when known."""

    text: str
    chunk_index: int
    start_line: int | None = None
    end_line: int | None = None


def _build_splitter(language: str | None, settings: Settings) -> RecursiveCharacterTextSplitter:
    """Build a recursive splitter, language-aware when the language is known.

    `strip_whitespace=False` keeps each chunk an exact substring of the source,
    which is what lets us recover correct line numbers afterwards.
    """
    lc_language = _LANG_TO_LC.get(language or "")
    common = {
        "chunk_size": settings.chunk_size,
        "chunk_overlap": settings.chunk_overlap,
        "strip_whitespace": False,
        "keep_separator": True,
    }
    if lc_language is not None:
        return RecursiveCharacterTextSplitter.from_language(language=lc_language, **common)
    return RecursiveCharacterTextSplitter(**common)


def _with_line_numbers(source: str, pieces: list[str]) -> list[TextChunk]:
    """Locate each piece in `source` and attach 1-based start/end line numbers."""
    chunks: list[TextChunk] = []
    cursor = 0
    for index, piece in enumerate(pieces):
        if not piece.strip():
            continue
        offset = source.find(piece, cursor)
        if offset == -1:
            # Fallback: keep the chunk without a precise span rather than dropping it.
            chunks.append(TextChunk(text=piece.strip(), chunk_index=index))
            continue
        start_line = source.count("\n", 0, offset) + 1
        end_line = start_line + piece.count("\n")
        cursor = offset + 1  # allow the next (overlapping) piece to be found
        chunks.append(
            TextChunk(
                text=piece.strip(),
                chunk_index=index,
                start_line=start_line,
                end_line=end_line,
            )
        )
    return chunks


def chunk_code_or_doc(
    text: str,
    content_type: ContentType,
    language: str | None = None,
    settings: Settings | None = None,
) -> list[TextChunk]:
    """Chunk a code/doc/config file, preserving line numbers for citations."""
    settings = settings or get_settings()
    splitter = _build_splitter(language if content_type == ContentType.CODE else None, settings)
    pieces = splitter.split_text(text)
    return _with_line_numbers(text, pieces)


def chunk_plain_text(text: str, settings: Settings | None = None) -> list[TextChunk]:
    """Chunk free text (issue/PR/commit/release bodies); no line numbers apply."""
    settings = settings or get_settings()
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
    )
    pieces = splitter.split_text(text)
    return [
        TextChunk(text=piece.strip(), chunk_index=i)
        for i, piece in enumerate(pieces)
        if piece.strip()
    ]
