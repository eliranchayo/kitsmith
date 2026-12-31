"""MCP server: the Kitsmith tools for any agent that speaks MCP (Claude Code, Cursor, Codex, Copilot...).

Run with `kitsmith mcp` (stdio). The Brick Owl key is read from the user config file, never passed through
the chat, and never appears in a reply.
"""

from __future__ import annotations

import functools
from pathlib import Path
from typing import Any

import anyio.to_thread
from mcp.server.mcpserver import Image, MCPServer

from . import tools, update
from .errors import KitsmithError
from .scene import load_scene

INSTRUCTIONS = """Kitsmith turns a BrickLayer scene (a folder with scene.py and kit.toml) into a LEGO(R) kit:
checked model, live Brick Owl stock, carts per store, and a printable manual.
Read AGENTS.md (or the kitsmith skill) for the full workflow. In short:
1. status: is Kitsmith set up? If the key is missing, ask the user to run `kitsmith setup` in a terminal.
2. Interview the user, write scene.py with bricklayer, use part_search for common parts.
3. render_scene after every change and show the images; iterate until the user likes the look.
4. build_kit. Exit 3 = questions.md: ask the user each visible change, never decide it for them.
5. After checkout: order_check, then report_missing for parts found short while sorting.
A flat picture (pixel art, a logo, a simple graphic) is a mosaic: make_mosaic writes its scene, then build_kit."""

server = MCPServer("kitsmith", instructions=INSTRUCTIONS)


async def _run(fn, *args, **kwargs) -> Any:
    return await anyio.to_thread.run_sync(functools.partial(fn, *args, **kwargs))


def _client(offline_fixtures: str | None):
    from .brickowl.client import HttpBrickOwl
    from .brickowl.fake import FakeBrickOwl
    from .config import load_config

    return FakeBrickOwl.from_json(Path(offline_fixtures)) if offline_fixtures else HttpBrickOwl(load_config())


def _outcome(code: int, log: list[str], scene_dir: Path, files: list[str]) -> dict:
    out = scene_dir / "out"
    return {"exit_code": code, "meaning": tools.EXIT_MEANING.get(code, "?"), "log": log,
            "files": [str(out / f) for f in files if (out / f).exists()]}


def _guard(fn):
    """KitsmithError (bad scene, no key, rejected key...) becomes a plain reply, not a stack trace. A reply also
    carries `update_available` when a newer Kitsmith is out."""

    @functools.wraps(fn)
    async def wrapper(*a, **kw):
        try:
            reply = await fn(*a, **kw)
        except KitsmithError as e:
            reply = {"error": str(e)}
        if isinstance(reply, dict):
            from . import __version__

            if text := await anyio.to_thread.run_sync(update.update_notice, __version__):
                reply["update_available"] = text  # AGENTS.md: tell the user once
        return reply

    return wrapper


@server.tool()
@_guard
async def status() -> dict:
    """What is set up: Brick Owl key saved or missing (never the key), LDraw parts library, version."""
    return await _run(tools.status)


@server.tool()
@_guard
async def check_scene(scene_dir: str) -> dict:
    """Run the check gate on a scene folder (scene.py + kit.toml): collisions, floating parts, the 32 x 32 stud
    limit, and step order (each step buildable from the parts placed so far). Writes out/model.ldr when it passes."""
    from .gate import check, write_model

    def go():
        scene = load_scene(scene_dir)
        report = check(scene.model)
        ldr = str(write_model(scene.model, scene.out, report)) if report.ok else None
        return {"ok": report.ok, "report": report.text(), "model_ldr": ldr}

    return await _run(go)


@server.tool(structured_output=False)
@_guard
async def render_scene(scene_dir: str, views: list[str] | None = None, reference: str | None = None) -> list[Any]:
    """Design-loop preview of the checked model. Views: front34, right34, front, top (default all four; a mosaic:
    mosaic). reference: the user's picture; the reply then starts with the picture and the model side by side.
    Show the images to the user. A model that fails the gate is not drawn; the reply says why."""

    def go():
        pv = tools.preview(load_scene(scene_dir), views, reference=reference)
        if not pv.gate.ok:
            return [pv.gate.text()]
        shown = [*([pv.compare] if pv.compare else []), *pv.images]
        return [pv.gate.text(), *(Image(path=p) for p in shown), "Saved: " + ", ".join(map(str, shown))]

    return await _run(go)


@server.tool()
@_guard
async def make_mosaic(picture: str, folder: str, name: str, width: int = 32, colours: int = 12,
                      dither: bool = False, country: str = "IL", piece: str = "auto", check_stock: bool = True,
                      offline_fixtures: str | None = None) -> dict:
    """A flat mosaic from a picture: 1 x 1 pieces on 16 x 16 plates, one piece a pixel. With check_stock the colours
    and the piece (auto: square tile, round tile, round plate or plate) come from what stores in `country` have;
    a colour they are short of becomes the nearest one they have (listed in `swapped`).
    width: studs across (16, 32, 48, 64, 80 or 96); the height follows the picture in whole plates. colours: at most
    this many. dither: for photos (spreads the colour error); off for pixel art and logos. Writes a scene folder;
    then render_scene and build_kit as for any scene (the manual shows a colour chart per plate)."""
    from .mosaic import write_mosaic_scene

    def go():
        from .config import load_config

        client = _client(offline_fixtures) if offline_fixtures or (check_stock and load_config().brickowl_key) \
            else None
        d = write_mosaic_scene(Path(picture), Path(folder), name=name, width=width, colours=colours, dither=dither,
                               country=country, piece=piece, client=client)
        import json

        data = json.loads((d / "mosaic.json").read_text(encoding="utf-8"))
        return {"scene_dir": str(d), "studs": f"{data['width']} x {data['height']}",
                "plates": data["width"] * data["height"] // 256, "tiles": data["width"] * data["height"],
                "colours": len(data["colours"]), "piece": data["piece"], "swapped": data["swapped"],
                "short": data["short"]}

    return await _run(go)


@server.tool()
@_guard
async def part_search(terms: str, category: str | None = None, limit: int = 20, printed: bool = False) -> dict:
    """Search LDraw parts by words ("slope 2 x 2", "tile round"), most common first. Printed and stickered
    variants are left out unless printed=true: they are rarely in stock. category: Brick, Plate, Tile, Slope..."""
    return {"parts": await _run(tools.part_search, terms, category, limit, printed)}


@server.tool()
@_guard
async def build_kit(scene_dir: str, country: str | None = None, mode: str | None = None, abroad: bool = False,
                    accept_buy_elsewhere: bool = False, offline_fixtures: str | None = None) -> dict:
    """Scene -> check -> live Brick Owl stock -> invisible swaps -> questions -> stores -> carts -> manual.
    country: ship-to code (default kit.toml). mode: fewest | cheapest | fastest. abroad: also use stores in
    other countries (offer it only after a redesign was considered). accept_buy_elsewhere: only after the user
    agreed that unbuyable parts go to buy-elsewhere.csv. Exit 3 means questions.md needs the user's answers."""
    from .pipeline import build

    def go():
        scene = load_scene(scene_dir)
        log: list[str] = []
        res = build(scene, _client(offline_fixtures), country=country, mode=mode, abroad=abroad or None,
                    accept_buy_elsewhere=accept_buy_elsewhere, say=log.append)
        reply = _outcome(res.code, log, scene.dir, ["questions.md", "notices.md", "bom.csv", "summary.md",
                                                     "manual/manual-print-A4.pdf", "manual/manual-reading.pdf"])
        reply["questions"] = [q.question for q in res.questions]
        if res.plan:
            carts = scene.out / "carts"
            reply["carts"] = sorted(str(p) for p in carts.glob("*")) if carts.exists() else []
            reply["buy_elsewhere_parts"] = sum(q for _, q in res.plan.buy_elsewhere)
        return reply

    return await _run(go)


@server.tool()
@_guard
async def order_check(scene_dir: str, order_ids: list[str] | None = None, order_file: str | None = None,
                      offline_fixtures: str | None = None) -> dict:
    """After checkout: compare the placed order with the parts list, swap from extra parts where allowed,
    rebuild the manual and sorting sheets from what was bought (out/as-bought/). order_ids: Brick Owl order
    numbers (one per store). order_file: CSV export. Neither: the last check, or else the planned carts."""
    from .pipeline import order_check as run

    def go():
        scene = load_scene(scene_dir)
        client = _client(offline_fixtures)
        items, label = tools.order_items(scene, client, order_file, order_ids)
        log: list[str] = []
        code = run(scene, client, items, label, say=log.append)
        return _outcome(code, log, scene.dir, ["as-bought/missing.md", "as-bought/notices.md",
                                               "as-bought/manual/manual-print-A4.pdf"])

    return await _run(go)


@server.tool()
@_guard
async def report_missing(scene_dir: str, parts: list[str], offline_fixtures: str | None = None) -> dict:
    """Parts the user found short while sorting, as ID:COLOUR:QTY, the colour as the sorting sheet names it or
    its LDraw number (e.g. "3005:Light Bluish Gray:2"). Added to earlier reports, then the order check runs
    again: swaps, missing.md and re-buy carts."""
    from .pipeline import order_check as run

    def go():
        scene = load_scene(scene_dir)
        client = _client(offline_fixtures)
        items, label = tools.order_items(scene, client)
        log: list[str] = []
        code = run(scene, client, items, label, also_missing=tools.missing_parts(scene, parts), say=log.append)
        return _outcome(code, log, scene.dir, ["as-bought/missing.md", "as-bought/manual/manual-print-A4.pdf"])

    return await _run(go)


def serve() -> None:
    from .agent import refresh_instructions
    from .net import use_system_certificates

    use_system_certificates()
    refresh_instructions(Path.cwd())  # the agent starts the server in its workspace: bring AGENTS.md up to date
    server.run("stdio")
