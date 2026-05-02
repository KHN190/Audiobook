from __future__ import annotations

import re
from pathlib import Path

import fitz  # pymupdf

from config import SKIP_PAGE_PATTERNS, MIN_PAGE_WORDS, MIN_READABLE_RATIO


def _readable_ratio(text: str) -> float:
    """Fraction of tokens that are real ascii words (>2 chars, alpha-only)."""
    words = text.split()
    if not words:
        return 0.0
    good = sum(1 for w in words if w.isascii() and w.isalpha() and len(w) > 2)
    return good / len(words)


def _is_skip_page(text: str) -> bool:
    # Front/back matter by heading pattern
    first_line = text.strip().split("\n")[0].strip()
    for pattern in SKIP_PAGE_PATTERNS:
        if re.match(pattern, first_line, re.IGNORECASE):
            return True
    # Plate / garbage page: too few real words even if word_count looks ok
    if _readable_ratio(text) < MIN_READABLE_RATIO:
        return True
    return False


_MIN_BLOCK_RATIO = 0.35  # drop a block if fewer than this fraction are real words

# Blocks containing any of these phrases are library/archive stamps → drop
_STAMP_KEYWORDS = re.compile(
    r"\b(LIBRARY|ARCHIVE|DIGITIZED|DIGITISED|COLLEGE\s+LIBRARY|"
    r"STATE\s+COLLEGE|WILLIMANTIC|INTERNET\s+ARCHIVE|Kahle)\b"
    r"|\b\d{5}\b",   # 5-digit ZIP code = address block
    re.IGNORECASE,
)


def _block_text(block: dict) -> str:
    return " ".join(
        span["text"] for line in block["lines"] for span in line["spans"]
    )


def _is_stamp_block(text: str) -> bool:
    return bool(_STAMP_KEYWORDS.search(text))


def _extract_page(page: fitz.Page) -> tuple[str, list[dict]]:
    """
    Return (plain_text, spans) for one page.
    - Strips header/footer bands (top/bottom 5% of page height).
    - Skips image-only blocks.
    - Drops library/archive stamp blocks and low-readable-ratio garbage blocks.
    """
    page_dict = page.get_text("dict")
    page_h = page.rect.height
    header_band = page_h * 0.05
    footer_band = page_h * 0.95

    lines: list[str] = []
    spans: list[dict] = []

    for block in page_dict["blocks"]:
        if block["type"] != 0:  # skip image blocks
            continue

        # skip header/footer bands
        y0, y1 = block["bbox"][1], block["bbox"][3]
        if y1 < header_band or y0 > footer_band:
            continue

        btext = _block_text(block)

        # drop library/archive stamp blocks
        if _is_stamp_block(btext):
            continue

        # drop garbage blocks (OCR noise on artwork)
        if _readable_ratio(btext) < _MIN_BLOCK_RATIO and len(btext.split()) > 3:
            continue

        for line in block["lines"]:
            line_text = ""
            for span in line["spans"]:
                line_text += span["text"]
                spans.append(
                    {
                        "text": span["text"],
                        "size": round(span["size"], 1),
                        "flags": span["flags"],
                        "y": span["bbox"][1],
                    }
                )
            if line_text.strip():
                lines.append(line_text)

    return "\n".join(lines), spans


def extract_pages(pdf_path: str) -> list[dict]:
    """
    Extract all pages from a PDF.

    Returns a list of dicts:
      page_num  — 1-based
      text      — raw extracted text
      spans     — list of span dicts with font size/flags (for heading detection)
      word_count
      skip      — True if this page should be excluded from chapters
    """
    doc = fitz.open(pdf_path)
    pages: list[dict] = []

    for idx in range(len(doc)):
        text, spans = _extract_page(doc[idx])
        word_count = len(text.split())
        skip = word_count < MIN_PAGE_WORDS or _is_skip_page(text)

        pages.append(
            {
                "page_num": idx + 1,
                "text": text,
                "spans": spans,
                "word_count": word_count,
                "skip": skip,
            }
        )

    doc.close()
    return pages
