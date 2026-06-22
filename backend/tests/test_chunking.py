"""Tests for the chunker — the line-number fidelity that citations depend on."""

from __future__ import annotations

from app.core.constants import ContentType
from app.ingestion import chunking


def test_code_chunks_preserve_line_numbers(settings) -> None:
    """Code chunks carry 1-based line spans that stay within the file."""
    code = "\n".join(f"line_{i} = {i}" for i in range(1, 81))  # 80 lines
    chunks = chunking.chunk_code_or_doc(code, ContentType.CODE, "python", settings)

    assert chunks, "expected at least one chunk"
    assert chunks[0].start_line == 1
    for chunk in chunks:
        assert chunk.start_line is not None and chunk.end_line is not None
        assert chunk.start_line <= chunk.end_line
    assert max(c.end_line for c in chunks) <= 80


def test_short_file_is_single_chunk(settings) -> None:
    """A file smaller than the chunk size produces exactly one chunk."""
    code = "def hello():\n    return 'hi'\n"
    chunks = chunking.chunk_code_or_doc(code, ContentType.CODE, "python", settings)
    assert len(chunks) == 1
    assert chunks[0].start_line == 1


def test_plain_text_chunks_have_no_line_numbers(settings) -> None:
    """Issue/PR-style plain text is chunked without line spans."""
    text = "sentence number {}. ".format
    body = "".join(text(i) for i in range(300))
    chunks = chunking.chunk_plain_text(body, settings)
    assert len(chunks) >= 1
    assert all(c.start_line is None and c.end_line is None for c in chunks)
