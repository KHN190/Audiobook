from __future__ import annotations
from pathlib import Path

BASE_DIR = Path(__file__).parent
CHAPTERS_DIR = BASE_DIR / "chapters"
OUTPUT_DIR = BASE_DIR / "output"

# Kokoro TTS
VOICE = "af_heart"   # American English female; see kokoro docs for alternatives
SPEED = 0.8
LANG_CODE = "a"      # 'a' = American English, 'b' = British English

# Pages whose first heading line matches these patterns are skipped (front/back matter)
SKIP_PAGE_PATTERNS = [
    r"^table\s+of\s+contents",
    r"^contents$",
    r"^index$",
    r"^bibliography$",
    r"^references$",
    r"^acknowledgements?$",
    r"^list\s+of\s+(figures|illustrations|plates)",
    r"^foreword$",
    r"^preface$",
    r"^chronology$",
    r"^colophon$",
    r"^photo\s+credits?$",
    r"^illustration\s+credits?$",
]

# Pages with fewer words than this are skipped (covers, blank pages, plate pages)
MIN_PAGE_WORDS = 30

# Pages where fewer than this fraction of tokens are real ascii words are treated
# as plate/garbage pages and skipped (OCR noise from scanned artwork)
MIN_READABLE_RATIO = 0.45

# Detected chapters with fewer words than this are merged into previous chapter
MIN_CHAPTER_WORDS = 150

# Chapters longer than this word count are auto-split at paragraph boundaries
# before synthesis. Each part becomes a separate MP3 (e.g. 02_sculptors_part01.mp3).
# Set to 0 to disable auto-splitting.
MAX_CHAPTER_WORDS = 4000

# Chapter heading patterns (matched against stripped first-line text)
CHAPTER_PATTERNS = [
    r"^chapter\s+\w+",
    r"^part\s+[ivxlc\d]+",
    r"^\d+\.\s+\w+",
    r"^[IVXLC]+\.\s+\w+",
]
