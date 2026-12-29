"""The API reference printed by `python -m kitsmith` (no arguments) and `kitsmith api`, from the docstrings."""

from __future__ import annotations

import inspect


def _doc(obj) -> str:
    return inspect.cleandoc(obj.__doc__ or "").strip()


def _sig(fn) -> str:
    return f"{fn.__name__}{inspect.signature(fn)}".replace("'", "")


def reference() -> str:
    from . import __version__, gate, mcp_server, pipeline, scene, tools

    out = [f"# Kitsmith {__version__} API reference", "",
           "Agents: read AGENTS.md (written by `kitsmith new`) for the workflow. BrickLayer's own reference:",
           "`python -m bricklayer`.", "", "## MCP tools (`kitsmith mcp`, stdio)", ""]
    for name in ("status", "check_scene", "render_scene", "part_search", "build_kit", "order_check",
                 "report_missing"):
        fn = getattr(mcp_server, name)
        out += [f"### `{_sig(inspect.unwrap(fn))}`", "", _doc(fn), ""]
    out += ["## Python API", ""]
    for fn in (scene.load_scene, gate.check, pipeline.build, pipeline.order_check, tools.part_search,
               tools.preview, tools.status, tools.order_items, tools.missing_parts):
        out += [f"### `{fn.__module__}.{_sig(fn)}`", "", _doc(fn) or "(no description)", ""]
    out += ["## Scene folder", "", _doc(scene), "",
            "`kit.toml` keys: name, country, mode (fewest | cheapest | fastest), bags, abroad, pinned_stores,",
            "excluded_stores, shipping.", "",
            "## Exit codes", ""] + [f"- {k}: {v}" for k, v in tools.EXIT_MEANING.items()]
    return "\n".join(out) + "\n"
