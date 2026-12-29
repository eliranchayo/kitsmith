from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
BAD = ROOT / "tests" / "fixtures" / "bad_scenes"


@pytest.fixture
def bench_dir(tmp_path):
    """A copy of examples/bench in tmp, so tests never write into the repo."""
    import shutil

    d = tmp_path / "bench"
    shutil.copytree(ROOT / "examples" / "bench", d, ignore=shutil.ignore_patterns("out", "__pycache__"))
    return d


def scene_dir(tmp_path: Path, bad: str) -> Path:
    d = tmp_path / bad
    d.mkdir()
    (d / "scene.py").write_text((BAD / f"{bad}.py").read_text())
    (d / "kit.toml").write_text('name = "bad"\n')
    return d
