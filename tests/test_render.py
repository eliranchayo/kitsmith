import pytest
from PIL import Image

from kitsmith.gate import write_model
from kitsmith.ldraw_lib import find_ldraw_library
from kitsmith.render import ARROW_COLOUR, DEFAULT_VIEWS, Renderer, draw_pointer
from kitsmith.render.pack import loader_key, pack_ldr
from kitsmith.scene import load_scene

LIB = find_ldraw_library()
needs_lib = pytest.mark.skipif(LIB is None, reason="LDraw library missing: run `kitsmith setup`")


def test_loader_key_matches_three_js_lookup():
    assert loader_key("s\\3005s01.dat") == "parts/s/3005s01.dat"
    assert loader_key("48\\4-4cyli.dat") == "p/48/4-4cyli.dat"
    assert loader_key("3001.DAT") == "3001.dat"


@needs_lib
def test_pack_inlines_every_file(bench_dir, tmp_path):
    ldr = write_model(load_scene(bench_dir).model, tmp_path)
    text, missing = pack_ldr(ldr, LIB)
    assert missing == []
    assert "0 FILE parts/s/3062bs01.dat" in text
    assert not text.startswith("0 FILE")


@pytest.fixture(scope="module")
def bench_renders(tmp_path_factory):
    import shutil
    from pathlib import Path

    d = tmp_path_factory.mktemp("r") / "bench"
    shutil.copytree(Path(__file__).resolve().parents[1] / "examples" / "bench", d)
    ldr = write_model(load_scene(d).model, d / "out")
    with Renderer(LIB) as r:
        r.load(ldr)
        views = r.render_views(DEFAULT_VIEWS, d / "out" / "renders")
        step = r.render_step(2, DEFAULT_VIEWS[0], d / "out" / "steps" / "step-3.png")
        vis = r.visible_pixels(DEFAULT_VIEWS)
    return views, step, vis


@pytest.mark.render
@needs_lib
def test_render_bench_four_views(bench_renders):
    views, _, _ = bench_renders
    assert [v.view for v in views] == ["front34", "right34", "front", "top"]
    for v in views:
        assert v.png.stat().st_size > 10_000
        im = Image.open(v.png).convert("RGB")
        assert len(im.resize((40, 40)).getcolors(1600) or []) > 20  # not one flat colour


@pytest.mark.render
@needs_lib
def test_projected_point_inside_image(bench_renders):
    views, _, _ = bench_renders
    for v in views:
        w, h = Image.open(v.png).size
        assert set(v.points) == set(range(7))
        for u, y in v.points.values():
            assert 0 <= u < w and 0 <= y < h


@pytest.mark.render
@needs_lib
def test_projected_point_is_on_its_part(bench_renders):
    # the lamp head (placement 6) is trans-clear on top of black posts; its point must be off the green base
    views, _, _ = bench_renders
    v = views[0]
    im = Image.open(v.png).convert("RGB")
    r, g, b = im.getpixel(tuple(int(c) for c in v.points[6]))
    assert not (g > r + 40 and g > b + 40), "point landed on the green base plate"


@pytest.mark.render
@needs_lib
def test_step_render_shows_only_earlier_steps(bench_renders):
    _, step, _ = bench_renders
    assert set(step.points) == set(range(7))
    assert step.new_parts == [4, 5, 6]


@pytest.mark.render
@needs_lib
def test_visible_pixels_counts_every_part(bench_renders):
    _, _, vis = bench_renders
    assert set(vis) == set(range(7))
    assert all(n > 0 for n in vis.values())


@pytest.mark.render
@needs_lib
def test_pointer_pixels_red_near_point(bench_renders, tmp_path):
    views, _, _ = bench_renders
    out = tmp_path / "p.png"
    draw_pointer(views[0].png, views[0].points[6], out)
    im = Image.open(out).convert("RGB")
    x, y = (int(c) for c in views[0].points[6])
    near = [im.getpixel((x + dx, y - dy)) for dx in range(4, 16) for dy in range(4, 16)]
    assert ARROW_COLOUR in near


@pytest.mark.render
@needs_lib
def test_boxes_contain_points(bench_renders):
    views, _, _ = bench_renders
    for i, (u, v) in views[0].points.items():
        x0, y0, x1, y1 = views[0].boxes[i]
        assert x0 <= u <= x1 and y0 <= v <= y1


@pytest.mark.render
@needs_lib
def test_part_thumbnail(tmp_path):
    with Renderer(LIB) as r:
        png = r.render_part("3001", 4, tmp_path / "3001-4.png")
    im = Image.open(png).convert("RGB")
    assert im.size == (160, 160)
    reds = sum(1 for p in im.resize((40, 40)).getcolors(1600) or [] if p[1][0] > 150 and p[1][1] < 80)
    assert reds > 0


@needs_lib
def test_pack_keeps_own_submodels(tmp_path):
    import bricklayer as bl

    m = bl.LegoBuild()
    m.add(bl.plate(4, 4, bl.Color.GREEN), (0, 0, 0))
    m.add(bl.minifig(), (1, 1, bl.PLATE))
    ldr = write_model(m, tmp_path)
    text, missing = pack_ldr(ldr, LIB)
    assert missing == []
    assert "0 FILE 3815b.dat" in text
