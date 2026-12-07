"""Turn digits, units and Latin acronyms in Korean text into the Hangul a speaker would say."""
from __future__ import annotations

import re
from typing import Iterable, Mapping

_DIGITS = "영일이삼사오육칠팔구"
_PHONE_DIGITS = "공일이삼사오육칠팔구"
_BIG_UNITS = ("", "만", "억", "조", "경")
_NATIVE_TENS = ("", "열", "스물", "서른", "마흔", "쉰", "예순", "일흔", "여든", "아흔")
_NATIVE_ONES = ("", "한", "두", "세", "네", "다섯", "여섯", "일곱", "여덟", "아홉")

# Counters that take native numerals (한, 두, 세 ...) up to 99.
NATIVE_COUNTERS = (
    "시간", "마리", "사람", "군데", "가지", "켤레", "그루", "송이", "차례", "번째",
    "개", "명", "대", "곳", "척", "번", "달", "살", "잔", "병", "권", "장", "벌", "채", "배", "쌍", "줄", "건", "편",
)
# Words that merely start with one of the counters above but take Sino-Korean numerals.
SINO_EXCEPTIONS = ("개월", "개국", "개년", "달러", "번지", "번길", "번가", "시간제", "배럴",
                   "대양", "대륙", "대 대통령", "대 국회", "대 총선", "대 대선")

_SYMBOL_UNITS = {
    "%p": "퍼센트포인트", "%": "퍼센트", "℃": "도", "°C": "도",
    "km": "킬로미터", "cm": "센티미터", "mm": "밀리미터", "m": "미터",
    "kg": "킬로그램", "mg": "밀리그램", "g": "그램", "L": "리터",
    "GB": "기가바이트", "MB": "메가바이트", "TB": "테라바이트",
    "GW": "기가와트", "MW": "메가와트", "kW": "킬로와트", "kV": "킬로볼트",
}
_LETTERS = dict(zip(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZ",
    "에이 비 씨 디 이 에프 지 에이치 아이 제이 케이 엘 엠 엔 오 피 큐 알 에스 티 유 브이 더블유 엑스 와이 제트".split(),
))

_NUM = r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?"


def _alternatives(words: Iterable[str]) -> str:
    return "|".join(re.escape(w) for w in sorted(words, key=len, reverse=True))


_SINO_UNIT = _alternatives(SINO_EXCEPTIONS)
_NATIVE_UNIT = _alternatives(NATIVE_COUNTERS)
_SYMBOL_UNIT = _alternatives(_SYMBOL_UNITS)
_RANGE_UNIT = f"{_SINO_UNIT}|{_NATIVE_UNIT}|{_SYMBOL_UNIT}|[만억조]|년|월|일|시|분|초|원|세|층|위|도"


def sino(n: int) -> str:
    """Sino-Korean reading: 12345 -> '만 이천삼백사십오'."""
    if n < 0:
        return "마이너스 " + sino(-n)
    if n == 0:
        return "영"
    if n >= 10 ** (4 * len(_BIG_UNITS)):
        raise ValueError(f"number too large: {n}")
    groups, power = [], 0
    while n:
        n, chunk = divmod(n, 10000)
        if chunk:
            s = ""
            for place, name in ((1000, "천"), (100, "백"), (10, "십"), (1, "")):
                d, chunk = divmod(chunk, place)
                if d:
                    s += ("" if d == 1 and name else _DIGITS[d]) + name
            groups.append((s, power, n == 0))
        power += 1
    return " ".join(
        "만" if (s == "일" and p == 1 and leading) else s + _BIG_UNITS[p]
        for s, p, leading in reversed(groups)
    )


def native(n: int) -> str:
    """Native reading before a counter: 3 -> '세', 20 -> '스무'. Falls back to Sino outside 1-99."""
    if not 1 <= n <= 99:
        return sino(n)
    return "스무" if n == 20 else _NATIVE_TENS[n // 10] + _NATIVE_ONES[n % 10]


def _number(s: str) -> str:
    whole, _, frac = s.replace(",", "").partition(".")
    out = sino(int(whole))
    return f"{out} 점 {''.join(_DIGITS[int(c)] for c in frac)}" if frac else out


def _phone(m: re.Match) -> str:
    return " ".join("".join(_PHONE_DIGITS[int(c)] for c in part) for part in m.group(0).split("-"))


def _event_date(m: re.Match) -> str:
    """6·25 -> 육이오, 5·18 -> 오일팔, 12·12 -> 십이십이."""
    month, day = m.groups()
    return sino(int(month)) + (sino(12) if (month, day) == ("12", "12") else "".join(_DIGITS[int(c)] for c in day))


def _hour(h: int) -> str:
    return native(h) if 1 <= h <= 12 else sino(h)


def _clock(m: re.Match) -> str:
    h, minute = int(m.group(1)), int(m.group(2))
    return f"{_hour(h)} 시" + (f" {sino(minute)} 분" if minute else "")


def _month(m: re.Match) -> str:
    return {6: "유", 10: "시"}.get(int(m.group(1)), sino(int(m.group(1)))) + "월"


def _counter(m: re.Match) -> str:
    raw, unit = m.group(1).replace(",", ""), m.group(2)
    if "." in raw:
        return f"{_number(raw)} {unit}"
    n = int(raw)
    if unit == "번째" and n == 1:
        return "첫 번째"
    if unit == "대" and n % 10 == 0:  # 20대 = people in their twenties, 30대 기업 = top 30
        return f"{sino(n)} 대"
    return f"{native(n)} {unit}"


class Reader:
    """Callable normalizer.

    words: exact replacements applied first, e.g. {"iPhone": "아이폰", "119": "일일구"}.
    rules: (regex, replacement) pairs applied after words.
    on_unknown: what to do with Latin words that are not acronyms: "keep" or "error".
    """

    def __init__(self, words: Mapping[str, str] | None = None,
                 rules: Iterable[tuple[str, str]] = (), on_unknown: str = "keep"):
        if on_unknown not in ("keep", "error"):
            raise ValueError("on_unknown must be 'keep' or 'error'")
        self.words = dict(words or {})
        self._words_re = re.compile(
            "|".join(self._word_pattern(w) for w in sorted(self.words, key=len, reverse=True))) if self.words else None
        self.rules = [(re.compile(p), r) for p, r in rules]
        self.on_unknown = on_unknown

    @staticmethod
    def _word_pattern(w: str) -> str:
        """Do not match inside a longer number or Latin word ('119' must not hit '1190')."""
        if not w:
            raise ValueError("empty word in dictionary")
        edge = lambda c: r"\d" if c.isdigit() else "A-Za-z" if c.isascii() and c.isalpha() else ""
        a, b = edge(w[0]), edge(w[-1])
        return (f"(?<![{a}])" if a else "") + re.escape(w) + (f"(?![{b}])" if b else "")

    def __call__(self, text: str) -> str:
        t = text
        if self._words_re:
            t = self._words_re.sub(lambda m: self.words[m.group(0)], t)
        for pattern, repl in self.rules:
            t = pattern.sub(repl, t)

        t = re.sub(r"(?<![\d-])(?:0\d{1,2}-\d{3,4}-\d{4}|1[568]\d{2}-\d{4})(?![\d-])", _phone, t)
        t = re.sub(r"(?<!\d)(\d{4})[.-](\d{1,2})[.-](\d{1,2})(?!\d)", r"\1년 \2월 \3일", t)
        t = re.sub(r"(?<!\d)(1[0-2]|[1-9])·(\d{1,2})(?!\d)", _event_date, t)
        t = re.sub(r"(?<![\d:])([01]?\d|2[0-4]):([0-5]\d)(?![\d:])", _clock, t)
        t = re.sub(rf"\$\s?({_NUM})\s?([천백]?[만억조]?)", r"\1\2 달러", t)
        t = re.sub(rf"({_NUM})\s?[~～∼]\s?({_NUM})\s?({_RANGE_UNIT})", r"\1\3에서 \2\3", t)
        t = re.sub(rf"({_NUM})\s?[~～∼]\s?(?=\d)", r"\1에서 ", t)
        t = re.sub(r"(?<![\w.)])[-−](?=\d)", "마이너스 ", t)

        t = re.sub(rf"({_NUM})\s?({_SYMBOL_UNIT})(?![A-Za-z])",
                   lambda m: f"{_number(m.group(1))} {_SYMBOL_UNITS[m.group(2)]}", t)
        t = re.sub(r"(?<![\d.,])(1[0-2]|[1-9])월", _month, t)
        t = re.sub(r"(?<![\d.,])(\d{1,2})\s?시(?![가-힣]*즌|간|리즈)", lambda m: f"{_hour(int(m.group(1)))} 시", t)
        t = re.sub(rf"제\s?(\d+)\s?(?=[가-힣])", lambda m: f"제{sino(int(m.group(1)))} ", t)
        t = re.sub(rf"(?<![\d.,])(\d+)\s?대\s?(\d+)(?![\d.,]|\s?(?:{_NATIVE_UNIT}))",
                   lambda m: f"{sino(int(m.group(1)))} 대 {sino(int(m.group(2)))}", t)  # 1대 1, 3대 2
        t = re.sub(rf"({_NUM})\s?({_SINO_UNIT})", lambda m: f"{_number(m.group(1))} {m.group(2)}", t)
        t = re.sub(rf"({_NUM})\s?({_NATIVE_UNIT})", _counter, t)
        t = re.sub(r"(?<![\d.,])1(?=[만천백])", "", t)
        t = re.sub(_NUM, lambda m: _number(m.group(0)), t)

        t = re.sub(r"(?<![A-Za-z])[A-Z]+(?![A-Za-z])", lambda m: "".join(_LETTERS[c] for c in m.group(0)), t)
        if self.on_unknown == "error":
            left = sorted(set(re.findall(r"[A-Za-z]+", t)))
            if left:
                raise ValueError(f"no Korean reading for: {', '.join(left)}")
        return re.sub(r"[ \t]{2,}", " ", t)


def hangul_only(s: str) -> str:
    return re.sub(r"[^가-힣]", "", s)
