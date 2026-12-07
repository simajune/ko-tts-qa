# ko-tts-qa

한국어 TTS(음성 합성)용 도구입니다. 합성 전에는 숫자·단위를 사람이 읽는 한글로 바꾸고, 합성 후에는 깨진 문장과 음높이가 튀는 문장을 찾습니다. 어떤 TTS 엔진과도 함께 쓸 수 있습니다.

*Korean text normalization and audio quality checks for TTS. Engine-independent: it works on text and WAV files.*

## 설치

```bash
git clone https://github.com/simajune/ko-tts-qa.git
cd ko-tts-qa
pip install -e ".[pitch]"
```

음높이 검사가 필요 없으면 `pip install -e .`, Whisper 받아쓰기까지 쓰려면 `pip install -e ".[pitch,whisper]"`로 설치합니다.

## 1. 숫자 읽기

```bash
ko-tts-qa read "11개월 동안 82명이 3달러씩, 6월 6:30에"
# 십일 개월 동안 여든두 명이 삼 달러씩, 유월 여섯 시 삼십 분에
```

```python
from ko_tts_qa import Reader

read = Reader({"iPhone": "아이폰", "119": "일일구"})
read("iPhone 3대")  # 아이폰 세 대
```

| 입력 | 읽기 |
|---|---|
| 사과 7개 / 11개월 | 사과 일곱 개 / 십일 개월 |
| 차 3대 / 20대 청년 | 차 세 대 / 이십 대 청년 |
| 3시간 / 주 52시간제 | 세 시간 / 주 오십이 시간제 |
| 10~20명 | 열 명에서 스무 명 |
| 6·25 / 0.42% | 육이오 / 영 점 사이 퍼센트 |

`Reader(on_unknown="error")`는 읽는 법을 모르는 영어 단어가 남으면 오류를 냅니다.

## 2. 문장 음성 검사

문장마다 WAV 하나를 만들고, 한 줄에 한 문장씩 적은 JSONL 파일을 준비합니다. `file`은 JSONL 파일 기준 상대 경로입니다.

```json
{"file": "001.wav", "text": "사과 7개를 샀습니다.", "para": 1, "heard": "사과 일곱 개를 샀습니다"}
```

- `heard`(선택): 음성 인식 결과. 있으면 대본과 비교해 누락·덧붙음·반복을 찾습니다.
- `para`(선택): 문단 번호. 음높이를 같은 문단 안에서 비교합니다.

```bash
ko-tts-qa check lines.jsonl                   # 파형 검사 + heard가 있으면 대본 비교
ko-tts-qa check lines.jsonl --whisper medium  # heard가 없는 문장은 Whisper로 받아쓰기
```

파형 검사는 글자당 길이, 긴 침묵, 클리핑, 잡음, 튀는 소리를 봅니다.

## 3. 음높이 튐 검사

```bash
ko-tts-qa pitch lines.jsonl --threshold 3.5
```

문장을 따로 합성하면 문장마다 목소리 높이가 달라질 수 있습니다. 앞뒤 두 문장의 중앙값에서 3.5반음 이상 벗어난 문장을 알려 줍니다.

종료 코드는 정상 0, 문제 발견 1, 실행 오류 2입니다.

## 한계

- 문맥을 이해하지 않는 규칙 기반입니다. `3번 출구`도 "세 번 출구"로 읽으므로 사전에 `{"3번 출구": "삼 번 출구"}`처럼 넣어야 합니다.
- 사전으로 단어를 바꿔도 조사(와/과, 을/를)는 고치지 않습니다.
- 검사 기준값은 한국어 내레이션을 만들며 정한 경험값입니다. 목소리와 말 빠르기에 따라 조정이 필요할 수 있습니다.
- 문제를 찾기만 하고 음성을 다시 만들지는 않습니다.

## 개발

```bash
pip install -e ".[dev]"
pytest
```

잘못 읽는 문장은 입력과 기대하는 읽기를 적어 이슈로 알려 주세요.

## 라이선스

MIT
