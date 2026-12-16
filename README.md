# FIRSTORY · AI Worker

부모가 아이와 나누기 어려운 이야기를 **AI 인터뷰로 정리해, 우리 아이만을 위한 10쪽 동화로 만들어 주는** 웹 서비스의 AI 워커입니다.
Spring 백엔드가 내부망으로 부르는 FastAPI 서버이며, 인터뷰·동화 글·그림·낭독·위기 신호 판단을 LangGraph 그래프 하나로 처리합니다.

![Python](https://img.shields.io/badge/Python_3.13-3776AB?style=flat-square&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-1C3C3C?style=flat-square&logo=langchain&logoColor=white)
![LangSmith](https://img.shields.io/badge/LangSmith-1C3C3C?style=flat-square&logo=langchain&logoColor=white)
![OpenAI](https://img.shields.io/badge/OpenAI-412991?style=flat-square&logo=openai&logoColor=white)
![ElevenLabs](https://img.shields.io/badge/ElevenLabs-000000?style=flat-square&logo=elevenlabs&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?style=flat-square&logo=sqlite&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?style=flat-square&logo=docker&logoColor=white)
![AWS](https://img.shields.io/badge/AWS_S3-FF9900?style=flat-square&logo=amazonwebservices&logoColor=white)

<br>

## 1. 프로젝트 개요

FIRSTORY는 부모가 고른 상황과 인터뷰 답변으로 **아이를 닮은 주인공이 나오는 맞춤 동화**를 만듭니다.
AI 워커는 그중 "AI가 하는 일" 전부를 맡습니다.

- **인터뷰** — 폼에서 비어 있는 내용만 골라 묻고, 매 답변마다 다음 질문과 답변 카드를 만들어 부모의 생각을 정리합니다.
- **동화 만들기** — 이야기 설계 → 글쓰기 → 문장 다듬기를 거쳐 10쪽 동화를 쓰고, 같은 캐릭터가 모든 쪽에 나오도록 그림을 그립니다.
- **함께 읽기 준비** — 쪽마다 아이에게 던질 대화 질문과 읽기 전 가이드를 만들고, 해설자·인물 목소리로 낭독 음성을 만듭니다.
- **아이 안전** — 부모가 쓴 글과 완성된 본문을 위기 신호 4단계로 판단합니다. 판단만 하고, 횟수를 세고 막는 것은 Spring이 합니다.

<br>

## 2. 서비스 아키텍처

```
React (Vercel) ──▶ Caddy ──▶ Spring Boot ──(내부망, X-Internal-Token)──▶ AI 워커 (FastAPI + LangGraph)
                                  │                                          │
                                  ├── PostgreSQL                             ├── SQLite 체크포인트 (/data 볼륨)
                                  └── Amazon S3 ◀── 같은 key로 읽기 ───────────┴── Amazon S3 (그림·음성 쓰기)
                                                                             └── OpenAI · ElevenLabs · LangSmith
```

| 구성 | 역할 |
|---|---|
| **Spring Boot** | AI 워커를 부르는 유일한 클라이언트. 동화 상태·이용권·위기 신호 횟수 관리, 5초마다 생성 진행 확인 |
| **AI 워커 (FastAPI)** | 인터뷰·생성·검토·재시도 API. 동화 한 편 = LangGraph thread 하나. 외부에 열지 않음 |
| **LangGraph** | 인터뷰 루프, 사람 입력 대기(`interrupt`), 병렬 생성, 멈춘 곳부터 다시 시작 |
| **SQLite 체크포인트** | 그래프 상태와 실행 기록(`ai_runs`). 다시 배포해도 남도록 볼륨(`/data`) 위에 둠 |
| **Amazon S3** | 그림·음성 파일. Spring이 실행마다 준 `stories/{id}/runs/{n}/` 아래에 쓰고, Spring이 같은 key로 읽음 |
| **OpenAI** | 인터뷰·글·가이드·위기 신호(텍스트), 캐릭터 시트·쪽 그림·표지(이미지) |
| **ElevenLabs** | 쪽별 낭독 음성 (Text to Dialogue, 해설자 + 인물 목소리) |
| **LangSmith** | 모든 LLM 호출을 노드별로 기록해 "왜 이렇게 나왔는지" 추적 |

EC2에서는 백엔드 저장소의 `deploy/ec2/` docker compose가 Caddy·Spring·PostgreSQL과 함께 이 이미지를 띄웁니다.

<br>

## 3. 생성 흐름

```
form_input ─▶ interview(루프) ─▶ ⏸ confirm_generate ─▶ design_story ─▶ write_story ─▶ polish_story
                                                                                          │
              ┌──────────────────────────────────────────────────────────────────────────┤
              ├─▶ reading_guide ─┬─▶ illustrate ──────────────────┐                        │
              │                  └─▶ assign_voices ─▶ narrate ─────┼─▶ render ─▶ ⏸ parent_review
              └─▶ safety_output ──────────────────────────────────┘                    │
                                                                                       │
           확정 → END   /   다시 만들기: 캐릭터와 이야기 → design_story · 글만 → write_story · 그림만 → illustrate_only
```

| 노드 | 하는 일 | 모델 |
|---|---|---|
| `form_input` | 동화 만들기 입력 검증(pydantic), 실행 결과 경로 정하기 | – |
| `interview_step` · `interview_answer` · `interview_finish` | 비어 있는 칸만 묻고, 매 턴 추출과 질문을 한 번에. 끝나면 요약 한 문단 | gpt-5.4 · 요약 mini |
| `confirm_generate` | 생성 전 확인에서 멈춤. 부모가 [만들기]를 누르면 시작 | – |
| `design_story` | 주인공·조연·세계·원인·해결 방법·부모가 바란 장면·10쪽 줄거리 설계. 인물 이름은 성별 이름 풀에서 | gpt-6.1-terra |
| `write_story` | 10쪽 글, 캐릭터 시트 설명, 쪽별 그림 지시 | gpt-6.1-terra |
| `polish_story` | 번역투·꾸밈말을 아이 말로 다듬기 (내용은 그대로) | gpt-6.1-terra |
| `reading_guide` | 쪽별 대화 질문 2~3개와 읽기 전 가이드 | gpt-6.1-terra |
| `safety_output` | 완성 본문 위기 신호 판단 | mini |
| `illustrate` | 캐릭터 시트 → 쪽 그림 10장과 앞·뒤표지(동시 3장), 글·의성어 자리 잡기 | gpt-image-2.5-flare · mini |
| `assign_voices` · `narrate` | 대사마다 말한 인물을 정해 목소리 배정 → 쪽별 낭독 음성 | mini · ElevenLabs eleven_v3 |
| `render` | 단계별 JSON과 확인용 `book.html` | – |
| `parent_review` | 부모 검토에서 멈춤. 확정 또는 범위를 골라 다시 만들기 | – |

<br>

## 4. 핵심 설계

### 4-1. 멈추고 이어 가는 그래프

인터뷰 답변, 생성 전 확인, 부모 검토처럼 **사람을 기다리는 곳은 모두 `interrupt()`로 멈추고**, 상태는 SQLite 체크포인트에 남깁니다.

- 인터뷰는 세 노드로 나눴습니다. `interrupt`는 재개할 때 노드를 처음부터 다시 실행하므로, LLM 호출과 같은 노드에 두면 답변마다 LLM이 다시 돌기 때문입니다
- 생성은 요청을 바로 `202`로 받고 백그라운드에서 돕니다. 지금 어느 노드인지와 실패는 실행 기록(`ai_runs`)에 적고, Spring은 `/status`로 확인합니다
- 배포 순간 돌던 생성은 다음 기동 때 `FAILED`로 바뀌고, 부모가 다시 시도하면 **체크포인트에서 멈춘 노드부터** 이어 갑니다
- thread마다 잠금을 걸어 같은 동화에 요청이 겹치면 `THREAD_BUSY`로 돌려보냅니다. 잠금이 프로세스 메모리에 있어 워커 프로세스는 1개로 띄웁니다

### 4-2. 인터뷰

- 폼에서 비어 있는 칸(`concern`, `message_direction`)만 묻고, 무엇이 비었는지는 **코드가 계산**해 프롬프트에 넣습니다
- 끝낼지는 AI 판단과 코드 검사를 둘 다 통과해야 합니다. 충분해지면 바로 끝내지 않고 "더 이야기할까요?"를 묻습니다
- "모르겠다"에는 정리 질문을 최대 2번, 전체는 최대 15개(백엔드 DB 제약과 같음), 질문마다 답변 카드 최대 4개
- 답변마다 다음 질문 만들기와 위기 신호 판단을 함께 하고, `REVISE`·`CRISIS`이거나 막은 주제(`blocked_topics`)면 **답을 받기 전으로 되돌려** 같은 질문을 다시 줍니다

### 4-3. 같은 캐릭터, 글이 들어갈 그림

- 인물마다 캐릭터 시트(정사각형 1장)를 먼저 그리고, 각 쪽은 **그 장면에 나오는 인물의 시트만** 참고 그림으로 넣어 그립니다
- 쪽 그림(1920×1088)은 글 덩어리 크기만큼 빈 곳을 남기도록 지시하고, 그린 뒤 AI가 그림을 보고 얼굴·인물·중요한 물건을 피해 글 자리를 고릅니다. 자리가 없으면 그 쪽을 다시 그립니다(한 실행에 최대 2쪽)
- 의성어는 소리가 나는 곳 옆에 크게 띄웁니다
- 이미지 정책에 막히면 장면 설명을 순화해 한 번 더 그리고, 그래도 실패한 쪽만 `failed`로 둡니다. 표지가 실패해도 실행 전체는 실패하지 않습니다

### 4-4. 다시 만들 때 바뀐 것만

- 다시 만들기 범위는 `story`(캐릭터와 이야기) · `text`(글만) · `images`(그림만, 쪽 선택)입니다
- Spring이 실행마다 새 `output_prefix`를 줘서 이전 버전 파일은 지우지 않습니다
- 그림만 다시 그리면 안 바뀐 쪽과 캐릭터 시트는 **이전 실행 파일을 그대로 가리킵니다**. 글만 다시 써도 장면(그림 지시·등장인물)이 바뀐 쪽만 새로 그립니다
- 낭독도 쪽 글과 목소리가 같으면 다시 만들지 않습니다

### 4-5. 위기 신호

`nodes/safety.py` 하나가 부모 글(`/v1/safety/check`), 인터뷰 답변, 완성 본문을 같은 프롬프트로 판단합니다.

| 단계 | 뜻 |
|---|---|
| `OK` | 그대로 진행 |
| `SENSITIVE` | 민감하지만 진행 가능 (Spring이 분위기 선택으로 안내) |
| `REVISE` | 다시 써 달라고 해야 함 |
| `CRISIS` | 아동 안전 위기, 바로 차단 |

- level과 따로, 이별·죽음 이야기면 `topic: separation`을 붙입니다. 어떤 주제를 막을지는 Spring 설정입니다
- 평가 사례 40개로 판단 품질을 확인합니다 (`evals/safety_eval.py`)

### 4-6. 돈 안 쓰고 확인하기

- `FIRSTORY_MOCK=true`면 OpenAI를 부르지 않고 가짜 응답으로 전체 흐름이 돕니다. 글에 `[[SENSITIVE]]`·`[[REVISE]]`·`[[CRISIS]]`·`[[SEPARATION]]`을 넣으면 그 판단이 나옵니다
- `evals/mock_run.py`가 API 없이 그래프 배선을 확인하고, `main`에 합치기 전 반드시 통과해야 합니다
- 생성 중 텍스트 호출은 OpenAI flex 요금으로 보내고, 사람이 기다리는 인터뷰·위기 신호는 보통 요금으로 보냅니다

<br>

## 5. 기술 스택

| 영역 | 사용 기술 |
|---|---|
| Language / Framework | Python 3.13, FastAPI, Uvicorn(h11), pydantic 2 |
| AI 파이프라인 | LangGraph, LangSmith(트레이싱) |
| 텍스트 모델 | OpenAI `gpt-6.1-terra`(글), `gpt-5.4`(인터뷰), `gpt-5.4-mini`(판단·요약·글 자리) |
| 이미지 모델 | OpenAI `gpt-image-2.5-flare` (화질 low, webp 저장) |
| 음성 | ElevenLabs Text to Dialogue `eleven_v3` |
| 상태 저장 | SQLite (LangGraph 체크포인트 + 실행 기록 `ai_runs`) |
| 파일 저장소 | 로컬 폴더 또는 Amazon S3 (boto3) |
| 글 배치 | Pillow, NumPy (줄 나누기·그림 복잡도 계산) |
| 패키지 · 배포 | uv, Docker (EC2 docker compose, Railway) |
| 확인용 도구 | Streamlit 뷰어, CLI, `evals/` 스크립트 |

<br>

## 6. API

모든 요청에 `X-Internal-Token` 헤더가 필요합니다. 동화 한 편은 `thread_id` 하나입니다. 자세한 형식은 백엔드 저장소의 [`docs/FIRSTORY-AI-API-SPEC-v0.3.md`](https://github.com/FirstoryAI/Backend_Mainpage/blob/main/docs/FIRSTORY-AI-API-SPEC-v0.3.md).

```
인터뷰   interview/start ─▶ interview/answer (반복) ─▶ CONFIRMING
생성     generate (202) ─▶ status로 진행 확인 ─▶ REVIEWING ─▶ result
검토     review: approve ─▶ 끝   /   review: regenerate(scope) ─▶ 다시 생성
실패     retry (202) ─▶ 멈춘 노드부터 이어 가기
```

| 엔드포인트 | 설명 |
|---|---|
| `GET /health` | 살아 있는지, mock 모드인지 |
| `POST /v1/safety/check` | 폼·다시 만들기 메모 위기 신호 판단 |
| `POST /v1/threads/{id}/interview/start` | 입력 검증 후 첫 질문 |
| `POST /v1/threads/{id}/interview/answer` | 답변 받기 → 다음 질문 또는 요약, 답변 위기 신호 |
| `POST /v1/threads/{id}/generate` | 생성 시작 (바로 응답, 백그라운드 실행) |
| `GET /v1/threads/{id}/status` | 진행 단계(1 글 설계 · 2 글쓰기 · 3 그림 · 4 마무리), 실패 정보 |
| `GET /v1/threads/{id}/result` | 동화 글·그림·음성 key·가이드·본문 위기 신호 |
| `POST /v1/threads/{id}/review` | 확정 또는 범위를 골라 다시 만들기 |
| `POST /v1/threads/{id}/retry` | 실패한 생성 다시 시도 |

오류는 `{"error": {"code", "message"}}` 형식이며 `UNAUTHORIZED`, `VALIDATION_ERROR`, `THREAD_NOT_FOUND`, `THREAD_BUSY`, `INVALID_STATE`, `INTERNAL_ERROR`로 나눕니다.

<br>

## 7. 실행 방법

```bash
uv sync                            # uv 없으면: brew install uv
cp .env.example .env               # OPENAI_API_KEY, LANGSMITH_API_KEY, ELEVENLABS_API_KEY(없으면 낭독 건너뜀)
uv run python -m firstory.models   # 계정에서 쓸 수 있는 모델 이름 확인 → .env 반영
```

```bash
# FastAPI 서버 (mock: 비용 0원)
FIRSTORY_INTERNAL_TOKEN=local-test-token FIRSTORY_MOCK=true uv run uvicorn firstory.server:app --port 8000 --http h11

# 확인 스크립트
uv run python evals/mock_run.py          # 그래프 배선 (API 없이)
uv run python evals/api_run.py           # 서버 배선 (인증, 오류 형식, mock)
uv run python evals/safety_eval.py       # 위기 신호 판단 품질 (진짜 OpenAI, 사례 40개)
uv run python evals/s3_storage_check.py  # S3 저장소 배선 (AWS 호출 없음)

# 동화 품질 보기
uv run streamlit run viewer/app.py                              # 뷰어
uv run firstory datasets/inputs/donggeul.json --auto            # CLI, 스크립트 답변으로 자동 완료
uv run firstory datasets/inputs/donggeul.json --skip-images     # 글만 (저렴)
uv run python evals/prompt_lab.py out/<기준 실행 폴더>             # 프롬프트 전략 비교
```

```bash
# Docker
docker build -t firstory-ai .
docker run -p 8000:8000 -v firstory-ai:/data \
  -e FIRSTORY_INTERNAL_TOKEN=local-test-token -e FIRSTORY_MOCK=true firstory-ai
curl -H 'X-Internal-Token: local-test-token' localhost:8000/health   # {"status":"ok","mock":true}
```

<details>
<summary><b>운영할 때 알아 둘 것</b></summary>

- **`--http h11`**: Spring(Java HttpClient)이 `Upgrade: h2c` 헤더를 붙여 보내는데, uvicorn 기본 파서(httptools)는 이때 본문을 버려 422가 납니다. h11 파서는 헤더를 무시하고 본문을 받습니다
- **워커 프로세스 1개**: thread 잠금과 실행 기록이 프로세스 메모리에 있어 여러 프로세스로 띄우면 안 됩니다
- **체크포인트 볼륨**: `FIRSTORY_CHECKPOINT_DB`(이미지 기본 `/data/checkpoints.db`)가 지워지면 진행 중인 인터뷰와 검토 중인 동화의 다시 만들기·다시 시도·확정이 모두 `THREAD_NOT_FOUND`가 됩니다. `/data`에 볼륨을 붙입니다. Railway에서 볼륨에 쓰지 못하면 `RAILWAY_RUN_UID=0`
- **S3**: `FIRSTORY_STORAGE=s3`, `FIRSTORY_S3_BUCKET`(Spring `STORAGE_S3_BUCKET`과 같은 버킷), `FIRSTORY_S3_REGION`(기본 `ap-northeast-2`). 접근 키는 `AWS_ACCESS_KEY_ID`·`AWS_SECRET_ACCESS_KEY` 또는 EC2 IAM 역할. 버킷은 공개하지 않습니다. S3 모드에서도 체크포인트는 로컬 파일입니다
- **결과물 위치**: 서버는 Spring이 준 `output_prefix` 아래, CLI·뷰어는 `out/<시각>_<이름>/` 아래에 `00-context.json … 05-illustrations.json`, `images/`, `book.html`, `99-cost.json`을 남깁니다
- **비용 기록**: 실행마다 `99-cost.json`(뷰어 "비용" 탭). 그림 화질은 `IMAGE_QUALITY`로 조절합니다

</details>

<br>

## 8. 어디를 고치나

| 바꾸고 싶은 것 | 위치 |
|---|---|
| AI가 하는 말·방식 | `src/firstory/prompts/*.md` — `{{변수}}`는 코드가 채움. 바꾸면 `prompt:` 커밋 |
| 프롬프트 실험 전략 | `prompts/strategies/*.md`, 상황별 흐름 `prompts/arcs/`, 채점 `prompts/story_judge.md` |
| 노드 순서·병렬 | `src/firstory/graph.py` |
| 입력·출력 구조 | `src/firstory/schemas.py` — `description`도 모델에게 전달됨 |
| 쪽 수·인터뷰 횟수·가이드 질문 수 | `src/firstory/config.py` (인터뷰 15개는 백엔드 DB 제약과 함께 바꿈) |
| 모델·이미지 크기·화질 | `.env` |
| 테스트 입력 | `datasets/inputs/*.json` — `scripted_answers`는 `--auto` 때 인터뷰 답변 |

더 자세한 문서: [ARCHITECTURE.md](ARCHITECTURE.md)(설계), [EVIDENCE.md](EVIDENCE.md)(입력 필드·페르소나 근거), [CONTRIBUTING.md](CONTRIBUTING.md)(커밋·브랜치 규칙), `docs/superpowers/specs/`(글 배치·의성어·표지 설계)

<br>

## 9. 팀

| 역할 | 담당       |
|----|----------|
| BE | 김고은, 이어진 |
| FE | 박서연, 차민상 |
| PM | 이영서, 정민규 |
| DE | 박윤서, 홍지영 |
