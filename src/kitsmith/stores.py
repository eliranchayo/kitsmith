"""Store picking: which store sells which lot.

  fewest   (default) as few stores as possible, cheapest within them
  cheapest lowest parts + shipping total (per-store flat shipping estimate)
  fastest  stores in the home country first, then abroad
Whatever no allowed store has goes to buy_elsewhere, so it is still in a file.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

from .bom import BomLine
from .brickowl.client import Offer
from .fx import RATES_DATE, home_currency, to_home
from .notices import Notice
from .stock import StockReport, offer_currency


@dataclass(frozen=True)
class Lot:
    line: BomLine
    offer: Offer
    qty: int

    @property
    def store_id(self) -> str:
        return self.offer.store_id

    @property
    def cost(self) -> float:
        return self.qty * self.offer.price


@dataclass
class StorePlan:
    mode: str
    shipping: float
    currency: str = ""
    lots: list[Lot] = field(default_factory=list)
    buy_elsewhere: list[tuple[BomLine, int]] = field(default_factory=list)
    notices: list[Notice] = field(default_factory=list)
    converted: bool = False  # some chosen store prices in another currency (totals use the dated rate table)

    @property
    def stores(self) -> list[str]:
        return sorted({lot.store_id for lot in self.lots})

    def store_name(self, store_id: str) -> str:
        return next(lot.offer.store_name for lot in self.lots if lot.store_id == store_id)

    def lots_for(self, line: BomLine) -> list[Lot]:
        return [lot for lot in self.lots if lot.line == line]

    def store_lots(self, store_id: str) -> list[Lot]:
        return [lot for lot in self.lots if lot.store_id == store_id]

    def store_total(self, store_id: str) -> float:
        return round(sum(lot.cost for lot in self.store_lots(store_id)), 2)

    @property
    def parts_total(self) -> float:
        return round(sum(lot.cost for lot in self.lots), 2)

    @property
    def total(self) -> float:
        return round(self.parts_total + self.shipping * len(self.stores), 2)

    def summary(self) -> str:
        cur = self.currency
        rows = [f"Stores ({self.mode}): {len(self.stores)}, parts {self.parts_total:.2f} {cur}, "
                f"shipping estimate {self.shipping * len(self.stores):.2f}, total {self.total:.2f} {cur}"
                + (f" (estimate: other currencies at {RATES_DATE} rates)" if self.converted else "")]
        for s in self.stores:
            o = self.store_lots(s)[0].offer
            rows.append(f"  {self.store_name(s)} ({o.country}): {len(self.store_lots(s))} lots, "
                        f"{self.store_total(s):.2f} {cur}")
        if self.buy_elsewhere:
            rows.append(f"  BUY ELSEWHERE: {sum(q for _, q in self.buy_elsewhere)} parts in "
                        f"{len(self.buy_elsewhere)} lines (see buy-elsewhere.csv)")
        return "\n".join(rows)


def _key(s: str) -> str:
    return s.lower()


def _fill(line: BomLine, need: int, offers: list[Offer], allowed: Stores | None) -> tuple[list[Lot], int]:
    """Cheapest-first fill of `need` from `offers` (limited to `allowed` stores if given)."""
    lots = []
    for o in sorted(offers, key=lambda o: (o.price, o.store_name)):
        if need <= 0:
            break
        if allowed is not None and o.store_id not in allowed:
            continue
        take = min(o.qty, need)
        lots.append(Lot(line, o, take))
        need -= take
    return lots, need


Stores = set[str] | frozenset[str]


def _assign(lines: list[BomLine], report: StockReport, chosen: Stores, pinned: Stores = frozenset(),
            ) -> tuple[list[Lot], list[tuple]]:
    """Each line from one chosen store if one has it all (cheapest such), else spread over chosen stores,
    then any store. Returns (lots, leftovers)."""
    lots, left = [], []
    for line in lines:
        offers = report.offers(line)
        whole = [o for o in offers if o.store_id in chosen and o.qty >= line.qty]
        whole = [o for o in whole if o.store_id in pinned] or whole  # a pinned store wins when it has it all
        if whole:
            o = min(whole, key=lambda o: (o.price, o.store_name))
            lots.append(Lot(line, o, line.qty))
            continue
        got, need = _fill(line, line.qty, offers, chosen)
        if need:
            more, need = _fill(line, need, [o for o in offers if o.store_id not in chosen], None)
            got += more
        lots += got
        if need:
            left.append((line, need))
    return lots, left


def _greedy(lines: list[BomLine], report: StockReport, start: set[str], candidates: list[str]) -> set[str]:
    """Set cover: add the store that can fully supply the most still-uncovered lines."""
    chosen = set(start)

    def covers(s: str, line: BomLine) -> bool:
        return any(o.store_id == s and o.qty >= line.qty for o in report.offers(line))

    open_lines = [x for x in lines if not any(covers(s, x) for s in chosen)]
    while open_lines:
        scored = []
        for s in candidates:
            if s in chosen:
                continue
            n = sum(1 for x in open_lines if covers(s, x))
            if n:
                cost = sum(min(o.price for o in report.offers(x) if o.store_id == s) * x.qty
                           for x in open_lines if covers(s, x))
                scored.append((-n, cost, s))
        if not scored:
            break
        s = min(scored)[2]
        chosen.add(s)
        open_lines = [x for x in open_lines if not covers(s, x)]
    return chosen


def _plan(mode: str, shipping: float, lines, report, chosen: Stores, pinned: Stores = frozenset()) -> StorePlan:
    lots, left = _assign(lines, report, chosen, set(pinned))
    return StorePlan(mode=mode, shipping=shipping, lots=lots, buy_elsewhere=left)


def _in_home_currency(report: StockReport, cur: str) -> tuple[StockReport, list[Notice]]:
    """Copy of the report with every price (and minimum order) in the home currency."""
    out = StockReport(ship_to=report.ship_to, allow_abroad=report.allow_abroad, short=list(report.short),
                      unmapped=list(report.unmapped))
    unknown: set[str] = set()

    def conv(offers: list[Offer]) -> list[Offer]:
        res = []
        for o in offers:
            c = offer_currency(o)
            price, minimum = to_home(o.price, c, cur), to_home(o.minimum_order, c, cur)
            if price is None or minimum is None:
                unknown.add(c or "unknown")
                continue
            res.append(Offer(**{**o.__dict__, "price": price, "minimum_order": minimum, "currency": cur}))
        return res

    out.available = {k: conv(v) for k, v in report.available.items()}
    out.partial = {k: conv(v) for k, v in report.partial.items()}
    notes = [Notice(what=f"stores pricing in {c}", where="store plan", why="no exchange rate, so they were skipped")
             for c in sorted(unknown)]
    return out, notes


def pick_stores(lines: list[BomLine], report: StockReport, mode: str = "fewest", home: str = "IL",
                shipping: float = 25.0, pinned: frozenset[str] | set[str] = frozenset()) -> StorePlan:
    cur = home_currency(home)
    foreign = {o.store_id for x in lines for o in report.offers(x) if offer_currency(o) and offer_currency(o) != cur}
    report, fx_notes = _in_home_currency(report, cur)
    buyable = [x for x in lines if x in report.available or x in report.partial]
    stores: dict[str, Offer] = {}
    for x in buyable:
        for o in report.offers(x):
            stores.setdefault(o.store_id, o)
    pin = {sid for sid, o in stores.items() if _key(sid) in {_key(p) for p in pinned}
           or _key(o.store_name) in {_key(p) for p in pinned}}
    everyone = sorted(stores)

    if mode == "fastest":
        local = [s for s in everyone if stores[s].country == home]
        chosen = _greedy(buyable, report, pin, local)
        chosen = _greedy(buyable, report, chosen, everyone)
        plan = _plan(mode, shipping, buyable, report, chosen, pin)
    elif mode == "cheapest":
        fewest = _plan(mode, shipping, buyable, report, _greedy(buyable, report, pin, everyone), pin)
        spread = _plan(mode, shipping, buyable, report, set(everyone), pin)
        # cheapest per unit everywhere, then drop stores whose lots are cheaper to buy in a chosen store
        cheap_lots = []
        for x in buyable:
            got, _ = _fill(x, x.qty, report.offers(x), None)
            cheap_lots += got
        per_unit = _plan(mode, shipping, buyable, report, {lot.store_id for lot in cheap_lots} | pin, pin)
        plan = min((fewest, spread, per_unit), key=lambda p: (p.total, len(p.stores)))
    elif mode == "fewest":
        plan = _plan(mode, shipping, buyable, report, _greedy(buyable, report, pin, everyone), pin)
    else:
        raise ValueError(f"unknown store mode {mode!r} (fewest, cheapest, fastest)")

    plan.currency = cur
    plan.converted = bool(foreign & set(plan.stores))
    plan.notices += fx_notes
    plan.buy_elsewhere += [(x, x.qty) for x in lines if x in report.unmapped]
    plan.buy_elsewhere += [(x, x.qty) for x in lines if x not in report.unmapped and x not in buyable]
    totals: dict[str, float] = defaultdict(float)
    for lot in plan.lots:
        totals[lot.store_id] += lot.cost
    for s, t in totals.items():
        o = stores[s]
        if o.minimum_order and t < o.minimum_order:
            plan.notices.append(Notice(
                what=f"{o.store_name}: cart {t:.2f} {o.currency}", where="store plan",
                why=f"below the store's minimum order of {o.minimum_order:.2f} {o.currency}; add parts or swap stores"))
    return plan
