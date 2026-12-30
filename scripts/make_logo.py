"""Build src/kitsmith/brand/logo.svg: the Kitsmith anvil badge with the name as outlines (no font needed to show it).

Usage: uv run --with fonttools python scripts/make_logo.py path/to/Fredoka-Bold.ttf
The letters come from Fredoka Bold (SIL Open Font License); the file stores only their outlines.
"""

from __future__ import annotations

import sys
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

OUT = Path(__file__).resolve().parents[1] / "src" / "kitsmith" / "brand" / "logo.svg"
RED, YELLOW, BLACK, WHITE = "#e3000b", "#f5c518", "#111111", "#ffffff"
ANVIL = ("M46 10 H236 V66 H196 Q180 70 180 82 V88 H212 V104 H80 V88 H112 V82 Q112 70 96 66 H66 "
         "Q30 60 4 30 Q20 12 46 10 Z")
WORD, SIZE, X, BASELINE, TRACK = "Kitsmith", 38.0, 68.0, 52.0, 1.0


def word_path(font: TTFont) -> tuple[str, float]:
    """The word as one path in font units (y up), and its width in font units."""
    glyphs, cmap, hmtx = font.getGlyphSet(), font.getBestCmap(), font["hmtx"]
    pen, x = SVGPathPen(glyphs), 0.0
    track = TRACK * font["head"].unitsPerEm / SIZE
    for ch in WORD:
        name = cmap[ord(ch)]
        glyphs[name].draw(TransformPen(pen, (1, 0, 0, 1, x, 0)))
        x += hmtx[name][0] + track
    return pen.getCommands(), x - track


def main(font_file: str) -> None:
    font = TTFont(font_file)
    d, _ = word_path(font)
    s = SIZE / font["head"].unitsPerEm
    # the same three layers as the badge: yellow outside, black inside, white letters; strokes in font units
    layer = (f'<path d="{d}" fill="{{c}}" stroke="{{c}}" stroke-width="{{w}}" stroke-linejoin="round"/>')
    letters = (layer.format(c=YELLOW, w=round(SIZE * .36 / s)) + layer.format(c=BLACK, w=round(SIZE * .2 / s))
               + f'<path d="{d}" fill="{WHITE}"/>')
    badge = (f'<path d="{ANVIL}" fill="{YELLOW}" stroke="{YELLOW}" stroke-width="14" stroke-linejoin="round"/>'
             f'<path d="{ANVIL}" fill="{BLACK}" stroke="{BLACK}" stroke-width="7" stroke-linejoin="round"/>'
             f'<path d="{ANVIL}" fill="{RED}"/>')
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-8 0 254 112" role="img" aria-label="Kitsmith">'
           f"<title>Kitsmith</title>{badge}"
           f'<g transform="translate({X} {BASELINE}) skewX(-10) scale({s:.6f} {-s:.6f})">{letters}</g></svg>\n')
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(svg, encoding="utf-8")
    print(f"wrote {OUT} ({len(svg)} bytes)")


if __name__ == "__main__":
    main(sys.argv[1])
