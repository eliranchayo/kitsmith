"""The kit page: one self-contained HTML file per build (out/kit.html) with the model to turn, the manual's steps
to browse (new parts tinted), each step's parts, one add-to-cart button per store, the notices and the downloads.
Everything is inlined (three.js as data URLs in an import map, the packed model, the part pictures), so it opens
from disk, offline, with no server and no tokens. `showcase=True` drops the carts and links to Kitsmith instead,
for a public page (the portfolio).
"""

from __future__ import annotations

import base64
import html
import json
import os
import re
import shutil
from importlib import resources
from pathlib import Path

from ..carts import CartFiles, button_form
from ..errors import KitsmithError
from ..manual import LDRAW_CREDIT, TRADEMARK, ManualResult
from ..notices import Notice
from ..render.pack import pack_ldr

REPO = "https://github.com/eliranchayo/kitsmith"
VENDOR = ("three.module.js", "LDrawLoader.js", "LDrawConditionalLineMaterial.js", "RoomEnvironment.js")


def _module(name: str) -> str:
    js = resources.files("kitsmith.render").joinpath(f"vendor/three/{name}").read_bytes()
    return "data:text/javascript;base64," + base64.b64encode(js).decode()


def _import_map() -> str:
    imports = {"three": _module("three.module.js")}
    imports.update({f"kitsmith/{n}": _module(n) for n in VENDOR[1:]})
    return json.dumps({"imports": imports})


def _raw(text: str) -> str:
    """Text for a <script type="text/plain"> block: it must not close the block early."""
    if "</script" in text.lower():
        raise KitsmithError("model text contains '</script': can't inline it in the kit page")
    return text


def _json(data: object) -> str:
    return json.dumps(data).replace("</", "<\\/")


def _href(target: Path, page: Path) -> str:
    return Path(os.path.relpath(target, page.parent)).as_posix()


def _carts(carts: CartFiles) -> str:
    rows = [f'<div class="store">{button_form(b)}<small>{b.cost:.2f} {html.escape(b.currency)} · opens Brick Owl '
            f"in a new tab</small></div>" for b in carts.buttons]
    rows += [f'<p class="note warn">{html.escape(s)} has no button: import its wanted list from the '
             f"<code>carts</code> folder into a Brick Owl wishlist.</p>" for s in carts.fallback]
    if carts.buy_elsewhere:
        rows.append('<p class="note warn">Some parts are not on Brick Owl: see <code>carts/buy-elsewhere.csv</code>.'
                    "</p>")
    return ('<h2>Buy the parts</h2><p class="hint">Log in to Brick Owl first, then press each button.</p>'
            + "".join(rows) + f'<script type="application/json" id="kitsmith-lots">{_json(carts.lots)}'
            "</script>")


def write_kit_page(path: Path, *, name: str, manual: ManualResult, lib: Path, carts: CartFiles | None,
                   notices: list[Notice], downloads: dict[str, Path], showcase: bool = False) -> Path:
    """Write the page to `path`. `downloads`: label -> file; links are relative to the page (a showcase copies the
    files next to it, so its folder can be hosted as it is)."""
    if manual.ldr is None:
        raise KitsmithError("the manual has no steps.ldr: build the manual first")
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    model, missing = pack_ldr(manual.ldr, lib)
    if missing:
        raise KitsmithError(f"LDraw library lacks: {', '.join(missing)}")
    links = []
    for label, f in downloads.items():
        if showcase:
            shutil.copyfile(f, path.parent / f.name)
            f = path.parent / f.name
        links.append([label, _href(f, path)])
    parts = sum(p.qty for s in manual.steps for p in s)
    data = {
        "name": name, "showcase": showcase, "parts": parts,
        # the step of each part, from Python: three.js counts two `0 STEP` lines in a row (an empty step) as one
        "stepOf": manual.placement_steps,
        "steps": [[{"pic": p.pic, "qty": p.qty, "name": p.name, "colour": p.colour} for p in s] for s in manual.steps],
        "notices": [{"what": n.what, "where": n.where, "why": n.why} for n in notices],
    }
    side = (f'<h2>Make your own</h2><p>Describe an idea or share a picture with your AI chat. Kitsmith designs the '
            f"model, checks which parts are in stock, fills the carts and writes the manual.</p>"
            f'<a class="btn" href="{REPO}" target="_blank" rel="noopener">Get Kitsmith on GitHub</a>'
            if showcase or carts is None else _carts(carts))
    values = {
        "title": html.escape(name),
        "importmap": _import_map(),
        "side": side,
        "downloads": "".join(f'<a class="btn" href="{html.escape(h)}">{html.escape(t)}</a>' for t, h in links),
        "credits": html.escape(f"{LDRAW_CREDIT} {TRADEMARK}"),
        "data": _json(data),
        "model": _raw(model),
        "ldconfig": _raw((lib / "LDConfig.ldr").read_text(encoding="utf-8", errors="replace")),
    }
    template = resources.files("kitsmith.companion").joinpath("page.html").read_text(encoding="utf-8")
    page = re.sub(r"\{\{(\w+)\}\}", lambda m: values[m.group(1)], template)  # one pass: inserted text stays as is
    path.write_text(page, encoding="utf-8")
    return path
