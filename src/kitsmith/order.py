"""Placed-order check: compare what was actually bought with the parts list, build the as-bought version.

Order sources: the Brick Owl API (a buyer can list their own orders: order/list list_type=customer, then
order/items; item field names are read leniently, ⚠️ not yet seen live), or an order file the agent writes from a
pasted order page or confirmation email (CSV: boid or design+color_id or ldraw_id+ldraw_color, qty, store).
"""

from __future__ import annotations

import csv
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from .bom import BomLine
from .brickowl.client import BrickOwlClient, Offer


@dataclass(frozen=True)
class OrderItem:
    design: str
    colour: str  # Brick Owl colour id
    qty: int
    store: str = ""


def _qty(d: dict) -> int:
    for k in ("ordered_quantity", "quantity", "qty", "order_qty"):
        if d.get(k) not in (None, ""):
            return int(float(d[k]))
    return 0


def parse_api_items(raw: object, store: str = "") -> list[OrderItem]:
    rows = list(raw.values()) if isinstance(raw, dict) else list(raw or [])  # type: ignore[union-attr]
    out = []
    for r in rows:
        if not isinstance(r, dict) or not r.get("boid"):
            continue
        design, _, colour = str(r["boid"]).partition("-")
        colour = colour or str(r.get("color_id") or r.get("colour_id") or "")
        q = _qty(r)
        if design and colour and q:
            out.append(OrderItem(design, colour, q, store or str(r.get("store_name", ""))))
    return out


def read_order_csv(path: Path, client: BrickOwlClient) -> list[OrderItem]:
    out = []
    with Path(path).open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            r = {k.strip().lower(): (v or "").strip() for k, v in r.items() if k}
            qty = int(float(r.get("qty") or r.get("quantity") or 0))
            if r.get("boid"):
                design, _, colour = r["boid"].partition("-")
                colour = colour or r.get("color_id", "")
            elif r.get("design"):
                design, colour = r["design"], r.get("color_id", "")
            elif r.get("ldraw_id"):
                design = client.design_for(r["ldraw_id"]) or ""
                colour = client.colour_for(int(r.get("ldraw_color") or 0)) or ""
            else:
                continue
            if design and colour and qty:
                out.append(OrderItem(design, colour, qty, r.get("store", "")))
    return out


@dataclass
class OrderCheck:
    bought: dict[BomLine, int] = field(default_factory=dict)
    missing: list[tuple[BomLine, int]] = field(default_factory=list)
    extra: list[OrderItem] = field(default_factory=list)

    @property
    def match(self) -> bool:
        return not self.missing

    def text(self) -> str:
        if self.match:
            return f"Order check: OK, every part was bought ({sum(self.bought.values())} parts)" + (
                f", plus {sum(i.qty for i in self.extra)} extra" if self.extra else "")
        return "Order check: MISSING\n" + "\n".join(f"  {q} x {x.name} ({x.ldraw_id}, colour {x.ldraw_color})"
                                                   for x, q in self.missing)


def line_key(line: BomLine, client: BrickOwlClient) -> tuple[str, str] | None:
    design = line.bo_design or client.design_for(line.ldraw_id)
    colour = client.colour_for(line.ldraw_color)
    return (design, colour) if design and colour else None


def compare(lines: list[BomLine], items: list[OrderItem], client: BrickOwlClient,
            also_missing: dict[tuple[str, int], int] | None = None) -> OrderCheck:
    """`also_missing`: parts found short while sorting (ldraw id, colour) -> qty."""
    got: Counter[tuple[str, str]] = Counter()
    for i in items:
        got[(i.design, i.colour)] += i.qty
    chk = OrderCheck()
    for x in lines:
        k = line_key(x, client)
        have = min(got[k], x.qty) if k else 0
        if k:
            got[k] -= have
        have -= min(have, (also_missing or {}).get(x.key, 0))
        chk.bought[x] = have
        if have < x.qty:
            chk.missing.append((x, x.qty - have))
    store_of = {(i.design, i.colour): i.store for i in items}
    chk.extra = [OrderItem(d, c, q, store_of.get((d, c), "")) for (d, c), q in sorted(got.items()) if q > 0]
    return chk


class InventoryClient:
    """What the user owns beyond the parts list (extra parts in the order), shaped like a Brick Owl client,
    so the same swap rules can use it."""

    def __init__(self, base: BrickOwlClient, extra: list[OrderItem]):
        self.base, self.extra = base, extra

    def design_for(self, ldraw_id: str) -> str | None:
        return self.base.design_for(ldraw_id)

    def colour_for(self, ldraw_color: int) -> str | None:
        return self.base.colour_for(ldraw_color)

    def ldraw_colour_for(self, bo_colour: str) -> int | None:
        return self.base.ldraw_colour_for(bo_colour)

    def bricklink_ids(self, design: str, bo_colour: str) -> tuple[str, str] | None:
        return self.base.bricklink_ids(design, bo_colour)

    def availability(self, design: str, ship_to: str) -> list[Offer]:
        return [Offer(boid=f"{i.design}-{i.colour}", design=i.design, color_id=i.colour, store_id="your-order",
                      store_name="Your order", country=ship_to, price=0.0, qty=i.qty, condition="", currency="")
                for i in self.extra if i.design == design]
