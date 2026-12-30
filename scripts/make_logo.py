"""Build src/kitsmith/brand/logo.svg: the brick anvil (docs/brand/anvil.png) with "kitsmith" below it, "kit" in brick
red and "smith" in brick white, each with a dark brick outline. The letters are stored as outlines (no font needed).

Usage: uv run --with fonttools python scripts/make_logo.py path/to/Fredoka-Bold.ttf
The letters come from Fredoka Bold (SIL Open Font License). Also writes docs/brand/logo.png for the README and
src/kitsmith/brand/icon.png, the tab icon.
"""

from __future__ import annotations

import base64
import io
import sys
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "src" / "kitsmith" / "brand" / "logo.svg"
ANVIL = ROOT / "docs" / "brand" / "anvil.png"
PNG = ROOT / "docs" / "brand" / "logo.png"
ICON = ROOT / "src" / "kitsmith" / "brand" / "icon.png"  # the browser tab icon: the anvil alone, 64 x 64
RED, WHITE, EDGE = "#ca142e", "#eceef1", "#1b2229"  # taken from the bricks and their outline
W = 480  # the anvil picture's width in pixels: sharp at header and print size, light enough to inline
NAME, SIZE, GAP, TRACK = "kitsmith", 0.15, 0.04, 2.0  # letter height and gap as parts of the width


def word_path(font: TTFont, text: str) -> tuple[str, float]:
    """The text as one path in font units (y up), and its advance width in font units."""
    glyphs, cmap, hmtx = font.getGlyphSet(), font.getBestCmap(), font["hmtx"]
    pen, x = SVGPathPen(glyphs), 0.0
    track = TRACK * font["head"].unitsPerEm / 100
    for ch in text:
        name = cmap[ord(ch)]
        glyphs[name].draw(TransformPen(pen, (1, 0, 0, 1, x, 0)))
        x += hmtx[name][0] + track
    return pen.getCommands(), x - track


def anvil_uri() -> tuple[str, int]:
    """The anvil, scaled to W wide and reduced to a small palette (it is flat colour), as a PNG data URI."""
    im = Image.open(ANVIL).convert("RGBA")
    im = im.resize((W, round(im.height * W / im.width)), Image.LANCZOS)
    small = im.quantize(colors=96, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
    buf = io.BytesIO()
    small.save(buf, "PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode(), im.height


def write_icon() -> None:
    """The anvil alone, centred on a see-through 64 x 64 square."""
    im = Image.open(ANVIL).convert("RGBA")
    box = im.getchannel("A").getbbox()
    im = im.crop(box) if box else im
    side = 62
    k = side / max(im.size)
    im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
    sq = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    sq.alpha_composite(im, ((64 - im.width) // 2, (64 - im.height) // 2))
    sq.save(ICON, optimize=True)
    print(f"wrote {ICON}")


def main(font_file: str) -> None:
    write_icon()
    font = TTFont(font_file)
    upm = font["head"].unitsPerEm
    uri, h = anvil_uri()
    size = SIZE * W
    s = size / upm
    _, full = word_path(font, NAME)
    x = (W - full * s) / 2
    base = h + GAP * W + size * 0.72
    layers = []
    for chunk, colour in ((NAME[:3], RED), (NAME[3:], WHITE)):
        d, cw = word_path(font, chunk)
        at = f'transform="translate({x:.1f} {base:.1f}) scale({s:.6f} {-s:.6f})"'
        layers.append(f'<path d="{d}" {at} fill="{EDGE}" stroke="{EDGE}" stroke-width="{round(size * .16 / s)}" '
                      f'stroke-linejoin="round"/><path d="{d}" {at} fill="{colour}"/>')
        x += (cw + TRACK * upm / 100) * s
    total = base + size * 0.3 + 4
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {total:.0f}" role="img" aria-label="Kitsmith">'
           f'<title>Kitsmith</title><image href="{uri}" width="{W}" height="{h}"/>{"".join(layers)}</svg>\n')
    OUT.write_text(svg, encoding="utf-8")
    print(f"wrote {OUT} ({len(svg)} bytes)")
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 600, "height": 600}, device_scale_factor=1)
        pg.set_content(f'<body style="margin:0;background:transparent">'
                       f'{svg.replace("<svg ", "<svg style=\"width:600px;display:block\" ", 1)}</body>')
        pg.locator("svg").screenshot(path=str(PNG), omit_background=True)
        b.close()
    print(f"wrote {PNG}")


if __name__ == "__main__":
    main(sys.argv[1])
