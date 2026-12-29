import bricklayer as bl

from kitsmith.bom import bom, read_bom_csv, write_bom_csv
from kitsmith.scene import load_scene

LOOSE_MINIFIG = {"3815b", "3816c", "3817c", "973", "3818", "3819", "3820", "3626bp01"}


def lines_by_id(lines):
    return {(x.ldraw_id, x.ldraw_color): x for x in lines}


def test_bench_bom(bench_dir):
    lines, notices = bom(load_scene(bench_dir).model)
    got = {(x.ldraw_id, x.ldraw_color, x.qty) for x in lines}
    assert got == {("41539", 2, 1), ("3005", 70, 2), ("3710", 70, 1), ("3062b", 0, 2), ("3062b", 47, 1)}
    assert notices == []
    assert all(x.name for x in lines)


def test_bom_total_equals_brick_count(bench_dir):
    model = load_scene(bench_dir).model
    lines, _ = bom(model)
    assert sum(x.part_count for x in lines) == model.brick_count


def figure_model(leg_color=bl.Color.BLUE, hips_color=None):
    m = bl.LegoBuild()
    m.add(bl.minifig(leg_color=leg_color, hips_color=hips_color, torso_color=bl.Color.RED), (0, 0, 0))
    return m


def test_minifig_parts_in_bom():
    m = figure_model()
    lines, _ = bom(m)
    covered = {c for x in lines for c in (x.contains or (x.ldraw_id,))}
    assert LOOSE_MINIFIG <= covered
    assert sum(x.part_count for x in lines) == m.brick_count


def test_minifig_rolled_up_to_sold_lots():
    lines, notices = bom(figure_model())
    by = lines_by_id(lines)
    legs = by[("970c00", 1)]  # LDraw colour 1 = Blue
    assert legs.qty == 1 and legs.bo_design == "863328"
    assert set(legs.contains) == {"3815b", "3816c", "3817c"}
    assert not any(x.ldraw_id in {"3815b", "3816c", "3817c"} for x in lines)
    # red torso with red arms and yellow hands: one assembled torso, like the stores sell it
    assert by[("973c002", 4)].contains == ("973", "3818", "3819", "3820", "3820")
    assert ("973", 4) not in by and not notices


def test_rollup_keeps_loose_parts_when_colours_differ():
    lines, notices = bom(figure_model(leg_color=bl.Color.BLUE, hips_color=bl.Color.BLACK))
    ids = {x.ldraw_id for x in lines}
    assert "970c00" not in ids
    assert {"3815b", "3816c", "3817c"} <= ids
    assert any("3815b" in n.what for n in notices)


def test_bom_csv_round_trip(tmp_path):
    lines, _ = bom(figure_model())
    p = tmp_path / "bom.csv"
    write_bom_csv(lines, p)
    assert read_bom_csv(p) == lines


def _figure_scene(*figs):
    import bricklayer as bl

    m = bl.LegoBuild()
    m.add(bl.plate(8, 8, bl.Color.GREEN), (0, 0, 0))
    for k, f in enumerate(figs):
        m.add(f, (k * 3, 2, bl.PLATE))
    return m


def test_torso_rolled_up_to_the_assembly_stores_sell():
    import bricklayer as bl

    lines, notices = bom(_figure_scene(bl.minifig(torso_color=bl.Color.RED)))  # red arms, yellow hands
    torso = [x for x in lines if x.ldraw_id == "973c002"]
    assert len(torso) == 1 and torso[0].ldraw_color == 4 and torso[0].bo_design and torso[0].qty == 1
    assert not any(x.ldraw_id in ("973", "3818", "3819", "3820") for x in lines)
    assert sum(x.part_count for x in lines) == 1 + 9  # base plate + all 9 minifig parts, nothing lost
    assert not notices


def test_torso_pairs_each_figure_with_its_own_arms():
    import bricklayer as bl

    a = bl.minifig(torso_color=bl.Color.WHITE, arm_color=bl.Color.RED)  # red arms: sold as 973c002
    b = bl.minifig(torso_color=bl.Color.RED, arm_color=bl.Color.DARK_GREEN)  # no assembly: stays loose
    lines, notices = bom(_figure_scene(a, b))
    assert [(x.ldraw_id, x.ldraw_color) for x in lines if x.ldraw_id == "973c002"] == [("973c002", 15)]
    loose = {(x.ldraw_id, x.ldraw_color): x.qty for x in lines if x.ldraw_id in ("973", "3818", "3819", "3820")}
    assert loose == {("973", 4): 1, ("3818", 288): 1, ("3819", 288): 1, ("3820", 14): 2}
    assert any("stays a loose part" in n.what for n in notices)
