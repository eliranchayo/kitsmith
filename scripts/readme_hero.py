"""Compose docs/images/hero.png from an example's render and manual pages (run readme_images.py first).

    uv run python scripts/readme_hero.py reading-corner
"""

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

D = Path("docs/images")


def card(im: Image.Image, h: int) -> Image.Image:
    im = im.convert("RGB")
    im = im.resize((round(im.width * h / im.height), h), Image.LANCZOS)
    return im


def main(name: str) -> None:
    sort = Image.open(D / f"{name}-page-sorting.png")
    crop = sort.crop((0, 0, sort.width, min(sort.height, round(sort.width * 1.0))))
    crop.save(D / f"{name}-page-sorting-top.png", optimize=True)

    H = 420
    render = card(Image.open(D / f"{name}-front34.png"), H)
    pages = [card(Image.open(D / f"{name}-page-{p}.png").crop((0, 0, 560, 792)), H - 60)
             for p in ("cover", "step-8")]
    pages.insert(1, card(crop.crop((0, 0, 560, 792)) if crop.height >= 792 else crop, H - 60))
    gap, pad = 28, 36
    W = pad * 2 + render.width + sum(p.width for p in pages) + gap * len(pages)
    canvas = Image.new("RGB", (W, H + pad * 2), (244, 241, 236))
    canvas.paste(render, (pad, pad))
    x = pad + render.width + gap
    for p in pages:
        y = pad + 30
        shadow = Image.new("RGBA", (p.width + 24, p.height + 24), (0, 0, 0, 0))
        ImageDraw.Draw(shadow).rectangle((12, 12, p.width + 12, p.height + 12), fill=(0, 0, 0, 60))
        shadow = shadow.filter(ImageFilter.GaussianBlur(8))
        canvas.paste(shadow, (x - 6, y - 2), shadow)
        canvas.paste(p, (x, y))
        ImageDraw.Draw(canvas).rectangle((x, y, x + p.width - 1, y + p.height - 1), outline=(210, 205, 198))
        x += p.width + gap
    canvas.save(D / "hero.png", optimize=True)
    print("hero", canvas.size)


if __name__ == "__main__":
    main(sys.argv[1])
