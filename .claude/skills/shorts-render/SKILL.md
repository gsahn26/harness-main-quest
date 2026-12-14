---
name: shorts-render
description: script.json을 macOS say 음성 + Pillow 글자 카드 + ffmpeg로 1080x1920 세로 쇼츠 mp4로 렌더하고, 유튜브 설명란 텍스트를 만드는 방법. shorts-producer가 사용한다. 영상 편집 일반이나 다른 해상도 영상에는 쓰지 않는다.
---

# shorts-render — 렌더와 설명란

## 렌더 실행
프로젝트 루트에서:
```bash
.venv/bin/python .claude/skills/shorts-render/scripts/render_short.py \
  _workspace/03_verify/script.json _workspace/03_verify/render --voice "Suhyun (Enhanced)" --rate 190
```
- 문장마다 음성 → 카드 → 클립을 만든 뒤 이어 붙인다. 결과: `render/short.mp4`, `render/render_report.json`, `render/cards/*.png`.
- 이 맥의 ffmpeg에는 drawtext/subtitles 필터가 없다. 자막을 ffmpeg로 넣으려 하지 말고 스크립트가 카드에 그리는 방식을 쓴다.
- 다른 목소리: `say -v '?' | grep ko_KR`로 확인(Suhyun·Minsu·Sora Enhanced가 가장 자연스럽다).
- `.venv`가 없으면: `python3 -m venv .venv && .venv/bin/pip install pillow`.

## 렌더 후 스스로 확인
- `render_report.json`의 `checks` 3개가 모두 true인지.
- 카드 2~3장을 열어 글자가 잘리거나 겹치지 않는지.
- 60초를 넘으면 문장을 줄인다(속도를 210 넘게 올리지 않는다).

## description.txt
```
{title}

{2~3문장 요약 — 자기 말로}

출처: {언론사} {URL}
※ 기사 내용을 요약했으며, 음성은 AI 합성 음성입니다.

{hashtags}
```
