---
name: shorts-script
description: IT 뉴스 쇼츠 대본(script.json)의 형식, 분량, 장면 구성, 숫자·용어 카드, 민감 이슈 표현 규칙. script-writer, number-visualizer, term-explainer, sensitivity-reviewer, shorts-producer가 사용한다. 쇼츠가 아닌 긴 영상 대본이나 블로그 글에는 쓰지 않는다.
---

# shorts-script — 대본 형식과 규칙

## 분량과 구성
- 목표 45~55초. 한국어 TTS(기본 속도 190)는 대략 **1초에 6~7글자**다 → 내레이션 전체 300~360자.
- 장면 5~7개. 장면 하나에 내레이션 1~2문장.
- 순서: ① 훅(3초 안에 "왜 봐야 하나") → ② 무슨 일 → ③ 핵심 숫자/내용 → ④ (필요시) 용어 풀이 → ⑤ 나에게 미치는 영향(기사 근거가 있을 때만) → ⑥ 마무리 한 줄.
- 문장은 짧게(40자 이내). TTS는 긴 문장에서 억양이 무너진다. 괄호, 영문 약어 남발, 특수문자를 피하고 숫자는 읽히는 대로 쓴다(예: "3.2조 원").

## 사실 근거
- 모든 장면에 `facts: ["F1", …]`를 단다. `opinion` 사실만으로 된 장면은 만들지 않는다.
- 훅도 사실이어야 한다. "충격", "역대급"처럼 기사에 없는 과장은 쓰지 않는다.
- **(회고 반영 2026-12-14)** 한 매체만 보도한 수치는 내레이션에 "보도에 따르면", "회사 발표로는"처럼 출처를 붙인다. 공식 발표 수치는 "오픈AI는 ~라고 밝혔습니다"처럼 주체를 밝힌다.
- **(회고 반영)** 기사에 없는 수식어("최신", "획기적인")를 붙이지 않는다. 형용사도 사실 확인 대상이다.
- **(회고 반영)** 화면 숫자 카드와 그 순간의 내레이션 숫자가 같아야 한다. 한 장면에 숫자가 둘이면 장면을 나눠 숫자마다 카드 하나.

## 숫자 카드 (number-visualizer)
- `value`는 6자 안팎(예: "3.2조 원", "40% ↑"), `label`은 무엇의 숫자인지 한 줄.
- 반올림·단위 변환을 하면 `original`에 원래 값을 적는다.

## 용어 카드 (term-explainer)
- `term` + `definition`(40자 안팎 한 문장). 내레이션에도 짧은 풀이를 넣는다.

## 민감 이슈 (sensitivity-reviewer)
- 의혹·혐의는 확정처럼 말하지 않는다. 피해 규모는 기사 수치 그대로. 반론이 기사에 있으면 한 문장 넣는다.
- 개인(일반인) 이름은 쓰지 않는다.

## script.json
```json
{
  "channel": "오늘의 IT 뉴스",
  "date": "2026.12.14",
  "title": "유튜브 제목 (40자 이내)",
  "scenes": [
    {"id": 1, "narration": "문장. 문장.", "facts": ["F1"],
     "visual": {"type": "title", "headline": "화면 큰 글씨"}},
    {"id": 2, "narration": "…", "facts": ["F3"],
     "visual": {"type": "number", "value": "3.2조 원", "label": "…", "original": "3조 2천억 원"}},
    {"id": 3, "narration": "…", "facts": ["F4"],
     "visual": {"type": "term", "term": "…", "definition": "…"}},
    {"id": 4, "narration": "…", "facts": ["F2", "F5"],
     "visual": {"type": "text", "bullets": ["요점1", "요점2"]}}
  ],
  "sources": [{"outlet": "언론사", "url": "https://…"}],
  "hashtags": ["#IT뉴스", "#Shorts"]
}
```
선택 필드(렌더러 v2): `visual.kicker`(요소 위 작은 라벨), title의 `highlight`(헤드라인 중 강조색 부분 문자열)·`sub`(작은 부제), 최상위 `badge`(좌상단 배지, 기본 "AI NEWS").
`number.value`가 "숫자+단위" 한 줄이면 화면에서 0부터 카운트업된다.
`visual.type`: `title` | `number` | `term` | `text`. 렌더러는 문장마다 하단 자막을 자동으로 넣는다.
