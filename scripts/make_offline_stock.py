"""Write made-up offline stock for an example scene: two example stores that together have every part.

    uv run python scripts/make_offline_stock.py examples/reading-corner

Not real stock. Lets the examples (and CI) run the whole pipeline without a Brick Owl key.
"""

import json
import sys
import zlib
from dataclasses import asdict
from pathlib import Path

from kitsmith.bom import bom
from kitsmith.brickowl.client import Offer
from kitsmith.brickowl.fake import FakeBrickOwl
from kitsmith.scene import load_scene


def example_lot(boid: str, store: str) -> str:
    """A made-up lot number, so the example kit page shows its cart buttons."""
    return str(9_000_000 + zlib.crc32(f"{store}:{boid}".encode()) % 1_000_000)


def example_url(store: str) -> str:
    """A store address on the reserved .example domain: the buttons show, but can never reach a real shop."""
    return f"https://{store.replace(' ', '-')}.example"


def main(scene_dir: str) -> None:
    scene = load_scene(scene_dir)
    lines, _ = bom(scene.model)
    lookup = FakeBrickOwl([])
    offers = []
    for i, line in enumerate(lines):
        design = line.bo_design or lookup.design_for(line.ldraw_id)
        colour = lookup.colour_for(line.ldraw_color)
        if not design or not colour:
            continue
        seed = zlib.crc32(f"{line.ldraw_id}:{line.ldraw_color}".encode())
        store = ("Example Store A", "example store a") if i % 4 else ("Example Store B", "example store b")
        price = round(0.2 + (seed % 90) / 100, 2) if not line.bo_design else 6.5
        offers.append(Offer(boid=f"{design}-{colour}", design=design, color_id=colour, store_id=store[1],
                            store_name=store[0], country=scene.kit.country, price=price, qty=line.qty + 10,
                            condition="new", currency="ILS", lot_id=example_lot(f"{design}-{colour}", store[1]),
                            store_url=example_url(store[1])))
    out = Path(scene_dir) / "offline-stock.json"
    out.write_text(json.dumps({"note": "Made-up stores for offline runs and tests. Not real stock.",
                               "offers": [asdict(o) for o in offers]}, indent=1) + "\n", encoding="utf-8")
    print(f"Wrote {out}: {len(offers)} offers for {len(lines)} lines")


if __name__ == "__main__":
    main(sys.argv[1])
