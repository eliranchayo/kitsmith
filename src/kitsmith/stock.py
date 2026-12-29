"""Live stock for a parts list: which open Brick Owl lots match each line (part + colour), per allowed store."""

from __future__ import annotations

from dataclasses import dataclass, field

from .bom import BomLine
from .brickowl.client import BrickOwlClient, Offer


@dataclass
class StockReport:
    ship_to: str
    available: dict[BomLine, list[Offer]] = field(default_factory=dict)  # lines with enough stock in total
    short: list[BomLine] = field(default_factory=list)  # mapped, but not enough stock (offers kept in partial)
    partial: dict[BomLine, list[Offer]] = field(default_factory=dict)
    unmapped: list[BomLine] = field(default_factory=list)  # no Brick Owl id: goes to the buy-elsewhere file
    abroad: dict[BomLine, list[Offer]] = field(default_factory=dict)  # short at home, offers abroad (not used)
    allow_abroad: bool = False

    def usable(self, o: Offer) -> bool:
        """Whether this offer's store may be used: home country, or anywhere when abroad is allowed."""
        return self.allow_abroad or not o.country or o.country.upper() == self.ship_to.upper()

    def offers(self, line: BomLine) -> list[Offer]:
        return self.available.get(line) or self.partial.get(line) or []


def _allowed(o: Offer, excluded: set[str]) -> bool:
    ex = {e.lower() for e in excluded}
    return o.store_id.lower() not in ex and o.store_name.lower() not in ex


def stock(lines: list[BomLine], client: BrickOwlClient, ship_to: str, excluded: set[str] | frozenset[str] = frozenset(),
          abroad: bool = False) -> StockReport:
    """Home-country stores only unless `abroad`. Lines short at home keep their abroad offers in `report.abroad`,
    so the user can be offered stores in other countries (third on the "can't be bought" ladder)."""
    r = StockReport(ship_to=ship_to, allow_abroad=abroad)
    by_design: dict[str, list[Offer]] = {}
    for line in lines:
        design = line.bo_design or client.design_for(line.ldraw_id)
        colour = client.colour_for(line.ldraw_color)
        if not design or not colour:
            r.unmapped.append(line)
            continue
        if design not in by_design:
            by_design[design] = client.availability(design, ship_to)
        every = [o for o in by_design[design] if o.color_id == colour and o.qty > 0 and _allowed(o, set(excluded))]
        every.sort(key=lambda o: (o.price, o.store_name))
        offers = [o for o in every if r.usable(o)]
        if sum(o.qty for o in offers) >= line.qty:
            r.available[line] = offers
        else:
            r.short.append(line)
            r.partial[line] = offers
            away = [o for o in every if o not in offers]
            if away:
                r.abroad[line] = away
    return r
