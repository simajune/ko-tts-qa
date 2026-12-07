"""Compare what was meant to be said with what a recognizer heard."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from difflib import SequenceMatcher

from .reading import Reader, hangul_only

FAIL_RATIO, REVIEW_RATIO = 0.75, 0.88


@dataclass
class Match:
    ratio: float
    reasons: list[str] = field(default_factory=list)

    @property
    def needs_review(self) -> bool:
        """Passed, but similar enough to a misreading that a person should listen."""
        return not self.reasons and self.ratio < REVIEW_RATIO


def compare(script: str, heard: str, reader: Reader | None = None) -> Match:
    """Both sides go through the same Reader, so '7개' and '일곱 개' count as equal."""
    reader = reader or Reader()
    want, got = hangul_only(reader(script)), hangul_only(reader(heard))
    if not want:
        raise ValueError(f"nothing to compare in script: {script!r}")
    ratio = SequenceMatcher(None, want, got, autojunk=False).ratio()
    reasons = []
    if ratio < FAIL_RATIO:
        reasons.append(f"low match ({ratio:.2f})")
    length = len(got) / len(want)
    if length > 1.3:
        reasons.append(f"extra speech ({length:.1f}x)")
    elif length < 0.75:
        reasons.append(f"missing speech ({length:.1f}x)")
    for m in re.finditer(r"(.{2,8}?)\1", got):
        if m.group(0) not in want:
            # Two-syllable echoes are common in normal Korean, so require a whole repeated word.
            if len(m.group(1)) >= 3 or re.search(rf"(?<!\S){m.group(1)}\s+{m.group(1)}(?!\S)", heard):
                reasons.append(f"repeated '{m.group(1)}'")
                break
    return Match(ratio, reasons)
