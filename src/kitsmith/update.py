"""Tell people a newer Kitsmith is out, while they use it.

At most once a day Kitsmith asks GitHub for the latest release (one request, nothing about the user is sent) and
remembers the answer in the data folder. When it is newer than the running version, the CLI prints one line after
the command and every MCP reply carries it as `update_available`, so the agent can pass it on. Set
KITSMITH_NO_UPDATE_CHECK=1 to turn it off. Any failure (offline, rate limit) means no notice, never an error.
"""

from __future__ import annotations

import json
import os
import time
import urllib.request
from collections.abc import Callable
from pathlib import Path

LATEST_URL = "https://api.github.com/repos/eliranchayo/kitsmith/releases/latest"
UPDATE_COMMAND = "uv tool install --python 3.12 --reinstall git+https://github.com/eliranchayo/kitsmith"
DAY = 24 * 3600


def _fetch_latest() -> str | None:
    from . import __version__

    req = urllib.request.Request(LATEST_URL, headers={"User-Agent": f"kitsmith/{__version__} (update check)",
                                                      "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=3) as r:
        return json.load(r).get("tag_name")


def _cache_path() -> Path:
    from .paths import data_dir

    return data_dir() / "update-check.json"


def _parse(version: str) -> tuple[int, ...]:
    return tuple(int(p) for p in version.strip().lstrip("v").split(".") if p.isdigit())


def update_notice(current: str, *, fetch: Callable[[], str | None] = _fetch_latest, cache: Path | None = None,
                  now: float | None = None, enabled: bool | None = None) -> str | None:
    """One line about a newer release, or None (up to date, turned off, or GitHub can't be reached)."""
    if enabled is None:
        enabled = not os.environ.get("KITSMITH_NO_UPDATE_CHECK")
    if not enabled:
        return None
    path = cache or _cache_path()
    now = time.time() if now is None else now
    latest = None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if now - float(data.get("checked", 0)) < DAY:
            latest = data.get("latest")
        else:
            data = None
    except (OSError, ValueError):
        data = None
    if data is None:
        try:
            latest = fetch()
        except Exception:  # noqa: BLE001 - offline, rate limited, bad JSON: no notice
            return None
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps({"checked": now, "latest": latest}), encoding="utf-8")
        except OSError:
            pass
    if not latest or _parse(latest) <= _parse(current):
        return None
    return (f"Kitsmith {latest.lstrip('v')} is out (you have {current}). To update: {UPDATE_COMMAND}, "
            f"then open a new chat. What's new: https://github.com/eliranchayo/kitsmith/releases")
