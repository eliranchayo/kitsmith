from PIL import Image

from kitsmith.render.compare import side_by_side


def test_reference_and_render_side_by_side_at_one_height(tmp_path):
    ref = tmp_path / "ref.png"
    Image.new("RGB", (400, 200), (201, 26, 9)).save(ref)  # a wide red picture
    ren = tmp_path / "ren.png"
    model = Image.new("RGBA", (300, 300), (0, 0, 0, 0))  # a see-through render with a blue model in the middle
    model.paste((30, 90, 168, 255), (100, 50, 200, 250))
    model.save(ren)
    out = side_by_side(ref, ren, tmp_path / "compare.png", height=100)
    sheet = Image.open(out).convert("RGB")
    assert sheet.height == 24 * 2 + 100 + 44
    assert sheet.width == 24 * 2 + 24 + 200 + 50  # 2:1 picture and the trimmed 1:2 model, both 100 px tall
    assert sheet.getpixel((30, 60)) == (201, 26, 9)  # the reference on the left
    assert sheet.getpixel((24 + 200 + 24 + 25, 60))[2] > 150  # the model on the right


def test_the_users_picture_is_never_cropped(tmp_path):
    ref = tmp_path / "ref.png"
    pic = Image.new("RGB", (100, 100), (10, 52, 99))  # a dark sky touching every edge
    pic.paste((255, 255, 0), (40, 40, 60, 60))
    pic.save(ref)
    ren = tmp_path / "ren.png"
    Image.new("RGB", (50, 50), (120, 120, 120)).save(ren)
    sheet = Image.open(side_by_side(ref, ren, tmp_path / "c.png", height=100))
    assert sheet.getpixel((24 + 2, 24 + 2)) == (10, 52, 99)  # the sky's edge is still there, at full size
