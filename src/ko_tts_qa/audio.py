"""Waveform checks that need no speech recognition."""
from __future__ import annotations

import numpy as np

from .reading import hangul_only

SECONDS_PER_SYLLABLE = (0.10, 0.30)
MAX_PAUSE = 1.0
_FRAME = 0.02


def _longest_run(mask: np.ndarray) -> int:
    run = best = 0
    for x in mask:
        run = run + 1 if x else 0
        best = max(best, run)
    return best


def audio_flags(wav: np.ndarray, sr: int, spoken: str,
                seconds_per_syllable: tuple[float, float] = SECONDS_PER_SYLLABLE) -> list[str]:
    """Return reasons the clip looks broken; an empty list means it passed.

    spoken must be the Hangul reading (see Reader), because its length is compared with the duration.
    """
    wav = np.asarray(wav, dtype=np.float32)
    if wav.ndim == 2:
        wav = wav.mean(axis=1)
    frame = int(sr * _FRAME)
    m = len(wav) // frame
    if m < 5:
        return ["too short"]
    if float(np.abs(wav).max()) < 1e-4:
        return ["silent"]

    flags = []
    per = len(wav) / sr / max(1, len(hangul_only(spoken)))
    if not seconds_per_syllable[0] <= per <= seconds_per_syllable[1]:
        flags.append(f"odd duration ({per:.2f}s per syllable)")
    if np.mean(np.abs(wav) > 0.985) > 0.0005:
        flags.append("clipping")

    frames = wav[: m * frame].reshape(m, frame)
    rms = np.sqrt((frames ** 2).mean(axis=1) + 1e-12)
    db = 20 * np.log10(rms / rms.max())
    pause = _longest_run(db < -40) * _FRAME
    if pause >= MAX_PAUSE:
        flags.append(f"long pause ({pause:.1f}s)")

    loud = db > -25
    if loud.sum() > 5:
        spec = np.abs(np.fft.rfft(frames[loud] * np.hanning(frame), axis=1)) + 1e-9
        flatness = np.exp(np.log(spec).mean(axis=1)) / spec.mean(axis=1)
        if np.mean(flatness > 0.45) > 0.08:
            flags.append("noise")
    typical = np.median(rms[rms > rms.max() * 0.05])
    if (rms > typical * 5).sum() >= 2:
        flags.append("loud burst")
    return flags
