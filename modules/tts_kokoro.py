from __future__ import annotations

import io
from pathlib import Path

import numpy as np
import soundfile as sf
from pydub import AudioSegment

import re

from config import VOICE, SPEED, LANG_CODE, OUTPUT_DIR, MAX_CHAPTER_WORDS

SAMPLE_RATE = 24_000


# ── internal helpers ─────────────────────────────────────────────────────────

def _load_pipeline():
    from kokoro import KPipeline
    print("  Loading Kokoro model...")
    return KPipeline(lang_code=LANG_CODE)


def _read_header(path: Path) -> dict[str, str]:
    """Parse key: value directives from the # comment header of a chapter file."""
    meta: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").split("\n"):
        if not line.startswith("#"):
            break
        # match lines like:  # Voice: bm_george
        m = re.match(r"#\s*(\w+)\s*:\s*(.+)", line)
        if m:
            meta[m.group(1).lower()] = m.group(2).strip()
    return meta


def _read_body(path: Path) -> str:
    """Read chapter text, skipping the metadata comment header."""
    lines = path.read_text(encoding="utf-8").split("\n")
    body = "\n".join(l for l in lines if not l.startswith("#"))
    return body.strip()


def _write_mp3(audio_chunks: list, output_path: Path) -> float:
    """Concatenate float32 audio chunks and export as MP3. Returns duration in seconds."""
    audio = np.concatenate(audio_chunks).astype(np.float32)

    buf = io.BytesIO()
    sf.write(buf, audio, SAMPLE_RATE, format="WAV", subtype="FLOAT")
    buf.seek(0)

    segment = AudioSegment.from_wav(buf)
    segment.export(str(output_path), format="mp3", bitrate="128k")

    return len(audio) / SAMPLE_RATE


# ── paragraph splitter ───────────────────────────────────────────────────────

def _split_into_chunks(text: str, max_words: int) -> list[str]:
    """
    Split text into chunks of at most max_words, always breaking at blank-line
    paragraph boundaries so no paragraph is cut mid-sentence.
    """
    paragraphs = [p.strip() for p in re.split(r"\n\n+", text) if p.strip()]

    chunks: list[str] = []
    current: list[str] = []
    count = 0

    for para in paragraphs:
        pw = len(para.split())
        if count + pw > max_words and current:
            chunks.append("\n\n".join(current))
            current = [para]
            count = pw
        else:
            current.append(para)
            count += pw

    if current:
        chunks.append("\n\n".join(current))

    return chunks


# ── public API ───────────────────────────────────────────────────────────────

def _synth_text(text: str, voice: str, speed: float, mp3_path: Path, pipeline) -> float:
    """Synthesize a text string → mp3_path. Returns duration in seconds."""
    audio_chunks: list = []
    for i, (gs, _ps, audio) in enumerate(pipeline(text, voice=voice, speed=speed)):
        audio_chunks.append(audio)
        preview = gs[:60].replace("\n", " ")
        print(f"     seg {i+1:>3}: {preview!r}", end="\r", flush=True)
    print()

    if not audio_chunks:
        return 0.0

    duration = _write_mp3(audio_chunks, mp3_path)
    print(f"     saved {mp3_path.name}  ({duration/60:.1f} min)")
    return duration


def synthesize_chapter(
    txt_path: Path,
    output_dir: Path = OUTPUT_DIR,
    pipeline=None,
) -> list[Path]:
    """
    Convert one chapter .txt → one or more .mp3 files.

    If the chapter exceeds MAX_CHAPTER_WORDS it is split at paragraph boundaries
    and produces 02_sculptors_part01.mp3, 02_sculptors_part02.mp3, etc.
    The source .txt is never modified.
    """
    if pipeline is None:
        pipeline = _load_pipeline()

    output_dir.mkdir(exist_ok=True)

    meta = _read_header(txt_path)
    voice = meta.get("voice", VOICE)
    speed = float(meta.get("speed", SPEED))

    text = _read_body(txt_path)
    if not text:
        print(f"  Skipping (empty): {txt_path.name}")
        return []

    word_count = len(text.split())
    parts = (
        _split_into_chunks(text, MAX_CHAPTER_WORDS)
        if MAX_CHAPTER_WORDS and word_count > MAX_CHAPTER_WORDS
        else [text]
    )

    n = len(parts)
    label = f"{n} parts" if n > 1 else "1 part"
    print(f"  → {txt_path.name}  [{word_count} words, {label}, voice={voice}, speed={speed}]")

    results: list[Path] = []
    for idx, chunk in enumerate(parts, 1):
        if n == 1:
            mp3_path = output_dir / (txt_path.stem + ".mp3")
        else:
            mp3_path = output_dir / f"{txt_path.stem}_part{idx:02d}.mp3"

        duration = _synth_text(chunk, voice, speed, mp3_path, pipeline)
        if duration > 0:
            results.append(mp3_path)

    return results


def synthesize_all(
    txt_files: list[Path],
    output_dir: Path = OUTPUT_DIR,
) -> list[Path]:
    """Synthesize a list of .txt files in order."""
    if not txt_files:
        return []

    pipeline = _load_pipeline()
    results: list[Path] = []

    for i, txt in enumerate(txt_files, 1):
        print(f"\n[{i}/{len(txt_files)}] {txt.name}")
        results.extend(synthesize_chapter(txt, output_dir, pipeline))

    return results
