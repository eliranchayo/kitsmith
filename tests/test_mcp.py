"""The MCP server over a real stdio session, the way an agent talks to it."""

import json
import os
import sys

import anyio
import pytest
from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client

from kitsmith.ldraw_lib import find_ldraw_library

needs_lib = pytest.mark.skipif(find_ldraw_library() is None, reason="LDraw library not installed")


def _session_call(calls: list[tuple[str, dict]]):
    async def go():
        params = StdioServerParameters(command=sys.executable, args=["-m", "kitsmith", "mcp"], env=dict(os.environ))
        async with stdio_client(params) as (read, write), ClientSession(read, write) as s:
            await s.initialize()
            names = {t.name for t in (await s.list_tools()).tools}
            return names, [await s.call_tool(n, a) for n, a in calls]

    return anyio.run(go)


def _json(result) -> dict:
    text = "".join(c.text for c in result.content if c.type == "text")
    return json.loads(text)


def test_tools_listed_and_key_never_shown(monkeypatch):
    monkeypatch.setenv("KITSMITH_BRICKOWL_KEY", "sekret-key-123")
    names, (st, ps) = _session_call([("status", {}), ("part_search", {"terms": "slope 2 x 2", "limit": 5})])
    assert {"status", "check_scene", "render_scene", "part_search", "build_kit", "order_check",
            "report_missing", "make_mosaic"} <= names
    text = "".join(c.text for c in st.content if c.type == "text")
    assert "sekret-key-123" not in text and "saved" in text
    ids = [p["ldraw_id"] for p in _json(ps)["parts"]]
    assert ids[0] == "3039" and not any("p" in i[4:] for i in ids)


def test_bad_input_is_a_plain_error(tmp_path):
    _, (r, s) = _session_call([("check_scene", {"scene_dir": str(tmp_path)}),
                               ("part_search", {"terms": "brick", "limit": 0})])
    assert "No scene.py" in _json(r)["error"]
    assert "limit" in _json(s)["error"]


@needs_lib
@pytest.mark.render
def test_render_and_build_offline(bench_dir):
    d = bench_dir
    fx = str(d / "offline-stock.json")
    _, (img, built) = _session_call([
        ("render_scene", {"scene_dir": str(d), "views": ["front34", "top"]}),
        ("build_kit", {"scene_dir": str(d), "offline_fixtures": fx, "accept_buy_elsewhere": True}),
    ])
    assert [c.type for c in img.content].count("image") == 2
    b = _json(built)
    assert b["exit_code"] == 0, b
    assert any(f.endswith("manual-print-A4.pdf") for f in b["files"])
    assert b["carts"]
