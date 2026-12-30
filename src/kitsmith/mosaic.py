"""Mosaics: a picture laid flat in 1 x 1 tiles on 16 x 16 plates, one tile a pixel (like a bead pattern).

`kitsmith mosaic picture.png folder` writes a scene folder (scene.py, kit.toml with kind = "mosaic", mosaic.json, the
picture); `kitsmith build folder` then does stock, carts, the manual (a colour chart per plate) and the kit page.
Colours come from tiles that are common in stores, matched by how alike they look (CIELAB), capped to a few.
"""

from __future__ import annotations

import json
import shutil
from collections import Counter
from pathlib import Path

import bricklayer as bl
from PIL import Image

from .bom import color_code
from .errors import KitsmithError

TILE = "3070b"  # Tile 1 x 1 with groove
PLATE = 16  # the base plates are 16 x 16 studs
WIDTHS = (16, 32, 48, 64, 80, 96)
BASE_COLOUR = bl.Color.BLACK  # under the tiles, only seen at the edges
PALETTE = (  # tile colours that are common in stores
    "BLACK", "WHITE", "LIGHT_BLUISH_GRAY", "DARK_BLUISH_GRAY", "RED", "DARK_RED", "YELLOW", "BRIGHT_LIGHT_YELLOW",
    "ORANGE", "BRIGHT_LIGHT_ORANGE", "DARK_ORANGE", "BLUE", "DARK_BLUE", "MEDIUM_BLUE", "MEDIUM_AZURE", "DARK_AZURE",
    "BRIGHT_LIGHT_BLUE", "GREEN", "BRIGHT_GREEN", "DARK_GREEN", "LIME", "SAND_GREEN", "TAN", "DARK_TAN",
    "REDDISH_BROWN", "DARK_BROWN", "MEDIUM_NOUGAT", "NOUGAT", "LIGHT_NOUGAT", "BRIGHT_PINK", "DARK_PINK", "CORAL",
    "LAVENDER", "MAGENTA", "DARK_TURQUOISE",
)
SCENE = '''"""{name}: a mosaic made by `kitsmith mosaic` from picture.png. The tiles are in mosaic.json."""

from pathlib import Path

from kitsmith.mosaic import load_mosaic


def build():
    return load_mosaic(Path(__file__).with_name("mosaic.json"))
'''
KIT = '''name = "{name}"
kind = "mosaic"          # the manual shows a colour chart per plate
country = "{country}"      # ship to; stores in this country are used first
mode = "fewest"         # fewest | cheapest | fastest
bags = [0]
abroad = false
pinned_stores = []
excluded_stores = []
'''


def _rgb(c: bl.Color) -> tuple[int, int, int]:
    v = c.rgb
    if isinstance(v, str):
        h = v.lstrip("#")
        return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    r, g, b = (int(x) for x in tuple(v)[:3])
    return r, g, b


def _lab(rgb: tuple[int, int, int]) -> tuple[float, float, float]:
    """sRGB (0-255) to CIELAB (D65): distances in Lab follow how different two colours look."""
    def lin(u: float) -> float:
        u /= 255
        return u / 12.92 if u <= 0.04045 else ((u + 0.055) / 1.055) ** 2.4

    r, g, b = (lin(x) for x in rgb)
    x = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047
    y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    z = (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883

    def f(t: float) -> float:
        return t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116

    fx, fy, fz = f(x), f(y), f(z)
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


def palette(names: tuple[str, ...] = PALETTE) -> dict[int, tuple[int, int, int]]:
    """LDraw colour code -> RGB for the tile colours."""
    return {color_code(getattr(bl.Color, n)): _rgb(getattr(bl.Color, n)) for n in names}


def _nearest(lab: tuple[float, float, float], labs: dict[int, tuple[float, float, float]]) -> int:
    return min(labs, key=lambda k: sum((a - b) ** 2 for a, b in zip(lab, labs[k], strict=True)))


def _fit(im: Image.Image, width: int) -> Image.Image:
    """Crop the picture to whole plates (centred) and scale it to one pixel a stud."""
    if width not in WIDTHS:
        raise KitsmithError(f"width must be a whole number of 16-stud plates: one of {', '.join(map(str, WIDTHS))}")
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA")
        white = Image.new("RGBA", im.size, (255, 255, 255, 255))
        im = Image.alpha_composite(white, im)
    im = im.convert("RGB")
    height = max(PLATE, round(width * im.height / im.width / PLATE) * PLATE)
    want = width / height
    if im.width / im.height > want:  # too wide: trim the sides
        w = round(im.height * want)
        im = im.crop(((im.width - w) // 2, 0, (im.width - w) // 2 + w, im.height))
    else:  # too tall: trim top and bottom
        h = round(im.width / want)
        im = im.crop((0, (im.height - h) // 2, im.width, (im.height - h) // 2 + h))
    return im.resize((width, height), Image.Resampling.BOX)  # each stud = the average of its block of pixels


def image_to_grid(im: Image.Image, width: int = 32, colours: int = 12, dither: bool = False,
                  names: tuple[str, ...] = PALETTE) -> list[list[int]]:
    """The picture as rows of LDraw colour codes, top row first. At most `colours` colours: the least used are
    folded into their nearest neighbours. `dither` spreads the error (photos); off keeps pixel art crisp."""
    small = _fit(im, width)
    pal = palette(names)
    labs = {k: _lab(v) for k, v in pal.items()}
    w, h = small.size
    pixels: list[tuple[int, int, int]] = [small.getpixel((x, y)) for y in range(h) for x in range(w)]  # type: ignore[misc]
    cache: dict[tuple[int, int, int], tuple[float, float, float]] = {}

    def lab_of(p: tuple[int, int, int]) -> tuple[float, float, float]:
        if p not in cache:
            cache[p] = _lab(p)
        return cache[p]

    keep = dict(labs)
    while True:
        use = Counter(_nearest(lab_of(p), keep) for p in pixels)
        if len(use) <= max(1, colours):
            keep = {k: keep[k] for k in use}
            break
        del keep[min(use, key=lambda k: (use[k], k))]
    if not dither:
        codes = [_nearest(lab_of(p), keep) for p in pixels]
        return [codes[r * w:(r + 1) * w] for r in range(h)]
    err = [[float(c) for c in p] for p in pixels]  # Floyd-Steinberg in RGB, colour picked in Lab
    codes = [0] * len(pixels)
    for i in range(len(pixels)):
        x, y = i % w, i // w
        r, g, b = (min(255, max(0, round(c))) for c in err[i])
        k = _nearest(_lab((r, g, b)), keep)
        codes[i] = k
        d = [err[i][j] - pal[k][j] for j in range(3)]
        for dx, dy, f in ((1, 0, 7 / 16), (-1, 1, 3 / 16), (0, 1, 5 / 16), (1, 1, 1 / 16)):
            if 0 <= x + dx < w and y + dy < h:
                n = err[i + dx + dy * w]
                for j in range(3):
                    n[j] += d[j] * f
    return [codes[r * w:(r + 1) * w] for r in range(h)]


def _colour(code: int) -> bl.Color:
    for c in bl.Color:
        if color_code(c) == code:
            return c
    raise KitsmithError(f"unknown LDraw colour {code}")


def mosaic_model(grid: list[list[int]]) -> bl.LegoBuild:
    """Step 1: the 16 x 16 base plates side by side. Then one step per plate, left to right from the top: its tiles.
    The top row of the picture lies at the back, so the mosaic reads upright from the front."""
    h, w = len(grid), len(grid[0])
    if w % PLATE or h % PLATE:
        raise KitsmithError("a mosaic grid is a whole number of 16 x 16 plates")
    m = bl.LegoBuild()
    plates = [(r, c) for r in range(0, h, PLATE) for c in range(0, w, PLATE)]
    for r, c in plates:
        name = f"plate_{r // PLATE + 1}_{c // PLATE + 1}"
        m.add(bl.plate(PLATE, PLATE, BASE_COLOUR), (c, h - r - PLATE, 0), name=name)
    colours = {code: _colour(code) for row in grid for code in row}
    for r0, c0 in plates:
        m.add_step()
        for r in range(r0, r0 + PLATE):
            for c in range(c0, c0 + PLATE):
                m.add(bl.tile(1, 1, colours[grid[r][c]]), (c, h - 1 - r, bl.PLATE))
    return m


def read_grid(model: bl.LegoBuild) -> list[list[int]]:
    """The tile colours back from a mosaic model, top row first (what the manual's charts show)."""
    cells: dict[tuple[int, int], int] = {}
    for p in model.placements:
        e = p.content
        if isinstance(e, bl.Element) and e.ldraw_id == TILE:
            lo = p.bounding_box[0]
            cells[(round(lo.x), round(lo.y))] = color_code(e.color)
    if not cells:
        raise KitsmithError("no mosaic tiles in this model")
    w = max(x for x, _ in cells) + 1
    h = max(y for _, y in cells) + 1
    return [[cells.get((c, h - 1 - r), -1) for c in range(w)] for r in range(h)]


def load_mosaic(path: Path) -> bl.LegoBuild:
    """The scene.py of a mosaic folder calls this with its mosaic.json."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return mosaic_model([[int(c) for c in row] for row in data["grid"]])


def write_mosaic_scene(picture: Path, folder: Path, *, name: str, width: int = 32, colours: int = 12,
                       dither: bool = False, country: str = "IL") -> Path:
    """Write a mosaic scene folder from a picture. An existing folder is never overwritten."""
    picture, folder = Path(picture), Path(folder)
    if (folder / "scene.py").exists():
        raise KitsmithError(f"{folder} already has a scene: pick a new folder")
    with Image.open(picture) as im:
        grid = image_to_grid(im, width=width, colours=colours, dither=dither)
    folder.mkdir(parents=True, exist_ok=True)
    used = Counter(c for row in grid for c in row)
    data = {"width": len(grid[0]), "height": len(grid), "colours": dict(sorted(used.items())), "grid": grid}
    (folder / "mosaic.json").write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
    (folder / "scene.py").write_text(SCENE.format(name=name), encoding="utf-8", newline="\n")
    (folder / "kit.toml").write_text(KIT.format(name=name.replace('"', "'"), country=country.upper()),
                                     encoding="utf-8", newline="\n")
    with Image.open(picture) as im:
        im.save(folder / "picture.png")
    shutil.copystat(picture, folder / "picture.png")
    return folder
