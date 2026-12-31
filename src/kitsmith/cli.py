"""kitsmith command line."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

from .errors import KitsmithError
from .gate import check, write_model
from .scene import load_scene
from .tools import missing_parts, order_items, part_search, preview, status


def _check(args) -> int:
    scene = load_scene(args.scene)
    report = check(scene.model)
    print(report.text())
    if not report.ok:
        return 1
    print(f"Wrote {write_model(scene.model, scene.out, report)}")
    return 0


def _build(args) -> int:
    from .pipeline import build

    scene = load_scene(args.scene)
    client = _client(args)
    return build(scene, client, country=args.country, mode=args.mode,
                 accept_buy_elsewhere=args.accept_buy_elsewhere, abroad=args.abroad or None).code


def _client(args):
    from .brickowl.client import HttpBrickOwl
    from .brickowl.fake import FakeBrickOwl
    from .config import load_config

    return FakeBrickOwl.from_json(Path(args.offline_fixtures)) if args.offline_fixtures \
        else HttpBrickOwl(load_config())


def _order_check(args) -> int:
    from .pipeline import order_check

    scene = load_scene(args.scene)
    client = _client(args)
    items, label = order_items(scene, client, args.order_file, args.order_id)
    return order_check(scene, client, items, label)


def _missing(args) -> int:
    from .pipeline import order_check

    scene = load_scene(args.scene)
    client = _client(args)
    items, label = order_items(scene, client, args.order_file, args.order_id)
    return order_check(scene, client, items, label, also_missing=missing_parts(scene, args.parts))


def _parts(args) -> int:
    hits = part_search(" ".join(args.terms), category=args.category, limit=args.limit, printed=args.printed)
    for h in hits:
        print(f"{h['ldraw_id']:<12} {h['name']}  [{h['category']}]")
    if not hits:
        print("No parts found. Try fewer words, e.g. `kitsmith parts slope 2 x 2`.")
    return 0


def _torsos(args) -> int:
    from .tools import torso_combos

    print("Minifig torsos sold assembled (torso in any colour) with these arms and hands:")
    for c in torso_combos():
        print(f"  {c['arms']} arms, {c['hands']} hands  ({c['bricklink_id']})")
    return 0


def _render(args) -> int:
    pv = preview(load_scene(args.scene), args.view or None, reference=args.reference)
    print(pv.gate.text())
    for p in [*pv.images, *([pv.compare] if pv.compare else [])]:
        print(f"Wrote {p}")
    return 0 if pv.gate.ok else 1


def _status(args) -> int:
    for k, v in status().items():
        print(f"{k}: {v}")
    return 0


def _new(args) -> int:
    from .agent import new_workspace

    for path, written in new_workspace(Path(args.folder), name=args.name, country=args.country):
        print(f"{'Wrote' if written else 'Kept (already there)'} {path}")
    print("\nNext: open this folder in your agent (Claude Code, Cursor...) and say what you want to build.")
    print("Codex and other agents: add the MCP server `kitsmith mcp` in their settings; AGENTS.md has the rest.")
    return 0


def _mosaic(args) -> int:
    from .mosaic import write_mosaic_scene

    name = args.name or Path(args.picture).stem.replace("-", " ").replace("_", " ").capitalize()
    client = None
    if args.offline_fixtures:
        client = _client(args)
    elif not args.no_stock:
        from .brickowl.client import HttpBrickOwl
        from .config import load_config

        config = load_config()
        if config.brickowl_key:
            client = HttpBrickOwl(config)
        else:
            print("No Brick Owl key: the colours are the common ones, not checked against stock (kitsmith setup).")
    d = write_mosaic_scene(Path(args.picture), Path(args.folder), name=name, width=args.width, colours=args.colours,
                           dither=args.dither, country=args.country, piece=args.piece, client=client)
    data = __import__("json").loads((d / "mosaic.json").read_text(encoding="utf-8"))
    print(f"Wrote {d}: {data['width']} x {data['height']} studs, {len(data['colours'])} colours, "
          f"{data['width'] * data['height']} pieces ({data['piece']}) "
          f"on {data['width'] * data['height'] // 256} plates.")
    for was, now in data["swapped"].items():
        print(f"  colour {was} is short in {args.country}: used colour {now} instead")
    for code, n in data["short"].items():
        print(f"  colour {code}: {n} pieces still short in {args.country}")
    print(f"Next: kitsmith build {d}")
    return 0


def _skill(args) -> int:
    from .agent import write_skill

    print(f"Wrote {write_skill(Path(args.out))}")
    return 0


def _api(args) -> int:
    from .reference import reference

    print(reference(), end="")
    return 0


def _mcp(args) -> int:
    from .mcp_server import serve

    serve()
    return 0


KEY_STEPS = """
Brick Owl key (Kitsmith reads live stock and your orders with it):
  1. Make a free account at https://www.brickowl.com (top right: Sign up), and confirm the email.
  2. Signed in, open https://www.brickowl.com/user/api_keys
  3. Create a key and copy it.
  4. Paste it below. It stays hidden, is saved outside every project folder, and is never shown again.
     (Or save it in a file and run: kitsmith setup --key-file PATH)
"""


def _verify_key() -> str:
    """'ok', or why the key could not be confirmed."""
    from .brickowl.client import HttpBrickOwl
    from .config import load_config

    try:
        HttpBrickOwl(load_config())._get("order/list", "orders_customer", _ttl=0, list_type="customer")
        return "ok"
    except KitsmithError as e:
        return str(e)


def _setup(args) -> int:
    from .config import save_key
    from .ldraw_lib import ensure_ldraw_library

    print("Kitsmith setup: 3 parts. Safe to run again at any time.\n")
    print(f"[1/3] LDraw parts library (the part shapes, about 140 MB once): {ensure_ldraw_library()}")
    print("[2/3] Headless Chromium (draws the renders and the manual PDF)")
    env = {**os.environ, "NODE_USE_SYSTEM_CA": "1"}  # trust the OS certificate store here too
    r = subprocess.run([sys.executable, "-m", "playwright", "install", "chromium-headless-shell"], env=env)
    if r.returncode:
        raise KitsmithError("Could not install headless Chromium (playwright install chromium-headless-shell)")
    print("      ready")
    print("[3/3] Brick Owl key")
    key = ""
    if args.key_file:
        key = Path(args.key_file).read_text(encoding="utf-8").strip()
    elif not args.no_key:
        import getpass

        print(KEY_STEPS)
        key = getpass.getpass("Brick Owl API key (hidden): ").strip()
    if not key:
        print("      skipped. Builds need it later: run `kitsmith setup` again.")
        return 0
    print(f"      saved to {save_key(key)} (outside every project folder)")
    verdict = _verify_key()
    if verdict == "ok":
        print("      Brick Owl accepted the key.")
    elif "rejected" in verdict:
        print("      Brick Owl rejected this key. Check you copied all of it, then run `kitsmith setup` again.")
        return 2
    else:
        print(f"      saved, but not confirmed yet: {verdict}")
    print("\nDone. Next: `kitsmith new my-kits` makes a folder to work in with your agent.")
    return 0


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    from .net import use_system_certificates

    use_system_certificates()
    ap = argparse.ArgumentParser(prog="kitsmith", description="LEGO® kit builder: model -> carts -> manual")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", help="run the check gate on a scene folder and write out/model.ldr")
    c.add_argument("scene")
    c.set_defaults(fn=_check)
    b = sub.add_parser("build", help="scene folder -> stock, swaps, carts, manual")
    b.add_argument("scene")
    b.add_argument("--country", help="ship-to country code (default from kit.toml)")
    b.add_argument("--mode", choices=["fewest", "cheapest", "fastest"], help="store picking (default from kit.toml)")
    b.add_argument("--offline-fixtures", help="JSON file with made-up stock instead of Brick Owl")
    b.add_argument("--abroad", action="store_true", help="also use stores outside the ship-to country")
    b.add_argument("--accept-buy-elsewhere", action="store_true",
                   help="skip the visible-swap questions; unbuyable parts go to buy-elsewhere.csv")
    b.set_defaults(fn=_build)
    o = sub.add_parser("order-check", help="compare the placed order with the parts list; as-bought manual")
    o.add_argument("scene")
    o.add_argument("--order-file", help="CSV: boid (or design+color_id, or ldraw_id+ldraw_color), qty, store")
    o.add_argument("--order-id", action="append", help="Brick Owl order id (repeat for several stores)")
    o.add_argument("--offline-fixtures", help=argparse.SUPPRESS)
    o.set_defaults(fn=_order_check)
    ms = sub.add_parser("missing",
                        help='parts found short while sorting: ID:COLOUR:QTY, e.g. "3005:Light Bluish Gray:2"')
    ms.add_argument("scene")
    ms.add_argument("parts", nargs="+")
    ms.add_argument("--order-file")
    ms.add_argument("--order-id", action="append")
    ms.add_argument("--offline-fixtures", help=argparse.SUPPRESS)
    ms.set_defaults(fn=_missing)
    pa = sub.add_parser("parts", help="search common parts (printed and stickered variants left out)")
    pa.add_argument("terms", nargs="+")
    pa.add_argument("--category", help="e.g. Brick, Plate, Tile, Slope")
    pa.add_argument("--limit", type=int, default=20)
    pa.add_argument("--printed", action="store_true", help="include printed and stickered variants")
    pa.set_defaults(fn=_parts)
    to = sub.add_parser("torsos", help="arm + hand colours stores sell as an assembled minifig torso")
    to.set_defaults(fn=_torsos)
    r = sub.add_parser("render", help="design-loop preview: the checked model from 2-4 angles (out/preview/)")
    r.add_argument("scene")
    r.add_argument("--view", action="append", choices=["front34", "right34", "front", "top", "mosaic"])
    r.add_argument("--reference", help="the user's picture: also writes out/preview/compare.png, side by side")
    r.set_defaults(fn=_render)
    st = sub.add_parser("status", help="what is set up (key saved or not, LDraw library, version)")
    st.set_defaults(fn=_status)
    nw = sub.add_parser("new", help="start a workspace: AGENTS.md, CLAUDE.md, MCP config, a first scene")
    nw.add_argument("folder")
    nw.add_argument("--name", default="My kit")
    nw.add_argument("--country", default="IL", help="ship-to country code, e.g. IL, DE, US")
    nw.set_defaults(fn=_new)
    mo = sub.add_parser("mosaic", help="picture -> a mosaic scene folder (1 x 1 tiles on 16 x 16 plates)")
    mo.add_argument("picture")
    mo.add_argument("folder")
    mo.add_argument("--name", help="kit name (default from the file name)")
    mo.add_argument("--width", type=int, default=32, choices=[16, 32, 48, 64, 80, 96], help="studs across")
    mo.add_argument("--colours", type=int, default=12, help="at most this many tile colours (default 12)")
    mo.add_argument("--dither", action="store_true", help="spread colour errors: for photos, not pixel art")
    mo.add_argument("--country", default="IL", help="ship-to country code, e.g. IL, DE, US")
    mo.add_argument("--piece", default="auto", choices=["auto", "square", "round", "round-plate", "plate"],
                    help="the 1 x 1 piece for a pixel (auto: the one the stores have most of)")
    mo.add_argument("--no-stock", action="store_true", help="don't check stock: common colours, square tiles")
    mo.add_argument("--offline-fixtures", help=argparse.SUPPRESS)
    mo.set_defaults(fn=_mosaic)
    sk = sub.add_parser("skill", help="write kitsmith-skill.zip (SKILL.md) for Claude apps")
    sk.add_argument("--out", default="dist")
    sk.set_defaults(fn=_skill)
    ap_ = sub.add_parser("api", help="print the API reference (MCP tools, Python API, exit codes)")
    ap_.set_defaults(fn=_api)
    mc = sub.add_parser("mcp", help="run the MCP server on stdio (for Claude Code, Cursor, Codex...)")
    mc.set_defaults(fn=_mcp)
    s = sub.add_parser("setup", help="download the LDraw library, install headless Chromium, save the Brick Owl key")
    s.add_argument("--key-file", help="read the Brick Owl key from this file (never printed)")
    s.add_argument("--no-key", action="store_true", help="skip the key (CI, offline use)")
    s.set_defaults(fn=_setup)
    args = ap.parse_args(argv)
    try:
        code = args.fn(args)
    except KitsmithError as e:
        print(f"Error: {e}")
        code = 2
    if args.cmd not in ("mcp", "api"):  # the MCP server speaks JSON on stdout; api is a reference to pipe
        from . import __version__, update

        if text := update.update_notice(__version__):
            print(f"\n{text}")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
