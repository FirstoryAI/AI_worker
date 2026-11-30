# 동화 결말 D안 서비스 반영 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 11/30 실험으로 정한 D안 결말 규칙을 서비스 프롬프트에 옮기고, 반영한 프롬프트로 4편을 뽑아 B안과 나란히 노션에 올린다.

**Architecture:** 실험 폴더 `evals/variants/ending-d/`의 프롬프트 5개를 `src/firstory/prompts/`로 그대로 복사하고, 설계 스키마 칸 설명과 mock 값을 맞춘다. 비교용 동화는 `evals/compare_ending.py`(실험 도구, PR 밖)로 뽑는다.

**Tech Stack:** Python 3 / uv, pydantic, LangGraph 노드(`src/firstory/nodes/story.py`), OpenAI(gpt-6.1-terra), Notion MCP.

**Spec:** `docs/superpowers/specs/2026-11-30-story-ending-d-design.md`

## Global Constraints
- 서비스에 넣는 프롬프트는 `evals/variants/ending-d/`의 `_persona.md`, `design_story.md`, `write_story.md`, `polish_story.md`, `reading_guide.md`와 바이트 단위로 같아야 한다.
- 반응 고정 줄(`ACCEPT`/`REJECT`)은 서비스 파일에 들어가지 않는다.
- 커밋: 프롬프트는 `prompt:`, 코드는 `feat:`/`docs:`로 나눈다 (CONTRIBUTING.md). 브랜치 `feat/story-ending-d`. PR 제목도 `<타입>(scope): 설명`.
- PR 전에 code-simplifier 점검(바뀐 코드만, 프롬프트 제외) + `uv run python evals/mock_run.py` 통과 (CLAUDE.md).
- PR은 사용자가 코드를 확인한 뒤에 올린다. 합치면 EC2 자동 배포.
- 노션 설명 글은 ~함/~음/명사 종결, AI 결과물과 인용은 원문 그대로.
- 실제 모델 호출 총 6편(B안 양치 1 + 4편 + 여유), 약 500원.

## Review Focus
- 서비스 프롬프트에 실험 전용 문구("(이번 실험)")가 섞이는 경우 → 서비스 파일에 그 문구가 없어야 한다 (Task 3 Step 2의 grep).
- 인터뷰가 `_persona`를 읽어 동작이 달라지는 경우 → mock_run 인터뷰 단계가 그대로 통과해야 한다 (Task 3 Step 5).
- B안 양치 편을 반영 후 프롬프트로 뽑아 버리는 경우 → Task 2는 Task 3보다 먼저, main 프롬프트 복사본으로 뽑는다.
- `schemas.py` 칸 설명만 바뀌고 필드·기본값이 바뀌면 API 응답이 달라짐 → 필드 이름·타입·기본값은 그대로, 설명 문자열만 바꾼다.
- 반응 고정 변형이 서비스 프롬프트와 다른 바탕에서 만들어지는 경우 → `ending-svc-accept`/`ending-svc-reject`는 반영 후 `src/firstory/prompts/`를 복사해 한 줄만 끼운다 (Task 4 Step 1).

---

### Task 1: 이슈·브랜치·설계 커밋

**Files:**
- Commit: `docs/superpowers/specs/2026-11-30-story-ending-d-design.md`, `docs/superpowers/plans/2026-11-30-story-ending-d.md`

- [ ] **Step 1:** GitHub 이슈 생성 (FirstoryAI/AI_worker): 제목 `동화 결말 D안: 해설자 교훈 대신 인물로, 상황 유형별 결말`, 본문에 PM 피드백 요지·설계 문서 경로·노션 실험 페이지 링크(1~5차). 번호를 기록한다.
- [ ] **Step 2:** `git switch -c feat/story-ending-d`
- [ ] **Step 3:** 설계·계획 문서 커밋 — `docs: 동화 결말 D안 설계와 계획` + 꼬리말 `Ref #<이슈>`

### Task 2: 양치 편 B안 비교본 (반영 전)

**Files:**
- Create (실험 폴더, PR 밖): `evals/variants/ending-b/` = 지금 `src/firstory/prompts/` 복사본
- Modify (PR 밖): `evals/compare_ending.py` — `SCHEMAS["b"] = StoryDesign`, `VARIANT_LABELS["b"] = "B — 11/27 서비스 (지금)"`

- [ ] **Step 1:** `cp -r src/firstory/prompts evals/variants/ending-b` (Task 3 전에)
- [ ] **Step 2:** `uv run python evals/compare_ending.py run brush b` → `out/ending-1130/brush__b/` 생성 확인 (02·03·04 JSON)
- [ ] **Step 3:** `brush__b/03-story.json` 마지막 쪽 끝 문장이 해설자 메시지 문장인지 눈으로 확인 (B안 특징이 나왔는지)

### Task 3: 서비스 프롬프트·스키마·mock 반영

**Files:**
- Modify: `src/firstory/prompts/{_persona,design_story,write_story,polish_story,reading_guide}.md` (← `evals/variants/ending-d/` 복사)
- Modify: `src/firstory/schemas.py` — `StoryDesign.core_message`, `StoryDesign.solution`의 `Field(description=...)`만
- Modify: `src/firstory/mock.py:70` — `core_message="속상한 마음은 말로 해도 괜찮아요."`

- [ ] **Step 1:** 5개 파일 복사 후 `diff -q`로 `evals/variants/ending-d/`와 같은지 확인 (출력 없음 = 통과)
- [ ] **Step 2:** `grep -rn "이번 실험" src/firstory/prompts` → 출력 없음
- [ ] **Step 3:** 커밋 `prompt(story): 결말을 인물로 닫고 상황 유형별로` (본문: PM 피드백 요지, 꼬리말 `Ref #<이슈>`)
- [ ] **Step 4:** `schemas.py` 두 설명을 `evals/compare_ending.py`의 `StoryDesignD` 설명 문자열과 같게, `mock.py` 값 교체
- [ ] **Step 5:** `uv run python evals/mock_run.py` → 통과
- [ ] **Step 6:** 커밋 `feat(story): 설계 칸 설명을 D안 결말 규칙에 맞춤` (`Ref #<이슈>`)

### Task 4: 반영한 서비스 프롬프트로 4편

**Files (PR 밖):**
- Create: `evals/variants/ending-svc/` = 반영 후 `src/firstory/prompts/` 복사본
- Create: `evals/variants/ending-svc-accept/`, `ending-svc-reject/` = `ending-svc` + `design_story.md`의 `"  - **앞으로 겪을 일**"` 줄 앞에 `build_ending_d.py`의 `ACCEPT`/`REJECT` 문자열 한 줄 삽입
- Modify: `evals/compare_ending.py` — `SCHEMAS`에 `svc`, `svc-accept`, `svc-reject` → `StoryDesign`(반영 후 서비스 스키마)

- [ ] **Step 1:** 세 폴더 만들고, `ending-svc`가 `src/firstory/prompts`와 `diff -rq` 같음, accept/reject는 `design_story.md`만 한 줄 다름 확인
- [ ] **Step 2:** 4편 병렬 실행: `friend svc-accept`, `friend svc-reject`, `sibling svc`, `brush svc` → 각 `out/ending-1130/<사연>__<안>/` 생성
- [ ] **Step 3:** 결과 점검(사실만): 마지막 쪽에 해설자 교훈 문장 없음, 가이드 질문·도움말에 "너" 없음, 친구 편 반응이 정한 대로 나왔는지

### Task 5: 노션 PM 공유 페이지

- [ ] **Step 1:** 생성기(스크래치)로 본문 만들기: 맨 위 설명(~함/~음), PM 피드백 항목별 반영 표, 유형별 B안 | D안 칸(친구 편은 B안 | D-받아줌 | D-거절, B안은 `out/compare-ending-1127.md`의 friend·sibling, 양치 B안은 `brush__b`), 질문은 본문 마지막 줄 파란 글씨, 부모 도움말 회색 칸, 맨 아래 예시 「나루와 보아」 전문
- [ ] **Step 2:** 노션 '겨울잠'(3d69457693fd801fa8d7e00a4fd023d9) 아래 새 페이지 「동화 결말 A/B 결과 공유 (B안 vs D안, 11/30)」 생성, 열어서 쪽 수·칸 확인

### Task 6: 코드 확인 → PR → 배포

- [ ] **Step 1:** code-simplifier 에이전트로 `git diff main...HEAD`의 코드(`schemas.py`, `mock.py`)만 점검. 고친 게 있으면 mock_run 다시 → `refactor:` 커밋
- [ ] **Step 2:** 사용자에게 diff 보여 주고 확인 기다리기 (여기서 멈춤)
- [ ] **Step 3:** 확인 뒤 push, PR 생성 (`Closes #<이슈>`, code-simplifier 결과 한 줄)
- [ ] **Step 4:** PR 합치기 → GitHub Actions 자동 배포 Success, EC2 AI 워커 health 확인
- [ ] **Step 5:** NEXT-STEPS.md 갱신 (결말 D안 배포, 남은 것: 예시 따라 쓰기·이름·동물 종·인터뷰 영향 미확인)
