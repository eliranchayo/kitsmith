from helpers import offer
from kitsmith.bom import BomLine
from kitsmith.brickowl.fake import FakeBrickOwl
from kitsmith.stock import stock
from kitsmith.stores import pick_stores

A = BomLine("3001", 4, "Brick 2 x 4", 2)
B = BomLine("3020", 1, "Plate 2 x 4", 3)
C = BomLine("3005", 15, "Brick 1 x 1", 4)


def plan(offers, mode="fewest", home="IL", shipping=25.0, pinned=frozenset(), lines=(A, B, C)):
    report = stock(list(lines), FakeBrickOwl(offers), home)
    return pick_stores(list(lines), report, mode=mode, home=home, shipping=shipping, pinned=pinned)


def test_fewest_stores_beats_cheapest_count():
    offers = [offer(A, "Big", 10, 1.0), offer(B, "Big", 10, 1.0), offer(C, "Big", 10, 1.0),
              offer(A, "Cheap1", 10, 0.5), offer(B, "Cheap2", 10, 0.5), offer(C, "Cheap3", 10, 0.5)]
    p = plan(offers)
    assert set(p.stores) == {"big"}
    assert p.parts_total == 2 * 1.0 + 3 * 1.0 + 4 * 1.0
    assert p.total == p.parts_total + 25.0


def test_cheapest_uses_more_stores_when_it_pays():
    offers = [offer(A, "Big", 10, 10.0), offer(B, "Big", 10, 10.0), offer(C, "Big", 10, 10.0),
              offer(A, "Cheap1", 10, 0.5), offer(B, "Cheap2", 10, 0.5), offer(C, "Cheap3", 10, 0.5)]
    p = plan(offers, mode="cheapest", shipping=5.0)
    assert set(p.stores) == {"cheap1", "cheap2", "cheap3"}


def test_fastest_prefers_home_country():
    offers = [offer(A, "Abroad", 10, 0.1, "DE"), offer(B, "Abroad", 10, 0.1, "DE"), offer(C, "Abroad", 10, 0.1, "DE"),
              offer(A, "Local1", 10, 1.0), offer(B, "Local1", 10, 1.0), offer(C, "Local2", 10, 1.0)]
    p = plan(offers, mode="fastest")
    assert set(p.stores) == {"local1", "local2"}


def test_pinned_store_is_used():
    offers = [offer(A, "Big", 10, 1.0), offer(B, "Big", 10, 1.0), offer(C, "Big", 10, 1.0), offer(C, "Pin", 10, 1.0)]
    p = plan(offers, pinned=frozenset({"Pin"}))
    assert "pin" in p.stores and p.lots_for(C)[0].store_id == "pin"


def test_split_lot_totals_match_bom():
    offers = [offer(C, "S1", 3, 1.0), offer(C, "S2", 3, 1.1)]
    p = plan(offers, lines=(C,))
    assert sum(lot.qty for lot in p.lots_for(C)) == C.qty
    assert {lot.store_id for lot in p.lots_for(C)} == {"s1", "s2"}
    assert p.buy_elsewhere == []


def test_short_and_unmapped_go_to_buy_elsewhere():
    weird = BomLine("99999zz", 4, "Unknown", 1)
    p = plan([offer(C, "S1", 3, 1.0)], lines=(C, weird))
    assert dict(p.buy_elsewhere) == {C: 1, weird: 1}
    assert sum(lot.qty for lot in p.lots_for(C)) == 3


def test_minimum_order_notice():
    o = offer(C, "S1", 10, 1.0)
    o = o.__class__(**{**o.__dict__, "minimum_order": 50.0})
    p = plan([o], lines=(C,))
    assert any("minimum order" in n.why for n in p.notices)
