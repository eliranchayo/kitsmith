from kitsmith.brand import logo_svg


def test_logo_is_the_brick_anvil_with_the_name_below():
    svg = logo_svg()
    assert svg.startswith('<svg class="logo" ')
    assert 'aria-label="Kitsmith"' in svg and "<title>Kitsmith</title>" in svg
    assert 'href="data:image/png;base64,' in svg  # the brick anvil picture, inlined so pages work offline
    assert svg.count("<path ") >= 4  # "kit" and "smith", each an outline under its fill


def test_logo_stays_light_enough_to_inline_on_every_page():
    assert len(logo_svg()) < 90_000  # it goes in the kit page header and on the manual cover and last page
