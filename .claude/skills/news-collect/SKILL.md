---
name: news-collect
description: 오늘 날짜의 IT 뉴스를 검색해 후보를 모으고, 쇼츠용 기사 1개를 골라 원문 근거가 붙은 사실 목록과 분류 결과(호출할 전문가)를 만드는 방법. news-collector와 fact-analyst가 사용한다. 일반 웹 검색이나 기사 요약 요청에는 쓰지 않는다.
---

# news-collect — 수집 · 사실 추출 · 분류

## 1. 수집 (news-collector)
1. 검색어는 날짜를 넣어 3~4개로 나눈다. 예: `IT 뉴스 2026년 12월 14일`, `AI 발표 오늘`, `반도체 뉴스 12월 14일`, `스마트폰 출시 12월`. 한 검색어만 쓰면 한 분야에 쏠린다.
2. 후보마다 기사 페이지를 열어 **발행 시각을 확인**한다. 오늘(KST)이 아니면 뺀다.
3. 선별 기준(높은 순):
   - 시청자 생활과 연결되는가 (쓰는 서비스, 기기, 요금, 보안)
   - 사실이 4개 이상 있는가 (숫자, 주체, 시점, 결과)
   - 공식 발표·자료에 근거한 기사인가 (익명 소식통 단독 보도보다 우선)
   - 무료로 열리는 기사인가
4. 같은 사건을 여러 언론사가 썼으면 원 출처(발표 기관에 가장 가까운 기사)를 고른다.

`articles.json`:
```json
{
  "date": "2026-12-14",
  "queries": ["…"],
  "candidates": [{"title": "", "url": "", "outlet": "", "published": "2026-12-14T09:10+09:00", "one_line": "자기 말로 한 줄 요약"}],
  "selected": {"index": 0, "reason": "선별 기준 중 무엇을 만족하는지"},
  "notes": ""
}
```

## 2. 사실 추출 (fact-analyst)
- 선택 기사를 직접 연다. 사실은 6~10개, 한 사실에 주장 하나.
- `evidence`는 원문에서 근거가 되는 **짧은 구절**(80자 이내)만 적는다. 검증용 내부 기록이며 영상에 그대로 쓰지 않는다.
- 사실이 아닌 것(기자 해석, 전망, "업계에서는 ~로 본다")은 `type: "opinion"`으로 표시한다. 대본에서는 쓰지 않거나 "~라는 전망"으로만 쓴다.

## 3. 분류 → 전문가 결정
| 조건 | 호출할 전문가 |
|------|---------------|
| 항상 | script-writer |
| 사실 중 수치(금액, %, 순위, 성능)가 2개 이상 | number-visualizer |
| 일반인이 모를 용어가 1개 이상 | term-explainer |
| 개인정보·보안 사고·소송·규제·특정 기업/인물 비판 | sensitivity-reviewer (sensitivity ≥ medium) |

`facts.json`:
```json
{
  "article": {"title": "", "url": "", "outlet": "", "published": ""},
  "facts": [{"id": "F1", "claim": "", "evidence": "원문 짧은 구절", "type": "number|actor|date|event|opinion"}],
  "category": "AI|반도체|모바일|보안|플랫폼|기타",
  "has_numbers": true,
  "has_jargon": ["용어"],
  "sensitivity": "low|medium|high",
  "experts": {"call": ["script-writer"], "skip": [{"name": "number-visualizer", "reason": ""}]},
  "notes": ""
}
```
