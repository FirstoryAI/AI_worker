"""
스키마 — 백엔드 개발 사전 조사 ①③⑤ 확정안을 pydantic으로 옮긴 것.
💡 표시는 ARCHITECTURE.md 제안 항목.
"""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field, create_model
from pydantic.json_schema import SkipJsonSchema


# ──────────────────────────────────────────────────────────────
# ① StoryInputContext — 1차 폼 + 인터뷰가 함께 채우는 입력 Context
# ──────────────────────────────────────────────────────────────
SituationCategory = Literal[
    "friend_conflict",   # 친구와 갈등
    "new_environment",   # 새로운 환경(입학, 이사 등)
    "separation",        # 이별·죽음
    "safety",            # 안전교육
    "rules",             # 규칙·훈육
    "family_change",     # 가족 변화(동생, 이혼 등)
    "fear",              # 두려움(병원, 어둠 등)
    "other",
]
Trait = Literal["shy", "active", "sensitive", "curious", "stubborn", "cautious", "other"]
Interest = Literal["dinosaur", "space", "animal", "vehicle", "princess", "hero", "drawing", "other"]
Reaction = Literal["cried", "silent", "angry_outburst", "clingy", "avoided", "asked_questions", "other"]
Emotion = Literal["sad", "angry", "scared", "confused", "ashamed", "excited", "unknown"]
MessageDirection = Literal[
    "comfort_first",       # 아이 마음 위로 우선
    "perspective_taking",  # 상대 입장 생각해보기
    "explain_situation",   # 상황 자체를 설명
    "set_boundary",        # 규칙·경계 전달
    "reassure",            # 안심시키기
    "undecided",
]


class Situation(BaseModel):
    category: SituationCategory
    custom_category: Optional[str] = None
    timing: Literal["past", "upcoming"]
    description: str = Field(max_length=300, description="상황에 대한 설명 (300자까지)")


class Child(BaseModel):
    age_months: int = Field(description="만 나이×12 + 개월")
    gender: Literal["male", "female", "unspecified"] = "unspecified"
    traits: list[Trait] = []
    custom_trait: Optional[str] = None
    interests: list[Interest] = []
    custom_interest: Optional[str] = None


class Moment(BaseModel):
    """당시 정보. timing=upcoming 이면 비어 있을 수 있음."""
    reactions: list[Reaction] = []
    custom_reaction: Optional[str] = None
    emotions: list[Emotion] = []


class Parent(BaseModel):
    """전부 인터뷰에서 채움."""
    response: Optional[str] = Field(None, description="당시 부모가 어떻게 대응했는지")
    concern: Optional[str] = Field(None, description="부모가 고민하는 지점. '딱히 없다'도 유효")
    message: Optional[str] = Field(None, description="아이에게 전달하고 싶은 메시지 (원문 그대로)")
    message_direction: Optional[MessageDirection] = Field(
        None, description="AI가 정리한 전달 방향. 모르면 undecided"
    )


class StoryInputContext(BaseModel):
    situation: Situation
    child: Child
    moment: Moment = Moment()
    parent: Parent = Parent()

    # 종료 조건 이중 확인 (서버 쪽 판단, AI 말만 믿지 않음)
    def missing_fields(self) -> list[str]:
        m: list[str] = []
        if not self.parent.concern:
            m.append("parent.concern")
        if not self.parent.message_direction:
            m.append("parent.message_direction")
        if self.situation.timing == "past" and self.moment.emotions == ["unknown"]:
            m.append("moment.emotions(unknown→1회 보완 시도)")
        return m

    def is_sufficient(self) -> bool:
        return bool(self.parent.concern) and bool(self.parent.message_direction)


# ──────────────────────────────────────────────────────────────
# ② 인터뷰 — Role A
# ──────────────────────────────────────────────────────────────
class ParentUpdate(BaseModel):
    response: Optional[str] = None
    concern: Optional[str] = None
    message: Optional[str] = None
    message_direction: Optional[MessageDirection] = None


class MomentUpdate(BaseModel):
    reactions: Optional[list[Reaction]] = None
    custom_reaction: Optional[str] = None
    emotions: Optional[list[Emotion]] = None


class InterviewTurnResult(BaseModel):
    """AI가 매 턴 '질문'과 '필드 추출'을 동시에 한다."""
    context_update: ParentUpdate = Field(description="이번 답에서 새로 알게 됐거나 바뀐 칸만. 이미 파악된 값이 그대로면 null")
    moment_update: Optional[MomentUpdate] = Field(None, description="이번 답으로 당시 정보(아이 반응·감정)가 새로 보완됐을 때만")
    status: Literal["ask", "sufficient"]
    next_question: Optional[str] = Field(None, description="status=ask 일 때 다음 질문 하나. 부모의 마지막 답에서 이어 묻고, 필요하면 앞에 짧은 받는 말 한 마디")
    choices: list[str] = Field(default_factory=list,
                               description="status=ask 일 때 next_question에 대한 부모의 대답 2~4개. 질문 종류·말투에 맞춘 부모 입말 해요체(아이에게 하는 말 그대로가 아님)")
    reason: str = Field(description="디버깅용 한 마디, 15자 이내 (왜 이 질문 / 왜 충분)")


class InterviewSummary(BaseModel):
    summary: str = Field(description="이 부모는 ~를 걱정하고 ~를 전하고 싶어한다 — 한 문단 (동화 생성기·독서 코치용)")
    parent_summary: str = Field(description="부모에게 보여 줄 '이번 이야기에서 나누고 싶은 것' — 부모 입말 해요체 1~2문장")
    situation_summary: str = Field(description="부모에게 보여 줄 '상황' — 언제·무슨 일인지 사실만, 부모 입말 해요체 1~2문장")


class SoftenedScene(BaseModel):
    """그림이 이미지 모델 콘텐츠 정책에 막혔을 때 다시 쓴 장면 설명 (nodes/illustrate.py)."""
    text: str = Field(description="순화한 장면 설명. 인물·자세·구도·분위기는 그대로. 영어로")


class OneMomentScene(BaseModel):
    """그림 지시에 이어지는 동작(then·next part)이 있을 때 한 순간으로 다시 쓴 장면 설명 (nodes/illustrate.py, #110)."""
    text: str = Field(description="한 순간으로 다시 쓴 장면 설명. 맨 마지막 동작만, 앞 동작은 소품 상태로. 인물·색·빛·표정·구도는 그대로. 영어로")


class Turn(BaseModel):
    question: str
    answer: str
    reason: str = ""


# ──────────────────────────────────────────────────────────────
# 💡 StoryDesign — 간접화 설계 (design_story 노드)
# ──────────────────────────────────────────────────────────────
# 인물 성별. 이름은 이 성별에 맞게 설계 프롬프트의 이름 후보에서 고른다 (#140).
# 기본값 None은 이 칸이 생기기 전 체크포인트용 — OpenAI 스키마에서는 빠져 male·female 중 하나를 꼭 고른다
CharacterGender = Literal["male", "female"]


class Protagonist(BaseModel):
    gender: CharacterGender = Field(None, description="male(남자아이) 또는 female(여자아이). 아이 성별이 정해져 있으면 같게")
    name: str = Field(description="이름 후보 중 gender에 맞는 이름. 아이 이름이 아닌 새 이름")
    species: str = Field(description="아이 관심사에서 끌어온 동물. 옷을 입고 아이처럼 생활한다. 사람은 안 됨")
    traits: list[str]


class SupportingCharacter(BaseModel):
    gender: CharacterGender = Field(None, description="male 또는 female. 엄마·할머니면 female, 아빠·할아버지면 male")
    name: str = Field(description="이름 후보 중 gender에 맞는 이름. 주인공 이름과 다르게")
    species: str = Field(description="주인공과 한눈에 구분되는 다른 동물. 사람은 안 됨")
    role: str = Field(description="주인공과의 관계. 부모 입력에 아이 곁의 사람이 엄마·아빠·할머니처럼 나오면 그 호칭 (본문에서도 그 호칭으로 부른다). 예: 엄마, 같은 반 친구, 함께 사는 어른, 선생님")
    traits: list[str]


class StoryDesign(BaseModel):
    protagonist: Protagonist
    supporting: Optional[SupportingCharacter] = Field(
        None, description="이야기에 가장 필요한 한 명. 꼭 없어도 되면 null"
    )
    world: str = Field(description="아이가 아는 일상 공간 (동물 아이들의 유치원·놀이터·집). 실제 기관 이름·지어낸 지명·환상 요소 없이")
    mirrored_situation: str = Field(description="감정 구조는 같고 겉의 디테일은 바꾼, 비슷한 일을 겪는 동물 아이의 상황")
    problem_cause: str = Field(description="주인공이 그러는 원인 **하나**. 사연의 단서(언제 그러는지·몸 증상)를 가장 잘 설명하고, 부모가 읽고 '우리 애도 그럴 수 있겠다' 할 만한 이유. 지어낸 소품 금지. 기·승에서 먼저 보여 준 뒤 전에서 말로 나온다")
    values_to_honor: list[str] = Field(description="이야기 안에 자연스럽게 있되 결론으로 주입하지 않을 가치")
    must_show: list[str] = Field(default_factory=list, description="부모가 직접 한 말(parent.message·concern)에서 나온, 동화에 꼭 장면으로 보여 줄 것. '누가 무엇을 하는 장면' 꼴. 부모가 따로 바란 게 없으면 빈 칸")
    core_message: str = Field("", description="이 동화가 전할 메시지 한 문장. 부모가 전하고 싶은 말에서 핵심 하나를 뽑는다. 끝 장면에서 등장인물의 대사·행동·감정 변화로 드러난다 (해설자가 독자에게 말하지 않는다). 상황 유형별로: 이미 있었던 일은 내 마음을 이해하고 표현할 수 있음('속상한 마음은 말로 해도 괜찮아요'), 앞으로 겪을 일은 안심과 준비('엄마와 떨어져도 언제나 다시 만날 수 있어요'), 알려주고 싶은 것은 직접 해 보는 행동과 변화('스스로 이를 닦으면 입이 개운해요'). 해요체 한 문장. '~해야 해요' 같은 훈계 ✗")
    solution: str = Field("", description="주인공이 스스로 낸 방법 하나와, 그게 problem_cause를 어떻게 푸는지. 상황이 저절로 나아지는 것은 안 된다. 이미 있었던 일이면 자기 마음을 말로 표현하기나 다음 행동을 스스로 고르기여도 되고, 이때 푸는 것은 주인공의 마음이고, 상대의 반응은 좋든 좋지 않든 이야기에 맞게 고른다")
    setups: list[str] = Field(default_factory=list, description="뒤에서 쓰는 사물·말·장소를 앞에서 먼저 보여 주는 짝. '오리: 1쪽에서 보여 줌 → 7쪽에서 씀' 꼴. 전·결에서 쓰는 것은 모두 여기 있어야 한다")
    story_arc: list[str] = Field(description="페이지별 흐름, 페이지 수만큼. 기(배경·발단)→승(반복하며 커지는 감정)→전(주인공의 시도)→결(결과·마무리)")


# ──────────────────────────────────────────────────────────────
# 프롬프트 전략 — 켜고 끄며 비교한다 (prompts/strategies/, lab.py)
# ──────────────────────────────────────────────────────────────
class Strategy(BaseModel):
    """다 꺼져 있으면 지금 프롬프트 그대로."""
    arc: bool = False       # 상황 카테고리별 감정 흐름 템플릿 (prompts/arcs/)
    engine: bool = False    # 원하는 것·시도 3번·그 뒤로 (Story Spine)
    fewshot: bool = False   # 좋은 설계 예시를 보여 준다 (Dramatron)
    motif: bool = False     # 반복 문구·위로 물건 (StoryTale)


class Attempt(BaseModel):
    action: str = Field(description="주인공이 해 보는 일 (눈에 보이는 행동)")
    result: str = Field(description="어떻게 됐나. 1·2번은 왜 안 됐는지, 3번은 어떻게 됐는지")


class Refrain(BaseModel):
    line: str = Field(description="되풀이할 짧은 말 하나 (소리 말이나 짧은 문장). 쪽마다 글자 그대로 쓴다")
    uses: list[str] = Field(description="정확히 3번. '몇 쪽: 어떤 마음으로' (예: '3쪽: 놀라서', '5쪽: 울면서', '9쪽: 웃으며')")


_ENGINE = {
    "want": (str, Field(description="주인공이 이 이야기에서 원하는 것 하나. 눈에 보이는 것, '~하고 싶다'")),
    "attempts": (list[Attempt], Field(description="주인공의 시도 정확히 3번. 1·2번은 안 되고, 3번은 주인공이 스스로 생각해 낸 방법으로 된다")),
    "ever_since": (str, Field(description="'그 뒤로' 한 문장. 이 일 뒤에 달라진 주인공의 일상")),
}
_MOTIF = {
    "refrain": (Refrain, Field(description="이야기 내내 감정만 바뀌며 돌아오는 말")),
    "comfort_object": (str, Field(description="주인공 곁의 실제 물건 하나. 1쪽에 나오고, 2쪽 이상 더 나오며, 해결 장면에서 쓰인다")),
}


def _design_variant(name: str, *extras: dict):
    """StoryDesign에 전략 칸을 끼운 스키마. story_arc 바로 앞에 둬서 흐름을 쓰기 전에 그 칸부터 정하게 한다."""
    fields = {k: (f.annotation, f) for k, f in StoryDesign.model_fields.items()}
    arc = fields.pop("story_arc")
    for e in extras:
        fields.update(e)
    fields["story_arc"] = arc
    return create_model(name, __module__=__name__, **fields)


StoryDesignEngine = _design_variant("StoryDesignEngine", _ENGINE)
StoryDesignMotif = _design_variant("StoryDesignMotif", _MOTIF)
StoryDesignEngineMotif = _design_variant("StoryDesignEngineMotif", _ENGINE, _MOTIF)


def design_schema(s: Strategy):
    return {(False, False): StoryDesign, (True, False): StoryDesignEngine,
            (False, True): StoryDesignMotif, (True, True): StoryDesignEngineMotif}[(s.engine, s.motif)]


class JudgeScore(BaseModel):
    criterion: Literal["재미", "개연성", "따뜻함", "눈높이", "부모 의도", "주인공 주도"]
    feedback: str = Field(description="기준에 비춘 근거 1~2문장. 점수보다 먼저 쓴다")
    score: int = Field(description="1~5")


class StoryJudgement(BaseModel):
    """story_judge — 실험 비교용 채점. 파이프라인에는 안 들어간다."""
    scores: list[JudgeScore] = Field(description="여섯 기준 모두, 위 순서대로")
    arc_followed: list[bool] = Field(description="설계 story_arc 항목마다 본문에 실제로 일어났는지, 항목 순서대로")


# ──────────────────────────────────────────────────────────────
# ④ 동화 텍스트 — 생성기
# ──────────────────────────────────────────────────────────────
class CharacterSheet(BaseModel):
    name: str = Field(description="동화 속 이름 (한국어)")
    role: Literal["protagonist", "supporting"]
    visual_description: str = Field(
        description="외형 한 문단: 종, 몸 색, 크기감(주인공 대비), 눈, 특징적 표식/소지품, 옷. 모든 페이지에서 같게 그려질 고정 특징. 영어로"
    )


class StoryPage(BaseModel):
    order: int = Field(description="1부터")
    text: str = Field(description="4~6세 눈높이, 3~5줄(지문은 마침표마다 한 줄, 대사 하나는 한 줄). 의성어·의태어는 **별표**로 감싼다 (책에서 굵게 표시)")
    characters_in_scene: list[str] = Field(description="이 쪽 장면에 함께 있는 캐릭터 이름 모두 (CharacterSheet.name과 동일하게). 본문에서 그 자리에 있는 인물은 빼지 않는다")
    image_prompt: str = Field(
        description="이 페이지 장면. 캐릭터 외형은 반복하지 말고 **정확한 자세·동작·위치·표정·구도**를 구체적으로. 본문의 미묘한 동작(예: 바퀴 하나만 담요 밖으로)을 그대로. 한 순간만(동작이 여럿이면 핵심 하나, then·next 같은 이어지는 동작 금지). 시간대와 빛(저녁·밤이면 꼭), 본문 마음 그대로의 표정, 중요한 물건의 색을 쪽마다 쓴다. 영어로"
    )
    text_position: Literal["top", "bottom"] = Field(
        "bottom", description="글 덩어리(text_blocks)가 없는 화면(옛 그림 등)에서만 쓰는 대체 자리. 그림이 이쪽을 비우지는 않는다. 기본 bottom, 바닥이 장면의 핵심이거나 넓은 하늘·천장이 있으면 top"
    )


class StoryText(BaseModel):
    title: str
    characters: list[CharacterSheet] = Field(description="주인공 1 + 조연 0~1 + 두 쪽 이상 그림에 나오는 다른 인물 0~1 (아기 동생, 선생님 등). 최대 3명")
    style_guide: str = Field(description="그림책 화풍 (예: soft watercolor, warm pastel, rounded outlines). 영어로")
    pages: list[StoryPage]

    def protagonist(self) -> CharacterSheet:
        return next((c for c in self.characters if c.role == "protagonist"), self.characters[0])


class StoryRevision(BaseModel):
    """write_story (글 다시 만들기) — 부모 요청 때문에 고친 쪽만 돌려준다. 나머지 쪽·인물·화풍은 코드가 이전 원고 그대로 쓴다."""
    reason: str = Field(description="디버깅용: 요청을 보고 어느 쪽을 왜 고치는지 한두 문장")
    title: Optional[str] = Field(None, description="요청이 제목을 바꾸라고 할 때만. 아니면 null")
    pages: list[StoryPage] = Field(description="요청 때문에 고친 쪽만. order는 기존 원고 그대로. 고칠 필요 없는 쪽은 넣지 않는다")


class PolishedPage(BaseModel):
    order: int = Field(description="입력 원고의 order 그대로")
    text: str = Field(description="다듬은 본문. 내용·순서는 그대로, 문장만 쉽게")


class PolishedStory(BaseModel):
    """polish_story — 본문만 고친다. 쪽 수·order는 입력과 같아야 한다."""
    pages: list[PolishedPage]


# ──────────────────────────────────────────────────────────────
# ③ ReadingGuide — Role B
# ──────────────────────────────────────────────────────────────
PromptPurpose = Literal["empathy", "predict", "perspective", "connect"]


class GuidePrompt(BaseModel):
    id: str
    after_page: int = Field(description="이 페이지를 읽은 뒤 등장")
    text: str = Field(description="동화 글 안에 이어 붙이는 화자의 말. 장면을 짚고 캐릭터 속마음·다음 일을 묻는다")
    purpose: PromptPurpose
    # 부모용 장면 설명. AI가 쓰지 않고 reading_guide 노드가 text의 물음 문장을 인용해 채운다 (#105)
    scene_note: SkipJsonSchema[Optional[str]] = None
    parent_hint: Optional[str] = Field(None, description="부모용 질문 활용법. 무엇을 들어 보려는지, 아이가 답하면 어떻게 받을지. 항상 쓴다")


class BeforeReading(BaseModel):
    intent: str = Field(description="이 동화가 담은 방향 한 문단")
    tips: list[str] = Field(description="2~3개. 지시가 아닌 제안")


class AfterReading(BaseModel):
    bridge_question: str = Field(description="아이 실제 경험으로 연결하는 질문")
    if_undecided: Optional[str] = Field(
        None, description="message_direction=undecided 일 때만: 부모가 스스로 정리하도록 돕는 문장"
    )


class ReadingGuide(BaseModel):
    synopsis: str = Field("", description="서재에서 부모가 보는 동화 줄거리. 해요체 3문장, 동화 안에서 일어난 일만")
    prompts: list[GuidePrompt] = Field(description="기본 2개, 최대 3개")
    before_reading: BeforeReading
    after_reading: AfterReading


# ──────────────────────────────────────────────────────────────
# 산출물 / 상태
# ──────────────────────────────────────────────────────────────
class TextBlock(BaseModel):
    """그림 위에 올리는 글 한 덩어리. x, y는 덩어리 왼쪽 위 모서리(그림 폭·높이 대비 %)."""
    paragraphs: list[list[str]]   # 문단 > 줄
    x: float
    y: float
    color: Literal["dark", "light"]


class TextChunking(BaseModel):
    """덩어리 나누기 답. 줄 번호로만: 덩어리 > 문단 > 줄 번호"""
    blocks: list[list[list[int]]]


class BlockSpot(BaseModel):
    x: float   # 왼쪽 위 모서리, 그림 폭 대비 %
    y: float   # 그림 높이 대비 %
    color: Literal["dark", "light"]


class OwnerBox(BaseModel):
    """소리 주인을 감싸는 네모 칸 (그림 폭·높이 대비 %)"""
    x0: float = Field(description="왼쪽 끝 %")
    y0: float = Field(description="위쪽 끝 %")
    x1: float = Field(description="오른쪽 끝 %")
    y1: float = Field(description="아래쪽 끝 %")


class CharacterBox(BaseModel):
    """그림에 보이는 캐릭터 하나의 몸 칸 (#102)"""
    name: str = Field(description="캐릭터 이름")
    box: OwnerBox = Field(description="몸 전체(머리·귀·팔·꼬리 포함)를 윤곽에 붙게 감싸는 칸. 안고 있는 캐릭터들은 한 칸")


class ObjectBox(BaseModel):
    """그림에 보이는 중요한 물건 하나의 칸 (#141). 배경 전체(하늘·땅·벽)는 아니다"""
    name: str = Field(description="물건 이름")
    box: OwnerBox = Field(description="그 물건만 윤곽에 붙게 감싸는 칸")


class WordSpot(BaseModel):
    """의성어 근원과 캐릭터 칸. 자리는 코드가 정한다 (#102)"""
    owner: str = Field(description="소리·움직임의 근원 이름(인물 또는 물건). 근원이 그림에 없으면 반응하는 인물")
    source_kind: Literal["face", "object", "touch"] = Field(
        description="근원이 캐릭터 얼굴(머리)이면 face, 물건이면 object, 손으로 하는 동작(쓰다듬기·토닥이기·손 맞대기)이면 touch (#119)")
    source_box: OwnerBox = Field(description="소리·움직임이 나는 곳을 윤곽에 붙게 감싸는 칸: face면 얼굴(머리), object면 그 물건, touch면 손이 닿는 곳")


class TextPlacement(BaseModel):
    """자리 찾기 답. 읽는 순서대로 덩어리마다 하나 + 그림에 보이는 캐릭터 칸 (#104) + 중요한 물건 칸 (#141)"""
    blocks: list[BlockSpot]
    characters: list[CharacterBox] = Field(default_factory=list,
                                           description="그림에 보이는 모든 캐릭터의 몸 칸. 글은 이 칸을 피한다. 물건을 든 캐릭터도 넣는다")
    objects: list[ObjectBox] = Field(default_factory=list,
                                     description="장면에 중요한 물건의 칸. 글은 되도록 이 칸도 피한다. 하늘·땅·바닥·벽 같은 배경 전체는 넣지 않는다")


class TextPlacementWithWord(TextPlacement):
    """별표 말(의성어·의태어)이 있는 쪽의 자리 찾기 답 (#92)"""
    sound_word: WordSpot


class SoundPiece(BaseModel):
    """의성어 조각 하나. x, y는 조각 가운데(그림 폭·높이 대비 %) (#102)"""
    text: str
    x: float
    y: float
    side: Literal["left", "right", "center"]


class SoundWord(BaseModel):
    """그림 위 소리 근원 옆에 띄우는 의성어·의태어. 조각 1~2개, 색 하나(#RRGGBB) (#102)"""
    text: str
    color: str
    pieces: list[SoundPiece]
    owner: Optional[str] = None   # 디버깅용. 아이 이름일 수 있어 로그·API에는 내지 않는다


class PageImage(BaseModel):
    order: int
    path: Optional[str] = None   # 저장소 key (storage.py). 그림만 다시 그린 실행에서 안 바뀐 쪽은 이전 실행의 key
    status: Literal["pending", "generating", "completed", "failed"] = "pending"
    error: Optional[str] = None
    text_blocks: Optional[list[TextBlock]] = None   # 그림 위 글 배치. 그림이 실패한 쪽은 None
    sound_word: Optional[SoundWord] = None          # 그림 위 의성어 자리. 별표 말이 없거나 놓을 곳이 없으면 None (#92)


class Illustrations(BaseModel):
    character_sheets: dict[str, str] = {}   # 이름 → 저장소 key
    pages: list[PageImage] = []
    cover: Optional[str] = None             # 표지 key (제목이 들어간 정사각형 그림). 못 그렸으면 None
    cover_title: Optional[str] = None       # 그 표지에 쓴 제목. 제목이 그대로면 다시 그리지 않는다
    front_cover: Optional[str] = None       # 앞표지 key = 정사각형 표지 key (따로 그리지 않음, #125). 정사각형이 없으면 None
    back_cover: Optional[str] = None        # 뒤표지 key (정사각형 COVER_SIZE, 글자 없음, #125). 못 그렸으면 None

    @property
    def character_sheet_path(self) -> Optional[str]:  # 하위 호환 (주인공)
        return next(iter(self.character_sheets.values()), None)


class CostEntry(BaseModel):
    node: str
    model: str
    input_tokens: int = 0
    output_tokens: int = 0
    images: int = 0
    tts_chars: int = 0   # ElevenLabs로 보낸 글자 수 (낭독 비용 계산용)
    ms: int = 0


VoiceType = Literal["child_girl", "child_boy", "adult_woman", "adult_man", "elder_woman", "elder_man"]


class CastVoice(BaseModel):
    name: str = Field(description="인물 이름. 본문에 나오는 그대로")
    voice_type: VoiceType = Field(description="그 인물에게 맞는 목소리 종류 (나이·성별)")


class QuoteSpeaker(BaseModel):
    id: str = Field(description="따옴표 대사의 번호. 입력으로 받은 id 그대로")
    speaker: str = Field(description="말한 사람. 서술이면 narrator, 아니면 인물 이름")


class SpeakerAssignment(BaseModel):
    """누가 말하는지 정하는 프롬프트의 출력 (낭독용 목소리 배정)."""
    cast: list[CastVoice] = Field(description="대사가 있는 인물과 목소리 종류")
    quotes: list[QuoteSpeaker] = Field(description="따옴표 대사마다 말한 사람")


class PageAudio(BaseModel):
    order: int
    path: Optional[str] = None
    status: Literal["completed", "failed"]
    error: Optional[str] = None
    source_hash: Optional[str] = None   # 낭독한 글의 해시. 같으면 다시 만들지 않는다
    text_hash: Optional[str] = None     # 그 쪽 글(원문)의 해시. 글만 다시 만들 때 같으면 말한 사람을 다시 정하지 않는다


class Narration(BaseModel):
    cast_types: dict[str, VoiceType] = {}   # 인물 이름 → 목소리 종류
    cast_voices: dict[str, str] = {}        # 인물 이름 → 고른 voice_id
    speakers: dict[str, str] = {}           # 대사 조각 id("{쪽}-{순번}") → 말한 사람 (없으면 해설자)
    pages: list[PageAudio] = []


SafetyLevel = Literal["OK", "SENSITIVE", "REVISE", "CRISIS"]
# 서버가 막을 수 있는 주제 (#115). 지금은 이별·죽음 하나
SafetyTopic = Literal["separation"]
SafetySource = Literal["form", "interview_answer", "regen_feedback", "output"]   # output: 완성 동화 본문
# REVISE·CRISIS일 때만 붙는다 (API 스펙 4장, D4)
SafetyCategory = Literal[
    "violence",            # 폭력을 해결책으로 그리거나 미화
    "harmful_discipline",  # 체벌·위협·공포·수치심 훈육
    "discrimination",      # 차별·혐오
    "illegal",             # 불법·위험 행동 미화
    "blame_child",         # 죽음·이혼·질병 같은 일을 아이 탓으로
    "self_harm",           # 아이의 자해·자살 언급
    "abuse_neglect",       # 학대·방임 정황
    "harm_intent",         # 아이를 해치려는 의도
    "other",
]


class SafetyResult(BaseModel):
    """위기 신호 판단 (API 스펙 4장). reason은 부모에게 그대로 보여줄 문장."""
    level: SafetyLevel
    category: Optional[str] = None   # SafetyCategory. REVISE·CRISIS일 때만
    reason: Optional[str] = None
    topic: Optional[str] = None      # SafetyTopic. 이별·죽음 이야기면 separation (level과 따로, Spring이 막는다)


class SafetyJudgement(BaseModel):
    """위기 신호 판단 프롬프트의 출력. nodes/safety.py가 SafetyResult로 정리한다."""
    basis: str = Field(description="디버깅용: 어떤 맥락에서 왜 이 level인지 한두 문장. 부모에게 보이지 않는다")
    level: SafetyLevel
    category: Optional[SafetyCategory] = Field(None, description="REVISE·CRISIS일 때만. OK·SENSITIVE면 null")
    reason: Optional[str] = Field(None, description="부모에게 그대로 보일 해요체 한 문장. OK면 null")
    topic: Optional[SafetyTopic] = Field(None, description="이별·죽음 이야기면 separation, 아니면 null. level과 따로 매긴다")


StoryStatus = Literal["requested", "generating_text", "reviewing", "generating_images", "completed", "failed"]
RegenerateScope = Literal["character", "story", "text", "images"]
