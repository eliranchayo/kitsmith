"""The check gate: nothing downstream (renders, BOM, carts, manual) is made from a model that fails it."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

import bricklayer as bl

MAX_STUDS = 32  # v1 builds are vignettes: at most 32 x 32 studs
MOSAIC_MAX_STUDS = 96  # a mosaic (`kitsmith mosaic`) may be bigger: it lies flat
MOSAIC_PARTS = {"91405", "3070b", "98138", "6141", "3024"}  # 16 x 16 plates and 1 x 1 pixels

ProblemKind = Literal["collision", "floating", "oversize", "disconnected", "step order"]


@dataclass(frozen=True)
class Problem:
    kind: ProblemKind
    parts: list[str]
    detail: str


@dataclass
class GateReport:
    problems: list[Problem] = field(default_factory=list)
    warnings: list[Problem] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.problems

    def text(self) -> str:
        lines = ["Check: OK" if self.ok else f"Check: FAILED ({len(self.problems)} problem(s))"]
        for p in self.problems:
            lines.append(f"  [{p.kind}] {p.detail}: " + "; ".join(p.parts))
        for w in self.warnings:
            lines.append(f"  warning [{w.kind}] {w.detail}: " + "; ".join(w.parts))
        return "\n".join(lines)


def describe(model: bl.LegoBuild, p: bl.Placement) -> str:
    """'name (3001 Red at 1,2,0.33)' for a placement, using the scene's own names where it gave one."""
    name = _name_of(model, p)
    e = p.content
    t = p.pose.translation
    pos = ",".join(f"{c:g}" for c in (round(t.x, 2), round(t.y, 2), round(t.z, 2)))
    label = f"{getattr(e, 'ldraw_id', '?')} {getattr(getattr(e, 'color', None), 'display_name', '?')} at {pos}"
    return f"{name} ({label})" if name else label


def _name_of(model: bl.LegoBuild, p: bl.Placement) -> str | None:
    for n, q in model.names.items():
        if q is p:
            return n
    return None


def _step_order(model: bl.LegoBuild) -> list[str]:
    """Parts that float in the model built up to their own step: they lean on a part from a later step."""
    steps = model.steps
    if len(steps) < 2:
        return []
    index = {id(p): i for i, p in enumerate(model.placements)}
    later: list[int] = []
    found: list[str] = []
    seen: set[int] = set()
    for k in range(len(steps) - 1, 0, -1):
        later += [index[id(p)] for p in steps[k] if id(p) in index]
        sub = model.copy()
        for i in sorted(later, reverse=True):
            sub.remove(i)
        for p in sub.floating_placements:
            i = sub.placements.index(p)
            if i not in seen:
                seen.add(i)
                found.append(f"step {k}: {describe(sub, p)}")
    return sorted(found)


def is_mosaic(model: bl.LegoBuild) -> bool:
    """Only 16 x 16 plates and 1 x 1 pieces: a flat mosaic, which may be up to 96 x 96 studs and whose plates lie
    side by side unjoined."""
    ids = {e.ldraw_id for p in model.placements
           for e in ([p.content] if isinstance(p.content, bl.Element) else [])}
    return bool(ids) and ids <= MOSAIC_PARTS and "91405" in ids and all(
        isinstance(p.content, bl.Element) for p in model.placements)


def check(model: bl.LegoBuild) -> GateReport:
    """The check gate: collisions, floating parts, the 32 x 32 stud limit, and the step order (every step must be
    buildable with only the parts placed so far). Loose groups are a warning. Unknown parts and colours never get
    this far: BrickLayer refuses them when they are added. A mosaic (`is_mosaic`) may be up to 96 x 96 studs, and
    its plates are not loose groups."""
    r = GateReport()
    mosaic = is_mosaic(model)
    limit = MOSAIC_MAX_STUDS if mosaic else MAX_STUDS
    for a, b in model.colliding_placements:
        r.problems.append(Problem("collision", [describe(model, a), describe(model, b)], "parts overlap"))
    floating = model.floating_placements
    if floating:
        r.problems.append(Problem("floating", [describe(model, p) for p in floating],
                                  "parts that don't rest on or connect to anything"))
    if not floating:
        order = _step_order(model)
        if order:
            r.problems.append(Problem("step order", order,
                                      "nothing to rest on yet: they need a part from a later step"))
    if model.brick_count:
        w, d = model.width, model.depth
        if w > limit or d > limit:
            r.problems.append(Problem("oversize", [f"{w:g} x {d:g} studs"],
                                      f"build is bigger than {limit} x {limit} studs"))
    if model.brick_count and not mosaic and not model.is_connected():
        groups = sorted(model.connected_components, key=len)
        r.warnings.append(Problem("disconnected", [f"{len(g)} part(s) starting with {describe(model, g[0])}"
                                                   for g in groups[:-1]], "loose groups not connected to the rest"))
    return r


def write_model(model: bl.LegoBuild, out: Path, report: GateReport | None = None) -> Path:
    """Write out/model.ldr (with 0 STEP lines). Refuses a model that fails the gate."""
    report = report or check(model)
    if not report.ok:
        raise ValueError("refusing to write a model that fails the check gate:\n" + report.text())
    out.mkdir(parents=True, exist_ok=True)
    path = out / "model.ldr"
    path.write_text(bl.to_ldraw(model), encoding="utf-8")
    return path
