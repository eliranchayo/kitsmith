from kitsmith.brand import logo_svg


def test_logo_is_the_wide_anvil_sticker_with_the_name_inside():
    import re

    svg = logo_svg()
    assert svg.startswith('<svg class="logo" ')
    assert 'aria-label="Kitsmith"' in svg and "<title>Kitsmith</title>" in svg
    assert 'href="data:image/png;base64,' in svg  # the sticker picture, inlined so pages work offline
    assert "<path " not in svg  # the name is part of the picture, no separate letters
    w, h = (float(v) for v in re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', svg).groups())
    assert 1.6 < w / h < 2.2  # one wide sticker, not the anvil over the name


def test_logo_stays_light_enough_to_inline_on_every_page():
    assert len(logo_svg()) < 90_000  # it goes in the kit page header and on the manual cover and last page


def test_tab_icon_is_the_anvil_alone_on_a_square():
    import base64
    import io

    from PIL import Image

    from kitsmith.brand import icon_uri

    uri = icon_uri()
    assert uri.startswith("data:image/png;base64,")
    im = Image.open(io.BytesIO(base64.b64decode(uri.split(",", 1)[1])))
    assert im.size == (64, 64) and im.mode == "RGBA"
    assert im.getpixel((0, 0))[3] == 0  # see-through around the anvil, so it sits on any tab colour
