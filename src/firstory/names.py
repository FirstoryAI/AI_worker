"""등장인물 이름 (#140).

- 이름 풀: 성별이 드러나는 흔한 아이 이름. 너무 중성적인 이름(지호·지민·유진·서윤 등), 흔한 낱말과 같은 이름
  (하늘·나은·영민·재현 등), 프롬프트 예시·문체 예시·샘플 동화에 나온 이름은 넣지 않는다.
- pick_names(): 설계(design_story) 때 코드가 풀에서 남·여 몇 개를 뽑아 넘긴다. 모델은 인물 gender에 맞게 그중에서 고른다.
- particle_issues(): 받침 있는 이름 바로 뒤에 조사가 붙은 곳("하람이 말했어요", "하람은")을 찾는다 (evals용).
"""
from __future__ import annotations

import random
import re
from typing import Iterable, Optional

MALE = (
    "민준", "서준", "도윤", "하준", "은호", "건우", "우진", "현우", "지훈", "승민",
    "태윤", "동하", "재민", "윤호", "준서", "태호", "진우", "민호", "도현", "성훈",
    "준혁", "태민", "정우", "지환", "승우", "현준", "도훈", "민규", "준기", "동건",
    "상우", "우현",
)
FEMALE = (
    "서연", "수아", "하은", "지아", "예린", "채원", "유나", "소윤", "지유", "다은",
    "예은", "하린", "은서", "나연", "혜린", "소희", "미나", "윤아", "가은", "서아",
    "채아", "다인", "주아", "예나", "해린", "연서", "소은", "민지", "은비", "수연",
    "혜원", "은지",
)
POOL = {"male": MALE, "female": FEMALE}

# 프롬프트 예시·문체 예시·샘플 동화(datasets/samples)에 나오는 이름. 풀에 넣지 않는다 (evals/mock_run.py가 확인)
EXAMPLE_NAMES = (
    "토리", "루미", "토토", "보미", "단", "포포", "두리", "나루", "보아", "다미", "나래", "라라", "타로", "보보",
    "미소", "제니", "세니", "타니", "나나", "모카", "코코", "마루", "모루", "밤이", "키루", "도도", "다람이", "미미",
    "나리", "하루", "별이", "동글이", "물음이", "초코", "하람",
)

PER_GENDER = 4   # 설계에 넘기는 후보 수 (성별마다). 인물은 주인공·조연 외 1명까지라 넉넉하다


def _mentioned(name: str, text: str) -> bool:
    return re.search(rf"(?<![가-힣]){name}", text) is not None


def pick_names(avoid_text: str = "", rng: Optional[random.Random] = None, n: int = PER_GENDER) -> dict[str, list[str]]:
    """남·여 이름을 n개씩 무작위로. 소리가 헷갈리지 않게 뽑힌 이름끼리 첫 글자·끝 글자가 겹치지 않는다.
    avoid_text(부모 입력·인터뷰 답)에 나온 이름은 뽑지 않는다 — 부모가 아이 실제 이름을 적었을 수 있다."""
    rng = rng or random.Random()
    used_firsts: set[str] = set()
    used_lasts: set[str] = set()
    out: dict[str, list[str]] = {}
    for gender, pool in POOL.items():
        picked: list[str] = []
        for name in rng.sample(pool, len(pool)):
            if name[0] in used_firsts or name[-1] in used_lasts or _mentioned(name, avoid_text):
                continue
            picked.append(name)
            used_firsts.add(name[0])
            used_lasts.add(name[-1])
            if len(picked) == n:
                break
        out[gender] = picked
    return out


def names_block(candidates: Optional[dict[str, list[str]]]) -> str:
    """프롬프트에 넣는 후보 목록."""
    if not candidates:
        return "(없음)"
    label = {"male": "남자아이 (male)", "female": "여자아이 (female)"}
    return "\n".join(f"- {label[g]}: {', '.join(candidates.get(g, []))}" for g in POOL)


def has_batchim(name: str) -> bool:
    """이름 마지막 글자에 받침이 있나. 한글 음절이 아니면 False."""
    code = ord(name[-1]) - 0xAC00 if name else -1
    return 0 <= code < 11172 and code % 28 != 0


# 받침 있는 이름 뒤에 바로 붙으면 안 되는 조사. "하람이가"·"하람이는"·"하람아"·"하람이에요"는 맞다
_AFTER_BATCHIM = r"(?:은|을|과|와|의|도|만|한테|에게|하고|처럼|보다|랑|가|는|를|야|네)"
# "이" 하나만 붙고 띄어 쓴 것: 주어 "하람이 말했어요" ✗. 다만 "하람이 마음"·"하람이 거"처럼 '의'를 줄인 말은 맞다.
# 둘은 글자로 가를 수 없어, 뒤 낱말이 아래처럼 흔히 소유되는 말이면 넘긴다 (나머지는 사람이 본다)
_POSSESSED = re.compile(r"(?:마음|거|것|엄마|아빠|할머니|할아버지|집|방|차례|자리|옆|앞|뒤|동생|친구|언니|오빠|형|누나|가방"
                        r"|손|발|얼굴|눈|코|입|귀|볼|등|머리|팔|다리|꼬리|배|품|곁|무릎|어깨|목소리|이름)"
                        r"(?:[은는이가을를도만에야]|에서|에게|한테|으로|로|이야|예요|이에요)?")
_BARE_I = re.compile(r"이(?=[\s.,!?…\"”’'~)]|$)\s*([가-힣]*)")
# "동생"·"엄마곰"·"부엉이 선생님"처럼 이름 대신 쓰는 호칭은 보통 낱말이라 검사하지 않는다
_ROLE_WORDS = ("동생", "엄마", "아빠", "할머니", "할아버지", "선생님", "아기", "형", "누나", "언니", "오빠", "친구")
# 받침 없는 이름에 "이"를 붙인 것 ("미미이가")
_AFTER_OPEN = r"이(?:가|는|를|랑|도|한테|에게|의|와|하고|만|처럼)"


def particle_issues(text: str, names: Iterable[str]) -> list[str]:
    """받침에 안 맞게 조사가 붙은 곳. "하람은 웃었어요. 하람이 말했어요." → ['하람은', '하람이 말했어요'].
    "이" 하나만 붙은 곳은 판단할 수 있게 뒤 낱말까지 돌려준다. 같은 꼴은 한 번만."""
    found: list[str] = []

    def add(word: str) -> None:
        if word not in found:
            found.append(word)

    for name in sorted({n.strip() for n in names if n and n.strip() and not any(r in n for r in _ROLE_WORDS)}):
        at = rf"(?<![가-힣]){re.escape(name)}"
        if not has_batchim(name):
            for m in re.finditer(at + _AFTER_OPEN, text):
                add(m.group(0))
            continue
        for m in re.finditer(at + _AFTER_BATCHIM, text):
            add(m.group(0))
        for m in re.finditer(at, text):
            bare = _BARE_I.match(text, m.end())
            if bare and not _POSSESSED.fullmatch(bare.group(1)):
                add((name + bare.group(0)).strip())
    return found
