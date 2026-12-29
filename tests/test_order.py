import json
import shutil
from pathlib import Path

import pytest

from kitsmith.bom import read_bom_csv
from kitsmith.cli import main
from kitsmith.ldraw_lib import find_ldraw_library
from kitsmith.order import OrderItem, compare, parse_api_items, read_order_csv

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(find_ldraw_library() is None, reason="LDraw library missing: run `kitsmith setup`")
needs = pytest.mark.skipif(find_ldraw_library() is None, reason="LDraw library missing: run `kitsmith setup`")


@pytest.fixture
def built(tmp_path):
    d = tmp_path / "bench"
    shutil.copytree(ROOT / "examples" / "bench", d, ignore=shutil.ignore_patterns("out", "__pycache__"))
    assert main(["build", str(d), "--offline-fixtures", str(d / "offline-stock.json")]) == 0
    return d


def order_from_plan(d: Path, drop: tuple[str, int] | None = None, short_by: int = 1) -> Path:
    """An order file that matches the plan, optionally short of one line."""
    plan = json.loads((d / "out" / "plan.json").read_text())
    rows = ["boid,qty,store"]
    for lot in plan["lots"]:
        qty = lot["qty"]
        if drop and (lot["ldraw_id"], lot["ldraw_color"]) == drop:
            qty -= short_by
        if qty > 0:
            rows.append(f"{lot['design']}-{lot['color_id']},{qty},{lot['store_name']}")
    f = d / "order.csv"
    f.write_text("\n".join(rows) + "\n")
    return f


def test_parse_api_items_is_lenient():
    raw = [{"boid": "763649-38", "ordered_quantity": "3"}, {"boid": "763649", "color_id": "1", "quantity": 2},
           {"name": "no boid"}]
    assert parse_api_items(raw, store="S") == [OrderItem("763649", "38", 3, "S"), OrderItem("763649", "1", 2, "S")]


@needs
def test_matching_order_is_ok(built, capsys):
    f = order_from_plan(built)
    assert main(["order-check", str(built), "--order-file", str(f), "--offline-fixtures",
                 str(built / "offline-stock.json")]) == 0
    out = built / "out" / "as-bought"
    assert (out / "manual" / "manual-print-A4.pdf").exists()
    assert "Checked against" in (out / "manual" / "manual.html").read_text(encoding="utf-8")
    assert "Order check: OK" in capsys.readouterr().out


@needs
def test_short_order_lists_missing_and_rebuy_carts(built, capsys):
    f = order_from_plan(built, drop=("3062b", 0))
    code = main(["order-check", str(built), "--order-file", str(f), "--offline-fixtures",
                 str(built / "offline-stock.json")])
    assert code == 5
    out = built / "out" / "as-bought"
    missing = (out / "missing.md").read_text(encoding="utf-8")
    assert "3062b" in missing
    assert list((out / "carts").glob("wanted-*.xml"))
    html = (out / "manual" / "manual.html").read_text(encoding="utf-8")
    assert "still missing" in html


def test_compare_counts_against_bom(built):
    lines = read_bom_csv(built / "out" / "bom.csv")
    from kitsmith.brickowl.fake import FakeBrickOwl

    client = FakeBrickOwl.from_json(built / "offline-stock.json")
    items = read_order_csv(order_from_plan(built, drop=("3005", 70), short_by=2), client)
    chk = compare(lines, items, client)
    assert [(x.ldraw_id, q) for x, q in chk.missing] == [("3005", 2)]
    assert chk.extra == []


def test_missing_command_records_short_parts(built):
    f = order_from_plan(built)
    args = ["--offline-fixtures", str(built / "offline-stock.json")]
    assert main(["order-check", str(built), "--order-file", str(f), *args]) == 0
    assert main(["missing", str(built), "3710:70:1", *args]) == 5
    assert "3710" in (built / "out" / "as-bought" / "missing.md").read_text(encoding="utf-8")
