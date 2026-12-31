"""Mosaics: a picture laid flat in 1 x 1 tiles on 16 x 16 plates, one tile a pixel (like a bead pattern).

`kitsmith mosaic picture.png folder` writes a scene folder (scene.py, kit.toml with kind = "mosaic", mosaic.json, the
picture); `kitsmith build folder` then does stock, carts, the manual (a colour chart per plate) and the kit page.
Colours come from tiles that are common in stores, matched by how alike they look (CIELAB), capped to a few.
"""

from __future__ import annotations

import json
import shutil
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

import bricklayer as bl
from PIL import Image

from .bom import color_code
from .errors import KitsmithError

if TYPE_CHECKING:
    from .brickowl.client import BrickOwlClient

TILE = "3070b"  # Tile 1 x 1 with groove
PIECES = {"square": "3070b", "round": "98138", "round-plate": "6141", "plate": "3024"}  # a pixel: any 1 x 1 piece
PIECE_NAMES = {"3070b": "tile", "98138": "round tile", "6141": "round plate", "3024": "plate"}
PLATE = 16  # the base plates are 16 x 16 studs
ROWS = 4  # rows of tiles a step: 64 tiles, one band of a plate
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
    crop = _crop(im, width)
    return crop.resize((width, _height(crop, width)), Image.Resampling.BOX)  # each stud = its block's average


def _height(im: Image.Image, width: int) -> int:
    return max(PLATE, round(width * im.height / im.width / PLATE) * PLATE)


def _crop(im: Image.Image, width: int) -> Image.Image:
    """The picture on white, cropped (centred) to the shape of whole plates, at full size."""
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
    return im


def image_to_grid(im: Image.Image, width: int = 32, colours: int = 12, dither: bool = False,
                  names: tuple[str, ...] = PALETTE, allowed: set[int] | None = None) -> list[list[int]]:
    """The picture as rows of LDraw colour codes, top row first. At most `colours` colours: the least used are
    folded into their nearest neighbours. `dither` spreads the error (photos); off keeps pixel art crisp.
    `allowed`: only these colour codes (e.g. the ones in stock)."""
    small = _fit(im, width)
    pal = {k: v for k, v in palette(names).items() if allowed is None or k in allowed}
    if not pal:
        raise KitsmithError("no tile colours left to make the mosaic from")
    labs = {k: _lab(v) for k, v in pal.items()}
    if not dither:  # each stud takes the colour most of its pixels are nearest to: a thin line never blends
        return _vote(im, width, labs, colours)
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


@dataclass
class MosaicPlan:
    grid: list[list[int]]
    piece: str = TILE  # LDraw id of the 1 x 1 piece every pixel is made of
    swapped: dict[int, int] = field(default_factory=dict)  # a colour short in stock -> the one used instead
    short: dict[int, int] = field(default_factory=dict)  # colour -> pieces still missing after every swap
    checked: bool = False  # True when the palette came from live (or offline) stock


def in_stock(client: BrickOwlClient, piece: str, country: str) -> dict[int, int]:
    """LDraw colour -> pieces of this 1 x 1 part in stock at stores in `country`."""
    design = client.design_for(piece)
    if not design:
        return {}
    codes = {client.colour_for(k): k for k in palette()}
    out: Counter[int] = Counter()
    for o in client.availability(design, country):
        if o.color_id in codes and (not o.country or o.country.upper() == country.upper()) and o.qty > 0:
            out[codes[o.color_id]] += o.qty  # type: ignore[index]
    return dict(out)


def _error(im: Image.Image, width: int, grid: list[list[int]]) -> float:
    """How far the mosaic's colours are from the picture's (sum of CIELAB distances)."""
    small = _fit(im, width)
    pal = palette()
    total = 0.0
    for r, row in enumerate(grid):
        for c, code in enumerate(row):
            a, b = _lab(small.getpixel((c, r))), _lab(pal[code])  # type: ignore[arg-type]
            total += sum((x - y) ** 2 for x, y in zip(a, b, strict=True)) ** 0.5
    return total


def plan_mosaic(im: Image.Image, width: int = 32, colours: int = 12, dither: bool = False, piece: str = "auto",
                client: BrickOwlClient | None = None, country: str = "IL") -> MosaicPlan:
    """The grid, made from what stores in `country` have. For each 1 x 1 piece (`piece`: auto = try them all), the
    colours come from its stock; a colour the picture needs more of than the stores hold is dropped and its pixels
    go to the nearest colour in stock. The piece with the fewest missing pieces, then the closest colours, wins
    (ties: square tiles first). Without a client the common palette and square tiles are used."""
    if piece != "auto" and piece not in PIECES and piece not in PIECES.values():
        raise KitsmithError(f"piece must be auto or one of {', '.join(PIECES)}")
    if client is None:
        part = PIECES.get(piece, piece) if piece != "auto" else TILE
        return MosaicPlan(image_to_grid(im, width=width, colours=colours, dither=dither), part)
    first = image_to_grid(im, width=width, colours=colours, dither=dither)  # what the picture wants
    wanted = Counter(c for row in first for c in row)
    best: tuple[tuple[int, float, int], MosaicPlan] | None = None
    order = list(PIECES.values()) if piece == "auto" else [PIECES.get(piece, piece)]
    for rank, part in enumerate(order):
        stock = in_stock(client, part, country)
        allowed = {k for k, q in stock.items() if q > 0}
        grid, short = first, {}
        while allowed:
            grid = image_to_grid(im, width=width, colours=colours, dither=dither, allowed=allowed)
            need = Counter(c for row in grid for c in row)
            short = {k: n - stock.get(k, 0) for k, n in need.items() if n > stock.get(k, 0)}
            if not short:
                break
            allowed -= set(short)
        if not allowed:
            continue
        need = Counter(c for row in grid for c in row)
        swapped = {k: _nearest(_lab(palette()[k]), {c: _lab(palette()[c]) for c in need}) for k in wanted
                   if k not in need}
        plan = MosaicPlan(grid, part, swapped, short, checked=True)
        score = (sum(short.values()), round(_error(im, width, grid)), rank)
        if best is None or score < best[0]:
            best = (score, plan)
    if best is None:
        raise KitsmithError(f"no 1 x 1 pieces in stock in {country} to make this mosaic from")
    return best[1]


def mosaic_model(grid: list[list[int]], piece: str = TILE) -> bl.LegoBuild:
    """Step 1: the 16 x 16 base plates side by side. Then each plate, left to right from the top, in steps of ROWS
    rows of tiles. The top row of the picture lies at the back, so the mosaic reads upright from the front."""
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
        for band in range(r0, r0 + PLATE, ROWS):
            m.add_step()
            for r in range(band, band + ROWS):
                for c in range(c0, c0 + PLATE):
                    m.add(bl.Element(piece, colours[grid[r][c]]), (c, h - 1 - r, bl.PLATE))
    return m


def _vote(im: Image.Image, width: int, labs: dict[int, tuple[float, float, float]], colours: int,
          per_stud: int = 8) -> list[list[int]]:
    """Rows of colour codes without dithering: every pixel (sampled `per_stud` x `per_stud` a stud) snapped to its
    nearest colour, the least used colours folded into their neighbours until `colours` are left, then each stud the
    colour most of its pixels have."""
    crop = _crop(im, width)
    w, h = width, _height(crop, width)
    fine = crop.resize((w * per_stud, h * per_stud), Image.Resampling.BOX)
    q = fine.quantize(colors=64, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    flat = q.getpalette() or []
    shades = [_lab(tuple(flat[3 * i:3 * i + 3])) for i in range(len(flat) // 3)]  # type: ignore[arg-type]
    idx = q.load()
    assert idx is not None
    cells = [[Counter(idx[c * per_stud + dx, r * per_stud + dy] for dy in range(per_stud) for dx in range(per_stud))
              for c in range(w)] for r in range(h)]

    def grid(keep: dict[int, tuple[float, float, float]]) -> list[list[int]]:
        code_of = [_nearest(lab, keep) for lab in shades]
        out = []
        for row in cells:
            line = []
            for cnt in row:
                votes: Counter[int] = Counter()
                for i, n in cnt.items():
                    votes[code_of[i]] += n  # type: ignore[index]
                line.append(max(votes, key=lambda k: (votes[k], -k)))
            out.append(line)
        return out

    keep = dict(labs)
    while True:
        g = grid(keep)
        use = Counter(c for row in g for c in row)
        if len(use) <= max(1, colours):
            return g
        keep = {k: keep[k] for k in use}
        del keep[min(use, key=lambda k: (use[k], k))]


def mosaic_piece(model: bl.LegoBuild) -> str:
    """The LDraw id of the 1 x 1 piece a mosaic model is made of."""
    for p in model.placements:
        if isinstance(p.content, bl.Element) and p.content.ldraw_id in PIECES.values():
            return p.content.ldraw_id
    raise KitsmithError("no mosaic tiles in this model")


def read_grid(model: bl.LegoBuild) -> list[list[int]]:
    """The tile colours back from a mosaic model, top row first (what the manual's charts show)."""
    cells: dict[tuple[int, int], int] = {}
    for p in model.placements:
        e = p.content
        if isinstance(e, bl.Element) and e.ldraw_id in PIECES.values():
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
    return mosaic_model([[int(c) for c in row] for row in data["grid"]], piece=str(data.get("piece", TILE)))


def write_mosaic_scene(picture: Path, folder: Path, *, name: str, width: int = 32, colours: int = 12,
                       dither: bool = False, country: str = "IL", piece: str = "auto",
                       client: BrickOwlClient | None = None) -> Path:
    """Write a mosaic scene folder from a picture. With a client the colours and the piece come from stock in
    `country` (see plan_mosaic). An existing folder is never overwritten."""
    picture, folder = Path(picture), Path(folder)
    if (folder / "scene.py").exists():
        raise KitsmithError(f"{folder} already has a scene: pick a new folder")
    with Image.open(picture) as im:
        plan = plan_mosaic(im, width=width, colours=colours, dither=dither, piece=piece, client=client,
                           country=country)
    grid = plan.grid
    folder.mkdir(parents=True, exist_ok=True)
    used = Counter(c for row in grid for c in row)
    data = {"width": len(grid[0]), "height": len(grid), "piece": plan.piece, "stock_checked": plan.checked,
            "swapped": {str(k): v for k, v in plan.swapped.items()},
            "short": {str(k): v for k, v in plan.short.items()},
            "colours": dict(sorted(used.items())), "grid": grid}
    (folder / "mosaic.json").write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
    (folder / "scene.py").write_text(SCENE.format(name=name), encoding="utf-8", newline="\n")
    (folder / "kit.toml").write_text(KIT.format(name=name.replace('"', "'"), country=country.upper()),
                                     encoding="utf-8", newline="\n")
    with Image.open(picture) as im:
        im.save(folder / "picture.png")
    shutil.copystat(picture, folder / "picture.png")
    return folder
