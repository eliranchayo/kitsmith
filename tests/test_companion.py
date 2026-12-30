import shutil
from pathlib import Path

import pytest

from helpers import offer
from kitsmith.bom import bom
from kitsmith.brickowl.fake import FakeBrickOwl
from kitsmith.carts import count_buttons, write_carts
from kitsmith.companion import write_kit_page
from kitsmith.gate import write_model
from kitsmith.ldraw_lib import find_ldraw_library
from kitsmith.manual import TRADEMARK, build_manual
from kitsmith.notices import Notice
from kitsmith.scene import load_scene
from kitsmith.stock import stock
from kitsmith.stores import pick_stores

LIB = find_ldraw_library()
pytestmark = [pytest.mark.render, pytest.mark.skipif(LIB is None, reason="LDraw library missing: run `kitsmith setup`")]


@pytest.fixture(scope="module")
def kit(tmp_path_factory):
    d = tmp_path_factory.mktemp("c") / "bench"
    shutil.copytree(Path(__file__).resolve().parents[1] / "examples" / "bench", d,
                    ignore=shutil.ignore_patterns("out", "__pycache__"))
    scene = load_scene(d)
    lines, _ = bom(scene.model)
    fake = FakeBrickOwl([offer(x, "Store One", 50, 1.0) for x in lines])
    plan = pick_stores(lines, stock(lines, fake, "IL"), home="IL")
    write_model(scene.model, scene.out)
    carts = write_carts(plan, fake, scene.out / "carts")
    manual = build_manual(scene.model, scene.kit, lines, plan, scene.out / "manual", LIB)
    notes = [Notice("2 x Brick 1 x 2 in Red", "used parts", "no new ones in stock")]
    downloads = {"Manual (PDF)": manual.print_pdf}
    page = write_kit_page(scene.out / "kit.html", name=scene.kit.name, manual=manual, lib=LIB, carts=carts,
                          notices=notes, downloads=downloads)
    show = write_kit_page(scene.out / "showcase" / "kit.html", name=scene.kit.name, manual=manual, lib=LIB,
                          carts=None, notices=[], downloads=downloads, showcase=True)
    return scene, manual, carts, page, show


def test_kit_page_carries_the_same_cart_buttons(kit):
    _, _, carts, page, _ = kit
    assert count_buttons(page) == count_buttons(carts.page)
    text = page.read_text(encoding="utf-8")
    assert "no new ones in stock" in text and TRADEMARK in text
    assert 'href="manual/manual-print-A4.pdf"' in text  # downloads are relative to the page


def test_showcase_has_no_carts_and_links_to_kitsmith(kit):
    _, _, _, _, show = kit
    text = show.read_text(encoding="utf-8")
    assert "addtocart" not in text and "github.com/eliranchayo/kitsmith" in text
    assert (show.parent / "manual-print-A4.pdf").exists()  # the showcase folder stands on its own
    assert 'href="manual-print-A4.pdf"' in text


def test_page_needs_nothing_from_the_internet(kit):
    _, _, _, page, _ = kit
    text = page.read_text(encoding="utf-8")
    assert "<script src=" not in text and "fonts.googleapis" not in text


def test_page_opens_from_disk_and_steps_through(kit):
    from playwright.sync_api import sync_playwright

    scene, manual, _, page, _ = kit
    errors: list[str] = []
    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True)
        pg = b.new_page()
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.goto(page.resolve().as_uri())
        pg.wait_for_function("window.kitsmithPage && window.kitsmithPage.ready", timeout=60_000)
        info = pg.evaluate("({parts: kitsmithPage.parts, steps: kitsmithPage.steps, step: kitsmithPage.step})")
        assert info == {"parts": len(scene.model.placements), "steps": len(manual.steps), "step": 1}
        pg.click("#next")
        assert pg.evaluate("kitsmithPage.step") == 2
        assert pg.inner_text("#stepNo") == "2"
        assert pg.locator("#stepParts li").count() == len(manual.steps[1])
        b.close()
    assert errors == []


def _logo_with_empty_step():
    import bricklayer as bl

    m = bl.LegoBuild()
    m.add(bl.plate(16, 16, bl.Color.GREEN), (0, 0, 0))
    m.add_step()
    m.add(bl.minifig(torso_color=bl.Color.RED), (8, 8, bl.PLATE), name="fig")
    m.add_step()
    m.add_step()  # an empty step in the middle
    m.add(bl.brick(1, 1, 1, bl.Color.BLUE), (10, 10, bl.PLATE))
    m.add(bl.brick(1, 1, 1, bl.Color.BLUE), (12, 10, bl.PLATE))
    return m


def test_3d_steps_match_the_parts_list_after_an_empty_step(tmp_path):
    from playwright.sync_api import sync_playwright

    from kitsmith.manual.steps import split_steps
    from kitsmith.scene import KitConfig

    m = _logo_with_empty_step()
    lines, _ = bom(m)
    fake = FakeBrickOwl([offer(x, "Store One", 50, 1.0) for x in lines])
    plan = pick_stores(lines, stock(lines, fake, "IL"), home="IL")
    manual = build_manual(m, KitConfig(name="empty step"), lines, plan, tmp_path / "manual", LIB)
    page = write_kit_page(tmp_path / "kit.html", name="empty step", manual=manual, lib=LIB, carts=None,
                          notices=[], downloads={})
    split = split_steps(m, (0,))[0]
    want, total = [], 0
    for g in split.steps:
        total += len(g)
        want.append(total)
    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True)
        pg = b.new_page()
        pg.goto(page.resolve().as_uri())
        pg.wait_for_function("window.kitsmithPage && window.kitsmithPage.ready", timeout=60_000)
        got = [pg.evaluate(f"(kitsmithPage.show({i + 1}), kitsmithPage.visible())") for i in range(len(want))]
        b.close()
    assert got == want


def test_names_with_placeholders_do_not_break_the_page(kit, tmp_path):
    _, manual, _, _, _ = kit
    page = write_kit_page(tmp_path / "kit.html", name="{{model}} kit", manual=manual, lib=LIB, carts=None,
                          notices=[Notice("{{data}}", "{{ldconfig}}", "x")], downloads={})
    text = page.read_text(encoding="utf-8")
    assert "<title>{{model}} kit</title>" in text
    data = text.split('<script type="application/json" id="kit-data">')[1].split("</script>")[0]
    import json

    assert json.loads(data)["notices"][0]["what"] == "{{data}}"
