"""Splits extracted page text into overlapping chunks suitable for embedding."""
from dataclasses import dataclass
from typing import List
from app.config import get_settings

settings = get_settings()


@dataclass
class ChunkRecord:
    chunk_index: int
    page_number: int
    content: str


def _split_text(text: str, chunk_size: int, overlap: int) -> List[str]:
    """Simple sliding-window chunker over words, keeps things dependency-free
    while still respecting rough token/character budgets."""
    words = text.split()
    if not words:
        return []

    chunks = []
    step = max(chunk_size - overlap, 1)
    i = 0
    while i < len(words):
        window = words[i:i + chunk_size]
        chunks.append(" ".join(window))
        if i + chunk_size >= len(words):
            break
        i += step
    return chunks


def chunk_document(pages: List[tuple], chunk_size: int = None, overlap: int = None) -> List[ChunkRecord]:
    """pages: list of (page_number, page_text). Chunk size/overlap measured in words."""
    chunk_size = chunk_size or settings.chunk_size
    overlap = overlap or settings.chunk_overlap

    records: List[ChunkRecord] = []
    idx = 0
    for page_number, text in pages:
        for piece in _split_text(text, chunk_size, overlap):
            records.append(ChunkRecord(chunk_index=idx, page_number=page_number, content=piece))
            idx += 1
    return records
