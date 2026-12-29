"""Cart files: one BrickLink-format wanted-list XML per store (Brick Owl imports these, the fountain kit was
ordered this way) plus buy-elsewhere.csv. Before anything is handed over, the files are read back from disk and
totalled against the full parts list (the fountain's 5 missing minifigures, 07.12.26, must never happen again).
"""

from __future__ import annotations

import csv
import re
import xml.etree.ElementTree as ET
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from .bom import BomLine
from .brickowl.client import BrickOwlClient
from .stores import StorePlan

TAG = re.compile(r"kitsmith:(?P<id>[^:]+):(?P<colour>-?\d+)")


@dataclass
class CartFiles:
    dir: Path
    store_files: dict[str, Path] = field(default_factory=dict)  # store id -> XML
    buy_elsewhere: Path | None = None


@dataclass
class CartCheck:
    match: bool
    counted: dict[tuple[str, int], int]
    diff: list[str]

    def text(self) -> str:
        if self.match:
            return f"Cart check: OK, every part is in a file ({sum(self.counted.values())} parts)"
        return "Cart check: MISMATCH\n" + "\n".join(f"  {d}" for d in self.diff)


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "store"


def write_carts(plan: StorePlan, client: BrickOwlClient, out: Path) -> CartFiles:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    for old in list(out.glob("wanted-*.xml")) + [out / "buy-elsewhere.csv"]:
        old.unlink(missing_ok=True)  # never leave a stale cart next to new ones
    files = CartFiles(out)
    elsewhere = list(plan.buy_elsewhere)
    for store in plan.stores:
        root = ET.Element("INVENTORY")
        per_item: Counter[tuple[str, str, str]] = Counter()
        for lot in plan.store_lots(store):
            ids = client.bricklink_ids(lot.offer.design, lot.offer.color_id)
            if ids is None:
                elsewhere.append((lot.line, lot.qty))
                continue
            per_item[(ids[0], ids[1], f"kitsmith:{lot.line.ldraw_id}:{lot.line.ldraw_color}")] += lot.qty
        for (item, colour, tag), qty in sorted(per_item.items()):
            it = ET.SubElement(root, "ITEM")
            ET.SubElement(it, "ITEMTYPE").text = "P"
            ET.SubElement(it, "ITEMID").text = item
            ET.SubElement(it, "COLOR").text = colour
            ET.SubElement(it, "MINQTY").text = str(qty)
            ET.SubElement(it, "CONDITION").text = "X"
            ET.SubElement(it, "REMARKS").text = tag
        ET.indent(root)
        f = out / f"wanted-{_slug(plan.store_name(store))}.xml"
        ET.ElementTree(root).write(f, encoding="utf-8", xml_declaration=False)
        files.store_files[store] = f
    if elsewhere:
        f = out / "buy-elsewhere.csv"
        with f.open("w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["ldraw_id", "ldraw_color", "name", "qty", "brickowl_design", "note"])
            for line, qty in elsewhere:
                w.writerow([line.ldraw_id, line.ldraw_color, line.name, qty, line.bo_design or "",
                            "not in stock at the chosen stores / no Brick Owl id"])
        files.buy_elsewhere = f
    return files


def count_files(files: CartFiles) -> Counter[tuple[str, int]]:
    got: Counter[tuple[str, int]] = Counter()
    for f in files.store_files.values():
        for it in ET.parse(f).getroot().findall("ITEM"):
            m = TAG.fullmatch(it.findtext("REMARKS") or "")
            if m:
                got[(m["id"], int(m["colour"]))] += int(it.findtext("MINQTY") or 0)
    if files.buy_elsewhere and files.buy_elsewhere.exists():
        with files.buy_elsewhere.open(encoding="utf-8", newline="") as fh:
            for r in csv.DictReader(fh):
                got[(r["ldraw_id"], int(r["ldraw_color"]))] += int(r["qty"])
    return got


def check_carts(lines: list[BomLine], files: CartFiles) -> CartCheck:
    """Read the cart files back from disk and compare with the parts list, line by line."""
    got = count_files(files)
    want = Counter({x.key: x.qty for x in lines})
    diff = []
    for key in sorted(set(want) | set(got)):
        if got[key] != want[key]:
            diff.append(f"{key[0]} colour {key[1]}: parts list {want[key]}, files {got[key]}")
    return CartCheck(match=not diff, counted=dict(got), diff=diff)
