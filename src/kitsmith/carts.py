"""Cart files: carts.html with one add-to-cart button per store (a form POST to the store's Brick Owl
`/addtocart` with its lot ids, tested 30.12.26), one BrickLink-format wanted-list XML per store as the fallback
(Brick Owl imports these, the fountain kit was ordered this way), plus buy-elsewhere.csv. Before anything is handed
over, the files are read back from disk and totalled against the full parts list (the fountain's 5 missing
minifigures, 07.12.26, must never happen again).
"""

from __future__ import annotations

import csv
import html
import json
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
class CartButton:
    """One store's add-to-cart form: POST `data` (lot ids + quantities) to `action`."""
    store: str
    action: str
    data: str
    parts: int
    cost: float
    currency: str


@dataclass
class CartFiles:
    dir: Path
    store_files: dict[str, Path] = field(default_factory=dict)  # store id -> XML
    buy_elsewhere: Path | None = None
    page: Path | None = None  # carts.html: one add-to-cart button per store
    buttons: list[CartButton] = field(default_factory=list)
    fallback: list[str] = field(default_factory=list)  # store names without a button (wanted list instead)
    fallback_files: dict[str, str] = field(default_factory=dict)  # store name -> its wanted-list file name
    lots: dict[str, list] = field(default_factory=dict)  # lot id -> [ldraw id, colour], for count_buttons


# Real stores are https://<store>.brickowl.com. The offline examples use the reserved .example domain (RFC 2606),
# which nobody can own, so their demo buttons stay.
_STORE_URL = re.compile(r"^https://[a-z0-9-]+\.(brickowl\.com|example)/?$", re.IGNORECASE)


def is_brickowl_store(url: str) -> bool:
    """Add-to-cart buttons post only to a Brick Owl store address; anything else gets the wanted list."""
    return bool(_STORE_URL.match(url or ""))


def button_form(b: CartButton) -> str:
    return (f'<form method="post" action="{html.escape(b.action)}" target="_blank"><input type="hidden" name="data" '
            f'value="{html.escape(b.data)}"><button>Add {b.parts} parts to my {html.escape(b.store)} cart'
            f"</button></form>")


def buttons_html(files: CartFiles) -> str:
    """Every store's form plus the lot map `count_buttons` reads: the same on carts.html and the kit page."""
    return ("".join(button_form(b) for b in files.buttons)
            + f'<script type="application/json" id="kitsmith-lots">{json.dumps(files.lots)}</script>')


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
    for old in list(out.glob("wanted-*.xml")) + [out / "buy-elsewhere.csv", out / "carts.html"]:
        old.unlink(missing_ok=True)  # never leave a stale cart next to new ones
    files = CartFiles(out)
    elsewhere = list(plan.buy_elsewhere)
    in_xml: dict[str, list] = {}  # store -> the lots its wanted list holds (the buttons hold the same)
    for store in plan.stores:
        root = ET.Element("INVENTORY")
        per_item: Counter[tuple[str, str, str]] = Counter()
        for lot in plan.store_lots(store):
            ids = client.bricklink_ids(lot.offer.design, lot.offer.color_id)
            if ids is None:
                elsewhere.append((lot.line, lot.qty))
                continue
            in_xml.setdefault(store, []).append(lot)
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
    files.page = _write_page(plan, files, in_xml, out / "carts.html")
    return files


def _write_page(plan: StorePlan, files: CartFiles, in_xml: dict[str, list], path: Path) -> Path:
    """One button per store; a store whose lots lack a lot id or store address points at its wanted list."""
    fallback = []
    for store in plan.stores:
        lots = in_xml.get(store, [])
        if not lots:
            continue
        name = plan.store_name(store)
        if all(lot.offer.lot_id and is_brickowl_store(lot.offer.store_url) for lot in lots):
            qty: Counter[str] = Counter()
            for lot in lots:
                qty[lot.offer.lot_id] += lot.qty
                files.lots[lot.offer.lot_id] = [lot.line.ldraw_id, lot.line.ldraw_color]
            data = json.dumps({"items": [{"lot_id": k, "qty": str(q)} for k, q in sorted(qty.items())]})
            files.buttons.append(CartButton(name, lots[0].offer.store_url.rstrip("/") + "/addtocart", data,
                                            sum(qty.values()), sum(lot.qty * lot.offer.price for lot in lots),
                                            lots[0].offer.currency))
        else:
            files.fallback.append(name)
            files.fallback_files[name] = files.store_files[store].name
            fallback.append(f"<li>{html.escape(name)}: import <code>{files.store_files[store].name}</code> into a "
                            f"Brick Owl wishlist, then buy it from {html.escape(name)} (the user guide shows the "
                            f"clicks).</li>")
    extra = ""
    if fallback:
        extra += "<h2>Stores without a button</h2><ul>" + "".join(fallback) + "</ul>"
    if files.buy_elsewhere:
        extra += ("<h2>Not on Brick Owl</h2><p>Some parts can't be bought at these stores: see "
                  "<code>buy-elsewhere.csv</code>.</p>")
    page = ("<!doctype html><html><head><meta charset='utf-8'><title>Kitsmith carts</title><style>"
            "body{font:16px system-ui,sans-serif;max-width:640px;margin:32px auto;padding:0 16px;color:#222}"
            "button{font-size:17px;padding:12px 18px;margin:6px 0;border-radius:8px;border:1px solid #c90;"
            "background:#ffd54a;cursor:pointer}</style></head><body><h1>Your carts</h1>"
            "<p>Log in to Brick Owl first. Then press each button: it opens that store's cart in a new tab with "
            "the parts already in it.</p>" + buttons_html(files) + extra + "</body></html>")
    path.write_text(page, encoding="utf-8")
    return path


def count_buttons(page: Path) -> tuple[Counter[tuple[str, int]], set[str]]:
    """Parts the page's buttons add, by part and colour, and the store addresses that have a button."""
    text = page.read_text(encoding="utf-8")
    m = re.search(r'<script type="application/json" id="kitsmith-lots">(.*?)</script>', text, re.S)
    keys = json.loads(m.group(1)) if m else {}
    got: Counter[tuple[str, int]] = Counter()
    actions = set()
    for action, data in re.findall(r'<form method="post" action="([^"]+)"[^>]*><input type="hidden" name="data" '
                                   r'value="([^"]+)">', text):
        actions.add(html.unescape(action))
        for item in json.loads(html.unescape(data))["items"]:
            ldraw_id, colour = keys.get(item["lot_id"], ["?" + item["lot_id"], 0])
            got[(ldraw_id, int(colour))] += int(item["qty"])
    return got, actions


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


def _count_xml(f: Path) -> Counter[tuple[str, int]]:
    got: Counter[tuple[str, int]] = Counter()
    for it in ET.parse(f).getroot().findall("ITEM"):
        m = TAG.fullmatch(it.findtext("REMARKS") or "")
        if m:
            got[(m["id"], int(m["colour"]))] += int(it.findtext("MINQTY") or 0)
    return got


def check_carts(lines: list[BomLine], files: CartFiles) -> CartCheck:
    """Read the cart files back from disk and compare with the parts list, line by line: the wanted lists, and
    the store buttons (with the wanted list of any store that has no button)."""
    got = count_files(files)
    want = Counter({x.key: x.qty for x in lines})
    diff = []
    for key in sorted(set(want) | set(got)):
        if got[key] != want[key]:
            diff.append(f"{key[0]} colour {key[1]}: parts list {want[key]}, files {got[key]}")
    if files.page and files.page.exists():
        pressed, actions = count_buttons(files.page)
        if files.buy_elsewhere and files.buy_elsewhere.exists():
            pressed += got - sum((_count_xml(f) for f in files.store_files.values()), Counter())
        text = files.page.read_text(encoding="utf-8")
        for f in files.store_files.values():
            if f.name in text:  # this store has no button: its wanted list stands in
                pressed += _count_xml(f)
        for key in sorted(set(want) | set(pressed)):
            if pressed[key] != want[key]:
                diff.append(f"{key[0]} colour {key[1]}: parts list {want[key]}, store buttons {pressed[key]}")
    return CartCheck(match=not diff, counted=dict(got), diff=diff)
