from __future__ import annotations

import gc
import io
import re
from pathlib import Path

import numpy as np
import soundfile as sf
from pydub import AudioSegment

from config import OUTPUT_DIR, MAX_CHAPTER_WORDS


def _free_mps():
    try:
        import torch
        if torch.backends.mps.is_available():
            torch.mps.empty_cache()
    except Exception:
        pass

_DEVICE = "mps"
_MAX_CHARS_PER_CALL = 300


def _load_model():
    from chatterbox.tts_turbo import ChatterboxTurboTTS
    print(f"  Loading Chatterbox Turbo model (device={_DEVICE})...")
    return ChatterboxTurboTTS.from_pretrained(device=_DEVICE)


def _read_header(path: Path) -> dict[str, str]:
    meta: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").split("\n"):
        if not line.startswith("#"):
            break
        m = re.match(r"#\s*(\w+)\s*:\s*(.+)", line)
        if m:
            meta[m.group(1).lower()] = m.group(2).strip()
    return meta


def _read_body(path: Path) -> str:
    lines = path.read_text(encoding="utf-8").split("\n")
    body = "\n".join(l for l in lines if not l.startswith("#"))
    return body.strip()


def _write_mp3(audio_array: np.ndarray, sample_rate: int, output_path: Path) -> float:
    audio = audio_array.astype(np.float32)

    buf = io.BytesIO()
    sf.write(buf, audio, sample_rate, format="WAV", subtype="FLOAT")
    buf.seek(0)

    segment = AudioSegment.from_wav(buf)
    segment.export(str(output_path), format="mp3", bitrate="128k")

    return len(audio) / sample_rate


def _split_into_chunks(text: str, max_words: int) -> list[str]:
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


def _split_sentences(text: str, max_chars: int) -> list[str]:
    raw = re.split(r'(?<=[.!?])\s+', text.strip())
    sentences = [s.strip() for s in raw if s.strip()]

    utterances: list[str] = []
    current: list[str] = []
    count = 0

    for sent in sentences:
        sc = len(sent)
        if count + sc > max_chars and current:
            utterances.append(" ".join(current))
            current = [sent]
            count = sc
        else:
            current.append(sent)
            count += sc + 1  # +1 for the joining space

    if current:
        utterances.append(" ".join(current))

    return _merge_utterances(utterances, max_chars)


def _merge_utterances(utterances: list[str], max_chars: int) -> list[str]:
    if not utterances:
        return utterances
    merged = [utterances[0]]
    for utt in utterances[1:]:
        combined = merged[-1] + " " + utt
        if len(combined) <= max_chars:
            merged[-1] = combined
        else:
            merged.append(utt)
    return merged


def _generate_one(text: str, voice_sample: str | None, model) -> np.ndarray:
    kwargs: dict = {}
    if voice_sample:
        kwargs["audio_prompt_path"] = voice_sample
    wav = model.generate(text, **kwargs)
    try:
        audio = wav.squeeze().cpu().numpy()
    except AttributeError:
        audio = np.array(wav).squeeze()
    del wav
    if audio.ndim > 1:
        audio = audio[0]
    return audio.astype(np.float32)


def _synth_text(
    text: str,
    voice_sample: str | None,
    mp3_path: Path,
    model,
) -> float:
    utterances = _split_sentences(text, _MAX_CHARS_PER_CALL)
    total = len(utterances)
    print(f"     {total} utterances")

    tmp_dir = mp3_path.parent / ".tmp"
    tmp_dir.mkdir(exist_ok=True)
    stem = mp3_path.stem

    chunks: list[np.ndarray] = []
    for i, utt in enumerate(utterances, 1):
        tmp_path = tmp_dir / f"{stem}_utt{i:04d}.npy"
        if tmp_path.exists():
            print(f"     utterance {i}/{total}: resuming from cache", end="\r", flush=True)
            chunks.append(np.load(str(tmp_path)))
        else:
            print(f"     utterance {i}/{total}: {len(utt)} chars...", end="\r", flush=True)
            audio = _generate_one(utt, voice_sample, model)
            np.save(str(tmp_path), audio)
            chunks.append(audio)
            _free_mps()

    print()
    if not chunks:
        return 0.0

    audio = np.concatenate(chunks)
    del chunks
    gc.collect()
    _free_mps()
    duration = _write_mp3(audio, model.sr, mp3_path)
    del audio

    for i in range(1, total + 1):
        tmp_path = tmp_dir / f"{stem}_utt{i:04d}.npy"
        tmp_path.unlink(missing_ok=True)

    print(f"     saved {mp3_path.name}  ({duration/60:.1f} min)")
    return duration


def synthesize_chapter(
    txt_path: Path,
    output_dir: Path = OUTPUT_DIR,
    model=None,
    voice_sample: str | None = None,
) -> list[Path]:
    if model is None:
        model = _load_model()

    output_dir.mkdir(exist_ok=True)

    meta = _read_header(txt_path)
    if voice_sample is None:
        voice_sample = meta.get("voice_sample", None)

    text = _read_body(txt_path)
    if not text:
        print(f"  Skipping (empty): {txt_path.name}")
        return []

    if voice_sample and not Path(voice_sample).exists():
        print(f"  WARNING: voice sample not found at {voice_sample!r} — using Chatterbox default voice")
        voice_sample = None

    word_count = len(text.split())
    parts = (
        _split_into_chunks(text, MAX_CHAPTER_WORDS)
        if MAX_CHAPTER_WORDS and word_count > MAX_CHAPTER_WORDS
        else [text]
    )

    n = len(parts)
    label = f"{n} parts" if n > 1 else "1 part"
    sample_name = Path(voice_sample).name if voice_sample else "default"
    print(f"  → {txt_path.name}  [{word_count} words, {label}, voice={sample_name}]")

    results: list[Path] = []
    for idx, chunk in enumerate(parts, 1):
        if n == 1:
            mp3_path = output_dir / (txt_path.stem + ".mp3")
        else:
            mp3_path = output_dir / f"{txt_path.stem}_part{idx:02d}.mp3"

        if mp3_path.exists():
            print(f"     skipping (already exists): {mp3_path.name}")
            results.append(mp3_path)
            continue

        duration = _synth_text(chunk, voice_sample, mp3_path, model)
        _free_mps()
        gc.collect()
        if duration > 0:
            results.append(mp3_path)

    return results


def synthesize_all(
    txt_files: list[Path],
    output_dir: Path = OUTPUT_DIR,
    voice_sample: str | None = None,
) -> list[Path]:
    if not txt_files:
        return []

    model = _load_model()
    results: list[Path] = []

    for i, txt in enumerate(txt_files, 1):
        print(f"\n[{i}/{len(txt_files)}] {txt.name}")
        results.extend(synthesize_chapter(txt, output_dir, model, voice_sample=voice_sample))

    return results
