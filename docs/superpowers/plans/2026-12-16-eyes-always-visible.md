# 그림에서 인물 눈이 빠지지 않게 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 쪽 그림·표지·뒤표지 지시에 눈 지시를 넣어, 중간 밝기 털 인물의 눈이 흰 얼룩으로 빠지는 일을 줄인다.

**Architecture:** `illustrate.py`에 눈 줄을 돌려주는 `eyes_line()`을 두고 세 지시 함수가 같이 쓴다(`single_moment()`와 같은 꼴). 참고 그림 따르기 목록에 `face and eyes`를 넣는다. 효과는 눈이 빠졌던 두 장면을 새 지시로 다시 그리는 작은 실험 스크립트로 본다.

**Tech Stack:** Python 3, uv, OpenAI 그림 모델(`config.image_model`), Pillow.

**Spec:** `docs/superpowers/specs/2026-12-16-eyes-always-visible-design.md`

## Global Constraints

- 고치는 지시는 `page_prompt`·`cover_prompt`·`back_cover_prompt` 셋. `sheet_prompt`와 `src/firstory/prompts/*.md`(화풍 문장 포함)는 그대로.
- 따르기 목록은 `(same species, colors, markings, face and eyes, proportions, outfit)`.
- 눈 줄 뜻: 얼굴이 보이는 인물은 두 눈을 화풍대로 작고 또렷한 검은 점으로. 작아도·털이 어두워도 뺄 수 없음. 흰색·밝은 얼룩·빈칸 눈 금지. 감은 눈은 잠·안기·울기 장면에서만 짧은 곡선.
- 얼굴이 안 보이는 구도(뒷모습, 발 클로즈업)에 얼굴을 억지로 넣지 않는다.
- 진짜 모델 호출은 실험에서만, 모두 합쳐 그림 8회 이하.
- 커밋 타입은 CONTRIBUTING.md 규칙. 지시 문구는 `.py`에 있지만 출력이 바뀌는 지시 수정이라 `prompt:`.

## Review Focus

1. 감은 눈이 필요한 장면(우는 아이가 엄마에게 안김, 잠든 아기): 눈 줄 때문에 눈을 뜨게 그리면 안 됨 → Task 1 확인에 "울며 안긴 장면" 문구가 눈 줄에 들어 있는지 검사.
2. 뒷모습·얼굴이 잘린 구도: 얼굴을 억지로 돌리면 안 됨 → 눈 줄이 "whose face is visible"로 조건을 거는지 Task 1에서 검사.
3. 눈이 커지거나 반짝이는 화풍 변화: 실험 결과(Task 2)에서 얼굴 크게 잘라 눈으로 확인, 결과 표에 적음.
4. 그림만 다시(부모 메모)·글 자리 다시 그리기도 같은 `page_prompt`를 쓰는지: 쓰므로 따로 할 일 없음(illustrate.py 547·571줄). Task 1 확인에서 `page_prompt` 출력에 눈 줄이 있는지만 본다.
5. 표지 제목 글자 지시와 충돌: 눈 줄은 글자에 관한 말이 없어야 함 → Task 1 검사에 "text" 단어가 눈 줄에 없는지.

---

### Task 1: 그림 지시에 눈 줄 넣기

**Files:**
- Modify: `src/firstory/nodes/illustrate.py` (`single_moment` 근처에 `eyes_line` 추가, 223·237·261줄 따르기 목록, 세 지시 함수에 줄 추가)

**Interfaces:**
- Produces: `eyes_line() -> str` (`illustrate.py`, 인자 없음). Task 2가 쓰지는 않지만 결과 HTML에 지시 전문을 저장한다.

- [ ] **Step 1: 검사 명령을 먼저 돌려 실패 확인**

```bash
uv run python - <<'EOF'
from pathlib import Path
from firstory.nodes import illustrate as il
from firstory.schemas import StoryText
s = StoryText.model_validate_json(Path("out/20261215-222710_familyApart/03-story.json").read_text())
line = il.eyes_line()
assert "face is visible" in line and "white" in line and "closed" in line and "hug" in line
assert "text" not in line.lower()
chars = s.characters
for p in (il.page_prompt(s, chars, "scene", []), il.cover_prompt(s), il.back_cover_prompt(s)):
    assert line in p
    assert "markings, face and eyes, proportions" in p
assert line not in il.sheet_prompt(chars[0], s.style_guide)
print("ok")
EOF
```
Expected: `AttributeError: ... has no attribute 'eyes_line'`

- [ ] **Step 2: `eyes_line() -> str` 구현, 세 지시에 넣기**

`single_moment()` 바로 아래에 둔다. 영어 한 줄, Global Constraints의 눈 줄 뜻을 모두 담는다("face is visible", "white", "closed", "hug" 낱말 포함, "text" 낱말 없음). 세 지시에서 따르기 목록을 `face and eyes`가 든 꼴로 바꾸고, 그 줄 바로 다음에 `eyes_line()`을 넣는다.

- [ ] **Step 3: Step 1 명령 다시 → `ok`**

- [ ] **Step 4: mock 실행**

Run: `uv run python evals/mock_run.py`
Expected: 끝까지 통과(실패 줄 없음)

- [ ] **Step 5: 커밋**

```bash
git add src/firstory/nodes/illustrate.py
git commit -m "prompt: 그림 지시에 인물 눈을 또렷한 검은 점으로 그리게"
```

### Task 2: 눈 실험 스크립트 + 두 장면 시험

**Files:**
- Create: `evals/eyes_lab.py`
- 받기(커밋 안 함): `out/eyes-139/`에 S3 `stories/139/runs/1/`의 `03-story.json`·`05-illustrations.json`·`images/sheet-*`·`images/page-10.webp`

**Interfaces:**
- Consumes: `il.page_prompt`, `il._edit`, `il._ref`, `il._safe`, `il._ext`, `layout.block_size` (모두 있음). `evals/single_moment_lab.py`의 실행 폴더 읽기·시트 찾기(NFC) 꼴을 그대로 따른다.

- [ ] **Step 1: `evals/eyes_lab.py` 작성**

사용법: `uv run python evals/eyes_lab.py <실행 폴더> <쪽> --crop x0,y0,x1,y1 [--n 3] [--out 이름]`
- 지금 `page_prompt`로 n장 그린다(고치기 전은 실행 폴더의 원래 `images/page-NN.webp`를 그대로 씀, 다시 그리지 않음).
- `--crop`(1920×1088 기준 픽셀)으로 원래 그림과 새 그림의 같은 자리를 잘라 한 장(`faces.jpg`)에 나란히 모은다. 새 그림은 구도가 달라질 수 있으니 전체 그림도 `index.html`에 같이 둔다.
- `prompts.json`에 지시 전문 저장. 출력은 `out/<이름>/`.

- [ ] **Step 2: 139번 실행 폴더 받기**

```bash
aws --profile firstory-new s3 cp --recursive s3://firstory-dev-storage-2/stories/139/runs/1/ out/eyes-139/ \
  --exclude '*' --include '03-story.json' --include '05-illustrations.json' --include 'images/sheet-*' --include 'images/page-10.webp'
```
Expected: 파일 6개

- [ ] **Step 3: 실험 (그림 7회)**

```bash
uv run python evals/eyes_lab.py out/eyes-139 10 --crop 1000,80,1700,600 --n 4 --out eyes-lab-139-p10
uv run python evals/eyes_lab.py out/20261215-222710_familyApart 5 --crop 1050,100,1650,600 --n 3 --out eyes-lab-familyApart-p5
```
Expected: 각 `out/<이름>/faces.jpg`·`index.html`. crop이 얼굴을 못 잡으면 좌표만 고쳐 `faces.jpg`를 다시 만든다(그림 다시 안 그림).

- [ ] **Step 4: 결과 세기**

장면마다 "눈이 빠지거나 흰 얼룩인 장 / 전체 장", 감은 눈·화풍 변화가 있었는지 적는다. 표본이 작다는 것도 같이 적는다.

- [ ] **Step 5: 커밋**

```bash
git add evals/eyes_lab.py docs/superpowers/specs/2026-12-16-eyes-always-visible-design.md docs/superpowers/plans/2026-12-16-eyes-always-visible.md
git commit -m "test: 눈 빠짐 실험 스크립트와 설계·계획 문서"
```
