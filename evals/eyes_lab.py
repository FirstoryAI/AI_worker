"""
그림에서 인물 눈이 흰 얼룩으로 빠지는 문제 실험 (#150): 저장된 쪽 하나를 지금 그림 지시로 여러 장 다시 그려 원래 그림과 비교한다.

  uv run python evals/eyes_lab.py <실행 폴더> <쪽 번호> --crop x0,y0,x1,y1 [--n 3] [--out 이름]

실행 폴더: 03-story.json, 05-illustrations.json(text_blocks), images/ 아래 시트(sheet-*.webp)와 원래 쪽 그림(page-NN.webp).
'고치기 전'은 원래 그림을 그대로 쓴다(다시 그리지 않음). --crop은 1920×1088 기준 얼굴 자리.
결과: out/<이름>/ 에 새 그림, faces.jpg(같은 자리를 잘라 나란히), index.html, prompts.json. 그림 한 장에 약 40원.
"""
from __future__ import annotations

import argparse
import html
import io
import json
import sys
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from firstory.nodes import illustrate as il  # noqa: E402
from firstory.nodes.layout import block_size  # noqa: E402
from firstory.schemas import StoryText  # noqa: E402

FACE = 360   # faces.jpg 한 칸 높이(px)


def faces_sheet(images: list[tuple[str, bytes]], box: tuple[int, int, int, int]) -> Image.Image:
    """그림마다 같은 자리를 잘라 이름을 붙여 가로로 잇는다."""
    cells = []
    for label, data in images:
        im = Image.open(io.BytesIO(data)).convert("RGB").resize((il.W, il.H)).crop(box)
        im = im.resize((round(im.width * FACE / im.height), FACE))
        ImageDraw.Draw(im).text((6, 4), label, fill="red")
        cells.append(im)
    sheet = Image.new("RGB", (sum(c.width for c in cells), FACE), "white")
    x = 0
    for c in cells:
        sheet.paste(c, (x, 0))
        x += c.width
    return sheet


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("src", type=Path)
    ap.add_argument("page", type=int)
    ap.add_argument("--crop", required=True, help="x0,y0,x1,y1 (1920×1088 기준)")
    ap.add_argument("--n", type=int, default=3)
    ap.add_argument("--out", default="eyes-lab")
    args = ap.parse_args()
    box = tuple(int(v) for v in args.crop.split(","))

    story = StoryText.model_validate_json((args.src / "03-story.json").read_text(encoding="utf-8"))
    ill = json.loads((args.src / "05-illustrations.json").read_text(encoding="utf-8"))
    page = next(x for x in story.pages if x.order == args.page)
    page_ill = next(x for x in ill["pages"] if x["order"] == args.page)
    blocks = [tb["paragraphs"] for tb in page_ill["text_blocks"]]
    by_name = {c.name: c for c in story.characters}
    chars = [by_name[n] for n in page.characters_in_scene if n in by_name]
    # 파일 이름은 NFD(맥)일 수 있어 NFC로 맞춰 인물 이름과 비교한다
    sheets = {unicodedata.normalize("NFC", f.name): f for f in args.src.glob("images/sheet-*.webp")}
    refs = []
    for c in chars:
        f = next(v for k, v in sheets.items() if unicodedata.normalize("NFC", c.name) in k)
        refs.append((f"{il._safe(c.name)}.png", il._ref(f.read_bytes())))
    original = (args.src / "images" / f"page-{args.page:02d}.webp").read_bytes()

    prompt = il.page_prompt(story, chars, page.image_prompt, [block_size(b) for b in blocks])
    out = ROOT / "out" / args.out
    out.mkdir(parents=True, exist_ok=True)
    (out / "prompts.json").write_text(json.dumps({"new": prompt}, ensure_ascii=False, indent=2), encoding="utf-8")
    (out / "original.webp").write_bytes(original)

    def draw(i: int) -> tuple[str, bytes]:
        img, tin, tout = il._edit(prompt, refs)
        name = f"new-{i + 1}.{il._ext(img)}"
        (out / name).write_bytes(img)
        print(f"{name}: 입력 {tin} 출력 {tout}", flush=True)
        return name, img

    with ThreadPoolExecutor(args.n) as ex:
        new = list(ex.map(draw, range(args.n)))

    faces_sheet([("original", original), *new], box).save(out / "faces.jpg", quality=90)
    imgs = "".join(f'<figure><img src="{n}"><figcaption>{n}</figcaption></figure>' for n in ["original.webp", *(n for n, _ in new)])
    (out / "index.html").write_text(
        f"<!doctype html><meta charset=utf-8><title>눈 실험</title><style>body{{font-family:sans-serif;margin:16px}}"
        f"figure{{display:inline-block;width:48%;margin:4px}}img{{width:100%}}pre{{white-space:pre-wrap;background:#f4f4f4;padding:8px}}</style>"
        f"<h1>{html.escape(story.title)} {args.page}쪽</h1><img src=faces.jpg style='width:100%'>"
        f"<pre>{html.escape(page.image_prompt)}</pre>{imgs}", encoding="utf-8")
    print(out / "index.html")


if __name__ == "__main__":
    main()
