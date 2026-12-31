"""The manual: cover, sorting sheets by store and by bag, numbered bag labels, minifigure pages, one page per
step (pointer on new parts, the step's parts with pictures, dashed outline on parts covered in that view),
final page. A4 print PDF + landscape reading PDF, both from the checked model (as designed or as bought).
"""

from __future__ import annotations

import base64
import html
import re
from collections import Counter
from dataclasses import dataclass, field
from importlib import resources
from pathlib import Path
from typing import Any

import bricklayer as bl

from ..bom import BomLine, bom, color_code, part_name
from ..brand import font_face, logo_svg
from ..mosaic import PIECE_NAMES, ROWS, mosaic_piece, read_grid
from ..render import (
    DEFAULT_VIEWS,
    MOSAIC_VIEW,
    Renderer,
    content_box,
    crop,
    draw_pointer,
    outline_boxes,
    pointer_targets,
)
from ..scene import KitConfig
from ..stores import StorePlan
from ..swaps import colour_name
from .steps import split_steps

LDRAW_CREDIT = ("Part shapes from the LDraw parts library (library.ldraw.org), licensed CC BY 4.0. "
                "Made with Kitsmith and BrickLayer.")
PLAN_BANNER = ("This manual follows the plan, not a checked order. If a part turns out short while sorting, "
               "tell Kitsmith it is missing (kitsmith missing) and it rebuilds the manual.")
MINIFIG_PREFIXES = ("3626", "973", "3815", "3816", "3817", "970", "3818", "3819", "3820")


@dataclass(frozen=True)
class StepPart:
    """One line of a step's parts: picture (data URI, '' if it could not be drawn), count, name, colour name."""
    pic: str
    qty: int
    name: str
    colour: str


@dataclass
class ManualResult:
    print_pdf: Path
    reading_pdf: Path
    html: Path
    pages: int
    steps: list[list[StepPart]] = field(default_factory=list)  # the split steps, for the kit page
    ldr: Path | None = None  # steps.ldr: the model as the manual builds it
    hero: Path | None = None  # the cropped front picture
    placement_steps: list[int] = field(default_factory=list)  # step of each top-level placement, in file order
    step_images: list[Path] = field(default_factory=list)  # the step pictures (pointers drawn, cropped)
    step_bags: list[int] = field(default_factory=list)  # bag number of each step
    pieces: int = 0  # the cover's count: every part on the parts list (what is bought)
    view: tuple[float, float] = (DEFAULT_VIEWS[0].azimuth, DEFAULT_VIEWS[0].elevation)  # the pictures' angle
    mosaic: tuple[int, int] | None = None  # a mosaic's studs across and down


def _elements(p: bl.Placement) -> list[bl.Element]:
    return [p.content] if isinstance(p.content, bl.Element) else [q.content for q in p.content.flattened_placements]


def step_parts(model: bl.LegoBuild) -> list[Counter[tuple[str, int]]]:
    """Parts added in each step. A minifig counts as the pieces stores sell it in (assembled legs, torso)."""
    out = []
    for step in model.steps:
        c: Counter[tuple[str, int]] = Counter()
        for p in step:
            if is_minifig(p) and isinstance(p.content, bl.LegoBuild):
                for x in bom(p.content)[0]:
                    c[(x.ldraw_id, x.ldraw_color)] += x.qty
                continue
            for e in _elements(p):
                c[(e.ldraw_id, color_code(e.color))] += 1
        out.append(c)
    return out


def bag_of(step: int, bags: tuple[int, ...]) -> int:
    return sum(1 for b in sorted(set(bags) | {0}) if b <= step)


def bag_parts(model: bl.LegoBuild, bags: tuple[int, ...]) -> dict[int, Counter[tuple[str, int]]]:
    out: dict[int, Counter[tuple[str, int]]] = {}
    for i, c in enumerate(step_parts(model)):
        out.setdefault(bag_of(i, bags), Counter()).update(c)
    return out


def is_minifig(p: bl.Placement) -> bool:
    return isinstance(p.content, bl.LegoBuild) and any(
        e.ldraw_id.startswith(MINIFIG_PREFIXES) for e in _elements(p))


def _rgb(code: int) -> str:
    for c in bl.Color:
        if color_code(c) == code:
            v = c.rgb
            if isinstance(v, str):
                return "#" + v.lstrip("#")
            r, g, b = (int(x) for x in tuple(v)[:3])
            return f"#{r:02x}{g:02x}{b:02x}"
    return "#cccccc"


def _text_on(code: int) -> str:
    """Dark or light numbers, whichever reads on this tile colour."""
    h = _rgb(code).lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return "#14213a" if 0.299 * r + 0.587 * g + 0.114 * b > 150 else "#ffffff"


def _img(path: Path) -> str:
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode()


class _Pics:
    """Part pictures, rendered once per (part, colour)."""

    def __init__(self, r: Renderer, d: Path):
        self.r, self.d, self.cache = r, d, {}
        self.uris: dict[tuple[str, int], str] = {}

    def __call__(self, ldraw_id: str, colour: int) -> str:
        key = (ldraw_id, colour)
        if key not in self.cache:
            try:
                png = self.r.render_part(ldraw_id, colour, self.d / f"{ldraw_id}-{colour}.png")
                self.uris[key] = _img(png)
                self.cache[key] = f'<img class="thumb" src="{self.uris[key]}">'
            except Exception:
                self.uris[key], self.cache[key] = "", ""
        return self.cache[key]


FOOT_MM = 8  # bottom margin of every PDF page, for its number (style.css takes it off the page height)
PAGE_NUMBERS: dict[str, Any] = {
    "display_header_footer": True, "header_template": "<div></div>",
    "footer_template": ('<div style="width:100%;font:600 8px sans-serif;color:#8a94a6;text-align:right;'
                        'padding:0 12mm"><span class="pageNumber"></span> / <span class="totalPages"></span></div>')}
PAD = 24  # px of background kept around what a step picture shows
PAIR_KINDS = 4  # steps with at most this many kinds of part share a page, two by two

BAG_SVG = ('<svg viewBox="0 0 200 240" aria-hidden="true"><rect x="22" y="8" width="156" height="24" rx="7" '
           'fill="#dbe2ec" stroke="#14213a" stroke-width="5"/><path d="M28 32 H172 L184 220 Q185 232 173 232 H27 '
           'Q15 232 16 220 Z" fill="#eef4ff" stroke="#14213a" stroke-width="6" stroke-linejoin="round"/>'
           '<path d="M44 52 L56 200" stroke="#ffffff" stroke-width="9" stroke-linecap="round"/></svg>')
STUD_COLOURS = ("#e3000b", "#f5c518", "#1e5aa8", "#2c9150", "#ffffff", "#f57d20")
STUDS = ('<svg viewBox="0 0 330 50" aria-hidden="true">' + "".join(
    f'<circle cx="{30 + k * 54}" cy="27" r="20" fill="{c}" stroke="#14213a" stroke-width="3"/>'
    f'<circle cx="{30 + k * 54}" cy="23" r="13" fill="{c}" stroke="#14213a" stroke-width="2" opacity=".85"/>'
    for k, c in enumerate(STUD_COLOURS)) + "</svg>")


def _size(name: str) -> str:
    """'Brick 2 x 4' -> a small '2 x 4' label under the part picture, so look-alike bricks can be told apart."""
    m = re.search(r"\d+ x \d+(?: x \d+)?", name if " " in name else part_name(name))
    return f"<span class='size'>{m.group(0)}</span>" if m else ""


def _row(pic: str, qty: int, ldraw_id: str, colour: int, name: str) -> str:
    return (f'<tr><td>{pic}</td><td class="qty">{qty}x</td><td><span class="swatch" '
            f'style="background:{_rgb(colour)}"></span>{html.escape(colour_name(colour))}</td>'
            f"<td>{html.escape(name)}</td><td class='id'>{html.escape(ldraw_id)}</td>"
            "<td class='check'><span class='tick'></span></td></tr>")


HEAD = "<table><tr><th></th><th>Qty</th><th>Colour</th><th>Part</th><th>ID</th><th></th></tr>"


def build_manual(model: bl.LegoBuild, kit: KitConfig, lines: list[BomLine], plan: StorePlan,
                 out: Path, ldraw_lib: Path, banner: str | None = None) -> ManualResult:
    """`banner`: None = built from the plan (says so on the cover); otherwise e.g. 'Checked against order 123'.
    Steps with more than MAX_NEW_PARTS new parts are split into small steps (`steps.split_steps`); `kit.bags` count
    the scene's own steps."""
    out = Path(out)
    img_dir = out / "images"
    pages: list[str] = []
    title = html.escape(kit.name)
    mosaic = kit.kind == "mosaic"
    # a mosaic keeps one step per plate (its page is a colour chart); a model's big steps are split
    model, bags = (model, tuple(kit.bags) or (0,)) if mosaic else split_steps(model, tuple(kit.bags) or (0,))
    view = MOSAIC_VIEW if mosaic else DEFAULT_VIEWS[0]
    out.mkdir(parents=True, exist_ok=True)
    ldr = out / "steps.ldr"  # the model as the manual builds it, with the split steps
    ldr.write_text(bl.to_ldraw(model), encoding="utf-8")
    n_bags = bag_of(len(model.steps) - 1, bags) if model.steps else 1
    shown = {x.ldraw_id: x.contains[0] for x in lines if x.contains}  # picture of an assembled piece
    names = {(x.ldraw_id, x.ldraw_color): x.name for x in lines}

    with Renderer(ldraw_lib, transparent=True) as r:  # pictures sit on the page's own light table
        pics = _Pics(r, img_dir / "parts")
        # minifigure pictures (each figure alone), before the main model is loaded
        figs: dict[int, Path] = {}
        for i, p in enumerate(model.placements):
            if is_minifig(p):
                solo = bl.LegoBuild()
                solo.add_raw(p.content)
                f = img_dir / f"figure-{i}.ldr"
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_text(bl.to_ldraw(solo), encoding="utf-8")
                r.load(f)
                figs[i] = r.render_views([DEFAULT_VIEWS[2]], img_dir / f"figure-{i}")[0].png
        step_of = {id(p): k for k, g in enumerate(model.steps) for p in g}
        r.load(ldr, steps=[step_of.get(id(p), 0) for p in model.placements])  # the model's own step numbers
        hero = r.render_views([view], img_dir)[0]
        steps = []
        for i in range(len(model.steps)):
            res = r.render_step(i, view, img_dir / f"step-{i + 1:03d}.png", fit=not mosaic)
            aim = []
            for k in ([] if mosaic else res.new_parts):  # a mosaic's chart says where each tile goes
                if k in res.covered and k in res.boxes:
                    outline_boxes(res.png, [res.boxes[k]])
                elif k in res.points:
                    aim.append(res.points[k])
            for at in pointer_targets(aim):  # one pointer per group of new parts, not one per part
                draw_pointer(res.png, at)
            steps.append(res)
        # zoom in: each step is framed on the parts built so far (fit=True above), then cropped to what is drawn,
        # pointers included, so the page shows the model, not the empty background around it
        for res in [hero, *steps]:
            crop(res.png, content_box(res.png, margin=PAD))
        # pictures for every part, rendered while the browser is up
        for x in lines:
            for pid in (x.contains or (x.ldraw_id,)):
                pics(pid, x.ldraw_color)
        for c in step_parts(model):
            for pid, col in c:
                pics(shown.get(pid, pid), col)

    note = (f'<div class="banner">{html.escape(banner)}</div>' if banner
            else f'<div class="banner warn">{PLAN_BANNER}</div>')
    grid = read_grid(model) if mosaic else []
    pixel = PIECE_NAMES[mosaic_piece(model)] if mosaic else ""
    n_plates = len(grid[0]) * len(grid) // 256 if mosaic else 0
    facts = (((sum(x.qty for x in lines), "pieces"), (f"{len(grid[0])} x {len(grid)}", "studs"),
              (n_plates, "plate" if n_plates == 1 else "plates")) if mosaic else
             ((sum(x.qty for x in lines), "pieces"), (len(model.steps), "steps"),
              (n_bags, "bag" if n_bags == 1 else "bags")))
    chips = "".join(f"<li>{v} {k}</li>" for v, k in facts)
    pages.append(f'<div class="page cover"><div class="band">{logo_svg()}<div><h1>{title}</h1>'
                 f'<ul class="chips">{chips}</ul></div></div><div class="table hero"><img src="{_img(hero.png)}"></div>'
                 "</div>")

    rows = [f'<h2>Sorting sheet by store</h2><p class="lead">Tick each part as you unpack it.</p>{note}']
    for s in plan.stores:
        lots = sorted(plan.store_lots(s), key=lambda lot: (lot.line.name, lot.line.ldraw_color))
        rows.append(f'<div class="store-head"><h3>{html.escape(plan.store_name(s))}</h3>'
                    f"<span>{sum(lot.qty for lot in lots)} parts</span></div>{HEAD}")
        for lot in lots:
            x = lot.line
            rows.append(_row(pics(x.contains[0] if x.contains else x.ldraw_id, x.ldraw_color), lot.qty, x.ldraw_id,
                             x.ldraw_color, x.name))
        rows.append("</table>")
    if plan.buy_elsewhere:
        rows.append(f'<div class="store-head"><h3>Bought elsewhere</h3></div>{HEAD}')
        rows += [_row(pics(x.ldraw_id, x.ldraw_color), q, x.ldraw_id, x.ldraw_color, x.name)
                 for x, q in plan.buy_elsewhere]
        rows.append("</table>")
    pages.append('<div class="page sorting store">' + "".join(rows) + "</div>")

    rows = []
    for b, c in sorted(bag_parts(model, bags).items()):
        rows.append(f'<div class="store-head"><h3>Bag {b}</h3><span>{sum(c.values())} parts</span></div>{HEAD}'
                    if n_bags > 1 else HEAD)
        rows += [_row(pics(shown.get(pid, pid), col), q, pid, col, names.get((pid, col)) or part_name(pid))
                 for (pid, col), q in sorted(c.items())]
        rows.append("</table>")
    head = ("Sorting sheet by bag: count each part into its bag." if n_bags > 1 else "Count sheet: count each part.")
    pages.append(f'<div class="page sorting bags"><h2>{head}</h2><p class="lead">'
                 "Anything short? Tell Kitsmith it is missing.</p>" + "".join(rows) + "</div>")

    if n_bags > 1:  # a one-bag kit needs no labels (the user is asked whether to split into bags)
        labels = "".join(f'<div class="label"><div class="big">{b}</div><div>{title}: bag {b} of {n_bags}</div></div>'
                         for b in range(1, n_bags + 1))
        pages.append(f'<div class="page bag-labels"><h2>Bag labels: cut out and stick on</h2>'
                     f'<div class="labels">{labels}</div></div>')

    fig_step = {i: next(k for k, s in enumerate(model.steps) if any(q is p for q in s))
                for i, p in enumerate(model.placements) if i in figs}
    parts_by_step = step_parts(model)
    n_steps = len(steps)
    bag_at = [bag_of(i, bags) for i in range(n_steps)]

    def bag_tag(i: int) -> str:
        return f'<div class="bag">Bag {bag_at[i]}</div>' if n_bags > 1 else ""

    def figure_page(fi: int) -> str:
        fig = model.placements[fi].content
        flines = bom(fig)[0] if isinstance(fig, bl.LegoBuild) else []  # as sold: assembled legs etc.
        plist = "".join(f"<div class='p'>{pics(x.contains[0] if x.contains else x.ldraw_id, x.ldraw_color)}"
                        f"<span>{x.qty}x {html.escape(x.name)}</span></div>" for x in flines)
        return (f'<div class="page figure"><h2>Build the minifigure</h2><div class="parts">{plist}</div>'
                f'<div class="table"><img src="{_img(figs[fi])}"></div></div>')

    def bag_page(b: int) -> str:
        mine = [k + 1 for k in range(n_steps) if bag_at[k] == b]
        span = f"Step {mine[0]}" if len(mine) == 1 else f"Steps {mine[0]} to {mine[-1]}"
        return (f'<div class="page bag-open"><div class="bag-art">{BAG_SVG}<span class="big">{b}</span></div>'
                f"<h1>Open bag {b}</h1><p>{span}</p></div>")

    size = (lambda pid, col: _size(names.get((pid, col)) or pid)) if kit.size_labels else (lambda pid, col: "")

    def section(i: int) -> str:
        res = steps[i]
        plist = "".join(f"<div class='p'>{pics(shown.get(pid, pid), col)}<b>{q}x</b>{size(pid, col)}</div>"
                        for (pid, col), q in sorted(parts_by_step[i].items()))
        hint = "<div class='hint'>Dashed outline: the part goes behind what you see.</div>" if res.covered else ""
        return (f'<section class="step"><div class="head"><div class="num">{i + 1}</div>{bag_tag(i)}'
                f'<div class="parts">{plist}</div>{hint}</div>'
                f'<div class="table shot"><img src="{_img(res.png)}"></div></section>')

    def step_page(group: list[int]) -> str:
        nums = [i + 1 for i in group]
        label = ("Lay the plates side by side" if mosaic else f"Step {nums[0]} of {n_steps}" if len(nums) == 1
                 else f"Steps {nums[0]} and {nums[1]} of {n_steps}")
        return (f'<div class="page steps n{len(group)}"><div class="row">{"".join(section(i) for i in group)}</div>'
                f'<div class="foot"><div class="prog"><span style="width:{100 * nums[-1] / n_steps:.1f}%"></span>'
                f"</div><span>{label}</span></div></div>")

    keys = {code: n + 1 for n, (code, _) in enumerate(Counter(c for row in grid for c in row).most_common())}

    def chart_page(step: int) -> str:
        """Step `step` of the mosaic (1-based, after the plates): ROWS rows of one plate. The plate's 16 x 16 chart
        shows those rows in their tile colours with the colour numbers, the rows already laid in plain colour, and
        the rest empty; then where the plate sits in the picture and the colours this step uses."""
        cols = len(grid[0]) // 16
        bands = 16 // ROWS
        k, band = (step - 1) // bands + 1, (step - 1) % bands  # plate k (1-based), band of rows in it
        r0, c0 = (k - 1) // cols * 16, (k - 1) % cols * 16
        squares, used = [], Counter()
        for r in range(16):
            for c in range(16):
                code = grid[r0 + r][c0 + c]
                if r // ROWS == band:
                    used[code] += 1
                    squares.append(f'<span class="now" style="background:{_rgb(code)};color:{_text_on(code)}">'
                                   f"{keys[code]}</span>")
                elif r // ROWS < band:
                    squares.append(f'<span class="done" style="background:{_rgb(code)}"></span>')
                else:
                    squares.append('<span class="todo"></span>')
        plates = (len(model.steps) - 1) // bands
        mini = "".join(f'<i class="{"on" if j + 1 == k else ""}"></i>' for j in range(plates))
        legend = "".join(f'<li><span class="key" style="background:{_rgb(c)};color:{_text_on(c)}">{keys[c]}</span>'
                         f"<b>{used[c]}x</b> {html.escape(colour_name(c))}</li>"
                         for c in sorted(used, key=lambda c: keys[c]))
        first, last = band * ROWS + 1, band * ROWS + ROWS
        total = n_steps - 1
        return (f'<div class="page chart"><div class="chart-head"><div class="num">{step}</div><div><h2>Plate {k} of '
                f'{plates}, rows {first} to {last}</h2><p class="lead">One 1 x 1 {pixel} on each numbered square, '
                f"in the colour of its number, row by row from the left. The top of the chart is the top of the "
                f'picture.</p></div><div class="mini" style="grid-template-columns:repeat({cols},1fr)">{mini}</div>'
                f'</div><div class="grid">{"".join(squares)}</div><ul class="legend">{legend}</ul>'
                f'<div class="foot"><div class="prog"><span style="width:{100 * step / total:.1f}%"></span></div>'
                f"<span>Step {step} of {total}</span></div></div>")

    if mosaic:  # first the plates laid side by side, then one chart a plate
        pages.append(step_page([0]))
        pages += [chart_page(k) for k in range(1, n_steps)]  # one page a step: four rows of a plate
    group: list[int] = []
    for i in range(0 if not mosaic else n_steps, n_steps):
        opens = n_bags > 1 and (i == 0 or bag_at[i] != bag_at[i - 1])
        figs_here = [fi for fi, s in fig_step.items() if s == i]
        small = len(parts_by_step[i]) <= PAIR_KINDS
        if group and (opens or figs_here or len(group) == 2 or not small
                      or len(parts_by_step[group[0]]) > PAIR_KINDS):
            pages.append(step_page(group))
            group = []
        if opens:
            pages.append(bag_page(bag_at[i]))
        pages += [figure_page(fi) for fi in figs_here]
        group.append(i)
    if group:
        pages.append(step_page(group))

    pages.append(f'<div class="page final"><h1>Done!</h1><div class="table"><img src="{_img(hero.png)}"></div>'
                 f'<div class="studs">{STUDS}</div><div class="sign">{logo_svg()}<span>Built with Kitsmith</span></div>'
                 "</div>")

    css = font_face() + resources.files("kitsmith.manual").joinpath("style.css").read_text(encoding="utf-8")
    doc = ("<!doctype html><html><head><meta charset='utf-8'><title>" + title + "</title><style>" + css
           + "</style></head><body class='{mode}'><!-- " + LDRAW_CREDIT + " -->" + "".join(pages) + "</body></html>")
    out.mkdir(parents=True, exist_ok=True)
    html_path = out / "manual.html"
    html_path.write_text(doc.replace("{mode}", "print"), encoding="utf-8")

    from playwright.sync_api import sync_playwright

    print_pdf, reading_pdf = out / "manual-print-A4.pdf", out / "manual-reading.pdf"
    margins: Any = {"top": "0", "bottom": f"{FOOT_MM}mm", "left": "0", "right": "0"}  # page numbers sit below
    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True)
        pg = b.new_page()
        pg.set_content(doc.replace("{mode}", "print"), wait_until="load")
        pg.pdf(path=str(print_pdf), format="A4", print_background=True, margin=margins, **PAGE_NUMBERS)
        pg.set_content(doc.replace("{mode}", "reading"), wait_until="load")
        pg.pdf(path=str(reading_pdf), width="297mm", height="210mm", print_background=True, margin=margins,
               **PAGE_NUMBERS)
        b.close()
    data = [[StepPart(pics.uris.get((shown.get(pid, pid), col), ""), q, names.get((pid, col)) or part_name(pid),
                      colour_name(col)) for (pid, col), q in sorted(c.items())] for c in parts_by_step]
    return ManualResult(print_pdf, reading_pdf, html_path, len(pages), data, ldr, hero.png,
                        [step_of.get(id(p), 0) for p in model.placements], [x.png for x in steps],
                        [bag_of(i, bags) for i in range(len(model.steps))], sum(x.qty for x in lines),
                        (view.azimuth, view.elevation), (len(grid[0]), len(grid)) if mosaic else None)
