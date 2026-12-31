import re
from collections import Counter

import pytest

from helpers import logo, offer
from kitsmith.bom import bom, color_code
from kitsmith.brickowl.fake import FakeBrickOwl
from kitsmith.gate import write_model
from kitsmith.ldraw_lib import find_ldraw_library
from kitsmith.manual import build_manual, step_parts
from kitsmith.manual.steps import split_steps
from kitsmith.scene import load_scene
from kitsmith.stock import stock
from kitsmith.stores import pick_stores

LIB = find_ldraw_library()
pytestmark = [pytest.mark.render, pytest.mark.skipif(LIB is None, reason="LDraw library missing: run `kitsmith setup`")]


@pytest.fixture(scope="module")
def manual(tmp_path_factory):
    import shutil
    from pathlib import Path

    d = tmp_path_factory.mktemp("m") / "bench"
    shutil.copytree(Path(__file__).resolve().parents[1] / "examples" / "bench", d)
    scene = load_scene(d)
    lines, _ = bom(scene.model)
    fake = FakeBrickOwl([offer(x, "Store One", 50, 1.0) for x in lines])
    plan = pick_stores(lines, stock(lines, fake, "IL"), home="IL")
    write_model(scene.model, scene.out)
    return scene, lines, build_manual(scene.model, scene.kit, lines, plan, scene.out / "manual", LIB)


def pdf_pages(path):
    return len(re.findall(rb"/Type\s*/Page[^s]", path.read_bytes()))


def _sections(html):
    """The step blocks, each cut at its own end (a page may hold two)."""
    return [x.split("</section>")[0] for x in html.split('<section class="step"')[1:]]


def test_manual_page_count(manual):
    scene, _, m = manual
    steps = len(scene.model.steps)
    html = m.html.read_text(encoding="utf-8")
    step_pages = html.count('class="page steps ')
    assert len(_sections(html)) == steps
    assert (steps + 1) // 2 <= step_pages <= steps
    assert m.pages == 1 + 1 + 1 + step_pages + 1  # cover, by store, count sheet, step pages, final (one bag)
    assert pdf_pages(m.print_pdf) >= m.pages  # long sorting sheets may run onto extra pages
    assert pdf_pages(m.reading_pdf) >= m.pages


def test_every_bom_line_on_a_step_page(manual):
    scene, _, _ = manual
    per_step = step_parts(scene.model)
    total = Counter()
    for parts in per_step:
        total.update(parts)
    want = Counter((p.content.ldraw_id, color_code(p.content.color)) for p in scene.model.flattened_placements)
    assert total == want


def test_step_lists_a_minifig_as_the_pieces_stores_sell():
    import bricklayer as bl

    m = bl.LegoBuild()
    m.add(bl.plate(8, 8, bl.Color.GREEN), (0, 0, 0))
    m.add(bl.minifig(torso_color=bl.Color.RED), (2, 2, bl.PLATE))
    total = Counter()
    for parts in step_parts(m):
        total.update(parts)
    assert total == Counter({(x.ldraw_id, x.ldraw_color): x.qty for x in bom(m)[0]})
    assert ("973c002", 4) in total and not any(pid in ("3818", "3819", "3820") for pid, _ in total)


def test_logo_no_credit_lines_on_the_pages(manual):
    _, _, m = manual
    html = m.html.read_text(encoding="utf-8")
    last = html.rsplit('class="page', 1)[1]
    assert 'class="logo"' in last and "LDraw" not in last.split("-->")[-1]  # no credit line on the page
    assert "<!-- Part shapes from the LDraw parts library" in html  # the CC BY 4.0 credit stays in the source
    cover = html.split('class="page cover"')[1].split('class="page')[0]
    assert 'class="logo"' in cover
    assert "trademark" not in html


def test_print_pdf_is_a4(manual):
    _, _, m = manual
    box = re.search(rb"/MediaBox\s*\[\s*0\s+0\s+([\d.]+)\s+([\d.]+)", m.print_pdf.read_bytes())
    assert box and abs(float(box[1]) - 595.3) < 2 and abs(float(box[2]) - 841.9) < 2


def test_sorting_sheet_lists_every_store_line(manual):
    _, lines, m = manual
    html = m.html.read_text(encoding="utf-8")
    sorting = html.split('class="page sorting store"', 1)[1].split('class="page', 1)[0]
    for x in lines:
        assert x.name in sorting


def test_sorting_sheet_says_plan_not_order(manual):
    _, _, m = manual
    html = m.html.read_text(encoding="utf-8")
    sorting = html.split('class="page sorting store"', 1)[1].split('class="page', 1)[0]
    assert "follows the plan, not a checked order" in sorting
    cover = html.split('class="page cover"')[1].split('class="page')[0]
    assert "follows the plan" not in cover


def test_one_bag_kit_has_no_bag_labels(manual):
    """The bench is one bag: no labels page, no "Bag 1" on the step pages; the count sheet stays."""
    scene, lines, m = manual
    html = m.html.read_text(encoding="utf-8")
    assert 'class="page sorting bags"' in html
    assert 'class="label"' not in html
    assert "Count sheet" in html and "into its bag" not in html
    assert "Bag 1" not in "".join(_sections(html)) and "Open bag" not in html


def test_bag_parts_split_by_kit_bags(bench_dir):
    from kitsmith.manual import bag_parts

    scene = load_scene(bench_dir)
    split = bag_parts(scene.model, (0, 2))  # bag 1 = steps 1-2, bag 2 = step 3 (the lamp)
    assert sum(split[1].values()) == 4 and sum(split[2].values()) == 3


def test_minifig_page(tmp_path):
    import bricklayer as bl

    from kitsmith.scene import KitConfig

    m = bl.LegoBuild()
    m.add(bl.plate(4, 4, bl.Color.GREEN), (0, 0, 0))
    m.add_step()
    m.add(bl.minifig(torso_color=bl.Color.RED), (1, 1, bl.PLATE))
    lines, _ = bom(m)
    fake = FakeBrickOwl([offer(x, "S", 9, 1.0) for x in lines])
    plan = pick_stores(lines, stock(lines, fake, "IL"), home="IL")
    write_model(m, tmp_path)
    res = build_manual(m, KitConfig(name="Fig"), lines, plan, tmp_path / "manual", LIB, banner="Checked")
    html = res.html.read_text(encoding="utf-8")
    assert "Build the minifigure" in html and "Checked" in html
    assert len(_sections(html)) == 2
    assert res.pages == 3 + 1 + html.count('class="page steps ') + 1  # cover, store, count + figure + steps + final
    figure = html[html.index("Build the minifigure"):]
    figure = figure[:figure.index('class="page')]
    assert "hips and legs assembled" in figure and "Minifig Hips" not in figure  # as the stores sell it
    assert f"{sum(x.qty for x in lines)} pieces" in html  # the cover counts what you buy, like the carts


def test_long_sorting_sheet_is_not_cut_off(tmp_path):
    """60 different parts: the sheet runs onto more PDF pages, it is never clipped."""
    import bricklayer as bl

    from kitsmith.scene import KitConfig

    m = bl.LegoBuild()
    m.add(bl.plate(16, 16, bl.Color.GREEN), (0, 0, 0))
    m.add_step()
    colours = [c for c in bl.Color if c.name in {"RED", "BLUE", "YELLOW", "BLACK", "WHITE", "TAN", "ORANGE",
                                                  "LIME", "DARK_BLUE", "DARK_RED", "MEDIUM_AZURE", "BRIGHT_PINK"}]
    k = 0
    for x in range(0, 16, 2):
        for y in range(0, 16, 2):
            if k < 60:
                c = colours[(k // 2) % len(colours)]
                m.add(bl.brick(1, 1, 1, c) if k % 2 else
                      bl.plate(1, 1, c), (x, y, bl.PLATE))
                k += 1
    lines, _ = bom(m)
    fake = FakeBrickOwl([offer(x, "S", 99, 1.0) for x in lines])
    plan = pick_stores(lines, stock(lines, fake, "IL"), home="IL")
    res = build_manual(m, KitConfig(name="Many"), lines, plan, tmp_path / "man", LIB)
    assert pdf_pages(res.print_pdf) > res.pages


def test_logo_manual_has_small_steps(tmp_path):
    """A 30-brick step (the first Mac test: one page per logo symbol) comes out as pages of at most 6 new parts."""
    from kitsmith.scene import KitConfig

    m = logo(minifig=True)
    lines, _ = bom(m)
    fake = FakeBrickOwl([offer(x, "S", 99, 1.0) for x in lines])
    plan = pick_stores(lines, stock(lines, fake, "IL"), home="IL")
    res = build_manual(m, KitConfig(name="Logo", bags=(0, 2), size_labels=True), lines, plan, tmp_path / "man", LIB)
    split, _ = split_steps(m, (0, 2))
    html = res.html.read_text(encoding="utf-8")
    sections = _sections(html)
    assert len(sections) == len(split.steps) >= 7
    assert all(len(g) <= 6 for g in split.steps)
    assert "Bag 2" in sections[-1]  # the agent's step 3 is still bag 2
    assert "Bag 2" not in sections[-2]
    assert (tmp_path / "man" / "steps.ldr").exists()
    first = sections[2]  # a red step: 1 x 1 bricks
    assert "<span class='size'>1 x 1</span>" in first  # size label under the part picture
    from PIL import Image

    w, h = Image.open(tmp_path / "man" / "images" / "step-003.png").size
    assert w / h > 1100 / 880 + 0.2  # cropped to the long, low model, not the 1100 x 880 frame


def test_size_labels_only_when_asked(manual):
    _, _, m = manual
    assert "class='size'" not in m.html.read_text(encoding="utf-8")  # the bench kit.toml doesn't ask for them


def test_kit_reads_size_labels(tmp_path):
    from kitsmith.scene import KitConfig

    (tmp_path / "kit.toml").write_text('name = "X"\nsize_labels = true\n', encoding="utf-8")
    assert KitConfig.read(tmp_path / "kit.toml").size_labels is True
    (tmp_path / "kit.toml").write_text('name = "X"\n', encoding="utf-8")
    assert KitConfig.read(tmp_path / "kit.toml").size_labels is False


def test_manual_keeps_step_data_for_the_kit_page(manual):
    scene, _, m = manual
    assert len(m.steps) == len(split_steps(scene.model, (0,))[0].steps)
    assert sum(p.qty for s in m.steps for p in s) == len(scene.model.flattened_placements)
    first = m.steps[0][0]
    assert first.pic.startswith("data:image/png;base64,") and first.name and first.colour
    assert m.ldr.name == "steps.ldr" and m.ldr.exists() and m.hero.exists()


@pytest.fixture(scope="module")
def logo_manual(tmp_path_factory):
    from kitsmith.scene import KitConfig

    d = tmp_path_factory.mktemp("lg")
    m = logo(minifig=True)
    lines, _ = bom(m)
    fake = FakeBrickOwl([offer(x, "S", 99, 1.0) for x in lines])
    plan = pick_stores(lines, stock(lines, fake, "IL"), home="IL")
    res = build_manual(m, KitConfig(name="Logo", bags=(0, 2)), lines, plan, d / "man", LIB)
    return m, res, res.html.read_text(encoding="utf-8")


def test_small_steps_share_a_page(logo_manual):
    _, _, html = logo_manual
    pages = [x.split('<div class="page', 1)[0] for x in html.split('<div class="page steps ')[1:]]
    per_page = [p.count('<section class="step"') for p in pages]
    assert max(per_page) == 2 and min(per_page) >= 1
    assert len(pages) < len(_sections(html))  # fewer pages than steps


def test_every_step_page_shows_where_you_are(logo_manual):
    _, res, html = logo_manual
    n = len(res.steps)
    pages = [x.split('<div class="page', 1)[0] for x in html.split('<div class="page steps ')[1:]]
    assert all(f" of {n}</span>" in p and 'class="prog"' in p for p in pages)
    assert f"Step {n} of {n}</span>" in pages[-1] or f"and {n} of {n}</span>" in pages[-1]


def test_a_new_bag_opens_on_its_own_page(logo_manual):
    _, _, html = logo_manual
    assert html.count('class="page bag-open"') == 2
    second = html.split('class="page bag-open"')[2]
    nxt = second.split('<section class="step"', 1)[1].split("</section>")[0]
    assert "Open bag 2" in second.split('class="page', 1)[0] and "Bag 2" in nxt  # straight before bag 2 starts


def test_pictures_sit_on_the_page_without_a_backdrop(logo_manual):
    import base64
    import io

    from PIL import Image

    _, res, html = logo_manual
    for png in (res.hero, res.step_images[0]):
        im = Image.open(png)
        assert im.mode == "RGBA" and im.getpixel((0, 0))[3] == 0
    pic = next(p.pic for s in res.steps for p in s if p.pic)
    im = Image.open(io.BytesIO(base64.b64decode(pic.split(",", 1)[1])))
    assert im.mode == "RGBA" and im.getpixel((0, 0))[3] == 0
    assert "font-family:'Kitsmith Sans'" in html


def test_cover_band_and_a_finished_page(logo_manual):
    _, _, html = logo_manual
    cover = html.split('class="page cover"')[1].split('class="page')[0]
    assert 'class="band"' in cover and 'class="chips"' in cover
    final = html.rsplit('class="page final"', 1)[1]
    assert "Done!" in final and "Built with Kitsmith" in final and 'class="studs"' in final


@pytest.fixture(scope="module")
def mosaic_manual(tmp_path_factory):
    from PIL import Image

    from kitsmith.mosaic import write_mosaic_scene

    d = tmp_path_factory.mktemp("mo")
    pic = Image.new("RGB", (32, 16), (255, 255, 255))
    for x in range(16):
        for y in range(16):
            pic.putpixel((x, y), (201, 26, 9))  # left half red, right half white
    pic.save(d / "pic.png")
    scene = load_scene(write_mosaic_scene(d / "pic.png", d / "kit", name="Flag", width=32, piece="round-plate"))
    lines, _ = bom(scene.model)
    fake = FakeBrickOwl([offer(x, "Store One", 600, 0.1) for x in lines])
    plan = pick_stores(lines, stock(lines, fake, "IL"), home="IL")
    res = build_manual(scene.model, scene.kit, lines, plan, scene.out / "manual", LIB)
    return res, res.html.read_text(encoding="utf-8")


def test_a_mosaic_gets_one_colour_chart_a_plate(mosaic_manual):
    res, html = mosaic_manual
    charts = html.split('class="page chart"')[1:]
    assert len(charts) == 8  # two 16 x 16 plates, four rows a page
    first = charts[0].split('class="legend"')[0]
    assert first.count("<span ") == 256 and "Plate 1 of 2" in charts[0] and "rows 1 to 4" in charts[0]
    assert first.count('class="now"') == 64  # the four rows of this step carry their colour numbers
    second = charts[1].split('class="legend"')[0]
    assert second.count('class="done"') == 64 and second.count('class="now"') == 64
    assert html.count('class="page steps ') == 1  # only the "lay the plates" page; no 6-part steps
    assert "32 x 16 studs" in html and "2 plates" in html
    assert len(res.step_images) == 9  # the kit page gets a picture a step


def test_a_mosaic_chart_names_the_piece_it_is_made_of(mosaic_manual):
    _, html = mosaic_manual
    assert "One 1 x 1 round plate on each numbered square" in html and "1 x 1 tile" not in html
