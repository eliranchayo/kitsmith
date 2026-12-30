"""Live stock for a parts list: which open Brick Owl lots match each line (part + colour), per allowed store."""

from __future__ import annotations

from dataclasses import dataclass, field

from .bom import BomLine
from .brickowl.client import BrickOwlClient, Offer
from .fx import home_currency, to_home


@dataclass
class StockReport:
    ship_to: str
    available: dict[BomLine, list[Offer]] = field(default_factory=dict)  # lines with enough stock in total
    short: list[BomLine] = field(default_factory=list)  # mapped, but not enough stock (offers kept in partial)
    partial: dict[BomLine, list[Offer]] = field(default_factory=dict)
    unmapped: list[BomLine] = field(default_factory=list)  # no Brick Owl id: goes to the buy-elsewhere file
    abroad: dict[BomLine, list[Offer]] = field(default_factory=dict)  # short at home, offers abroad (not used)
    allow_abroad: bool = False
    condition: str = "new"  # the condition in use: "new" unless the user chose "used"
    used_saving: dict[BomLine, float] = field(default_factory=dict)  # new chosen by default, used would be cheaper
    other_condition: list[BomLine] = field(default_factory=list)  # not enough in the wanted condition: other used
    new_abroad: dict[BomLine, float] = field(default_factory=dict)  # only used at home, new abroad: extra cost

    def usable(self, o: Offer) -> bool:
        """Whether this offer's store may be used: home country, or anywhere when abroad is allowed."""
        return self.allow_abroad or not o.country or o.country.upper() == self.ship_to.upper()

    def offers(self, line: BomLine) -> list[Offer]:
        return self.available.get(line) or self.partial.get(line) or []


def _allowed(o: Offer, excluded: set[str]) -> bool:
    ex = {e.lower() for e in excluded}
    return o.store_id.lower() not in ex and o.store_name.lower() not in ex


def offer_currency(o: Offer) -> str:
    """The offer's currency; a lot without one is taken to be in its store country's currency."""
    return o.currency or (home_currency(o.country) if o.country else "")


def _fill_cost(offers: list[Offer], qty: int, home: str | None = None) -> float | None:
    """Cheapest cost of `qty` parts from `offers`, or None when they don't have enough. With `home`, prices are
    compared in that currency (offers with an unknown rate are left out)."""
    priced = [(o, o.price if home is None else to_home(o.price, offer_currency(o), home)) for o in offers]
    cost, need = 0.0, qty
    for o, price in sorted(((o, p) for o, p in priced if p is not None), key=lambda x: x[1]):
        take = min(need, o.qty)
        cost, need = cost + take * price, need - take
        if not need:
            return cost
    return None


def stock(lines: list[BomLine], client: BrickOwlClient, ship_to: str, excluded: set[str] | frozenset[str] = frozenset(),
          abroad: bool = False, condition: str | None = None) -> StockReport:
    """Home-country stores only unless `abroad`. Lines short at home keep their abroad offers in `report.abroad`,
    so the user can be offered stores in other countries (third on the "can't be bought" ladder).

    `condition`: "new" or "used" as the user chose; None = not asked yet, so new is used and `used_saving` says
    where used would be cheaper (one question per build). A line without enough parts in the wanted condition
    takes the other condition too and is listed in `other_condition` (flagged, nothing to ask)."""
    want = condition or "new"
    r = StockReport(ship_to=ship_to, allow_abroad=abroad, condition=want)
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
        pref = [o for o in offers if (o.condition or want) == want]
        alt = [o for o in offers if o not in pref]
        if sum(o.qty for o in pref) >= line.qty:
            r.available[line] = pref
            new, used = _fill_cost(pref, line.qty), _fill_cost(alt, line.qty)
            if condition is None and new is not None and used is not None and used < new:
                r.used_saving[line] = new - used
        elif sum(o.qty for o in offers) >= line.qty:
            r.available[line] = offers
            r.other_condition.append(line)
            if want == "new" and not abroad:
                away_new = [o for o in every if o not in offers and (o.condition or "new") == "new"]
                cur = home_currency(ship_to)
                new, used = _fill_cost(away_new, line.qty, cur), _fill_cost(offers, line.qty, cur)
                if new is not None and used is not None:
                    r.new_abroad[line] = new - used
        else:
            r.short.append(line)
            r.partial[line] = offers
            away = [o for o in every if o not in offers]
            if away:
                r.abroad[line] = away
    return r
