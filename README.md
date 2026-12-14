# 오늘의 IT 뉴스 쇼츠 하네스

오늘 발행된 IT 기사 1개를 골라 45~55초 세로 유튜브 쇼츠(mp4 + 설명란)로 만드는 Claude Code 에이전트 하네스입니다.
[revfactory/harness](https://github.com/revfactory/harness) v2 메타스킬로 설계했습니다.

- 결과 페이지: https://gsahn26.github.io/harness-main-quest/
- 첫 결과물: 2026-12-14 「전 국민 무료 국산 AI '모두의 AI' 오늘 공개」 (44.8초, 검증 1회차 합격)

## 구조: 파이프라인 → 전문가 풀 → 생성·검증

```
[1 파이프라인]               [2 전문가 풀]                 [3 생성·검증]
기사 수집 → 사실 추출 → 분류 ─▶ 분류에 맞는 전문가만 호출 ─▶ 제작자 ⇄ 검증자 (최대 3회) ─▶ mp4
```

| 단계 | 에이전트 (`.claude/agents/`) | 스킬 (`.claude/skills/`) |
|------|------|------|
| 1 파이프라인 | news-collector → fact-analyst | news-collect |
| 2 전문가 풀 | script-writer (항상), number-visualizer · term-explainer · sensitivity-reviewer (조건부) | shorts-script |
| 3 생성·검증 | shorts-producer ⇄ shorts-verifier | shorts-render, shorts-verify |
| 조율 | — | it-news-shorts (오케스트레이터) |

## 실행

필요: macOS(`say` 한국어 음성), ffmpeg, Python 3, Claude Code.

```bash
python3 -m venv .venv && .venv/bin/pip install pillow
claude          # 이 폴더에서 실행
> 오늘 IT 쇼츠 만들어줘
```

결과는 `out/<날짜>_<키워드>/`(short.mp4, description.txt, script.json, verdict)에, 중간 산출물은 `_workspace/`에 남습니다. 둘 다 git에는 올리지 않습니다.
업로드는 하네스가 하지 않습니다. 결과를 확인한 뒤 직접 올리세요.

렌더만 따로:
```bash
.venv/bin/python .claude/skills/shorts-render/scripts/render_short.py script.json out_dir --voice "Suhyun (Enhanced)"
```

## 주의
- 대본은 기사를 요약해 다시 쓴 문장이며 출처를 표기합니다. 기사 본문·사진은 쓰지 않습니다.
- 음성은 AI 합성 음성입니다. 유튜브 업로드 시 합성 콘텐츠 표시 여부를 확인하세요.

## 라이선스
`.claude/skills/harness`, `.claude/skills/harness-evolve`는 revfactory/harness의 파일로 Apache License 2.0을 따릅니다(각 폴더의 LICENSE).
