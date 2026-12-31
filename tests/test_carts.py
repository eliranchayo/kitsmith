import xml.etree.ElementTree as ET

from helpers import offer
from kitsmith.bom import BomLine
from kitsmith.brickowl.fake import FakeBrickOwl
from kitsmith.carts import buttons_html, check_carts, count_buttons, write_carts
from kitsmith.stock import stock
from kitsmith.stores import pick_stores

A = BomLine("3001", 4, "Brick 2 x 4", 2)
C = BomLine("3005", 15, "Brick 1 x 1", 6)
LEGS = BomLine("970c00", 1, "Minifig Legs", 1, bo_design="863328", contains=("3815b", "3816c", "3817c"))
WEIRD = BomLine("99999zz", 4, "Unknown", 1)


def make(tmp_path, lines, offers):
    fake = FakeBrickOwl(offers)
    p = pick_stores(lines, stock(lines, fake, "IL"), mode="fewest", home="IL", shipping=0.0)
    return fake, p, write_carts(p, fake, tmp_path / "carts")


def test_cart_xml_uses_bricklink_ids(tmp_path):
    _, _, files = make(tmp_path, [A], [offer(A, "S1", 5, 1.0)])
    items = ET.parse(files.store_files["s1"]).getroot().findall("ITEM")
    assert [(i.findtext("ITEMID"), i.findtext("COLOR"), i.findtext("MINQTY")) for i in items] == [("3001", "5", "2")]


def test_cart_files_read_back_match_bom(tmp_path):
    lines = [A, C, LEGS, WEIRD]
    offers = [offer(A, "S1", 5, 1.0), offer(C, "S1", 4, 1.0), offer(C, "S2", 4, 1.0), offer(LEGS, "S2", 1, 3.0)]
    fake, p, files = make(tmp_path, lines, offers)
    check = check_carts(lines, files)
    assert check.match, check.diff
    assert check.counted == {A.key: 2, C.key: 6, LEGS.key: 1, WEIRD.key: 1}


def test_buy_elsewhere_listed_in_check(tmp_path):
    _, _, files = make(tmp_path, [WEIRD], [])
    assert files.buy_elsewhere.exists()
    assert "99999zz" in files.buy_elsewhere.read_text()
    assert check_carts([WEIRD], files).match


def test_check_catches_a_missing_item(tmp_path):
    _, _, files = make(tmp_path, [A, C], [offer(A, "S1", 5, 1.0), offer(C, "S1", 9, 1.0)])
    f = files.store_files["s1"]
    root = ET.parse(f).getroot()
    root.remove(root.findall("ITEM")[0])
    ET.ElementTree(root).write(f)
    check = check_carts([A, C], files)
    assert not check.match and check.diff


def _forms(page):
    import html
    import json
    import re

    text = page.read_text(encoding="utf-8")
    forms = re.findall(r'<form method="post" action="([^"]+)"[^>]*><input type="hidden" name="data" value="([^"]+)">',
                       text)
    return {action: json.loads(html.unescape(data))["items"] for action, data in forms}


def test_one_add_to_cart_button_per_store(tmp_path):
    lines = [A, C]
    offers = [offer(A, "S1", 5, 1.0), offer(C, "S1", 4, 1.0), offer(C, "S2", 4, 1.0)]
    _, p, files = make(tmp_path, lines, offers)
    forms = _forms(files.page)
    assert set(forms) == {"https://s1.brickowl.com/addtocart", "https://s2.brickowl.com/addtocart"}
    for store in p.stores:
        want = sorted((lot.offer.lot_id, str(lot.qty)) for lot in p.store_lots(store))
        got = sorted((i["lot_id"], i["qty"]) for i in forms[f"https://{store}.brickowl.com/addtocart"])
        assert got == want


def test_buttons_are_checked_against_the_parts_list(tmp_path):
    lines = [A, C, WEIRD]
    _, _, files = make(tmp_path, lines, [offer(A, "S1", 5, 1.0), offer(C, "S1", 9, 1.0)])
    check = check_carts(lines, files)
    assert check.match, check.diff
    six, five = "&quot;qty&quot;: &quot;6&quot;", "&quot;qty&quot;: &quot;5&quot;"
    files.page.write_text(files.page.read_text(encoding="utf-8").replace(six, five), encoding="utf-8")  # one too few
    assert not check_carts(lines, files).match


def test_store_without_lot_ids_falls_back_to_the_wanted_list(tmp_path):
    from dataclasses import replace

    o = replace(offer(A, "S1", 5, 1.0), lot_id="", store_url="")
    _, _, files = make(tmp_path, [A], [o])
    text = files.page.read_text(encoding="utf-8")
    assert "<form" not in text and "wanted-s1.xml" in text
    assert check_carts([A], files).match


def test_buttons_are_kept_as_data_for_the_kit_page(tmp_path):
    lines = [A, C]
    offers = [offer(A, "S1", 5, 1.0), offer(C, "S1", 4, 1.0), offer(C, "S2", 4, 0.5)]
    _, p, files = make(tmp_path, lines, offers)
    assert {b.store for b in files.buttons} == {p.store_name(s) for s in p.stores}
    assert sum(b.parts for b in files.buttons) == 8
    for b in files.buttons:
        assert b.cost == sum(lot.qty * lot.offer.price for s in p.stores if p.store_name(s) == b.store
                             for lot in p.store_lots(s))
        assert b.currency == "ILS" and b.action.endswith("/addtocart")
    page = tmp_path / "kit.html"
    page.write_text(buttons_html(files), encoding="utf-8")  # the kit page reuses the same forms
    assert count_buttons(page) == count_buttons(files.page)


def test_button_only_posts_to_a_brick_owl_store(tmp_path):
    """A store address from the API that isn't https://<store>.brickowl.com gets the wanted list, not a button."""
    from dataclasses import replace

    for bad in ("https://evil.test/", "http://s1.brickowl.com", "https://brickowl.com.evil.example",
                "javascript:alert(1)//.brickowl.com"):
        o = replace(offer(A, "S1", 5, 1.0), store_url=bad)
        _, _, files = make(tmp_path, [A], [o])
        text = files.page.read_text(encoding="utf-8")
        assert "<form" not in text and "wanted-s1.xml" in text, bad
