---
name: it-news-shorts
description: 오늘의 IT 뉴스 기사 1개를 골라 45~55초 세로 유튜브 쇼츠(mp4 + 설명란)로 만드는 하네스 오케스트레이터. "오늘 IT 쇼츠 만들어줘", "IT 뉴스 쇼츠", "뉴스 쇼츠 생성", "쇼츠 다시 만들어줘", "쇼츠 수정", "목소리 바꿔서 다시" 같은 요청과 이전 결과의 부분 재실행에 사용한다. 쇼츠 업로드나 긴 영상 제작에는 쓰지 않는다.
---

# IT 뉴스 쇼츠 오케스트레이터

3단계 복합 구조: **파이프라인 → 전문가 풀 → 생성·검증**. 기본 1회 실행에 에이전트 4~8명.

## 에이전트 구성
| 단계 | 에이전트 | 스킬 | 산출물 |
|------|----------|------|--------|
| 1 파이프라인 | news-collector → fact-analyst | news-collect | `01_pipeline/articles.json` → `facts.json` |
| 2 전문가 풀 | script-writer (항상) · number-visualizer · term-explainer · sensitivity-reviewer (조건부) | shorts-script | `02_experts/*` |
| 3 생성·검증 | shorts-producer ⇄ shorts-verifier (최대 3회) | shorts-render · shorts-verify | `03_verify/*` |

## 작업 절차

### 0단계: 기존 작업 확인
- `_workspace/01_pipeline/`이 없으면 → 처음부터.
- 있고 날짜가 오늘이며 "수정/다시"를 요청받았으면 → 해당 단계부터(예: 목소리만 바꿈 → 3단계 렌더만).
- 있고 날짜가 다르면 → `_workspace/`를 `_workspace_<날짜>/`로 옮기고 새로 시작.

### 1단계: 파이프라인
**실행 모드:** 서브에이전트 위임 (순차 2회)
1. `news-collector` 호출: 오늘 날짜(KST)와 분야 IT 전달 → `articles.json`.
2. `news-collector`가 0개를 찾으면 중단하고 사용자에게 보고.
3. `fact-analyst` 호출 → `facts.json`.

### 2단계: 전문가 풀
**실행 모드:** 서브에이전트 위임 (병렬)
- `facts.json`의 `experts.call`에 있는 전문가만 **한 메시지에서 병렬 호출**한다. 부르지 않은 전문가와 이유는 `experts.skip`에 이미 있다.
- sensitivity-reviewer가 "기사 교체 권고"를 내면 3단계로 가지 말고 사용자에게 묻는다.

### 3단계: 생성·검증
**실행 모드:** 서브에이전트 위임 (생성자와 검증자를 번갈아 호출, 최대 3회)
1. `shorts-producer` → `script.json`, `render/short.mp4`, `description.txt`.
2. `shorts-verifier` → `verdict_1.json`.
3. 불합격이면 `shorts-producer`에 verdict 경로를 주고 지적만 고치게 한 뒤 다시 검증(n+1).
4. 3회째도 불합격이면 멈추고 남은 지적을 사용자에게 보고한다.

### 4단계: 결과 정리
- 합격본을 `out/<YYYY-MM-DD>_<기사키워드>/`에 복사: `short.mp4`, `description.txt`, `script.json`, 최종 `verdict_<n>.json`.
- 사용자에게 보고: 고른 기사와 이유, 부른/건너뛴 전문가, 검증 회차와 지적 요약, 영상 길이, 파일 경로.
- **업로드하지 않는다.** 업로드는 사용자가 확인 후 직접 한다.

## 오류 처리
| 상황 | 대응 |
|------|------|
| 오늘 기사 0개 | 중단·보고. 어제 기사로 대체하지 않는다(영상 전제가 "오늘") |
| 기사 페이지 열람 실패 | fact-analyst가 다음 후보로 교체하고 기록 |
| 렌더 실패 | 오류 원문을 보고. `.venv`/Pillow 누락이면 shorts-render 스킬의 설치 명령 |
| 검증 3회 불합격 | 멈추고 사람에게 넘김 |

## 테스트 시나리오
- 정상: 오늘 IT 기사 8개 수집 → 1개 선택 → 전문가 2~3명 → 검증 1~2회 → `out/`에 50초 내외 mp4.
- 오류: 선택 기사가 유료벽 → fact-analyst가 2순위로 교체, `facts.json.notes`에 기록 → 이후 정상 진행.
