import pytest
from PIL import Image

from kitsmith.bom import bom
from kitsmith.errors import KitsmithError
from kitsmith.gate import check
from kitsmith.mosaic import TILE, image_to_grid, mosaic_model, read_grid, write_mosaic_scene
from kitsmith.scene import load_scene

RED, WHITE, BLACK = 4, 15, 0


def heart() -> Image.Image:
    """16 x 16 pixel art: a red heart on white."""
    rows = ["................", "..XXX......XXX..", ".XXXXX....XXXXX.", "XXXXXXX..XXXXXXX", "XXXXXXXXXXXXXXXX",
            "XXXXXXXXXXXXXXXX", ".XXXXXXXXXXXXXX.", "..XXXXXXXXXXXX..", "...XXXXXXXXXX...", "....XXXXXXXX....",
            ".....XXXXXX.....", "......XXXX......", ".......XX.......", "................", "................",
            "................"]
    im = Image.new("RGB", (16, 16))
    im.putdata([(201, 26, 9) if ch == "X" else (255, 255, 255) for row in rows for ch in row])
    return im


def test_pixel_art_maps_pixel_for_stud():
    grid = image_to_grid(heart(), width=16)
    assert len(grid) == 16 and all(len(r) == 16 for r in grid)
    assert grid[0] == [WHITE] * 16  # top row of the picture = first row of the grid
    assert grid[4] == [RED] * 16
    assert {c for r in grid for c in r} == {RED, WHITE}


def test_a_big_picture_is_scaled_down_pixel_art_stays_sharp():
    big = heart().resize((160, 160), Image.NEAREST)  # pixel art saved 10x bigger
    assert image_to_grid(big, width=16) == image_to_grid(heart(), width=16)


def test_height_follows_the_picture_in_whole_plates():
    wide = Image.new("RGB", (300, 200), (255, 255, 255))
    grid = image_to_grid(wide, width=32)
    assert len(grid[0]) == 32 and len(grid) == 16  # 32 x 21.3 rounds to one row of 16 x 16 plates
    tall = Image.new("RGB", (200, 300), (255, 255, 255))
    assert len(image_to_grid(tall, width=32)) == 48


def test_colours_are_capped():
    ramp = Image.new("RGB", (64, 64))
    ramp.putdata([(x * 4, y * 4, 128) for y in range(64) for x in range(64)])
    grid = image_to_grid(ramp, width=32, colours=5)
    assert 2 <= len({c for r in grid for c in r}) <= 5


def test_width_must_be_whole_plates():
    with pytest.raises(KitsmithError, match="16"):
        image_to_grid(heart(), width=20)


def test_model_is_plates_then_four_rows_a_step():
    grid = [[RED] * 32 for _ in range(16)]
    m = mosaic_model(grid)
    assert len(m.steps) == 1 + 2 * 4  # the base plates, then each plate in four steps of four rows
    assert len(m.steps[0]) == 2 and all(len(s) == 64 for s in m.steps[1:])
    lines, _ = bom(m)
    assert {(x.ldraw_id, x.qty) for x in lines} == {("91405", 2), (TILE, 512)}
    assert check(m).ok


def test_grid_reads_back_from_the_model():
    grid = image_to_grid(heart(), width=16)
    assert read_grid(mosaic_model(grid)) == grid


def test_write_scene_folder_loads_as_a_mosaic_kit(tmp_path):
    pic = tmp_path / "heart.png"
    heart().save(pic)
    d = write_mosaic_scene(pic, tmp_path / "heart-kit", name="Heart", width=16)
    scene = load_scene(d)
    assert scene.kit.kind == "mosaic" and scene.kit.name == "Heart"
    assert read_grid(scene.model) == image_to_grid(heart(), width=16)
    assert (d / "picture.png").exists() and (d / "mosaic.json").exists()


def test_write_scene_keeps_an_existing_folder(tmp_path):
    pic = tmp_path / "heart.png"
    heart().save(pic)
    d = write_mosaic_scene(pic, tmp_path / "k", name="Heart", width=16)
    with pytest.raises(KitsmithError, match="already"):
        write_mosaic_scene(pic, d, name="Heart", width=16)


def test_cli_makes_a_mosaic_folder(tmp_path, capsys):
    from kitsmith.cli import main

    pic = tmp_path / "heart.png"
    heart().save(pic)
    assert main(["mosaic", str(pic), str(tmp_path / "m"), "--width", "16", "--name", "Heart", "--no-stock"]) == 0
    assert "16 x 16 studs" in capsys.readouterr().out


def test_a_big_mosaic_passes_the_gate_as_a_mosaic():
    import bricklayer as bl

    m = mosaic_model([[RED] * 48 for _ in range(16)])
    report = check(m)  # only 16 x 16 plates and 1 x 1 tiles: the mosaic rules apply
    assert report.ok and report.warnings == []  # plates lying side by side are not "loose groups" here
    m.add(bl.brick(1, 1, 1, bl.Color.RED), (60, 0, 0))  # anything else: a model again, and 61 studs is too big
    assert not check(m).ok


def test_scene_check_uses_the_mosaic_rules(tmp_path):
    from kitsmith.cli import main

    big = Image.new("RGB", (48, 16), (201, 26, 9))
    big.save(tmp_path / "wide.png")
    d = write_mosaic_scene(tmp_path / "wide.png", tmp_path / "wide", name="Wide", width=48)
    assert main(["check", str(d)]) == 0


@pytest.mark.render
def test_design_preview_of_a_mosaic_faces_the_picture(tmp_path):
    from kitsmith.ldraw_lib import find_ldraw_library
    from kitsmith.tools import preview

    if find_ldraw_library() is None:
        pytest.skip("LDraw library missing: run `kitsmith setup`")
    heart().save(tmp_path / "heart.png")
    scene = load_scene(write_mosaic_scene(tmp_path / "heart.png", tmp_path / "k", name="Heart", width=16))
    pv = preview(scene)
    assert [p.stem for p in pv.images] == ["mosaic"]  # one picture, from the front and above


@pytest.mark.render
def test_preview_puts_the_picture_next_to_the_model(tmp_path):
    from kitsmith.ldraw_lib import find_ldraw_library
    from kitsmith.tools import preview

    if find_ldraw_library() is None:
        pytest.skip("LDraw library missing: run `kitsmith setup`")
    heart().save(tmp_path / "heart.png")
    scene = load_scene(write_mosaic_scene(tmp_path / "heart.png", tmp_path / "k", name="Heart", width=16))
    pv = preview(scene)  # a mosaic compares with its own picture.png
    assert pv.compare is not None and pv.compare.name == "compare.png" and pv.compare.exists()
    other = tmp_path / "other.png"
    heart().save(other)
    assert preview(scene, reference=other).compare == pv.compare


def _stock(*lots: tuple[str, int, int]):
    """A fake Brick Owl with one Israeli store holding (ldraw part, ldraw colour, qty) lots."""
    from kitsmith.brickowl.client import Offer
    from kitsmith.brickowl.fake import FakeBrickOwl

    f = FakeBrickOwl([])
    offers = []
    for i, (part, colour, qty) in enumerate(lots):
        design, bo = f.design_for(part), f.colour_for(colour)
        assert design and bo
        offers.append(Offer(f"{design}-{bo}", design, bo, "s1", "Store One", "IL", 0.1, qty, "new", "ILS",
                            lot_id=str(1000 + i), store_url="https://s1.example"))
    return FakeBrickOwl(offers)


def test_stock_picks_the_piece_the_stores_have_in_every_colour():
    from kitsmith.mosaic import plan_mosaic

    client = _stock(("3070b", WHITE, 500), ("6141", WHITE, 500), ("6141", RED, 500))  # no red square tiles
    plan = plan_mosaic(heart(), width=16, client=client, country="IL")
    assert plan.piece == "6141"  # round 1 x 1 plates: both colours in stock
    assert {c for r in plan.grid for c in r} == {RED, WHITE} and plan.short == {}


def test_a_colour_the_stores_lack_becomes_the_nearest_one_they_have():
    from kitsmith.mosaic import plan_mosaic

    client = _stock(("3070b", WHITE, 500), ("3070b", RED, 5), ("3070b", 320, 500))  # 5 red, plenty of dark red
    plan = plan_mosaic(heart(), width=16, piece="square", client=client, country="IL")
    assert {c for r in plan.grid for c in r} == {320, WHITE}  # the heart turns dark red
    assert plan.swapped == {RED: 320}


def test_without_a_client_the_palette_is_the_common_one():
    from kitsmith.mosaic import plan_mosaic

    plan = plan_mosaic(heart(), width=16)
    assert plan.piece == "3070b" and plan.swapped == {} and {c for r in plan.grid for c in r} == {RED, WHITE}


def test_a_round_plate_mosaic_reads_back_and_passes_the_gate():
    grid = image_to_grid(heart(), width=16)
    m = mosaic_model(grid, piece="6141")
    assert read_grid(m) == grid and check(m).ok
    lines, _ = bom(m)
    assert {x.ldraw_id for x in lines} == {"91405", "6141"}


def test_thin_lines_do_not_blend_into_a_colour_the_picture_lacks():
    from PIL import ImageDraw

    from kitsmith.mosaic import image_to_grid

    def solid(rgb):
        return image_to_grid(Image.new("RGB", (160, 160), rgb), width=16)[0][0]

    red, orange, black = (210, 25, 30), (252, 180, 0), (20, 20, 20)
    pic = Image.new("RGB", (320, 320), red)
    d = ImageDraw.Draw(pic)
    d.rectangle((0, 160, 320, 320), fill=orange)
    for x in range(7, 320, 23):  # black lines 4 px wide: a cell is 20 px, so most cells straddle a line
        d.rectangle((x, 0, x + 3, 320), fill=black)
    grid = image_to_grid(pic, width=32, colours=5)
    assert {c for row in grid for c in row} <= {solid(red), solid(orange), solid(black)}
