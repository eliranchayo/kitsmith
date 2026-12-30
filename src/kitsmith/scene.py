"""A scene is a folder with `scene.py` (a `build() -> LegoBuild` function) and `kit.toml` (kit settings)."""

from __future__ import annotations

import importlib.util
import tomllib
import traceback
from dataclasses import dataclass, field
from pathlib import Path

import bricklayer as bl

from .errors import KitsmithError


class SceneError(KitsmithError):
    """The scene file could not be loaded or its build() failed."""


@dataclass(frozen=True)
class KitConfig:
    name: str
    country: str = "IL"
    mode: str = "fewest"
    bags: tuple[int, ...] = (0,)
    pinned_stores: frozenset[str] = field(default_factory=frozenset)
    excluded_stores: frozenset[str] = field(default_factory=frozenset)
    shipping: float = 25.0  # flat per-store shipping estimate, in the store currency
    abroad: bool = False  # also use stores outside `country` (third on the "can't be bought" ladder)
    size_labels: bool = False  # "2 x 4" under each part in a step's parts strip, only if the user asks for it
    condition: str | None = None  # "new" or "used" once the user chose; None = not asked yet (new is used)
    kind: str = "model"  # "model", or "mosaic" (made by `kitsmith mosaic`: the manual shows a chart per plate)

    @classmethod
    def read(cls, path: Path) -> KitConfig:
        data = tomllib.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        return cls(
            name=str(data.get("name", path.parent.name)),
            country=str(data.get("country", "IL")).upper(),
            mode=str(data.get("mode", "fewest")),
            bags=tuple(int(b) for b in data.get("bags", [0])),
            pinned_stores=frozenset(str(s) for s in data.get("pinned_stores", [])),
            excluded_stores=frozenset(str(s) for s in data.get("excluded_stores", [])),
            shipping=float(data.get("shipping", 25.0)),
            abroad=bool(data.get("abroad", False)),
            size_labels=bool(data.get("size_labels", False)),
            condition=_condition(data.get("condition")),
            kind=_kind(data.get("kind", "model")),
        )


def _kind(value: object) -> str:
    v = str(value).strip().lower()
    if v not in ("model", "mosaic"):
        raise KitsmithError(f'kit.toml: kind must be "model" or "mosaic", not {value!r}')
    return v


def _condition(value: object) -> str | None:
    if value is None:
        return None
    v = str(value).strip().lower()
    if v not in ("new", "used"):
        raise KitsmithError(f'kit.toml: condition must be "new" or "used", not {value!r}')
    return v


@dataclass
class Scene:
    dir: Path
    model: bl.LegoBuild
    kit: KitConfig

    @property
    def out(self) -> Path:
        return self.dir / "out"


def load_scene(path: Path | str) -> Scene:
    """Load a scene folder: run scene.py's build() and read kit.toml. Raises SceneError with the failing line."""
    d = Path(path)
    src = d / "scene.py"
    if not src.exists():
        raise SceneError(f"No scene.py in {d}")
    spec = importlib.util.spec_from_file_location(f"kitsmith_scene_{abs(hash(str(src)))}", src)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(module)
        build = getattr(module, "build", None)
        if build is None:
            raise SceneError(f"{src} has no build() function")
        model = build()
    except SceneError:
        raise
    except Exception as e:  # the agent's scene code: report it, don't crash
        tb = traceback.extract_tb(e.__traceback__)
        where = next((f"line {f.lineno}" for f in reversed(tb) if f.filename == str(src)), "")
        raise SceneError(f"scene.py failed {where}: {type(e).__name__}: {e}".replace("  ", " ")) from e
    if not isinstance(model, bl.LegoBuild):
        raise SceneError(f"build() must return a bricklayer.LegoBuild, got {type(model).__name__}")
    return Scene(dir=d, model=model, kit=KitConfig.read(d / "kit.toml"))
