"""PDF -> text extraction."""
from typing import List, Tuple
from pypdf import PdfReader


def extract_text_by_page(file_path: str) -> List[Tuple[int, str]]:
    """Returns a list of (page_number, page_text) tuples, 1-indexed pages.
    Pages with no extractable text (e.g. pure images) are skipped."""
    reader = PdfReader(file_path)
    pages = []
    for i, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        text = text.strip()
        if text:
            pages.append((i, text))
    return pages


def get_num_pages(file_path: str) -> int:
    reader = PdfReader(file_path)
    return len(reader.pages)
