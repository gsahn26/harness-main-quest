---
name: shorts-verify
description: 완성된 IT 뉴스 쇼츠를 사실·형식·저작권/정책 체크리스트로 판정하고 verdict JSON을 쓰는 방법. shorts-verifier가 사용한다. 제작자가 자기 결과를 검증하는 데 쓰지 않는다.
---

# shorts-verify — 판정 체크리스트

## A. 사실 (하나라도 critical이면 불합격)
- [ ] A1 모든 장면의 `facts` ID가 `facts.json`에 있고, 내레이션이 그 사실과 같은 뜻이다 (숫자·주체·시점 일치)
- [ ] A2 원문 기사를 직접 열어 핵심 사실 3개 이상을 대조했다
- [ ] A3 기사에 없는 과장·해석·전망을 사실처럼 말하지 않는다
- [ ] A4 숫자 카드의 value가 원문 값과 같거나, 변환이 맞다 (`original` 확인)
- [ ] A5 기사 날짜가 오늘이다
- [ ] A6 단일 출처 수치에 출처 표현("보도에 따르면" 등)이 붙어 있고, 숫자 카드와 그 순간 내레이션 숫자가 같다 (회고 반영)

## B. 형식
- [ ] B1 `render_report.json` checks 3개 모두 true (60초 이하, 1080x1920, 음성 있음)
- [ ] B2 카드 이미지에서 글자 잘림·겹침이 없다 (최소 3장 확인)
- [ ] B3 첫 장면이 3초 안에 주제를 알린다
- [ ] B4 TTS가 이상하게 읽을 표기(영문 약어 연속, 괄호, 기호)가 없다

## C. 저작권·정책
- [ ] C1 기사 문장을 연속 2문장 이상 그대로 옮기지 않았다 (내레이션·카드·설명란)
- [ ] C2 언론사 사진·로고를 쓰지 않았다
- [ ] C3 설명란에 출처 URL과 AI 음성 고지가 있다
- [ ] C4 일반인 실명, 혐의 단정 표현이 없다

## D. 분류 점검
- [ ] D1 `experts.call/skip` 판단이 기사 내용과 맞다 (수치가 많은데 숫자 전문가를 건너뛰었으면 major)

## 판정
- critical 1개 이상 → 불합격. major 2개 이상 → 불합격. minor만 → 합격(고칠 점은 남김).

`verdict_<n>.json`:
```json
{
  "round": 1,
  "pass": false,
  "checked": {"A1": true, "A2": true, "…": true},
  "issues": [{"id": "A3", "severity": "critical|major|minor", "where": "scene 2, 문장 1", "problem": "", "fix": "구체적인 수정 문장"}],
  "limits": "원문 열람 실패 등 판정의 한계"
}
```
