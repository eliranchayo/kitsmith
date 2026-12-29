"""One-off live lookup, part 2: the 88 plain minifig torso assemblies (BrickLink 973c000 ... 973c0xx).

Brick Owl item lookups are not open to every key, but stock replies are, and each lot links to the item's
page; the link carries the item name ("...-plain-torso-with-red-arms-and-yellow-hands-..."). This script asks
for stock of every assembly, keeps those names and the stock per torso colour, and saves it all.

    uv run python scripts/torso_designs.py IL

Read-only, about 180 calls (1-2 minutes). Uses the key saved by `kitsmith setup`; never prints it.
"""

from __future__ import annotations

import gzip
import json
import re
import sys
from collections import defaultdict
from importlib import resources

from kitsmith.brickowl.client import HttpBrickOwl
from kitsmith.config import load_config
from kitsmith.errors import KitsmithError
from kitsmith.paths import data_dir


def bl_torso_designs() -> dict[str, str]:
    """BrickLink id -> Brick Owl design, for the plain torso assemblies in the shipped id list."""
    raw = json.loads(gzip.decompress(resources.files("kitsmith.data").joinpath("bo_idlist_bl.json.gz").read_bytes()))
    out = {}
    for boid, ids in raw.items():
        for i in ids if isinstance(ids, list) else [ids]:
            if re.fullmatch(r"973c\d{3}", str(i)):
                out[str(i)] = boid.partition("-")[0]
    return dict(sorted(out.items()))


def slug_name(url: str) -> str:
    """'https://x.brickowl.com/store/lego-plain-torso-with-red-arms-973-1234' -> 'plain torso with red arms 973'."""
    tail = url.rstrip("/").rsplit("/", 1)[-1]
    tail = re.sub(r"^lego-", "", tail)
    tail = re.sub(r"-\d+$", "", tail)  # the trailing Brick Owl id
    return tail.replace("-", " ")


def main(country: str = "IL") -> None:
    cfg = load_config()
    if cfg.brickowl_key is None:
        sys.exit("No Brick Owl key yet. Run: kitsmith setup")
    bo = HttpBrickOwl(cfg)
    designs = bl_torso_designs()
    print(f"{len(designs)} plain torso assemblies in the id list; asking Brick Owl for stock...")
    out: dict = {"country": country, "designs": {}, "errors": []}
    for k, (bl_id, design) in enumerate(designs.items(), 1):
        row: dict = {"design": design, "names": set(), "colours": defaultdict(lambda: {
            "ldraw_colour": None, "home_stores": set(), "home_qty": 0, "world_qty": 0})}
        for scope in ("local", "world"):
            params: dict[str, object] = {"boid": design, "country": country, "limit": 300}
            if scope == "local":
                params["store_country"] = country
            try:
                raw = bo._get("catalog/availability", f"avail_{design}_{country}_{scope}", None, **params)
            except KitsmithError as e:
                out["errors"].append(f"{bl_id} {scope}: {e}")
                continue
            lots = list(raw.values()) if isinstance(raw, dict) else list(raw or [])  # type: ignore[arg-type]
            for lot in lots:
                if not isinstance(lot, dict) or not lot.get("open"):
                    continue
                if lot.get("url"):
                    row["names"].add(slug_name(str(lot["url"])))
                colour = str(lot.get("boid", "")).partition("-")[2]
                c = row["colours"][colour]
                c["ldraw_colour"] = bo.ldraw_colour_for(colour)
                qty = int(float(lot.get("qty") or 0))
                if scope == "world":
                    c["world_qty"] += qty
                if str(lot.get("country", "")).upper() == country.upper() and scope == "local":
                    c["home_stores"].add(str(lot.get("store_name", "")))
                    c["home_qty"] += qty
        out["designs"][bl_id] = {
            "design": design, "names": sorted(row["names"])[:3],
            "colours": {col: {**v, "home_stores": len(v["home_stores"])} for col, v in row["colours"].items()}}
        if k % 10 == 0:
            print(f"  {k}/{len(designs)}")

    path = data_dir() / "torso_designs.json"
    path.write_text(json.dumps(out, indent=1), encoding="utf-8")
    named = sum(1 for d in out["designs"].values() if d["names"])
    stocked = sum(1 for d in out["designs"].values() if any(c["home_stores"] for c in d["colours"].values()))
    print(f"Named {named}/{len(designs)}; in stock in {country}: {stocked}. Errors: {len(out['errors'])}")
    for bl_id, d in list(out["designs"].items())[:8]:
        print(f"  {bl_id}: {d['names'][:1]}")
    print(f"Saved {path}")


if __name__ == "__main__":
    main(*(sys.argv[1:2] or ["IL"]))
