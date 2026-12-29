import xml.etree.ElementTree as ET

from helpers import offer
from kitsmith.bom import BomLine
from kitsmith.brickowl.fake import FakeBrickOwl
from kitsmith.carts import check_carts, write_carts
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
