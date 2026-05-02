from __future__ import annotations

import re
from pathlib import Path

# ── lookup tables ────────────────────────────────────────────────────────────

_LIGATURES: dict[str, str] = {
    "ﬀ": "ff",
    "ﬁ": "fi",
    "ﬂ": "fl",
    "ﬃ": "ffi",
    "ﬄ": "ffl",
    "ﬅ": "st",
    "ﬆ": "st",
}

# Order matters: longer abbreviations first to avoid partial replacement
_ABBREVIATIONS: list[tuple[str, str]] = [
    (r"\bProf\.", "Professor"),
    (r"\bDr\.", "Doctor"),
    (r"\bMr\.", "Mister"),
    (r"\bMrs\.", "Missus"),
    (r"\bMs\.", "Miss"),
    (r"\bJr\.", "Junior"),
    (r"\bSr\.", "Senior"),
    (r"\bSt\.", "Saint"),
    (r"\bFig\.", "Figure"),
    (r"\bNo\.", "Number"),
    (r"\bVol\.", "Volume"),
    (r"\bEd\.", "Edition"),
    (r"\bCo\.", "Company"),
    (r"\bInc\.", "Incorporated"),
    (r"\bLtd\.", "Limited"),
    (r"\bpp?\.", "page"),
    (r"\bvs\.", "versus"),
    (r"\betc\.", "and so on"),
    (r"\be\.g\.", "for example"),
    (r"\bi\.e\.", "that is"),
    (r"\bc\.", "circa"),   # c. 1920
    (r"\bca\.", "circa"),
]

_SYMBOLS: list[tuple[str, str]] = [
    ("—", ", "),      # em dash → brief pause
    ("–", " to "),    # en dash (range)
    ("…", "..."),     # ellipsis
    (" ", " "),       # non-breaking space
    ("&", " and "),
    ("%", " percent"),
    ("°", " degrees"),
    ("$", "dollars "),
    ("£", "pounds "),
    ("€", "euros "),
    ("¥", "yen "),
    ("§", "section "),
    ("#", "number "),
    ("©", ""),        # ©
    ("®", ""),        # ®
    ("™", ""),        # ™
    ("†", ""),        # † dagger
    ("‡", ""),        # ‡ double dagger
]


# ── individual passes ────────────────────────────────────────────────────────

def _fix_ligatures(text: str) -> str:
    for lig, rep in _LIGATURES.items():
        text = text.replace(lig, rep)
    return text


def _fix_hyphenated_line_breaks(text: str) -> str:
    """Rejoin words split across lines: 'sculp-\nture' → 'sculpture'."""
    return re.sub(r"(\w)-\n(\w)", r"\1\2", text)


def _strip_footnote_markers(text: str) -> str:
    text = re.sub(r"\[\d+\]", "", text)
    # superscript digits immediately after word characters
    text = re.sub(r"(?<=\w)[¹²³⁰-⁹]+", "", text)
    return text


def _strip_numeric_noise(text: str) -> str:
    """
    Remove lines that are just numeric noise from scanned art books:
    - Standalone page/plate numbers: '92'
    - Plate reference lists:         '93, 95-97  99,105  103'
    - Year-only lines:               '1961'
    """
    # lines that are entirely digits, commas, hyphens, spaces (plate ref lines)
    text = re.sub(r"^\s*[\d,\s\-–]+\s*$", "", text, flags=re.MULTILINE)
    return text


def _fix_ocr_errors(text: str) -> str:
    """
    Correct systematic OCR errors common in Internet Archive scans.
    """
    # year OCR: leading 'e' or 'l' before 3 digits that look like a year (e912→1912, l906→1906)
    text = re.sub(r"\b[el]([89]\d{2})\b", r"1\1", text)

    # pronoun 'I' joined to preceding word: 'AllI' → 'All I', 'theI' → 'the I'
    # safe because English words don't legitimately end with capital I after a lowercase
    text = re.sub(r"([a-z])(I)\b", r"\1 I", text)

    # pronoun 'I' joined to following function word: 'Iam' → 'I am', 'Iwas' → 'I was'
    _i_contractions = (
        r"am|was|were|had|have|has|would|could|should|will|can|do|did|don't|"
        r"can't|won't|didn't|hadn't|wasn't|knew|know|think|thought|felt|feel|"
        r"remember|realized|decided|wanted|needed|went|came|saw|said|told|asked|"
        r"found|looked|made|got|took|kept|left|stood|sat|lay|moved|turned|began"
    )
    text = re.sub(rf"\bI({_i_contractions})\b", r"I \1", text, flags=re.IGNORECASE)

    # missing space before a CamelCase boundary in mid-sentence: wordWord → word Word
    # e.g. 'sculptorsMakiura' → 'sculptors Makiura'
    text = re.sub(r"([a-z])([A-Z][a-z])", r"\1 \2", text)

    return text


def _fix_symbols(text: str) -> str:
    for sym, rep in _SYMBOLS:
        text = text.replace(sym, rep)
    return text


def _fix_abbreviations(text: str) -> str:
    for pattern, replacement in _ABBREVIATIONS:
        text = re.sub(pattern, replacement, text)
    return text


def _reflow_paragraphs(text: str) -> str:
    """
    Join soft-wrapped lines within a paragraph into a single line.
    Blank lines (paragraph separators) are preserved.

    Before: "Things which are so far back are not like a part of myself,\nmore like the life..."
    After:  "Things which are so far back are not like a part of myself, more like the life..."
    """
    paragraphs = re.split(r"\n{2,}", text)
    reflowed = []
    for para in paragraphs:
        # join lines within the paragraph; strip trailing spaces each line left behind
        joined = " ".join(line.rstrip() for line in para.splitlines() if line.strip())
        if joined:
            reflowed.append(joined)
    return "\n\n".join(reflowed)


def _fix_whitespace(text: str) -> str:
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


# ── public API ───────────────────────────────────────────────────────────────

def normalize(text: str) -> str:
    """Run the full normalization pipeline on a string."""
    text = _fix_ligatures(text)
    text = _fix_hyphenated_line_breaks(text)
    text = _fix_ocr_errors(text)
    text = _strip_footnote_markers(text)
    text = _strip_numeric_noise(text)
    text = _fix_symbols(text)
    text = _fix_abbreviations(text)
    text = _reflow_paragraphs(text)
    text = _fix_whitespace(text)
    return text


def normalize_file(path: Path) -> None:
    """
    Normalize a chapter .txt file in-place.
    Preserves the leading comment lines (# Title, # Pages: ...).
    """
    content = path.read_text(encoding="utf-8")
    lines = content.split("\n")

    # split header comments from body
    header: list[str] = []
    body_start = 0
    for i, line in enumerate(lines):
        if line.startswith("#"):
            header.append(line)
            body_start = i + 1
        else:
            break

    body = "\n".join(lines[body_start:])
    normalized = normalize(body)

    result = ("\n".join(header) + "\n\n" + normalized) if header else normalized
    path.write_text(result, encoding="utf-8")
    print(f"  Normalized: {path.name}")
