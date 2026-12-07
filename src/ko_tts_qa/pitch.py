"""Find sentences whose pitch jumps away from their neighbours."""
from __future__ import annotations

from typing import Sequence

import numpy as np

THRESHOLD = 3.5  # semitones


def median_pitch(wav: np.ndarray, sr: int) -> float:
    """Median F0 in semitones (12*log2 Hz), or NaN when there is too little voiced speech."""
    try:
        import librosa
    except ImportError as e:
        raise ImportError("pitch checks need librosa: pip install 'ko-tts-qa[pitch]'") from e
    wav = np.asarray(wav, dtype=np.float32)
    if wav.ndim == 2:
        wav = wav.mean(axis=1)
    y = librosa.resample(wav, orig_sr=sr, target_sr=16000)
    f0, voiced, _ = librosa.pyin(y, fmin=70, fmax=400, sr=16000, frame_length=1024)
    f0 = f0[voiced & ~np.isnan(f0)]
    return float(12 * np.log2(np.median(f0))) if len(f0) > 5 else float("nan")


def pitch_jumps(pitches: Sequence[float], paragraphs: Sequence[object] | None = None,
                threshold: float = THRESHOLD) -> dict[int, float]:
    """{index: semitones off} for sentences far from the median of up to two neighbours on each side.

    Neighbours must share a paragraph; with fewer than two, the overall median is used.
    """
    p = np.asarray(pitches, dtype=float)
    paras = list(paragraphs) if paragraphs is not None else [None] * len(p)
    if len(paras) != len(p):
        raise ValueError("pitches and paragraphs differ in length")
    if not len(p) or np.isnan(p).all():
        return {}
    overall, out = float(np.nanmedian(p)), {}
    for i, value in enumerate(p):
        if np.isnan(value):
            continue
        near = [p[j] for j in range(max(0, i - 2), min(len(p), i + 3))
                if j != i and paras[j] == paras[i] and not np.isnan(p[j])]
        diff = float(value - (np.median(near) if len(near) >= 2 else overall))
        if abs(diff) >= threshold:
            out[i] = diff
    return out
