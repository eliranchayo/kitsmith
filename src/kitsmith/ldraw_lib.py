"""The LDraw parts library (CC BY 4.0, library.ldraw.org), downloaded once into the data dir."""

from __future__ import annotations

import os
import shutil
import urllib.request
import zipfile
from pathlib import Path

from .errors import KitsmithError
from .paths import data_dir

LDRAW_URL = "https://library.ldraw.org/library/updates/complete.zip"
# Cloudflare in front of library.ldraw.org answers Python's default user agent with 403 (CI, 28.12.26)
USER_AGENT = "kitsmith/0.1.0 (LEGO kit builder; LDraw library download)"


def _ok(d: Path) -> bool:
    return (d / "parts" / "3001.dat").exists() and (d / "LDConfig.ldr").exists()


def find_ldraw_library() -> Path | None:
    for d in (os.environ.get("KITSMITH_LDRAW"), data_dir() / "ldraw"):
        if d and _ok(Path(d)):
            return Path(d)
    return None


def ensure_ldraw_library(progress=print) -> Path:
    found = find_ldraw_library()
    if found:
        return found
    target = data_dir()
    target.mkdir(parents=True, exist_ok=True)
    z = target / "complete.zip"
    progress(f"Downloading the LDraw parts library (about 140 MB) to {target} ...")
    try:
        req = urllib.request.Request(LDRAW_URL, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=120) as r, z.open("wb") as f:
            shutil.copyfileobj(r, f)
        with zipfile.ZipFile(z) as zf:
            zf.extractall(target)  # the zip holds a top-level ldraw/ folder
    except Exception as e:
        raise KitsmithError(f"Could not download the LDraw library from {LDRAW_URL}: {e}") from e
    finally:
        z.unlink(missing_ok=True)
    if not _ok(target / "ldraw"):
        raise KitsmithError(f"LDraw library download looks incomplete in {target / 'ldraw'}")
    return target / "ldraw"
