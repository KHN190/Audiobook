# PDF → Audiobook

Converts a scanned PDF book to MP3 audiobooks using [Kokoro TTS](https://github.com/hexgrad/kokoro) or [Chatterbox TTS](https://github.com/resemble-ai/chatterbox) (voice cloning).

I originally used an excerpt of Isamu Noguchi's talk, to generate his own autobigraphy.

[![Isamu Noguchi Talk](https://img.youtube.com/vi/7Y05dzPTnq8/0.jpg)](https://www.youtube.com/watch?v=7Y05dzPTnq8)

Here's where you can listen to him talking about [himself](voice_sample/chapter01.mp3)

## Requirements

- Python 3.11+
- ffmpeg

```bash
brew install python@3.11 ffmpeg
```

## Setup

```bash
python3.11 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

## Workflow

### Extract

PDF → `chapters/*.txt`

```bash
.venv/bin/python pipeline.py extract book.pdf
```

### Review

Optional: edit `chapters/*.txt` manually.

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

Add `# Speed: 0.9` to slow down a specific chapter.

### Normalize

```bash
.venv/bin/python pipeline.py normalize        # all chapters
.venv/bin/python pipeline.py normalize 2      # chapter 2 only
```

### Synthesize

`chapters/*.txt` → `output/*.mp3`

```bash
# Kokoro TTS (default)
.venv/bin/python pipeline.py synthesize       # all chapters
.venv/bin/python pipeline.py synthesize 1     # chapter 1 only (good for testing)

# Chatterbox TTS — voice cloning from a reference audio file
.venv/bin/python pipeline.py synthesize --engine chatterbox --voice-sample /path/to/speaker.wav
.venv/bin/python pipeline.py synthesize 1 --engine chatterbox --voice-sample /path/to/speaker.wav
```

Chapters longer than `MAX_CHAPTER_WORDS` (default: 4000) are automatically split at paragraph boundaries into `_part01.mp3`, `_part02.mp3`, etc.

### Or...

Run everything:

```bash
# Kokoro TTS
.venv/bin/python pipeline.py run book.pdf

# Chatterbox TTS
.venv/bin/python pipeline.py run book.pdf --engine chatterbox --voice-sample /path/to/speaker.wav # or .mp3
```

## Output

`*.mp3` under `/output`.

## Configuration

Edit `config.py` to change defaults:

| Setting | Default | Description |
|---|---|---|
| `VOICE` | `af_heart` | Default TTS voice |
| `SPEED` | `0.8` | Playback speed |
| `MAX_CHAPTER_WORDS` | `4000` | Auto-split threshold |
| `MIN_READABLE_RATIO` | `0.45` | Garbage page filter sensitivity |
