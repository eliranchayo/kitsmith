from helpers import offer
from kitsmith.bom import BomLine
from kitsmith.brickowl.fake import FakeBrickOwl
from kitsmith.fx import home_currency, to_home
from kitsmith.stock import stock
from kitsmith.stores import pick_stores

C = BomLine("3005", 15, "Brick 1 x 1", 4)


def test_home_currency():
    assert home_currency("IL") == "ILS" and home_currency("DE") == "EUR" and home_currency("US") == "USD"


def test_to_home_converts_and_flags_unknown():
    assert to_home(1.0, "ILS", "ILS") == 1.0
    assert 3.0 < to_home(1.0, "EUR", "ILS") < 5.0
    assert to_home(1.0, "XYZ", "ILS") is None


def test_cheapest_compares_in_home_currency():
    eur = offer(C, "Euro", 10, 0.5, "DE")
    eur = eur.__class__(**{**eur.__dict__, "currency": "EUR"})  # 0.5 EUR is more than 1 ILS
    ils = offer(C, "Shekel", 10, 1.0)
    p = pick_stores([C], stock([C], FakeBrickOwl([eur, ils]), "IL"), mode="cheapest", home="IL", shipping=0.0)
    assert p.stores == ["shekel"]
    assert p.currency == "ILS"


def test_rate_note_only_when_a_store_was_converted():
    from dataclasses import replace

    from helpers import offer
    from kitsmith.bom import BomLine
    from kitsmith.brickowl.fake import FakeBrickOwl
    from kitsmith.stock import stock
    from kitsmith.stores import pick_stores

    line = BomLine("3001", 4, "Brick 2 x 4", 2)
    home = offer(line, "Home", 5, 1.0)
    ils = pick_stores([line], stock([line], FakeBrickOwl([home]), "IL"), home="IL")
    assert "rates" not in ils.summary()
    eur = replace(home, currency="EUR", store_id="euro", store_name="Euro")
    mixed = pick_stores([line], stock([line], FakeBrickOwl([eur]), "IL"), home="IL")
    assert "rates" in mixed.summary()
