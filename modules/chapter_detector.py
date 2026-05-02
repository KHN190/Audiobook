from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

from config import CHAPTER_PATTERNS, MIN_CHAPTER_WORDS, CHAPTERS_DIR


# ── font-size helpers ────────────────────────────────────────────────────────

def _body_font_size(all_spans: list[dict]) -> float:
    """Most common font size across the document = body text size."""
    sizes = [s["size"] for s in all_spans if s["text"].strip()]
    if not sizes:
        return 12.0
    return Counter(sizes).most_common(1)[0][0]


def _is_bold(flags: int) -> bool:
    return bool(flags & 16)  # pymupdf bit 4


def _is_heading_span(span: dict, body_size: float) -> bool:
    bigger = span["size"] > body_size * 1.3
    bold_bigger = _is_bold(span["flags"]) and span["size"] >= body_size * 1.1
    return bigger or bold_bigger


# ── chapter-pattern helper ───────────────────────────────────────────────────

def _matches_chapter_pattern(text: str) -> bool:
    for pattern in CHAPTER_PATTERNS:
        if re.match(pattern, text.strip(), re.IGNORECASE):
            return True
    return False


# ── main detection ───────────────────────────────────────────────────────────

def _find_page_heading(page: dict, body_size: float) -> str | None:
    """
    Return the heading text if this page starts a new chapter, else None.
    Checks the first few spans for heading-sized or pattern-matching text.
    """
    for span in page["spans"][:15]:
        candidate = span["text"].strip()
        if not candidate or len(candidate) < 2 or len(candidate) > 120:
            continue
        if _is_heading_span(span, body_size) or _matches_chapter_pattern(candidate):
            return candidate
    return None


def detect_chapters(pages: list[dict]) -> list[dict]:
    """
    Group non-skipped pages into chapters by heading detection.

    Falls back to treating the whole book as one chapter if no boundaries found.

    Returns list of dicts:
      title  — heading text (used as filename)
      text   — joined page text
      pages  — list of 1-based page numbers
    """
    active = [p for p in pages if not p["skip"]]
    if not active:
        return []

    all_spans = [s for p in active for s in p["spans"]]
    body_size = _body_font_size(all_spans)

    chapters: list[dict] = []
    current: dict = {"title": "opening", "text_parts": [], "pages": []}

    for page in active:
        heading = _find_page_heading(page, body_size)

        if heading and current["text_parts"]:
            chapters.append(current)
            current = {"title": heading, "text_parts": [], "pages": []}

        current["text_parts"].append(page["text"])
        current["pages"].append(page["page_num"])

    if current["text_parts"]:
        chapters.append(current)

    # Filter out stub chapters; merge into the previous one
    merged: list[dict] = []
    for ch in chapters:
        text = "\n\n".join(ch["text_parts"])
        if merged and len(text.split()) < MIN_CHAPTER_WORDS:
            # absorb into previous
            merged[-1]["text"] += "\n\n" + text
            merged[-1]["pages"].extend(ch["pages"])
        else:
            merged.append(
                {"title": ch["title"], "text": text, "pages": ch["pages"]}
            )

    return merged


# ── saving ───────────────────────────────────────────────────────────────────

def _safe_filename(title: str, index: int) -> str:
    slug = re.sub(r"[^\w\s-]", "", title)
    slug = re.sub(r"\s+", "_", slug.strip()).lower()[:50]
    return f"{index:02d}_{slug}.txt"


def save_chapters(chapters: list[dict], chapters_dir: Path = CHAPTERS_DIR) -> list[Path]:
    """Write each chapter as a numbered .txt file with a metadata header."""
    chapters_dir.mkdir(exist_ok=True)
    saved: list[Path] = []

    for i, ch in enumerate(chapters, 1):
        path = chapters_dir / _safe_filename(ch["title"], i)
        page_range = f"{ch['pages'][0]}-{ch['pages'][-1]}"
        words = len(ch["text"].split())

        with open(path, "w", encoding="utf-8") as f:
            f.write(f"# {ch['title']}\n")
            f.write(f"# Pages: {page_range} | Words: {words}\n\n")
            f.write(ch["text"])

        print(f"  [{i:02d}] {path.name}  ({words} words, pages {page_range})")
        saved.append(path)

    return saved
