import json

import numpy as np
import soundfile as sf

from ko_tts_qa import audio_flags, compare, pitch_jumps
from ko_tts_qa.cli import main

SR = 16000
TEXT = "안녕하세요 반갑습니다"  # 10 syllables


def tone(seconds=1.6, amp=0.3):
    t = np.arange(int(SR * seconds)) / SR
    return (amp * np.sin(2 * np.pi * 150 * t)).astype(np.float32)


def test_audio_flags():
    assert audio_flags(tone(), SR, TEXT) == []
    assert audio_flags(np.zeros(SR, np.float32), SR, TEXT) == ["silent"]
    assert audio_flags(tone(0.05), SR, TEXT) == ["too short"]
    assert "odd duration" in audio_flags(tone(5), SR, TEXT)[0]
    assert "clipping" in audio_flags(np.clip(tone(amp=3), -1, 1), SR, TEXT)
    gap = np.concatenate([tone(0.6), np.zeros(int(SR * 1.2), np.float32), tone(0.6)])
    assert any("long pause" in f for f in audio_flags(gap, SR, TEXT))
    noise = np.random.default_rng(0).normal(0, 0.1, int(SR * 1.6)).astype(np.float32)
    assert "noise" in audio_flags(noise, SR, TEXT)


def test_compare():
    assert compare("사과 7개를 샀습니다", "사과 일곱 개를 샀습니다").ratio == 1
    assert "missing" in " ".join(compare("오늘은 날씨가 아주 좋습니다", "오늘은").reasons)
    assert "repeated" in " ".join(compare("이번 조사의 결과는 놀라웠습니다", "이번 조사의 결과는 결과는 놀라웠습니다").reasons)
    assert "repeated" in " ".join(compare("우리 회사는 성장했습니다", "우리 우리 회사는 성장했습니다").reasons)
    assert compare("하나하나 살펴봅니다", "하나하나 살펴봅니다").reasons == []


def test_pitch_jumps():
    assert list(pitch_jumps([80, 80.5, 86, 80, 80.2])) == [2]
    assert pitch_jumps([80, 80, 90, 90, 90, 90, 90], [1, 1, 2, 2, 2, 2, 2]).keys() == {0, 1}
    assert pitch_jumps([float("nan")] * 3) == {}
    assert pitch_jumps([]) == {}


def test_cli(tmp_path, capsys):
    sf.write(tmp_path / "a.wav", tone(), SR)
    m = tmp_path / "m.jsonl"
    m.write_text(json.dumps({"file": "a.wav", "text": TEXT, "heard": TEXT}), encoding="utf-8")
    assert main(["check", str(m)]) == 0
    m.write_text(json.dumps({"file": "a.wav", "text": TEXT, "heard": "전혀 다른 말"}), encoding="utf-8")
    assert main(["check", str(m)]) == 1
    assert main(["check", str(tmp_path / "none.jsonl")]) == 2
    capsys.readouterr()
    assert main(["read", "사과", "7개"]) == 0
    assert capsys.readouterr().out == "사과 일곱 개\n"
