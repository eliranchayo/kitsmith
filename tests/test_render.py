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


def test_content_box_finds_the_model_on_the_background(tmp_path):
    from PIL import Image, ImageDraw

    from kitsmith.render.overlay import content_box

    img = Image.new("RGB", (400, 300), (128, 124, 120))
    ImageDraw.Draw(img).rectangle([100, 120, 299, 159], fill=(220, 0, 0))
    p = tmp_path / "a.png"
    img.save(p)
    x0, y0, x1, y1 = content_box(p, margin=10)
    assert (x0, y0, x1, y1) == (90, 110, 310, 170)


def test_content_box_stays_inside_the_image(tmp_path):
    from PIL import Image

    from kitsmith.render.overlay import content_box

    img = Image.new("RGB", (100, 100), (128, 124, 120))  # the most common colour is the background
    img.putpixel((2, 2), (0, 0, 0))
    img.putpixel((97, 97), (0, 0, 0))
    p = tmp_path / "b.png"
    img.save(p)
    assert content_box(p, margin=30) == (0, 0, 100, 100)


@needs_lib
def test_step_fit_zooms_in_on_what_is_built(tmp_path):
    """Step 1 is a small plate; step 2 puts a brick far away. Framed on its own, step 1 shows the plate bigger."""
    import bricklayer as bl

    m = bl.LegoBuild()
    m.add(bl.plate(4, 4, bl.Color.GREEN), (0, 0, 0))
    m.add_step()
    m.add(bl.brick(1, 1, 1, bl.Color.RED), (14, 14, 0))
    ldr = write_model(m, tmp_path)
    with Renderer(LIB) as r:
        r.load(ldr)
        first = r.render_step(0, DEFAULT_VIEWS[0], tmp_path / "s1.png", fit=True)
        last = r.render_step(1, DEFAULT_VIEWS[0], tmp_path / "s2.png", fit=True)
        same = r.render_step(0, DEFAULT_VIEWS[0], tmp_path / "s1-whole.png")
        whole = r.render_step(1, DEFAULT_VIEWS[0], tmp_path / "s2-whole.png")

    def width(res):
        x0, _, x1, _ = res.boxes[0]
        return x1 - x0

    assert width(first) > width(last) * 1.1
    assert width(same) == pytest.approx(width(whole), rel=0.01)  # without fit: framed for the whole model


def test_one_pointer_for_parts_that_sit_together():
    from kitsmith.render.overlay import pointer_targets

    row = [(100 + 30 * i, 200 + 5 * i) for i in range(6)]  # six neighbouring bricks
    assert len(pointer_targets(row)) == 1


def test_far_apart_parts_keep_their_own_pointer():
    from kitsmith.render.overlay import pointer_targets

    pts = [(100, 100), (120, 110), (900, 600)]
    got = pointer_targets(pts)
    assert len(got) == 2 and (900, 600) in got
    assert pointer_targets([]) == []


def test_pointer_sits_on_a_real_part_of_the_group():
    from kitsmith.render.overlay import pointer_targets

    pts = [(0, 0), (40, 0), (80, 0)]
    assert pointer_targets(pts) == [(40, 0)]  # the part nearest the middle, never empty space


@needs_lib
def test_transparent_renders_have_no_backdrop(tmp_path):
    """Manual pictures sit on the page itself: corners fully clear, the part solid, grey bricks included."""
    with Renderer(LIB, transparent=True) as r:
        png = r.render_part("3001", 72, tmp_path / "3001-72.png")  # dark bluish grey, close to the old backdrop
    im = Image.open(png)
    assert im.mode == "RGBA"
    assert im.getpixel((0, 0))[3] == 0 and im.getpixel((159, 159))[3] == 0
    assert im.getpixel((80, 80))[3] == 255


def test_overlays_keep_a_clear_background(tmp_path):
    from PIL import ImageDraw

    from kitsmith.render.overlay import content_box, outline_boxes

    img = Image.new("RGBA", (400, 300), (0, 0, 0, 0))
    ImageDraw.Draw(img).rectangle([100, 120, 299, 159], fill=(220, 0, 0, 255))
    p = tmp_path / "c.png"
    img.save(p)
    assert content_box(p, margin=10) == (90, 110, 310, 170)  # found by its alpha, not by colour
    draw_pointer(p, (200, 140))
    outline_boxes(p, [(120, 125, 180, 150)])
    out = Image.open(p)
    assert out.mode == "RGBA" and out.getpixel((5, 295))[3] == 0  # still see-through after drawing


@needs_lib
def test_a_grey_cached_part_picture_is_redrawn_clear(tmp_path):
    """Older builds left part pictures with the grey backdrop in out/: a see-through build draws them again."""
    with Renderer(LIB) as r:
        png = r.render_part("3001", 4, tmp_path / "3001-4.png")
    with Renderer(LIB, transparent=True) as r:
        png = r.render_part("3001", 4, tmp_path / "3001-4.png")
    assert Image.open(png).getpixel((0, 0))[3] == 0


@needs_lib
def test_steps_come_from_the_model_not_the_loader(tmp_path):
    """three.js renumbers steps after an empty one (0, 1, 2 for the model's 0, 2, 3): the manual passes its own."""
    import bricklayer as bl

    m = bl.LegoBuild()
    m.add(bl.plate(4, 4, bl.Color.GREEN), (0, 0, 0))
    m.add_step()
    m.add_step()  # an empty step
    m.add(bl.brick(1, 1, 1, bl.Color.RED), (0, 0, bl.PLATE))
    m.add_step()
    m.add(bl.brick(1, 1, 1, bl.Color.BLUE), (1, 0, bl.PLATE))
    ldr = tmp_path / "m.ldr"
    ldr.write_text(bl.to_ldraw(m), encoding="utf-8")
    with Renderer(LIB) as r:
        r.load(ldr, steps=[0, 2, 3])
        assert r.steps == [0, 2, 3]
        assert r.render_step(3, DEFAULT_VIEWS[0], tmp_path / "s3.png").new_parts == [2]
        assert r.render_step(1, DEFAULT_VIEWS[0], tmp_path / "s1.png").new_parts == []
