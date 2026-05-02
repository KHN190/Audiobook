# PDF → Audiobook Pipeline

Converts a scanned PDF book to MP3 audiobooks using [Kokoro TTS](https://github.com/hexgrad/kokoro) (local, free, high quality). Includes a manual text validation step between extraction and synthesis.

## Requirements

- Python 3.11+ (via Homebrew: `brew install python@3.11`)
- ffmpeg (`brew install ffmpeg`)

## Setup

```bash
python3.11 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

## Workflow

### 1. Extract — PDF → `chapters/*.txt`

```bash
.venv/bin/python pipeline.py extract book.pdf
```

Detects chapter boundaries by font size and heading patterns. Skips plate pages, library stamps, and front/back matter. Each chapter is saved as a numbered text file with a metadata header.

### 2. Review — edit `chapters/*.txt` manually

Open the `.txt` files in any editor. The header lines (starting with `#`) control per-chapter settings:

```
# Chapter Title
# Voice: bm_george
# Pages: 9-14 | Words: 548
```

**Available voices:**

| Voice | Character |
|---|---|
| `bm_george` | British male, distinguished (good for older narrators) |
| `bm_lewis` | British male, warmer |
| `am_michael` | American male, mid-range |
| `am_adam` | American male, lighter |
| `af_heart` | American female |

You can also add `# Speed: 0.9` to slow down a specific chapter.

### 3. Normalize — clean text for TTS (optional)

```bash
.venv/bin/python pipeline.py normalize        # all chapters
.venv/bin/python pipeline.py normalize 2      # chapter 2 only
```

Fixes OCR artifacts, abbreviations, symbols, hyphenated line breaks, and plate-number noise from scanned art books. Runs paragraph reflow so wrapped lines become continuous sentences.

### 4. Synthesize — `chapters/*.txt` → `output/*.mp3`

```bash
.venv/bin/python pipeline.py synthesize       # all chapters
.venv/bin/python pipeline.py synthesize 1     # chapter 1 only (good for testing)
```

Chapters longer than `MAX_CHAPTER_WORDS` (default: 4000) are automatically split at paragraph boundaries into `_part01.mp3`, `_part02.mp3`, etc. Source `.txt` files are never modified.

### Full unattended run

```bash
.venv/bin/python pipeline.py run book.pdf
```

Runs extract → normalize → synthesize with no manual gate.

## Output

```
output/
  01_opening.mp3
  02_sculptors_part01.mp3
  02_sculptors_part02.mp3
  ...
  10_mountain.mp3
```

## Configuration

Edit `config.py` to change defaults:

| Setting | Default | Description |
|---|---|---|
| `VOICE` | `af_heart` | Default TTS voice |
| `SPEED` | `0.8` | Playback speed |
| `MAX_CHAPTER_WORDS` | `4000` | Auto-split threshold |
| `MIN_READABLE_RATIO` | `0.45` | Garbage page filter sensitivity |
