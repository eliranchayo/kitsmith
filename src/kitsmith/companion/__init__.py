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

from ..brand import logo_svg
from ..carts import CartFiles, button_form
from ..errors import KitsmithError
from ..manual import ManualResult
from ..notices import Notice
from ..render.pack import pack_ldr

REPO = "https://github.com/eliranchayo/kitsmith"
LINKEDIN = "https://www.linkedin.com/in/eliran-chayo"
_HEART_ROWS = (".XX.XX.", "XXXXXXX", "XXXXXXX", ".XXXXX.", "..XXX..", "...X...")
HEART = ('<svg class="heart" viewBox="0 0 7 6" aria-label="love" role="img">'
         + "".join(f'<rect x="{x}" y="{y}" width="1" height="1" fill="#e0314b"/>'
                   for y, row in enumerate(_HEART_ROWS) for x, c in enumerate(row) if c == "X") + "</svg>")
GITHUB_PATH = ("M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01"
               ".37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72"
               " 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08"
               "-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27.68 0 1.36.09 2 .27 1.53-1.04 2.2-."
               "82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.5"
               "4 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.013 8.013 0 0 0 16 8c0-4.42-3.58-8-8-8z")
GITHUB_ICON = f'<svg viewBox="0 0 16 16" aria-hidden="true"><path fill="currentColor" d="{GITHUB_PATH}"/></svg>'
LINKEDIN_ICON = ('<svg viewBox="0 0 16 16" aria-hidden="true"><rect width="16" height="16" rx="3" fill="#0a66c2"/>'
                 '<rect x="3.3" y="6.3" width="2.2" height="6.6" fill="#fff"/><circle cx="4.4" cy="4.2" r="1.3" '
                 'fill="#fff"/><path fill="#fff" d="M7.3 6.3h2.1v.9c.3-.6 1.1-1.1 2.2-1.1 2 0 2.4 1.3 2.4 3v3.8h-2.2'
                 'V9.6c0-.8-.1-1.7-1.1-1.7s-1.2.8-1.2 1.7v3.3H7.3z"/></svg>')
FOOTER = (f'<div class="made"><span>Built with {HEART}</span>'
          f'<a href="{REPO}" target="_blank" rel="noopener">{GITHUB_ICON}GitHub</a>'
          f'<a href="{LINKEDIN}" target="_blank" rel="noopener">{LINKEDIN_ICON}LinkedIn</a></div>')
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
        "downloads": "".join(f'<a class="btn" href="{html.escape(h)}" target="_blank" rel="noopener">'
                             f"{html.escape(t)}</a>" for t, h in links),
        "footer": FOOTER,
        "logo": logo_svg(),
        "data": _json(data),
        "model": _raw(model),
        "ldconfig": _raw((lib / "LDConfig.ldr").read_text(encoding="utf-8", errors="replace")),
    }
    template = resources.files("kitsmith.companion").joinpath("page.html").read_text(encoding="utf-8")
    page = re.sub(r"\{\{(\w+)\}\}", lambda m: values[m.group(1)], template)  # one pass: inserted text stays as is
    path.write_text(page, encoding="utf-8")
    return path
