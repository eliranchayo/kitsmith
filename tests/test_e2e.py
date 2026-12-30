import json
import shutil
from pathlib import Path

import pytest

from kitsmith.cli import main
from kitsmith.ldraw_lib import find_ldraw_library

ROOT = Path(__file__).resolve().parents[1]
pytestmark = [pytest.mark.render,
              pytest.mark.skipif(find_ldraw_library() is None, reason="LDraw library missing: run `kitsmith setup`")]


def copy_bench(tmp_path):
    d = tmp_path / "bench"
    shutil.copytree(ROOT / "examples" / "bench", d, ignore=shutil.ignore_patterns("out", "__pycache__"))
    return d


def test_bench_end_to_end_offline(tmp_path, capsys):
    d = copy_bench(tmp_path)
    assert main(["build", str(d), "--offline-fixtures", str(d / "offline-stock.json")]) == 0
    out = d / "out"
    for f in ["model.ldr", "bom.csv", "notices.md", "summary.md", "manual/manual-print-A4.pdf",
              "manual/manual-reading.pdf"]:
        assert (out / f).exists(), f
    assert len(list((out / "renders").glob("*.png"))) == 4
    assert list((out / "carts").glob("wanted-*.xml"))
    text = capsys.readouterr().out
    assert "Cart check: OK" in text
    assert "Example Store A" in (out / "summary.md").read_text(encoding="utf-8")
    assert (out / "kit.html").exists() and "kit.html" in text  # the kit page, pointed to first
    page = (out / "kit.html").read_text(encoding="utf-8")
    assert "Buy the parts" in page and 'action="https://example-store-a.example/addtocart"' in page  # made-up lots
    show = out / "showcase" / "kit.html"
    assert show.exists() and "addtocart" not in show.read_text(encoding="utf-8")


def test_visible_swap_stops_with_question(tmp_path, capsys):
    d = copy_bench(tmp_path)
    fx = json.loads((d / "offline-stock.json").read_text())
    # first line = the bench legs (visible): move all their stock to another colour
    green = [o for o in fx["offers"] if o["design"] == fx["offers"][0]["design"]]
    for o in green:
        o["color_id"], o["boid"] = "38", f"{o['design']}-38"
    (d / "fx.json").write_text(json.dumps(fx))
    assert main(["build", str(d), "--offline-fixtures", str(d / "fx.json")]) == 3
    q = (d / "out" / "questions.md").read_text(encoding="utf-8")
    assert "can't be bought" in q
    assert not (d / "out" / "carts").exists()
    assert "questions.md" in capsys.readouterr().out


def test_old_questions_are_cleared_after_a_good_build(tmp_path):
    """The Mac test left questions.md from an earlier run next to a finished kit."""
    d = copy_bench(tmp_path)
    fx = json.loads((d / "offline-stock.json").read_text())
    for o in [o for o in fx["offers"] if o["design"] == fx["offers"][0]["design"]]:
        o["color_id"], o["boid"] = "38", f"{o['design']}-38"
    (d / "fx.json").write_text(json.dumps(fx))
    assert main(["build", str(d), "--offline-fixtures", str(d / "fx.json")]) == 3
    assert main(["build", str(d), "--offline-fixtures", str(d / "offline-stock.json")]) == 0
    assert not (d / "out" / "questions.md").exists()


def _with_cheaper_used(d):
    fx = json.loads((d / "offline-stock.json").read_text())
    used = [dict(o, store_id="used shop", store_name="Used Shop", price=o["price"] / 4, condition="used")
            for o in fx["offers"]]
    fx["offers"] += used
    (d / "fx.json").write_text(json.dumps(fx))
    return d / "fx.json"


def test_cheaper_used_parts_ask_once_per_build(tmp_path, capsys):
    d = copy_bench(tmp_path)
    assert main(["build", str(d), "--offline-fixtures", str(_with_cheaper_used(d))]) == 3
    q = (d / "out" / "questions.md").read_text(encoding="utf-8")
    assert q.count("used") >= 1 and "New or used?" in q and q.count("\n- ") == 1  # one question for the build
    assert 'condition = "used"' in q


def test_chosen_condition_is_not_asked_again(tmp_path):
    d = copy_bench(tmp_path)
    fx = _with_cheaper_used(d)
    (d / "kit.toml").write_text((d / "kit.toml").read_text() + 'condition = "new"\n')
    assert main(["build", str(d), "--offline-fixtures", str(fx)]) == 0
    assert "Used Shop" not in (d / "out" / "summary.md").read_text(encoding="utf-8")


def test_only_used_parts_are_flagged(tmp_path):
    d = copy_bench(tmp_path)
    fx = json.loads((d / "offline-stock.json").read_text())
    for o in fx["offers"]:
        o["condition"] = "used"
    (d / "fx.json").write_text(json.dumps(fx))
    assert main(["build", str(d), "--offline-fixtures", str(d / "fx.json")]) == 0  # nothing to choose: no question
    notices = (d / "out" / "notices.md").read_text(encoding="utf-8")
    assert "used" in notices and "no new" in notices


def test_new_parts_abroad_are_offered_once(tmp_path):
    d = copy_bench(tmp_path)
    fx = json.loads((d / "offline-stock.json").read_text())
    away = [dict(o, store_id="away shop", store_name="Away Shop", country="DE", price=o["price"] * 2)
            for o in fx["offers"]]
    for o in fx["offers"]:
        o["condition"] = "used"
    fx["offers"] += away
    (d / "fx.json").write_text(json.dumps(fx))
    assert main(["build", str(d), "--offline-fixtures", str(d / "fx.json")]) == 3
    q = (d / "out" / "questions.md").read_text(encoding="utf-8")
    assert q.count("\n- ") == 1 and "abroad" in q and "abroad = true" in q
    notices = (d / "out" / "notices.md").read_text(encoding="utf-8")
    assert notices.count("no new") == 1  # one line for all the used lots, not one per lot
