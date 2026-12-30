import pytest

from helpers import offer
from kitsmith.bom import BomLine, bom
from kitsmith.brickowl.fake import FakeBrickOwl
from kitsmith.scene import load_scene
from kitsmith.stock import stock

RED_2X4 = BomLine("3001", 4, "Brick 2 x 4", 3)
BLUE_PLATE = BomLine("3020", 1, "Plate 2 x 4", 2)


def test_bench_all_mapped(bench_dir):
    lines, _ = bom(load_scene(bench_dir).model)
    report = stock(lines, FakeBrickOwl([]), "IL")
    assert report.unmapped == []
    assert set(report.short) == set(lines)  # nothing in stock in an empty fake


def test_unmapped_part_goes_to_buy_elsewhere():
    weird = BomLine("99999zz", 4, "Unknown part", 1)
    report = stock([weird, RED_2X4], FakeBrickOwl([offer(RED_2X4, "A", 10, 1.0)]), "IL")
    assert report.unmapped == [weird]
    assert weird not in report.available and weird not in report.short


def test_offers_filtered_to_colour_and_summed():
    other_colour = BomLine("3001", 1, "Brick 2 x 4", 1)
    o = [offer(RED_2X4, "A", 2, 1.0), offer(RED_2X4, "B", 1, 1.2), offer(other_colour, "C", 50, 0.1)]
    report = stock([RED_2X4], FakeBrickOwl(o), "IL")
    assert {x.store_name for x in report.available[RED_2X4]} == {"A", "B"}
    assert report.short == []


def test_short_when_total_too_small():
    report = stock([RED_2X4], FakeBrickOwl([offer(RED_2X4, "A", 2, 1.0)]), "IL")
    assert report.short == [RED_2X4]


def test_excluded_store_ignored_by_id_or_name():
    o = [offer(RED_2X4, "A", 5, 1.0), offer(RED_2X4, "B", 5, 1.0)]
    for ex in ({"a"}, {"A"}):
        report = stock([RED_2X4], FakeBrickOwl(o), "IL", excluded=ex)
        assert {x.store_name for x in report.available[RED_2X4]} == {"B"}


def test_one_availability_call_per_design():
    fake = FakeBrickOwl([offer(RED_2X4, "A", 5, 1.0)])
    stock([RED_2X4, BomLine("3001", 1, "Brick 2 x 4", 1)], fake, "IL")
    assert len(fake.calls) == 1


def test_rollup_uses_its_design():
    legs = BomLine("970c00", 1, "Minifig Legs", 1, bo_design="863328", contains=("3815b", "3816c", "3817c"))
    report = stock([legs], FakeBrickOwl([offer(legs, "A", 3, 2.0)]), "IL")
    assert report.available[legs][0].design == "863328"


def test_abroad_stores_only_when_allowed():
    o = [offer(RED_2X4, "Home", 1, 1.0), offer(RED_2X4, "Away", 10, 0.5, country="DE")]
    home = stock([RED_2X4], FakeBrickOwl(o), "IL")
    assert home.short == [RED_2X4]
    assert [x.store_name for x in home.partial[RED_2X4]] == ["Home"]
    assert [x.store_name for x in home.abroad[RED_2X4]] == ["Away"]
    anywhere = stock([RED_2X4], FakeBrickOwl(o), "IL", abroad=True)
    assert {x.store_name for x in anywhere.available[RED_2X4]} == {"Home", "Away"}
    assert anywhere.abroad == {}


def test_new_is_used_when_nothing_is_decided():
    o = [offer(RED_2X4, "A", 10, 1.0), offer(RED_2X4, "B", 10, 0.4, condition="used")]
    report = stock([RED_2X4], FakeBrickOwl(o), "IL")
    assert {x.condition for x in report.available[RED_2X4]} == {"new"}
    assert report.used_saving[RED_2X4] == pytest.approx((1.0 - 0.4) * 3)  # the build asks: new or used?


def test_used_when_the_user_chose_used():
    o = [offer(RED_2X4, "A", 10, 1.0), offer(RED_2X4, "B", 10, 0.4, condition="used")]
    report = stock([RED_2X4], FakeBrickOwl(o), "IL", condition="used")
    assert {x.condition for x in report.available[RED_2X4]} == {"used"}


def test_only_used_in_stock_is_used_and_flagged():
    o = [offer(RED_2X4, "B", 10, 0.4, condition="used")]
    report = stock([RED_2X4], FakeBrickOwl(o), "IL")  # new wanted, none in stock
    assert {x.condition for x in report.available[RED_2X4]} == {"used"}
    assert report.other_condition == [RED_2X4]
    assert RED_2X4 not in report.used_saving  # nothing to ask: there is no new alternative


def test_no_saving_when_new_is_cheaper():
    o = [offer(RED_2X4, "A", 10, 0.3), offer(RED_2X4, "B", 10, 0.4, condition="used")]
    report = stock([RED_2X4], FakeBrickOwl(o), "IL")
    assert RED_2X4 not in report.used_saving


def test_new_abroad_is_offered_when_home_has_only_used():
    o = [offer(RED_2X4, "B", 10, 0.4, condition="used"), offer(RED_2X4, "Away", 10, 0.9, country="DE")]
    report = stock([RED_2X4], FakeBrickOwl(o), "IL")
    assert {x.condition for x in report.available[RED_2X4]} == {"used"}  # the cart stays at home for now
    assert report.new_abroad[RED_2X4] == pytest.approx((0.9 - 0.4) * 3)  # extra cost of new from abroad


def test_no_new_abroad_question_when_used_was_chosen_or_abroad_is_on():
    o = [offer(RED_2X4, "B", 10, 0.4, condition="used"), offer(RED_2X4, "Away", 10, 0.9, country="DE")]
    assert stock([RED_2X4], FakeBrickOwl(o), "IL", condition="used").new_abroad == {}
    anywhere = stock([RED_2X4], FakeBrickOwl(o), "IL", abroad=True, condition="new")
    assert anywhere.new_abroad == {}
    assert {x.condition for x in anywhere.available[RED_2X4]} == {"new"}


def test_new_abroad_cost_is_compared_in_the_home_currency():
    from dataclasses import replace

    away = replace(offer(RED_2X4, "Away", 10, 0.5, country="DE"), currency="EUR")  # 0.5 EUR = 2.0 ILS
    report = stock([RED_2X4], FakeBrickOwl([offer(RED_2X4, "B", 10, 0.4, condition="used"), away]), "IL")
    assert report.new_abroad[RED_2X4] == pytest.approx((0.5 * 1.08 / 0.27 - 0.4) * 3)


def test_new_abroad_question_says_less_when_new_is_cheaper():
    from kitsmith.swaps import abroad_new_question

    o = [offer(RED_2X4, "B", 10, 0.9, condition="used"), offer(RED_2X4, "Away", 10, 0.4, country="DE")]
    q = abroad_new_question(stock([RED_2X4], FakeBrickOwl(o), "IL")).question
    assert "1.50 ILS less" in q and "-" not in q.split("less")[0][-8:]


def test_an_offer_without_a_currency_counts_in_its_country_currency():
    from dataclasses import replace

    away = replace(offer(RED_2X4, "Away", 10, 0.5, country="DE"), currency="")  # no currency: Germany's euro
    report = stock([RED_2X4], FakeBrickOwl([offer(RED_2X4, "B", 10, 0.4, condition="used"), away]), "IL")
    assert report.new_abroad[RED_2X4] == pytest.approx((0.5 * 1.08 / 0.27 - 0.4) * 3)
