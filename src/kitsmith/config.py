"""User config (outside every project): config.toml in the Kitsmith config dir. Holds the Brick Owl key."""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from .paths import config_dir


class Secret:
    """A string that never shows itself in repr/str/logs. Use reveal() only where the API call is made."""

    __slots__ = ("_v",)

    def __init__(self, value: str):
        self._v = value

    def reveal(self) -> str:
        return self._v

    def __repr__(self) -> str:
        return "Secret('***')"

    __str__ = __repr__

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Secret) and other._v == self._v

    def __hash__(self) -> int:
        return hash(self._v)


@dataclass
class Config:
    brickowl_key: Secret | None = None
    renderer: str = "three"
    extra: dict = field(default_factory=dict, repr=False)


def config_path() -> Path:
    return config_dir() / "config.toml"


def load_config() -> Config:
    data: dict = {}
    p = config_path()
    if p.exists():
        data = tomllib.loads(p.read_text(encoding="utf-8"))
    key = os.environ.get("KITSMITH_BRICKOWL_KEY") or data.get("brickowl_key")
    return Config(brickowl_key=Secret(str(key).strip()) if key else None,
                  renderer=str(data.get("renderer", "three")), extra=data)


def save_key(key: str) -> Path:
    """Write the key into config.toml (other settings kept). The file lives outside every project folder."""
    p = config_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    data = tomllib.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    data["brickowl_key"] = key.strip()
    lines = [f"{k} = {_toml(v)}" for k, v in data.items()]
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    try:
        os.chmod(p, 0o600)
    except OSError:
        pass
    return p


def _toml(v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int | float):
        return str(v)
    return '"' + str(v).replace("\\", "\\\\").replace('"', '\\"') + '"'
