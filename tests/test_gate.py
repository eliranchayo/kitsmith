from conftest import scene_dir
from kitsmith.cli import main
from kitsmith.gate import check
from kitsmith.scene import SceneError, load_scene


def kinds(report):
    return {p.kind for p in report.problems}


def test_bench_passes(bench_dir):
    scene = load_scene(bench_dir)
    report = check(scene.model)
    assert report.ok, report.problems
    assert scene.kit.name == "Park bench"
    assert scene.kit.country == "IL"


def test_collision_named(tmp_path):
    report = check(load_scene(scene_dir(tmp_path, "collide")).model)
    assert not report.ok
    p = next(p for p in report.problems if p.kind == "collision")
    assert any("red" in s for s in p.parts) and any("blue" in s for s in p.parts)


def test_floating_named(tmp_path):
    report = check(load_scene(scene_dir(tmp_path, "floating")).model)
    assert "floating" in kinds(report)
    assert any("hovering" in s for p in report.problems for s in p.parts)


def test_step_order_named(tmp_path):
    report = check(load_scene(scene_dir(tmp_path, "step_order")).model)
    assert "step order" in kinds(report)
    assert any("step 2: roof" in s for p in report.problems for s in p.parts)


def test_examples_build_in_step_order():
    from conftest import ROOT

    for ex in ("bench", "bus-stop", "reading-corner"):
        assert check(load_scene(ROOT / "examples" / ex).model).ok, ex


def test_oversize_rejected(tmp_path):
    report = check(load_scene(scene_dir(tmp_path, "oversize")).model)
    assert "oversize" in kinds(report)
    assert "32" in next(p.detail for p in report.problems if p.kind == "oversize")


def test_scene_exception_reported(tmp_path, capsys):
    d = scene_dir(tmp_path, "raises")
    try:
        load_scene(d)
        raise AssertionError("expected SceneError")
    except SceneError as e:
        assert "no such part: 99999" in str(e)
    assert main(["check", str(d)]) == 2
    assert "no such part: 99999" in capsys.readouterr().out


def test_invalid_scene_writes_nothing(tmp_path):
    d = scene_dir(tmp_path, "collide")
    assert main(["check", str(d)]) == 1
    assert not (d / "out").exists()


def test_check_writes_model_when_ok(bench_dir):
    assert main(["check", str(bench_dir)]) == 0
    ldr = (bench_dir / "out" / "model.ldr").read_text()
    assert ldr.count("0 STEP") == 2
