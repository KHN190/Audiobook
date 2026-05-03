#!/usr/bin/env python3
"""
PDF → Audiobook pipeline

Commands
--------
  extract  <pdf>             PDF → chapters/*.txt  (phase 1)
  normalize [N]              normalize chapters/*.txt in-place  (all or chapter N)
  synthesize [--engine E]    chapters/*.txt → output/*.mp3  (phase 2)
  run <pdf> [--engine E]     full unattended pipeline

Engines
-------
  kokoro      Kokoro TTS — fast, high quality, no voice sample needed  (default)
  chatterbox  Chatterbox TTS — voice cloning from voice_samples/voice.wav

Typical workflow
----------------
  python pipeline.py extract  book.pdf
  # review / edit chapters/*.txt manually
  python pipeline.py normalize          # optional: auto-fix abbreviations etc.
  python pipeline.py synthesize --engine chatterbox
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from config import CHAPTERS_DIR, OUTPUT_DIR
from modules.pdf_extractor import extract_pages
from modules.chapter_detector import detect_chapters, save_chapters
from modules.text_normalizer import normalize_file


# ── engine loader ─────────────────────────────────────────────────────────────

def _get_tts(engine: str):
    if engine == "chatterbox":
        from modules.tts_chatterbox import synthesize_all, synthesize_chapter
    else:
        from modules.tts_kokoro import synthesize_all, synthesize_chapter
    return synthesize_all, synthesize_chapter


# ── commands ─────────────────────────────────────────────────────────────────

def cmd_extract(pdf: str) -> None:
    path = Path(pdf)
    if not path.exists():
        sys.exit(f"Error: file not found — {pdf}")

    print(f"\n=== EXTRACT: {path.name} ===")
    pages = extract_pages(str(path))
    skipped = sum(1 for p in pages if p["skip"])
    print(f"Pages total: {len(pages)}  |  skipped: {skipped}  |  kept: {len(pages)-skipped}")

    print("\nDetecting chapters...")
    chapters = detect_chapters(pages)
    print(f"Found {len(chapters)} chapter(s)\n")

    save_chapters(chapters, CHAPTERS_DIR)

    print(f"\nDone. Review {CHAPTERS_DIR}/ before synthesizing.")
    print("Next step:  python pipeline.py normalize   (optional)")
    print("            python pipeline.py synthesize")


def cmd_normalize(chapter_num: int | None = None) -> None:
    txt_files = sorted(CHAPTERS_DIR.glob("*.txt"))
    if not txt_files:
        sys.exit(f"No .txt files in {CHAPTERS_DIR}/  — run 'extract' first.")

    if chapter_num is not None:
        prefix = f"{chapter_num:02d}_"
        txt_files = [f for f in txt_files if f.name.startswith(prefix)]
        if not txt_files:
            sys.exit(f"No file matching {prefix}*.txt found in {CHAPTERS_DIR}/")

    print(f"\n=== NORMALIZE: {len(txt_files)} file(s) ===")
    for f in txt_files:
        normalize_file(f)
    print("Done.")


def cmd_synthesize(
    chapter_num: int | None = None,
    engine: str = "kokoro",
    voice_sample: str | None = None,
) -> None:
    txt_files = sorted(CHAPTERS_DIR.glob("*.txt"))
    if not txt_files:
        sys.exit(f"No .txt files in {CHAPTERS_DIR}/  — run 'extract' first.")

    if chapter_num is not None:
        prefix = f"{chapter_num:02d}_"
        txt_files = [f for f in txt_files if f.name.startswith(prefix)]
        if not txt_files:
            sys.exit(f"No file matching {prefix}*.txt found in {CHAPTERS_DIR}/")

    print(f"\n=== SYNTHESIZE [{engine}]: {len(txt_files)} chapter(s) → {OUTPUT_DIR}/ ===")
    synthesize_all, _ = _get_tts(engine)

    kwargs = {}
    if engine == "chatterbox" and voice_sample is not None:
        kwargs["voice_sample"] = voice_sample

    results = synthesize_all(txt_files, OUTPUT_DIR, **kwargs)
    print(f"\nDone. {len(results)} MP3(s) saved to {OUTPUT_DIR}/")


def cmd_run(pdf: str, engine: str = "kokoro", voice_sample: str | None = None) -> None:
    cmd_extract(pdf)
    cmd_normalize()
    cmd_synthesize(engine=engine, voice_sample=voice_sample)


# ── CLI ───────────────────────────────────────────────────────────────────────

def _add_engine_args(p) -> None:
    p.add_argument(
        "--engine",
        choices=["kokoro", "chatterbox"],
        default="kokoro",
        help="TTS engine: kokoro (default) or chatterbox (voice cloning)",
    )
    p.add_argument(
        "--voice-sample",
        metavar="PATH",
        default=None,
        help="Path to reference audio file for Chatterbox voice cloning (.wav or .mp3)",
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="PDF → Audiobook pipeline",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("extract", help="PDF → chapters/*.txt")
    p.add_argument("pdf", help="Path to the PDF file")

    p = sub.add_parser("normalize", help="Normalize chapter text for TTS")
    p.add_argument(
        "chapter",
        nargs="?",
        type=int,
        metavar="N",
        help="Chapter number to normalize (omit = all)",
    )

    p = sub.add_parser("synthesize", help="chapters/*.txt → output/*.mp3")
    p.add_argument(
        "chapter",
        nargs="?",
        type=int,
        metavar="N",
        help="Chapter number to synthesize (omit = all)",
    )
    _add_engine_args(p)

    p = sub.add_parser("run", help="Full pipeline (no manual gate)")
    p.add_argument("pdf", help="Path to the PDF file")
    _add_engine_args(p)

    args = parser.parse_args()

    if args.command == "extract":
        cmd_extract(args.pdf)
    elif args.command == "normalize":
        cmd_normalize(getattr(args, "chapter", None))
    elif args.command == "synthesize":
        cmd_synthesize(
            getattr(args, "chapter", None),
            engine=args.engine,
            voice_sample=args.voice_sample,
        )
    elif args.command == "run":
        cmd_run(args.pdf, engine=args.engine, voice_sample=args.voice_sample)


if __name__ == "__main__":
    main()
