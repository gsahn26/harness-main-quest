---
name: shorts-render
description: script.json을 macOS say 음성 + Pillow 글자 카드 + ffmpeg로 1080x1920 세로 쇼츠 mp4로 렌더하고, 유튜브 설명란 텍스트를 만드는 방법. shorts-producer가 사용한다. 영상 편집 일반이나 다른 해상도 영상에는 쓰지 않는다.
---

# shorts-render — 렌더와 설명란

## 렌더 실행
프로젝트 루트에서:
```bash
.venv/bin/python .claude/skills/shorts-render/scripts/render_motion.py \
  _workspace/03_verify/script.json _workspace/03_verify/render --voice "Suhyun (Enhanced)" --rate 190
```
- 기본은 **v2 모션 렌더러**(`render_motion.py`): 프레임 단위 애니메이션(흐르는 배경, 요소 순차 등장, 숫자 카운트업, 말하는 위치까지 밝아지는 자막), 직접 합성한 배경음(음성 구간 자동 감쇠), -14 LUFS 정규화. 약 20초 걸린다. 배경음 없이: `--no-music`.
- 배경: 기본은 `assets/bg-tech.gif`(사용자 제공 테크 배경)를 **강하게 흐리고(sigma 34) 어둡게(0.4)** 깐다. 원본에 "BREAKING NEWS"·가짜 수치가 박혀 있어 흐림을 약하게 하면 실제 사실 카드 뒤에 지어낸 숫자가 비친다 — `--bg-blur`를 25 아래로 내리지 않는다. 그라데이션 배경: `--no-bg-video`. 글자 없는 배경으로 바꾸면 흐림을 줄여도 된다.
- 결과: `render/short.mp4`, `render/render_report.json`(장면별 시작·끝 포함), `render/cards/sceneNN.png`(장면 대표 프레임), `render/poster.png`.
- v1(`render_short.py`, 정지 카드)은 비교·대체용으로 남겨 둔다.
- 이 맥의 ffmpeg에는 drawtext/subtitles 필터가 없다. 자막을 ffmpeg로 넣으려 하지 말고 스크립트가 카드에 그리는 방식을 쓴다.
- 다른 목소리: `say -v '?' | grep ko_KR`로 확인(Suhyun·Minsu·Sora Enhanced가 가장 자연스럽다).
- `.venv`가 없으면: `python3 -m venv .venv && .venv/bin/pip install pillow`.

## 렌더 후 스스로 확인
- `render_report.json`의 `checks` 3개가 모두 true인지.
- `cards/scene*.png` 2~3장을 열어 글자가 잘리거나 겹치지 않는지.
- 60초를 넘으면 문장을 줄인다(속도를 210 넘게 올리지 않는다).

## description.txt
```
{title}

{2~3문장 요약 — 자기 말로}

출처: {언론사} {URL}
※ 기사 내용을 요약했으며, 음성은 AI 합성 음성입니다.

{hashtags}
```
