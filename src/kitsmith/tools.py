"""The actions an agent (or the CLI) runs: part search, design-loop preview, status, order inputs.

The CLI and the MCP server both call these, so the two never drift apart.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

import bricklayer as bl

from .errors import KitsmithError
from .gate import GateReport, check, write_model
from .render import DEFAULT_VIEWS, MOSAIC_VIEW, View
from .scene import Scene

# Printed and stickered variants: BrickLayer ids like 3039p16, 3039pt2, 3626bpr01, 3039d01, 3001pb05.
_PRINTED_ID = re.compile(r"^\d+[a-z]?(p[a-z]?\d|pr\d|pb\d|pat\d|d\d)", re.IGNORECASE)
_PRINTED_NAME = re.compile(r"\b(pattern|sticker|print(ed)?)\b", re.IGNORECASE)

PREVIEW_SIZE = (720, 576)


def is_printed(spec: bl.PartSpec) -> bool:
    return bool(_PRINTED_ID.match(spec.ldraw_id) or _PRINTED_NAME.search(spec.name))


def part_search(terms: str, category: str | None = None, limit: int = 20, printed: bool = False) -> list[dict]:
    """Common parts first (BrickLayer ranks by how many sets use them). Printed and stickered variants are left
    out unless `printed`: they are rare in stores and the cause of most swaps."""
    if limit < 1:
        raise KitsmithError("limit must be 1 or more")
    filters = {"category": category} if category else {}
    words = terms.split()
    try:
        found = bl.search_parts(*words, limit=min(limit * 25, 500) if not printed else limit, **filters)
    except ValueError as e:
        raise KitsmithError(f"Part search failed: {e}") from None
    out = []
    for s in found:
        if not printed and is_printed(s):
            continue
        out.append({"ldraw_id": s.ldraw_id, "name": s.name, "category": s.category})
        if len(out) == limit:
            break
    return out


@dataclass
class Preview:
    gate: GateReport
    images: list[Path]
    compare: Path | None = None  # the user's picture next to the model, when there is a picture


def preview(scene: Scene, views: list[str] | None = None, reference: Path | str | None = None) -> Preview:
    """Design-loop render: the checked model from 2 to 4 angles. A model that fails the gate is not drawn
    (everything shown must be buildable); the gate report says why. `reference`: the user's picture, put next to
    the first view in out/preview/compare.png (a mosaic uses its own picture.png)."""
    from .ldraw_lib import find_ldraw_library
    from .render import Renderer

    by_name = {v.name: v for v in [*DEFAULT_VIEWS, MOSAIC_VIEW]}
    names = views or (["mosaic"] if scene.kit.kind == "mosaic" else [v.name for v in DEFAULT_VIEWS])
    unknown = [n for n in names if n not in by_name]
    if unknown:
        raise KitsmithError(f"Unknown view(s) {', '.join(unknown)}. Views: {', '.join(by_name)}")
    report = check(scene.model)
    if not report.ok:
        return Preview(report, [])
    lib = find_ldraw_library()
    if lib is None:
        raise KitsmithError("No LDraw parts library yet. Run: kitsmith setup")
    ldr = write_model(scene.model, scene.out, report)
    picked: list[View] = [by_name[n] for n in names]
    with Renderer(lib, size=PREVIEW_SIZE) as r:
        r.load(ldr)
        results = r.render_views(picked, scene.out / "preview")
    images = [x.png for x in results]
    ref = Path(reference) if reference else scene.dir / "picture.png" if scene.kit.kind == "mosaic" else None
    if ref is not None and not ref.exists():
        raise KitsmithError(f"No picture at {ref}")
    compare = None
    if ref is not None and images:
        from .render.compare import side_by_side

        compare = side_by_side(ref, images[0], scene.out / "preview" / "compare.png")
    return Preview(report, images, compare)


def status() -> dict:
    """What is set up. Never includes the key itself."""
    from . import __version__
    from .config import config_path, load_config
    from .ldraw_lib import find_ldraw_library

    found = find_ldraw_library()
    lib = str(found) if found else None
    cfg = load_config()
    return {
        "version": __version__,
        "brickowl_key": "saved" if cfg.brickowl_key else "missing: run `kitsmith setup` in a terminal",
        "config_file": str(config_path()),
        "ldraw_library": lib or "missing: run `kitsmith setup`",
        "renderer": cfg.renderer,
    }


EXIT_MEANING = {
    0: "done",
    1: "the model failed the check gate (see the problems listed)",
    2: "error (see the message)",
    3: "visible changes need the user's answer (questions.md)",
    4: "carts do not match the parts list (nothing handed over)",
    5: "parts are still missing after the order check (missing.md, re-buy carts)",
}


def order_items(scene: Scene, client, order_file: str | None = None, order_ids: list[str] | None = None):
    """The placed order: from an order file, Brick Owl order ids, the last check, or else the planned carts."""
    from .order import OrderItem, parse_api_items, read_order_csv

    if order_file:
        return read_order_csv(Path(order_file), client), f"the order file {Path(order_file).name}"
    if order_ids:
        items = []
        orders = {str(o.get("order_id")): o for o in client.list_orders()}
        for oid in order_ids:
            store = str(orders.get(oid, {}).get("store_name", ""))
            items += parse_api_items(client.order_items(oid), store=store)
        return items, "Brick Owl order(s) " + ", ".join(order_ids)
    state = scene.out / "as-bought" / "state.json"
    if state.exists():
        data = json.loads(state.read_text(encoding="utf-8"))
        return [OrderItem(**i) for i in data["items"]], data["label"]
    plan_file = scene.out / "plan.json"
    if not plan_file.exists():
        raise KitsmithError("No plan yet: run `kitsmith build` first")
    plan = json.loads(plan_file.read_text(encoding="utf-8"))
    return [OrderItem(x["design"], x["color_id"], x["qty"], x["store_name"]) for x in plan["lots"]], \
        "the planned carts (no order given)"


def colour_code(text: str) -> int:
    """An LDraw colour from its number ("71") or its name as the sorting sheet prints it ("Light Bluish Gray")."""
    from .bom import color_code
    from .swaps import colour_name

    t = text.strip()
    if t.isdigit():
        return int(t)
    want = re.sub(r"[^a-z]", "", t.lower())
    for c in bl.Color:
        code = color_code(c)
        if want in (re.sub(r"[^a-z]", "", colour_name(code).lower()), re.sub(r"[^a-z]", "", c.name.lower())):
            return code
    raise KitsmithError(f"Unknown colour '{text}'. Use the name on the sorting sheet or the LDraw number.")


def missing_parts(scene: Scene, specs: list[str]) -> dict[tuple[str, int], int]:
    """Parts found short while sorting, added to the ones reported before. Specs are ID:COLOUR:QTY, the colour as
    a name ("3005:Light Bluish Gray:2") or an LDraw number ("3005:71:2")."""
    state = scene.out / "as-bought" / "state.json"
    also: dict[tuple[str, int], int] = {}
    if state.exists():
        for pid, col, q in json.loads(state.read_text(encoding="utf-8")).get("also_missing", []):
            also[(pid, int(col))] = also.get((pid, int(col)), 0) + int(q)
    for spec in specs:
        try:
            pid, col, q = spec.split(":")
            qty = int(q)
        except ValueError:
            raise KitsmithError(f"'{spec}': write missing parts as ID:COLOUR:QTY, "
                                "e.g. 3005:Light Bluish Gray:2 or 3005:71:2") from None
        code = colour_code(col)
        also[(pid.strip(), code)] = also.get((pid.strip(), code), 0) + qty
    return also


def torso_combos() -> list[dict]:
    """Arm + hand colours that stores sell as one assembled torso (any torso colour). Other combinations
    stay loose parts, which stores rarely have."""
    from .bom import _torso_assemblies
    from .swaps import colour_name

    return [{"arms": colour_name(a), "hands": colour_name(h), "bricklink_id": v[0]}
            for (a, h), v in sorted(_torso_assemblies().items(), key=lambda kv: (colour_name(kv[0][0]), kv[0][1]))]
