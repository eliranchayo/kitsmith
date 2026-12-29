"""Pack an .ldr and every part/primitive it references into one MPD text for three.js LDrawLoader.

Spike 1 (28.12.26): embedded `0 FILE` names must be the loader's own lookup keys, and the main model must not
start with a `0 FILE` line.
"""

from __future__ import annotations

from pathlib import Path


def loader_key(name: str) -> str:
    """The key three.js LDrawLoader looks a sub-file up by: s/ -> parts/s/, 48/ -> p/48/, lower case."""
    k = name.strip().replace("\\", "/").lower()
    if k.startswith("s/"):
        return "parts/" + k
    if k.startswith("48/"):
        return "p/" + k
    return k


def _refs(text: str) -> list[str]:
    out = []
    for line in text.splitlines():
        f = line.split()
        if len(f) >= 15 and f[0] == "1":
            out.append(" ".join(f[14:]))
    return out


def _find(lib: Path, name: str) -> Path | None:
    rel = name.strip().replace("\\", "/").lower()
    for d in ("parts", "p", "models", "p/48", "p/8"):
        p = lib / d / rel
        if p.exists():
            return p
    return None


def pack_ldr(ldr: Path, lib: Path) -> tuple[str, list[str]]:
    """(packed text, missing file names)."""
    main = ldr.read_text(encoding="utf-8", errors="replace")
    blocks: dict[str, str] = {}
    missing: set[str] = set()
    # sub-models the file defines itself (BrickLayer writes minifigs and sub-builds as 0 FILE blocks)
    own = {loader_key(line.split(None, 2)[2]) for line in main.splitlines()
           if line.startswith("0 FILE ") and len(line.split(None, 2)) == 3}
    todo = _refs(main)
    while todo:
        name = todo.pop()
        key = loader_key(name)
        if key in blocks or key in missing or key in own:
            continue
        p = _find(lib, name)
        if p is None:
            missing.add(key)
            continue
        txt = p.read_text(encoding="utf-8", errors="replace")
        blocks[key] = txt
        todo.extend(_refs(txt))
    parts = [main.rstrip() + "\n"] + [f"0 FILE {k}\n{t.rstrip()}\n" for k, t in blocks.items()]
    return "\n".join(parts), sorted(missing)
