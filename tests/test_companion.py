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
from kitsmith.manual import build_manual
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
                          notices=notes, downloads=downloads, plan=plan)
    show = write_kit_page(scene.out / "showcase" / "kit.html", name=scene.kit.name, manual=manual, lib=LIB,
                          carts=None, notices=[], downloads=downloads, showcase=True)
    return scene, manual, carts, page, show


def test_kit_page_carries_the_same_cart_buttons(kit):
    _, _, carts, page, _ = kit
    assert count_buttons(page) == count_buttons(carts.page)
    text = page.read_text(encoding="utf-8")
    assert "no new ones in stock" in text
    assert 'href="manual/manual-print-A4.pdf"' in text  # downloads are relative to the page


def test_showcase_has_no_carts_and_links_to_kitsmith(kit):
    _, _, _, _, show = kit
    text = show.read_text(encoding="utf-8")
    assert "addtocart" not in text and "github.com/eliranchayo/kitsmith" in text
    assert (show.parent / "manual-print-A4.pdf").exists()  # the showcase folder stands on its own
    assert 'href="manual-print-A4.pdf"' in text


def test_header_credits_links_and_short_credit(kit):
    _, _, _, page, show = kit
    for text in (page.read_text(encoding="utf-8"), show.read_text(encoding="utf-8")):
        assert "<footer" not in text  # the credits moved into the header band
        foot = text.split('<div class="credits"')[1].split("</div>")[0]
        assert text.index('class="credits"') < text.index("</header>")
        assert "Built with" in foot and 'class="heart"' in foot
        assert "https://github.com/eliranchayo/kitsmith" in foot and "https://www.linkedin.com/in/eliran-chayo" in foot
        assert "LDraw" not in foot and "trademark" not in foot
        assert "<!-- Part shapes: LDraw parts library" in text  # the CC BY 4.0 credit stays in the source
        for a in text.split("<a ")[1:]:
            assert 'target="_blank"' in a.split(">")[0], a[:80]  # every link opens a new tab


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
        assert info == {"parts": len(scene.model.placements), "steps": len(manual.steps) + 1, "step": 1}
        pg.click("#next")
        assert pg.evaluate("kitsmithPage.step") == 2
        assert pg.inner_text("#stepNo") == "2"
        assert pg.locator("#stepParts li").count() == len(manual.steps[1])
        pg.evaluate(f"kitsmithPage.show({len(manual.steps) + 1})")  # the last step: the finished build
        assert pg.evaluate("[kitsmithPage.visible(), kitsmithPage.tinted()]") == [len(scene.model.placements), 0]
        assert "finished" in pg.inner_text("#stepParts")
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


def test_header_and_manual_carry_the_logo(kit):
    _, manual, _, page, show = kit
    for text in (page.read_text(encoding="utf-8"), show.read_text(encoding="utf-8")):
        header = text.split("<header")[1].split("</header>")[0]
        assert 'class="logo"' in header and 'aria-label="Kitsmith"' in header
    final = manual.html.read_text(encoding="utf-8").split('class="page final"')[1]
    assert 'class="logo"' in final and 'aria-label="Kitsmith"' in final


def test_page_has_the_anvil_as_its_tab_icon(kit):
    _, _, _, page, show = kit
    for text in (page.read_text(encoding="utf-8"), show.read_text(encoding="utf-8")):
        head = text.split("</head>")[0]
        assert '<link rel="icon" type="image/png" href="data:image/png;base64,' in head


def _data(page):
    import json

    text = page.read_text(encoding="utf-8")
    return json.loads(text.split('<script type="application/json" id="kit-data">')[1].split("</script>")[0])


def test_page_data_for_the_redesign(kit):
    import base64
    import io

    from PIL import Image

    _, manual, carts, page, _ = kit
    d = _data(page)
    assert len(d["thumbs"]) == len(manual.steps) + 1 and all(x.startswith("data:image/") for x in d["thumbs"])
    assert d["bags"] == [1] * len(manual.steps)
    pic = next(p["pic"] for s in d["steps"] for p in s if p["pic"])
    img = Image.open(io.BytesIO(base64.b64decode(pic.split(",", 1)[1])))
    assert img.mode == "RGBA" and img.getpixel((0, 0))[3] == 0  # part pictures on a clear background
    assert d["summary"]["stores"] == len(carts.buttons) and d["summary"]["total"] > 0
    assert "@font-face" in page.read_text(encoding="utf-8")  # the display face travels with the page


def test_tabs_progress_and_parts_checklist(kit):
    from playwright.sync_api import sync_playwright

    _, manual, _, page, show = kit
    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True)
        ctx = b.new_context()
        pg = ctx.new_page()
        pg.goto(page.resolve().as_uri())
        pg.wait_for_function("window.kitsmithPage && window.kitsmithPage.ready", timeout=60_000)
        assert pg.locator("#strip .thumb").count() == len(manual.steps) + 1  # every step plus the finished build
        pg.click("#next")
        pg.click("#tab-parts")
        assert pg.is_visible("#view-parts") and not pg.is_visible("#view-build")
        cards = pg.locator("#partsList input[type=checkbox]")
        assert cards.count() == len({(p.name, p.colour) for s in manual.steps for p in s})
        cards.first.check()
        pg.reload()
        pg.wait_for_function("window.kitsmithPage && window.kitsmithPage.ready", timeout=60_000)
        assert pg.evaluate("kitsmithPage.step") == 2  # the step you reached is remembered
        pg.click("#tab-parts")
        assert pg.locator("#partsList input[type=checkbox]").first.is_checked()
        pg.click("#tab-buy")
        assert pg.is_visible("#view-buy")
        pg.evaluate(f"kitsmithPage.show({len(manual.steps) + 1})")
        assert pg.evaluate("kitsmithPage.turning") is True  # the finished build turns on its own
        label = pg.inner_text("#themeToggle").strip()
        assert label in ("Dark mode", "Light mode")  # a word, not only an icon
        pg.click("#themeToggle")
        theme = pg.evaluate("document.documentElement.dataset.theme")
        assert theme in ("light", "dark")
        assert pg.inner_text("#themeToggle").strip() != label
        pg.reload()
        assert pg.evaluate("document.documentElement.dataset.theme") == theme  # the choice is remembered
        pg2 = ctx.new_page()
        pg2.goto(show.resolve().as_uri())
        pg2.wait_for_function("window.kitsmithPage && window.kitsmithPage.ready", timeout=60_000)
        assert pg2.locator("#tab-buy").count() == 0
        b.close()


def test_one_clear_typeface_and_no_heat_colours(kit):
    _, manual, _, page, _ = kit
    text = page.read_text(encoding="utf-8")
    assert "font-family:'Kitsmith Sans'" in text and "font-weight:200 800" in text
    assert "Kitsmith Display" not in text and "Fredoka" not in text
    assert "var(--red), var(--yellow)" not in text  # progress bars are not a red-to-yellow heat scale
    html = manual.html.read_text(encoding="utf-8")
    assert "font-family:'Kitsmith Sans'" in html  # the manual uses the same face


def test_zoom_button_says_what_it_does(kit):
    from playwright.sync_api import sync_playwright

    _, manual, _, page, _ = kit
    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True)
        pg = b.new_page()
        pg.goto(page.resolve().as_uri())
        pg.wait_for_function("window.kitsmithPage && window.kitsmithPage.ready", timeout=60_000)
        pg.evaluate("kitsmithPage.show(2)")
        wide = pg.evaluate("kitsmithPage.frame()")
        assert pg.inner_text("#zoom").strip() == "Zoom in on new parts"
        pg.click("#zoom")
        assert pg.inner_text("#zoom").strip() == "Zoom out"
        pg.wait_for_timeout(700)
        assert pg.evaluate("kitsmithPage.frame()") <= wide + 1e-6  # never wider than the step view
        pg.evaluate(f"kitsmithPage.show({len(manual.steps) + 1})")
        assert not pg.is_visible("#zoom")  # the finished build always shows whole
        b.close()


def test_see_through_pictures_keep_their_dark_bricks():
    import base64
    import io

    from PIL import Image, ImageDraw

    from kitsmith.companion import _clear

    img = Image.new("RGBA", (120, 120), (0, 0, 0, 0))
    ImageDraw.Draw(img).rectangle([30, 30, 90, 90], fill=(12, 12, 14, 255))  # near-black: as dark as the clear pixels
    buf = io.BytesIO()
    img.save(buf, "PNG")
    out = Image.open(io.BytesIO(base64.b64decode(_clear(buf.getvalue()).split(",", 1)[1])))
    assert out.getpixel((60, 60))[3] == 255


def test_saved_picture_is_a_still_shot_with_a_footer(kit):
    import base64
    import io

    from PIL import Image
    from playwright.sync_api import sync_playwright

    _, manual, _, page, _ = kit
    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True)
        pg = b.new_page()
        pg.goto(page.resolve().as_uri())
        pg.wait_for_function("window.kitsmithPage && window.kitsmithPage.ready", timeout=60_000)
        pg.evaluate(f"kitsmithPage.show({len(manual.steps) + 1})")
        pg.wait_for_timeout(300)
        one = pg.evaluate("kitsmithPage.picture()")
        pg.wait_for_timeout(600)  # the turntable keeps turning on screen
        two = pg.evaluate("kitsmithPage.picture()")
        b.close()
    assert one == two  # the same still shot, whatever the turntable shows
    im = Image.open(io.BytesIO(base64.b64decode(one.split(",", 1)[1]))).convert("RGB")
    assert im.size == (1600, 1320)  # the shot plus a 120 px footer
    assert im.getpixel((5, 1310)) == (42, 45, 51)  # charcoal footer band
    shot = im.crop((0, 0, 1600, 1200))
    box = Image.eval(shot.convert("L"), lambda v: 255 if v < 150 else 0).getbbox()  # the model's outline
    assert box and ((box[2] - box[0]) > 1600 * 0.6 or (box[3] - box[1]) > 1200 * 0.6)  # a good, tight zoom


def test_a_store_without_a_button_names_its_wanted_list_file():
    from pathlib import Path

    from kitsmith.carts import CartFiles
    from kitsmith.companion import _buy

    carts = CartFiles(dir=Path("carts"), fallback=["Brick Corner"], fallback_files={"Brick Corner": "brick-corner.xml"})
    card = _buy(carts, None)
    assert "Brick Corner" in card and "<code>carts/brick-corner.xml</code>" in card


def test_page_piece_count_is_the_cover_count(kit, tmp_path):
    """The cover counts the parts list (what you buy); the page shows that same number, not a sum over steps."""
    from dataclasses import replace

    _, manual, _, _, _ = kit
    assert manual.pieces == 7  # the bench: 7 parts on its cover
    page = write_kit_page(tmp_path / "kit.html", name="Bench", manual=replace(manual, pieces=99), lib=LIB,
                          carts=None, notices=[], downloads={})
    assert _data(page)["summary"]["pieces"] == 99


def test_page_works_in_webkit_from_a_file(kit):
    """Safari's engine (WebKit) opens the page from disk: import map with data: URLs, model drawn, no errors."""
    from playwright.sync_api import sync_playwright

    _, _, _, page, _ = kit
    with sync_playwright() as p:
        try:
            b = p.webkit.launch()
        except Exception:
            pytest.skip("WebKit not installed: uv run playwright install webkit")
        pg = b.new_page()
        errors: list[str] = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.goto(page.as_uri())
        pg.wait_for_function("window.kitsmithPage && window.kitsmithPage.ready", timeout=60_000)
        parts = pg.evaluate("window.kitsmithPage.parts")
        b.close()
    assert errors == [] and parts > 0


def test_a_mosaic_page_faces_the_picture_and_counts_studs(tmp_path):
    from PIL import Image

    from kitsmith.mosaic import write_mosaic_scene

    Image.new("RGB", (16, 16), (201, 26, 9)).save(tmp_path / "red.png")
    scene = load_scene(write_mosaic_scene(tmp_path / "red.png", tmp_path / "kit", name="Red", width=16))
    lines, _ = bom(scene.model)
    fake = FakeBrickOwl([offer(x, "Store One", 300, 0.1) for x in lines])
    plan = pick_stores(lines, stock(lines, fake, "IL"), home="IL")
    manual = build_manual(scene.model, scene.kit, lines, plan, scene.out / "manual", LIB)
    page = write_kit_page(scene.out / "kit.html", name="Red", manual=manual, lib=LIB, carts=None, notices=[],
                          downloads={})
    data = _data(page)
    assert data["view"] == {"az": 0, "el": 62}  # the manual's mosaic view: upright, from well above
    assert data["summary"]["studs"] == "16 x 16" and data["summary"]["plates"] == 1
