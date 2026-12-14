# harness-main-quest

## 하네스 호출 조건
- "하네스 구성해줘", "하네스 설계", "에이전트 팀 만들어줘" → `.claude/skills/harness` 실행. 입력 요구서는 `HARNESS_BRIEF.md`.
- "하네스 회고해줘", "피드백 반영해줘" → `.claude/skills/harness-evolve` 실행.
- 설계 제약: **파이프라인 → 전문가 풀 → 생성·검증** 3단계 복합 구조 (HARNESS_BRIEF.md §1). 이 구조를 바꾸려면 사용자 확인 필요.

- "오늘 IT 쇼츠 만들어줘", "IT 뉴스 쇼츠", "쇼츠 다시 만들어줘" → `.claude/skills/it-news-shorts` (오케스트레이터).

## 현재 상태
- 메인퀘스트: 오늘의 IT 뉴스 → 유튜브 쇼츠 1편/일. 에이전트 8명, 스킬 5개(오케스트레이터 포함).
- 렌더: `.venv`(Pillow) + macOS `say` + ffmpeg. 결과물은 `out/`, 중간 산출물은 `_workspace/`.

**변경 이력:**
| 날짜 | 변경 내용 | 대상 | 사유 |
|------|----------|------|------|
| 2026-12-14 | 폴더 생성, harness v2.1.0 · harness-evolve 설치, 설계 요구서 작성 | 전체 | 메인퀘스트 준비 |
| 2026-12-14 | IT 뉴스 쇼츠 하네스 초기 구축: 에이전트 8, 스킬 5, render_short.py | agents/, skills/ | 주제 확정(IT, 1편/일, macOS 음성) |
| 2026-12-14 | 회고 반영: 단일 출처 표기·수식어 금지·숫자 카드=내레이션 규칙, 검증 체크 A6 추가 | shorts-script, shorts-verify | 1편 검증 minor 3건 일반화 |
| 2026-12-14 | 모션 렌더러 v2 `render_motion.py`(애니메이션·카운트업·자막 하이라이트·합성 배경음·-14 LUFS·어절 균형 줄바꿈) 기본화 | shorts-render, shorts-producer | 정적 카드 넘김 품질 개선 |
| 2026-12-14 | 2편(오픈AI GPT-6.3 아스트라) 제작: 전문가 4명 호출, 검증 1회 불합격(critical 1·major 1) → 2회차 합격 | out/, docs/ | 생성·검증 루프 첫 실작동 |
| 2026-12-14 | 배경을 사용자 제공 테크 영상(assets/bg-tech.gif, 흐림 34·어둡게 0.4)으로 기본화, 2편 재렌더(내용 동일) | shorts-render, docs/ | 사용자 요청 — 배경 속 글자·가짜 수치 노출 방지 위해 강한 흐림 |
