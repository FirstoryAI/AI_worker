"""
그림 지시에 눈 줄이 들어갔는지 검사 (#150). 모델 호출 없음.

  uv run python evals/eyes_prompt_check.py

쪽 그림·표지·뒤표지 지시는 눈 줄과 'face and eyes' 따르기 목록을 갖고, 캐릭터 시트 지시는 그대로여야 한다.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from firstory.nodes import illustrate as il  # noqa: E402
from firstory.schemas import CharacterSheet, StoryPage, StoryText  # noqa: E402


def sample_story() -> StoryText:
    chars = [CharacterSheet(name="토리", role="protagonist", visual_description="a small gray rabbit"),
             CharacterSheet(name="엄마", role="supporting", visual_description="a brown bear mother")]
    return StoryText(title="토리의 하루", characters=chars, style_guide="soft colored pencil, small black dot eyes",
                     pages=[StoryPage(order=1, text="토리가 웃었어요.", image_prompt="daytime, Tori hugs Mom",
                                      characters_in_scene=["토리", "엄마"])])


def main() -> None:
    story = sample_story()
    chars = story.characters
    line = il.eyes_line()
    # 얼굴이 보일 때만, 흰 눈 금지, 감은 눈은 안기·울기·잠 장면에서만 — 표지 제목 글자와 섞이지 않게 글자 말은 없음
    # 옆모습은 보이는 눈 하나만(눈을 더 그려 넣지 않게), 웃을 때 ^^ 감은 눈도 허용 (#150 리뷰)
    for word in ("face is visible", "white", "closed", "hug", "side view", "laugh"):
        assert word in line, f"눈 줄에 '{word}'가 없음: {line}"
    assert "text" not in line.lower(), f"눈 줄에 글자 지시가 섞임: {line}"

    prompts = {
        "page": il.page_prompt(story, chars, "daytime, Tori hugs Mom", []),
        "cover": il.cover_prompt(story),
        "back_cover": il.back_cover_prompt(story),
    }
    for name, p in prompts.items():
        assert line in p, f"{name} 지시에 눈 줄이 없음"
        assert "markings, face and eyes, proportions" in p, f"{name} 지시의 따르기 목록에 얼굴·눈이 없음"
    assert line not in il.sheet_prompt(chars[0], story.style_guide), "시트 지시는 그대로여야 함"
    print("ok")


if __name__ == "__main__":
    main()
