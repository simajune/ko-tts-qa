from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .audio import audio_flags
from .match import compare
from .pitch import THRESHOLD, median_pitch, pitch_jumps
from .reading import Reader


def load_manifest(path: Path) -> list[dict]:
    rows = []
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        row = json.loads(line)
        if "file" not in row or "text" not in row:
            raise ValueError(f"{path}:{n}: each line needs 'file' and 'text'")
        row["path"] = path.parent / row["file"]
        rows.append(row)
    if not rows:
        raise ValueError(f"{path}: empty manifest")
    return rows


def transcribe(rows: list[dict], model_name: str) -> None:
    try:
        import whisper
    except ImportError as e:
        raise ImportError("--whisper needs openai-whisper: pip install 'ko-tts-qa[whisper]'") from e
    model = whisper.load_model(model_name)
    for row in rows:
        if "heard" not in row:
            row["heard"] = model.transcribe(str(row["path"]), language="ko", temperature=0.0,
                                            condition_on_previous_text=False)["text"].strip()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="ko-tts-qa", description="Korean TTS text normalization and audio checks")
    ap.add_argument("--dict", type=Path, help="JSON object of exact replacements, e.g. {\"iPhone\": \"아이폰\"}")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("read", help="print the Hangul reading of text (or stdin)")
    r.add_argument("text", nargs="*")
    c = sub.add_parser("check", help="check every clip in a JSONL manifest")
    c.add_argument("manifest", type=Path)
    c.add_argument("--whisper", metavar="MODEL", help="transcribe clips that have no 'heard' field")
    p = sub.add_parser("pitch", help="find pitch jumps between neighbouring clips")
    p.add_argument("manifest", type=Path)
    p.add_argument("--threshold", type=float, default=THRESHOLD, help="semitones (default %(default)s)")
    args = ap.parse_args(argv)

    try:
        reader = Reader(json.loads(args.dict.read_text(encoding="utf-8")) if args.dict else None)
        if args.cmd == "read":
            print(reader(" ".join(args.text) if args.text else sys.stdin.read().rstrip("\n")))
            return 0
        import soundfile as sf
        rows = load_manifest(args.manifest)
        if args.cmd == "pitch":
            jumps = pitch_jumps([median_pitch(*sf.read(x["path"], dtype="float32")) for x in rows],
                                [x.get("para") for x in rows], args.threshold)
            for i, d in jumps.items():
                print(f"JUMP {rows[i]['file']} {d:+.1f} semitones | {rows[i]['text']}")
            print(f"{len(rows)} clips, {len(jumps)} pitch jumps")
            return int(bool(jumps))
        if args.whisper:
            transcribe(rows, args.whisper)
        failed = review = compared = 0
        for x in rows:
            wav, sr = sf.read(x["path"], dtype="float32")
            reasons, look = audio_flags(wav, sr, reader(x["text"])), False
            if "heard" in x:
                compared += 1
                m = compare(x["text"], x["heard"], reader)
                reasons, look = reasons + m.reasons, m.needs_review
            if reasons:
                failed += 1
                print(f"FAIL {x['file']} {', '.join(reasons)} | {x['text']}")
            elif look:
                review += 1
                print(f"REVIEW {x['file']} match {m.ratio:.2f} | {x['text']} | heard: {x['heard']}")
        print(f"{len(rows)} clips, {failed} failed, {review} to review, {compared} compared with a transcript")
        return int(bool(failed))
    except (OSError, ValueError, ImportError, RuntimeError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
