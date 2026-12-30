"""Swaps for parts that can't be bought.

Invisible swaps happen automatically and each one becomes a notice (what, where, why):
  - a hidden part gets an in-stock colour;
  - a brick, plate or tile is split into two halves of the same colour.
Visible swaps (another colour or shape someone can see) are only offered as questions, never applied.
Every automatic swap is re-checked through the gate; a swap that breaks the model is undone.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

import bricklayer as bl

from .bom import BomLine, bom, color_code, part_name
from .brickowl.client import BrickOwlClient
from .fx import home_currency
from .gate import check, describe
from .notices import Notice
from .stock import StockReport

_FACTORY = {"Brick": bl.brick, "Plate": bl.plate, "Tile": bl.tile}


@dataclass(frozen=True)
class SwapQuestion:
    line: BomLine | None  # None: a question about the whole build (new or used parts)
    options: list[str]  # "Red (40 in stock)" ...
    question: str


def colour_name(code: int) -> str:
    for c in bl.Color:
        if color_code(c) == code:
            return c.display_name
    return f"colour {code}"


def _step_of(model: bl.LegoBuild, p: bl.Placement) -> int:
    for i, s in enumerate(model.steps):
        if any(q is p for q in s):
            return i
    return 0


def _matches(p: bl.Placement, line: BomLine) -> bool:
    e = p.content
    return isinstance(e, bl.Element) and e.ldraw_id == line.ldraw_id and color_code(e.color) == line.ldraw_color


def _stock_by_colour(report: StockReport, client: BrickOwlClient, line: BomLine) -> dict[int, int]:
    """Open stock of this part in every colour, keyed by LDraw colour code (minus what the BOM already needs)."""
    design = line.bo_design or client.design_for(line.ldraw_id)
    if not design:
        return {}
    have: Counter[int] = Counter()
    for o in client.availability(design, report.ship_to):
        if not report.usable(o):
            continue
        code = client.ldraw_colour_for(o.color_id)
        if code is not None and code != line.ldraw_color:
            have[code] += o.qty
    return dict(have)


def _recolour(model: bl.LegoBuild, p: bl.Placement, colour: int) -> bl.LegoBuild:
    m = model.copy()
    q = m.placements[model.placements.index(p)]
    i, name = m.placements.index(q), m.name_of(q)
    m.remove(q)
    new_colour = next(c for c in bl.Color if color_code(c) == colour)
    m.add_raw(bl.Element(q.content.ldraw_id, new_colour), q.pose, name=name, index=i)
    return m


def _halves(p: bl.Placement) -> tuple[bl.Element, list[tuple[float, float, float]], bl.Rotation] | None:
    """Two same-colour halves for a grid brick/plate/tile, or None if it doesn't split cleanly."""
    e = p.content
    spec = bl.PartSpec(e.ldraw_id)
    factory = _FACTORY.get(spec.category)
    if factory is None:
        return None
    lo, hi = p.alignment_box
    sx, sy = round(hi.x - lo.x), round(hi.y - lo.y)
    along_x = sx >= sy
    long, short = (sx, sy) if along_x else (sy, sx)
    if long < 2 or long % 2:
        return None
    half_long = long // 2
    w, d = max(half_long, short), min(half_long, short)
    try:
        if spec.category == "Brick":
            h = round(hi.z - lo.z, 3)
            half = factory(w, d, 1 if abs(h - 1) < 1e-6 else h, e.color)
        else:
            half = factory(w, d, e.color)
    except Exception:
        return None
    # half's own x extent must match the model axis it lies along
    half_x = half_long if along_x else short
    rot = bl.Rotation.DEG_0 if half_x == w else bl.Rotation.DEG_90
    if along_x:
        spots = [(lo.x, lo.y, lo.z), (lo.x + half_long, lo.y, lo.z)]
    else:
        spots = [(lo.x, lo.y, lo.z), (lo.x, lo.y + half_long, lo.z)]
    return half, spots, rot


def _split(model: bl.LegoBuild, p: bl.Placement, halves) -> bl.LegoBuild:
    half, spots, rot = halves
    m = model.copy()
    q = m.placements[model.placements.index(p)]
    i, name = m.placements.index(q), m.name_of(q)
    m.remove(q)
    for k, spot in enumerate(spots):
        m.add(half, spot, rotation=rot, index=i + k, name=f"{name}_{k + 1}" if name else None)
    return m


def auto_swaps(model: bl.LegoBuild, report: StockReport, client: BrickOwlClient, hidden: set[int],
               ) -> tuple[bl.LegoBuild, list[Notice]]:
    """Apply the invisible swaps for every short line. `hidden` = top-level placement indices nobody can see."""
    notices: list[Notice] = []
    for line in report.short:
        if line.bo_design:  # roll-ups (minifig legs): no automatic swap
            continue
        # 1. hidden copies take an in-stock colour
        need = Counter(x.key for x in bom(model)[0])
        targets = [p for i, p in enumerate(model.placements) if i in hidden and _matches(p, line)]
        if targets:
            stock_by = _stock_by_colour(report, client, line)
            spare = {c: q - need.get((line.ldraw_id, c), 0) for c, q in stock_by.items()}
            best = max(spare, key=lambda c: spare[c], default=None)
            if best is not None and spare[best] >= len(targets):
                trial = model
                for p in targets:
                    trial = _recolour(trial, trial.placements[model.placements.index(p)], best)
                if check(trial).ok:
                    where = "; ".join(f"step {_step_of(model, p) + 1}: {describe(model, p)}" for p in targets)
                    notices.append(Notice(
                        what=f"{len(targets)} x {part_name(line.ldraw_id)}: {colour_name(line.ldraw_color)} -> "
                             f"{colour_name(best)}",
                        where=where,
                        why=f"hidden inside the build, so the colour can't be seen; "
                            f"{colour_name(line.ldraw_color)} is not in stock"))
                    model = trial
                    continue
        # 2. split into two halves of the same colour, if the half part is in stock
        copies = [p for p in model.placements if _matches(p, line)]
        hv = [_halves(p) for p in copies]
        if not copies or any(h is None for h in hv):
            continue
        half = hv[0][0]  # type: ignore[index]
        half_line = BomLine(half.ldraw_id, line.ldraw_color, part_name(half.ldraw_id), 2 * len(copies))
        design, colour = client.design_for(half.ldraw_id), client.colour_for(line.ldraw_color)
        if not design or not colour:
            continue
        have = sum(o.qty for o in client.availability(design, report.ship_to)
                   if o.color_id == colour and report.usable(o))
        if have < half_line.qty + need.get(half_line.key, 0):
            continue
        trial = model
        order = sorted(zip(copies, hv, strict=True), key=lambda ph: model.placements.index(ph[0]), reverse=True)
        for p, h in order:  # highest index first, so earlier splits don't shift the later ones
            trial = _split(trial, trial.placements[model.placements.index(p)], h)
        if check(trial).ok:
            where = "; ".join(f"step {_step_of(model, p) + 1}: {describe(model, p)}" for p in copies)
            notices.append(Notice(
                what=f"{len(copies)} x {part_name(line.ldraw_id)} split into 2 x {part_name(half.ldraw_id)} each",
                where=where,
                why=f"same colour and outline; {part_name(line.ldraw_id)} in {colour_name(line.ldraw_color)} "
                    f"is not in stock"))
            model = trial
    return model, notices


def abroad_note(report: StockReport, line: BomLine) -> str:
    """'DE 40, NL 12' for a line that is short at home but in stock in other countries ('' if none)."""
    by: Counter[str] = Counter()
    for o in report.abroad.get(line, []):
        by[o.country.upper()] += o.qty
    return ", ".join(f"{c} {q}" for c, q in by.most_common(4))


def visible_swaps(report: StockReport, client: BrickOwlClient, limit: int = 3) -> list[SwapQuestion]:
    """Questions for the agent to ask, in the "can't be bought" ladder order: colours in stock at home,
    a redesign, stores abroad, buy elsewhere."""
    qs = []
    for line in report.short:
        stock_by = _stock_by_colour(report, client, line)
        ok = sorted(((q, c) for c, q in stock_by.items() if q >= line.qty), reverse=True)[:limit]
        options = [f"{colour_name(c)} ({q} in stock)" for q, c in ok]
        away = abroad_note(report, line)
        steps = []
        if options:
            steps.append(f"switch colour to {', '.join(options)}")
        steps.append("redesign that spot" if not line.bo_design else "change the minifigure's colours")
        if away:
            steps.append(f"buy from stores abroad ({away} in stock; set abroad = true in kit.toml)")
        steps.append("buy it elsewhere")
        where = f"in {report.ship_to}" if not report.allow_abroad else "on Brick Owl"
        qs.append(SwapQuestion(line, options,
                               f"{line.qty} x {line.name} in {colour_name(line.ldraw_color)} can't be bought {where}. "
                               f"Options: {'; '.join(steps)}."))
    return qs


def condition_question(report: StockReport) -> SwapQuestion:
    """New parts are the default; when used ones would be cheaper, ask once for the whole build."""
    saving = sum(report.used_saving.values())
    cur = next((o.currency for x in report.used_saving for o in report.offers(x) if o.currency), "")
    n = len(report.used_saving)
    return SwapQuestion(None, ["new", "used"],
                        f"{n} lot(s) are cheaper used: new parts cost about {saving:.2f} {cur} more. New or used? "
                        f'Set condition = "new" or condition = "used" in kit.toml (used parts can be scratched '
                        f"or faded).")


def abroad_new_question(report: StockReport) -> SwapQuestion:
    """Only used parts at home for some lots, new ones abroad: ask once whether to buy new from abroad."""
    extra = sum(report.new_abroad.values())
    cur = home_currency(report.ship_to)
    n = len(report.new_abroad)
    cost = (f"about {extra:.2f} {cur} more for the parts" if extra >= 0
            else f"about {-extra:.2f} {cur} less for the parts, but with a second shipping")
    return SwapQuestion(None, ["used from home", "new from abroad"],
                        f"No new parts in {report.ship_to} for {n} lot(s). New ones are in stock abroad ({cost}, "
                        f"shipped separately). Use stores abroad for new parts? "
                        f'Set abroad = true and condition = "new" in kit.toml, or keep the used parts.')


def condition_notices(report: StockReport) -> list[Notice]:
    """Lines bought in the other condition because the wanted one isn't in stock: flagged, nothing to ask.
    More than 3 such lines become one line."""
    other = "used" if report.condition == "new" else "new"
    if len(report.other_condition) > 3:
        return [Notice(f"{len(report.other_condition)} lots", f"{other} parts",
                       f"no {report.condition} ones in stock in {report.ship_to}, so the carts take {other} ones")]
    return [Notice(f"{x.qty} x {x.name} in {colour_name(x.ldraw_color)}", f"{other} parts",
                   f"no {report.condition} ones in stock, so the cart takes {other} ones")
            for x in report.other_condition]
