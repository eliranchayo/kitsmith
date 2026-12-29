import bricklayer as bl

from helpers import offer
from kitsmith.bom import BomLine, bom
from kitsmith.brickowl.fake import FakeBrickOwl
from kitsmith.gate import check
from kitsmith.stock import stock
from kitsmith.swaps import auto_swaps, visible_swaps


def wall_model():
    """8x8 plate, a 2x4 red brick hidden under a 4x4 cap of plates, a visible 1x1 blue brick."""
    m = bl.LegoBuild()
    m.add(bl.plate(8, 8, bl.Color.GREEN), (0, 0, 0), name="base")
    m.add_step()
    m.add(bl.brick(4, 2, 1, bl.Color.RED), (1, 1, bl.PLATE), name="core")
    m.add(bl.brick(1, 1, 1, bl.Color.BLUE), (6, 6, bl.PLATE), name="post")
    return m


def lines_of(m):
    return {x.key: x for x in bom(m)[0]}


def test_hidden_brick_recoloured_with_notice():
    m = wall_model()
    lines = lines_of(m)
    core = lines[("3001", 4)]
    black = BomLine("3001", 0, "Brick 2 x 4", 1)
    fake = FakeBrickOwl([offer(black, "A", 10, 1.0)] + [offer(x, "A", 10, 1.0) for x in lines.values() if x != core])
    report = stock(list(lines.values()), fake, "IL")
    new, notices = auto_swaps(m, report, fake, hidden={1})
    assert ("3001", 0) in lines_of(new) and ("3001", 4) not in lines_of(new)
    assert check(new).ok
    assert len(notices) == 1 and "core" in notices[0].where and "hidden" in notices[0].why


def test_visible_part_never_auto_swapped():
    m = wall_model()
    lines = lines_of(m)
    post = lines[("3005", 1)]
    other = BomLine("3005", 4, "Brick 1 x 1", 1)
    fake = FakeBrickOwl([offer(other, "A", 10, 1.0)] + [offer(x, "A", 10, 1.0) for x in lines.values() if x != post])
    report = stock(list(lines.values()), fake, "IL")
    new, notices = auto_swaps(m, report, fake, hidden=set())
    assert lines_of(new) == lines and notices == []
    qs = visible_swaps(stock(list(lines_of(new).values()), fake, "IL"), fake)
    assert len(qs) == 1 and qs[0].line == post and "Red" in qs[0].options[0]


def test_split_keeps_colour_and_passes_gate():
    m = wall_model()
    lines = lines_of(m)
    core = lines[("3001", 4)]
    half = BomLine("3003", 4, "Brick 2 x 2", 2)
    fake = FakeBrickOwl([offer(half, "A", 10, 0.5)] + [offer(x, "A", 10, 1.0) for x in lines.values() if x != core])
    report = stock(list(lines.values()), fake, "IL")
    new, notices = auto_swaps(m, report, fake, hidden=set())  # visible: split is still allowed (same colour)
    after = lines_of(new)
    assert after[("3003", 4)].qty == 2 and ("3001", 4) not in after
    assert check(new).ok
    assert [len(s) for s in new.steps] == [1, 3]  # the halves stay in the core's step
    assert "split" in notices[0].what


def test_split_two_copies_in_order():
    m = bl.LegoBuild()
    m.add(bl.plate(8, 8, bl.Color.GREEN), (0, 0, 0), name="base")
    m.add_step()
    m.add(bl.brick(4, 2, 1, bl.Color.RED), (0, 0, bl.PLATE), name="a")
    m.add(bl.brick(1, 1, 1, bl.Color.BLUE), (6, 6, bl.PLATE), name="mid")
    m.add(bl.brick(4, 2, 1, bl.Color.RED), (0, 4, bl.PLATE), name="b")
    lines = lines_of(m)
    half = BomLine("3003", 4, "Brick 2 x 2", 4)
    fake = FakeBrickOwl([offer(half, "A", 10, 0.5)] + [offer(x, "A", 10, 1.0) for k, x in lines.items()
                                                        if k != ("3001", 4)])
    new, notices = auto_swaps(m, stock(list(lines.values()), fake, "IL"), fake, hidden=set())
    assert check(new).ok
    assert [new.name_of(p) for p in new.placements] == ["base", "a_1", "a_2", "mid", "b_1", "b_2"]


def test_question_offers_abroad_after_redesign():
    line = BomLine("3001", 4, "Brick 2 x 4", 3)
    fake = FakeBrickOwl([offer(line, "Away", 10, 0.5, country="DE")])
    (q,) = visible_swaps(stock([line], fake, "IL"), fake)
    text = q.question
    assert "can't be bought in IL" in text
    assert text.index("redesign") < text.index("abroad (DE 10") < text.index("buy it elsewhere")
