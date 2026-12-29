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
    # torso stays loose for now, and says so
    assert ("973", 4) in by
    assert any("973" in n.what for n in notices)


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
