"""Build src/kitsmith/data/torso_assemblies.csv from the live lookup (scripts/torso_designs.py, run with a key).

    uv run python scripts/build_torso_table.py

Keeps plain torso assemblies whose name gives the arm and hand colours, maps those colour words to LDraw
colours (words it can't map for sure, like "flesh" or the old greys, are skipped, never guessed), and keeps the
best-stocked Brick Owl item per (arms, hands) pair. The torso colour is the item's colour variant.
"""

from __future__ import annotations

import csv
import json
import re
from pathlib import Path

import bricklayer as bl

from kitsmith.bom import color_code
from kitsmith.paths import data_dir
from kitsmith.swaps import colour_name

OUT = Path("src/kitsmith/data/torso_assemblies.csv")
ALIASES = {"medium stone gray": "LIGHT_BLUISH_GRAY", "medium stone grey": "LIGHT_BLUISH_GRAY",
           "dark stone gray": "DARK_BLUISH_GRAY", "dark stone grey": "DARK_BLUISH_GRAY"}
PLAIN = re.compile(r"^(?:plain (?:minifig |red )?torso|undecorated torso|minifigure torso undecorated|"
                   r"minifig torso plain|minifig torso) with ([a-z ]+?) arms and (?:([a-z ]+?) )?hands(?: \d+)*$")


def colour(words: str) -> int | None:
    w = words.strip()
    name = ALIASES.get(w) or w.upper().replace(" ", "_")
    c = getattr(bl.Color, name, None)
    return color_code(c) if c is not None else None


def main() -> None:
    data = json.loads((data_dir() / "torso_designs.json").read_text(encoding="utf-8"))["designs"]
    best: dict[tuple[int, int], dict] = {}
    skipped = []
    for bl_id, x in data.items():
        world = sum(c["world_qty"] for c in x["colours"].values())
        m = next((PLAIN.match(n) for n in x["names"] if PLAIN.match(n)), None)
        if not m or not world:
            continue
        arms, hands = colour(m.group(1)), colour(m.group(2) or m.group(1))
        if arms is None or hands is None:
            skipped.append(f"{bl_id}: {m.group(0)}")
            continue
        row = {"bl_id": bl_id, "bo_design": x["design"], "arm_colour": arms, "hand_colour": hands,
               "name": f"Minifig Torso with {colour_name(arms)} Arms and {colour_name(hands)} Hands (assembled)",
               "world_qty": world}
        key = (arms, hands)
        if key not in best or world > best[key]["world_qty"]:
            best[key] = row
    rows = sorted(best.values(), key=lambda r: (r["arm_colour"], r["hand_colour"]))
    with OUT.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["bl_id", "bo_design", "arm_colour", "hand_colour", "name"],
                           extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"Wrote {OUT}: {len(rows)} assemblies; skipped (colour words not mapped): {len(skipped)}")
    for s in skipped:
        print("  ", s)


if __name__ == "__main__":
    main()
