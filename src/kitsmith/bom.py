"""Parts list (BOM) from a checked model, with minifig parts rolled up into the lots stores actually sell.

Spike 2 (28.12.26): loose minifig hips, legs and bare torsos had 0 Israeli stores, assembled legs had 4.
"""

from __future__ import annotations

import csv
from collections import Counter
from dataclasses import dataclass
from functools import cache
from importlib import resources
from pathlib import Path

import bricklayer as bl

from .notices import Notice

MINIFIG_LOOSE_RISK = {
    "973": "Minifig Torso",
    "3818": "Minifig Arm Right",
    "3819": "Minifig Arm Left",
    "3820": "Minifig Hand",
}


@dataclass(frozen=True)
class BomLine:
    ldraw_id: str
    ldraw_color: int
    name: str
    qty: int
    bo_design: str | None = None  # set when the id is not an LDraw part (roll-ups)
    contains: tuple[str, ...] = ()  # LDraw parts inside one roll-up unit

    @property
    def part_count(self) -> int:
        """LDraw parts this line stands for (a roll-up of 3 parts x qty 2 = 6)."""
        return self.qty * (len(self.contains) or 1)

    @property
    def key(self) -> tuple[str, int]:
        return (self.ldraw_id, self.ldraw_color)


@dataclass(frozen=True)
class _Rollup:
    rollup_id: str
    name: str
    bo_design: str
    slots: tuple[frozenset[str], ...]


@cache
def _rollups() -> tuple[_Rollup, ...]:
    text = resources.files("kitsmith.data").joinpath("minifig_rollups.csv").read_text(encoding="utf-8")
    out = []
    for r in csv.DictReader(text.splitlines()):
        slots = tuple(frozenset(s.split("|")) for s in r["parts"].split("+"))
        out.append(_Rollup(r["rollup_id"], r["name"], r["bo_design"], slots))
    return tuple(out)


def color_code(color: object) -> int:
    code = getattr(color, "ldraw_id", None)
    if code is None:
        code = getattr(color, "code", None)
    if code is None:
        raise ValueError(f"colour without an LDraw code: {color!r}")
    return int(code)


@cache
def part_name(ldraw_id: str) -> str:
    try:
        return " ".join(bl.PartSpec(ldraw_id).name.split())
    except Exception:
        return ldraw_id


def bom(model: bl.LegoBuild) -> tuple[list[BomLine], list[Notice]]:
    counts: Counter[tuple[str, int]] = Counter()
    for p in model.flattened_placements:
        e = p.content
        counts[(e.ldraw_id, color_code(e.color))] += 1

    lines: list[BomLine] = []
    notices: list[Notice] = []
    for ru in _rollups():
        colours = {c for (pid, c) in counts if any(pid in s for s in ru.slots)}
        for c in sorted(colours):
            # how many full sets of this colour exist: min over slots of the parts available for that slot
            per_slot = [[(pid, counts[(pid, c)]) for pid in sorted(slot) if counts[(pid, c)] > 0] for slot in ru.slots]
            n = min(sum(q for _, q in slot) for slot in per_slot)
            if n == 0:
                continue
            used: list[str] = []
            for slot in per_slot:
                need = n
                for pid, q in slot:
                    take = min(q, need)
                    counts[(pid, c)] -= take
                    need -= take
                    if take:
                        used.append(pid)
            lines.append(BomLine(ru.rollup_id, c, ru.name, n, bo_design=ru.bo_design, contains=tuple(used)))

    rollup_parts = {pid for ru in _rollups() for s in ru.slots for pid in s}
    for (pid, c), q in sorted(counts.items()):
        if q <= 0:
            continue
        lines.append(BomLine(pid, c, part_name(pid), q))
        if pid in rollup_parts or pid in MINIFIG_LOOSE_RISK:
            notices.append(Notice(
                what=f"{q} x {pid} {part_name(pid)} (colour {c}) stays a loose part",
                where="parts list",
                why="stores rarely sell this minifig part loose; check stock before designing around it",
            ))
    lines.sort(key=lambda x: (x.name, x.ldraw_color, x.ldraw_id))
    return lines, notices


FIELDS = ["ldraw_id", "ldraw_color", "name", "qty", "bo_design", "contains"]


def write_bom_csv(lines: list[BomLine], path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(FIELDS)
        for x in lines:
            w.writerow([x.ldraw_id, x.ldraw_color, x.name, x.qty, x.bo_design or "", "+".join(x.contains)])
    return path


def read_bom_csv(path: Path) -> list[BomLine]:
    with path.open(encoding="utf-8", newline="") as f:
        return [BomLine(r["ldraw_id"], int(r["ldraw_color"]), r["name"], int(r["qty"]), r["bo_design"] or None,
                        tuple(r["contains"].split("+")) if r["contains"] else ()) for r in csv.DictReader(f)]
