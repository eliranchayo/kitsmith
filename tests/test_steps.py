import bricklayer as bl

from helpers import logo
from kitsmith.gate import check
from kitsmith.manual.steps import split_steps
from kitsmith.scene import load_scene


def hanging():
    """Step 2 holds a brick that only hangs from a cap plate placed above it (sorted later, by height)."""
    m = bl.LegoBuild()
    m.add(bl.plate(8, 8, bl.Color.GREEN), (0, 0, 0))
    for z in range(3):
        m.add(bl.brick(1, 1, 1, bl.Color.WHITE), (0, 0, bl.PLATE + z))
    m.add_step()
    for x in range(5):
        m.add(bl.brick(1, 1, 1, bl.Color.RED), (x + 1, 6, bl.PLATE))
    m.add(bl.brick(1, 1, 1, bl.Color.BLUE), (1, 0, bl.PLATE + 2), name="hang")  # 6th by height: floats alone
    m.add(bl.plate(2, 1, bl.Color.BLUE), (0, 0, bl.PLATE + 3), name="cap")
    m.add(bl.plate(1, 1, bl.Color.YELLOW), (0, 0, bl.PLATE * 2 + 3))
    m.add(bl.plate(1, 1, bl.Color.YELLOW), (1, 0, bl.PLATE * 2 + 3))
    return m


def test_big_step_split_into_small_buildable_steps():
    m = logo()
    assert check(m).ok
    s, bags = split_steps(m, (0, 2))
    assert len(s.steps) >= 1 + 5 + 1
    assert all(len(g) <= 6 for g in s.steps)
    assert check(s).ok
    assert sorted(map(id, s.placements)) == sorted(map(id, m.placements))
    assert bags == (0, len(s.steps) - 1)


def test_lower_layer_first():
    s, _ = split_steps(logo(), (0,))
    zs = [p.pose.translation.z for g in s.steps[1:-1] for p in g]
    assert zs == sorted(zs)


def test_small_steps_untouched(bench_dir):
    m = load_scene(bench_dir).model
    s, bags = split_steps(m, (0, 2))
    assert [list(map(id, g)) for g in s.steps] == [list(map(id, g)) for g in m.steps]
    assert bags == (0, 2)


def test_empty_steps_at_the_end_are_dropped():
    m = logo()
    m.add_step()
    m.add_step()
    s, _ = split_steps(m, (0,))
    assert all(s.steps) and len(s.steps) == len(split_steps(logo(), (0,))[0].steps)


def test_empty_steps_are_dropped_even_when_no_step_needs_splitting(bench_dir):
    m = load_scene(bench_dir).model
    n = len(m.steps)
    m.add_step()
    m.add_step()
    s, bags = split_steps(m, (0, 2, n))  # a bag that starts on an empty step starts with the next real one
    assert len(s.steps) == n and all(s.steps)
    assert bags == (0, 2, n)


def test_an_empty_step_in_the_middle_is_dropped_and_bags_follow():
    m = bl.LegoBuild()
    m.add(bl.plate(4, 4, bl.Color.GREEN), (0, 0, 0))
    m.add_step()
    m.add_step()  # empty: the agent called add_step twice
    m.add(bl.brick(1, 1, 1, bl.Color.RED), (0, 0, bl.PLATE))
    s, bags = split_steps(m, (0, 2))
    assert [len(g) for g in s.steps] == [1, 1]
    assert bags == (0, 1)


def test_part_that_cannot_stand_alone_waits_for_its_support():
    m = hanging()
    assert check(m).ok
    s, _ = split_steps(m, (0,))
    assert check(s).ok
    step_of = {id(p): k for k, g in enumerate(s.steps) for p in g}
    assert step_of[id(m.names["hang"])] >= step_of[id(m.names["cap"])]
    assert all(len(g) <= 6 for g in s.steps)


def test_hanging_part_far_from_its_support_does_not_freeze_the_step():
    """A brick hanging under a cap plate sorts 11 parts before the cap: the rest of the step still splits."""
    m = bl.LegoBuild()
    m.add(bl.plate(8, 8, bl.Color.GREEN), (0, 0, 0))
    for z in range(3):
        m.add(bl.brick(1, 1, 1, bl.Color.WHITE), (0, 0, bl.PLATE + z))
    m.add_step()
    for z in range(3):  # three layers of 10 on the far side, the top one level with the hanging brick
        for x in range(5):
            for y in (4, 5):
                m.add(bl.brick(1, 1, 1, bl.Color.RED), (x, y, bl.PLATE + z))
    m.add(bl.brick(1, 1, 1, bl.Color.BLUE), (1, 0, bl.PLATE + 2), name="hang")
    m.add(bl.plate(2, 1, bl.Color.BLUE), (0, 0, bl.PLATE + 3), name="cap")
    assert check(m).ok
    s, _ = split_steps(m, (0,))
    assert check(s).ok
    assert all(len(g) <= 6 for g in s.steps), [len(g) for g in s.steps]
