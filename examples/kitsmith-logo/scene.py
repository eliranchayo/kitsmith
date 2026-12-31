"""Example scene: the Kitsmith logo as a standing brick sign, traced from logo.png: the red anvil brick with its four
studs, the black outline and the orange rim, on a black base. The name is left out: at 32 studs across its letters
would be 2 studs wide, too small to read (the kitsmith-logo-mosaic example carries the name).

One cell of the trace is a stud across and a plate up (a plate is 2.5 times finer than a stud), so the round ends
follow the picture. The layers alternate so the sign holds together:
- even layers: 2-deep plates, one piece per colour run;
- odd layers: 1-deep pieces in the colours at the front, and one long black row behind them that spans the colour
  seams, so the outline and the rim are bonded to the body instead of being stacks of their own.
"""

from pathlib import Path

import bricklayer as bl
from PIL import Image

HERE = Path(__file__).parent
WIDTH = 32  # studs across
Y = 1  # the sign is 2 studs deep, centred on the 4-deep base
BASE_Z = 2 * bl.PLATE  # top of the two base layers
NAME_BOX = (0.24, 0.17, 0.86, 0.53)  # where the name sits in the picture (parts of width, height): body red here
LONG = (16, 12, 10, 8, 6, 4, 3, 2)  # 2 x N plates
THIN = (12, 10, 8, 6, 4, 3, 2, 1)  # 1 x N plates
INK = {"orange": (252, 180, 0), "black": (22, 22, 24), "red": (212, 24, 30), "white": (250, 250, 250)}
COLOUR = {"orange": bl.Color.BRIGHT_LIGHT_ORANGE, "black": bl.Color.BLACK, "red": bl.Color.RED}
BAND = 6  # plate layers a step


def trace() -> list[list[str | None]]:
    """The sign as rows of cells, bottom row first: "orange", "black", "red" or None (no part)."""
    im = Image.open(HERE / "logo.png").convert("RGBA")
    px = im.load()
    assert px is not None
    cell = im.width / WIDTH
    rows = round(im.height / cell * 2.5)

    def kind(x: float, y: float) -> str | None:
        r, g, b, a = px[min(int(x), im.width - 1), min(int(y), im.height - 1)]  # type: ignore[misc]
        if a < 128:
            return None
        if NAME_BOX[0] * im.width <= x <= NAME_BOX[2] * im.width and NAME_BOX[1] * im.height <= y <= NAME_BOX[3] * \
                im.height:
            return "red"
        k = min(INK, key=lambda n: sum((p - q) ** 2 for p, q in zip((r, g, b), INK[n], strict=True)))
        return "red" if k == "white" else k

    inside, dark = [], []  # per cell: part of the sign; on the picture's black line inside the sign (horn edge)
    for r in range(rows):
        votes = [[kind((c + sx) * cell, im.height - (r + sy) * cell / 2.5) for sy in (0.2, 0.5, 0.8)
                  for sx in (0.2, 0.5, 0.8)] for c in range(WIDTH)]
        inside.append([v.count(None) < 5 for v in votes])
        dark.append([v.count("black") >= 3 for v in votes])

    def at(grid: list[list[bool]], r: int, c: int) -> bool:
        return 0 <= r < rows and 0 <= c < WIDTH and grid[r][c]

    # The rim and the outline are each about half a stud wide in the picture, too thin for one stud: draw each as a
    # ring one stud wide on the sides and one plate high on the top and bottom.
    rim = [[inside[r][c] and not all(at(inside, r + dr, c + dc) for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)))
            for c in range(WIDTH)] for r in range(rows)]
    core = [[inside[r][c] and not rim[r][c] for c in range(WIDTH)] for r in range(rows)]
    out: list[list[str | None]] = []
    for r in range(rows):
        row: list[str | None] = []
        for c in range(WIDTH):
            if not inside[r][c]:
                row.append(None)
            elif rim[r][c]:
                row.append("orange")
            elif at(rim, r + 1, c) or at(rim, r - 1, c):
                row.append("black")
            elif at(rim, r, c - 1) or at(rim, r, c + 1) or dark[r][c]:  # black unless the red would vanish (studs)
                width = next(n for s0, n, _ in runs(core[r]) if s0 <= c < s0 + n)
                row.append("black" if width >= 5 else "red")
            else:
                row.append("red")
        out.append(row)
    while out and not any(out[-1]):
        out.pop()
    return support(out)


def support(rows: list[list[str | None]]) -> list[list[str | None]]:
    """A 1-stud colour run that hangs over an empty cell would rest on nothing: it takes the colour of the cell next
    to it, so it becomes part of a longer piece that reaches the layer below."""
    for r in range(1, len(rows)):
        row, below = rows[r], rows[r - 1]
        for start, n, _ in runs(row):
            if n == 1 and below[start] is None:
                for nb in (start + 1, start - 1):
                    if 0 <= nb < len(row) and row[nb] is not None:
                        row[start] = row[nb]
                        break
    return rows


def runs(row: list, same=lambda a, b: a == b) -> list[tuple[int, int, object]]:
    """(start, length, value) of each run of cells that belong together, skipping empty cells."""
    out, c = [], 0
    while c < len(row):
        if row[c] is None:
            c += 1
            continue
        s = c
        while c < len(row) and row[c] is not None and same(row[c], row[s]):
            c += 1
        out.append((s, c - s, row[s]))
    return out


def fill(n: int, lengths: tuple[int, ...]) -> list[int]:
    """Plate lengths that make n studs, longest first, with no 1-stud piece left over when it can be avoided."""
    if n <= 0:
        return []
    for k in lengths:
        if k <= n and (n - k == 0 or n - k >= min(lengths) + (1 if min(lengths) == 1 else 0)):
            return [k, *fill(n - k, lengths)]
    return [n]


def build() -> bl.LegoBuild:
    m = bl.LegoBuild()
    for x in (0, 8, 16, 24):
        m.add(bl.plate(8, 4, bl.Color.BLACK), (x, 0, 0))
    m.add(bl.plate(4, 4, bl.Color.BLACK), (0, 0, bl.PLATE))
    for x in (4, 12, 20):
        m.add(bl.plate(8, 4, bl.Color.BLACK), (x, 0, bl.PLATE))
    m.add(bl.plate(4, 4, bl.Color.BLACK), (28, 0, bl.PLATE))
    for r, row in enumerate(trace()):
        if r % BAND == 0 and any(row):
            m.add_step()
        z = BASE_Z + r * bl.PLATE
        if r % 2 == 0:
            for start, n, name in runs(row):
                x = start
                for k in fill(n, LONG + (1,)):
                    if k == 1:  # a 1-stud run: a 1 x 2 plate turned to run front to back
                        m.add(bl.plate(2, 1, COLOUR[str(name)]), (x, Y, z), bl.Rotation.DEG_90)
                    else:
                        m.add(bl.plate(k, 2, COLOUR[str(name)]), (x, Y, z))
                    x += k
        else:
            for start, n, name in runs(row):
                x = start
                for k in fill(n, THIN):
                    m.add(bl.plate(k, 1, COLOUR[str(name)]), (x, Y, z))
                    x += k
            for start, n, _ in runs(row, same=lambda a, b: True):  # the black row behind spans every seam
                x = start
                for k in fill(n, THIN):
                    m.add(bl.plate(k, 1, bl.Color.BLACK), (x, Y + 1, z))
                    x += k
    return m
