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
