"""Where Kitsmith keeps things outside the project folder."""

from __future__ import annotations

import os
from pathlib import Path

from platformdirs import user_config_dir, user_data_dir


def data_dir() -> Path:
    """Large downloads (LDraw library). Windows: %LOCALAPPDATA%\\kitsmith."""
    return Path(os.environ.get("KITSMITH_DATA") or user_data_dir("kitsmith", appauthor=False))


def config_dir() -> Path:
    """config.toml with the Brick Owl key. Never inside a project."""
    return Path(os.environ.get("KITSMITH_CONFIG") or user_config_dir("kitsmith", appauthor=False))


def cache_dir() -> Path:
    return data_dir() / "cache"
