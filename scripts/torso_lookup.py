"""One-off live lookup: how Brick Owl sells assembled minifig torsos (torso + arms + hands), and who stocks them.

Run it yourself (it uses the Brick Owl key saved by `kitsmith setup`; the key is never printed):

    uv run python scripts/torso_lookup.py IL

Read-only Brick Owl calls. Writes torso_lookup.json into the Kitsmith data folder and prints a summary.
The results decide how the parts list rolls a BrickLayer minifig torso up into what stores sell.
"""

from __future__ import annotations

import json
import sys
from collections import defaultdict

from kitsmith.brickowl.client import HttpBrickOwl
from kitsmith.config import load_config
from kitsmith.errors import KitsmithError
from kitsmith.paths import data_dir

# LDraw 76382 = "Minifig Torso with Arms and Hands"; the shipped id list maps it to these Brick Owl items.
CANDIDATES = ["1214146", "1353083"]
SEARCHES = ["Minifig Torso Assembly", "Plain Torso with Arms", "Minifigure Torso Plain"]


def main(country: str = "IL") -> None:
    cfg = load_config()
    if cfg.brickowl_key is None:
        sys.exit("No Brick Owl key yet. Run: kitsmith setup")
    bo = HttpBrickOwl(cfg)
    report: dict = {"country": country, "lookups": {}, "searches": {}, "stock": {}, "errors": []}

    def get(path: str, name: str, **params):
        try:
            return bo._get(path, name, _ttl=0, **params)
        except KitsmithError as e:  # search/lookup can be refused for a key that may read stock: note it, go on
            msg = "not allowed for this key" if "rejected the key" in str(e) else str(e)
            report["errors"].append(f"{path} {params}: {msg}")
            return None

    for q in SEARCHES:  # catalog/search may not exist for every key; errors are recorded, not fatal
        raw = get("catalog/search", f"torso_search_{q.replace(' ', '_')}", query=q)
        if raw is not None:
            report["searches"][q] = raw

    designs = list(CANDIDATES)
    for boid in designs:
        raw = get("catalog/lookup", f"torso_lookup_{boid}", boid=boid)
        report["lookups"][boid] = raw

    seen_variants: set[str] = set()
    for design in designs:
        try:
            offers = bo.availability(design, country)
        except KitsmithError as e:
            sys.exit(f"Stock lookup failed for {design}: {e}")
        by_colour: dict[str, dict] = defaultdict(lambda: {"home_stores": set(), "home_qty": 0, "world_qty": 0,
                                                          "boids": set()})
        for o in offers:
            row = by_colour[o.color_id]
            row["boids"].add(o.boid)
            row["world_qty"] += o.qty
            if o.country.upper() == country.upper():
                row["home_stores"].add(o.store_name)
                row["home_qty"] += o.qty
        report["stock"][design] = {
            c: {"ldraw_colour": bo.ldraw_colour_for(c), "home_stores": len(r["home_stores"]),
                "home_qty": r["home_qty"], "world_qty": r["world_qty"], "boids": sorted(r["boids"])}
            for c, r in sorted(by_colour.items(), key=lambda kv: -kv[1]["home_qty"])}
        for r in by_colour.values():
            seen_variants |= r["boids"]

    for boid in sorted(seen_variants)[:25]:  # names tell whether arms/hands colours are part of the variant
        if boid not in report["lookups"]:
            report["lookups"][boid] = get("catalog/lookup", f"torso_lookup_{boid}", boid=boid)

    out = data_dir() / "torso_lookup.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=1, default=sorted), encoding="utf-8")

    print(f"Assembled torsos, stores in {country}:")
    for design, colours in report["stock"].items():
        print(f"  Brick Owl {design}: {len(colours)} colour(s) on offer")
        for c, r in list(colours.items())[:12]:
            print(f"    colour {c:>4} (LDraw {r['ldraw_colour']}): {r['home_stores']} store(s) here, "
                  f"{r['home_qty']} here / {r['world_qty']} worldwide")
    print(f"Lookups: {len(report['lookups'])}, searches: {len(report['searches'])}")
    for e in report["errors"][:6]:
        print(f"  skipped: {e}")
    print(f"Saved {out}")


if __name__ == "__main__":
    main(*(sys.argv[1:2] or ["IL"]))
