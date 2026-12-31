"""The kit page: one self-contained HTML file per build (out/kit.html). Build tab: the model to turn, the manual's
steps (new parts drop in, earlier ones fade back), each step's parts, a step strip, the finished build. Buy tab: one
add-to-cart button per store, the totals, the notices. Parts tab: a checklist for sorting. Light and dark themes.
Everything is inlined (three.js as data URLs in an import map, the packed model, the part pictures), so it opens
from disk, offline, with no server and no tokens. `showcase=True` drops the carts and links to Kitsmith instead,
for a public page (the portfolio).
"""

from __future__ import annotations

import base64
import html
import io
import json
import os
import re
import shutil
from collections import Counter
from importlib import resources
from pathlib import Path

from ..brand import font_face, icon_uri, logo_svg
from ..carts import CartFiles, button_form
from ..errors import KitsmithError
from ..manual import ManualResult
from ..notices import Notice
from ..render.pack import pack_ldr
from ..stores import StorePlan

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
FOOTER = (f'<span>Built with {HEART}</span>'
          f'<a href="{REPO}" target="_blank" rel="noopener">{GITHUB_ICON}GitHub</a>'
          f'<a href="{LINKEDIN}" target="_blank" rel="noopener">{LINKEDIN_ICON}LinkedIn</a>')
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


def _clear(png: bytes, width: int | None = None) -> str:
    """A PNG data URI with the flat render background made transparent (soft edge), optionally scaled down."""
    from PIL import Image

    img = Image.open(io.BytesIO(png)).convert("RGBA")
    if width and img.width > width:
        img = img.resize((width, round(img.height * width / img.width)), Image.Resampling.LANCZOS)
    w, h = img.size
    border = [img.getpixel((x, y)) for x in range(0, w, max(1, w // 40)) for y in (0, h - 1)]
    see_through = all(px[3] < 255 for px in border)  # type: ignore[index]  # rendered without a backdrop
    bg = Counter(px[:3] for px in border).most_common(1)[0][0]  # type: ignore[index]
    px = img.load()
    assert px is not None
    for y in range(0 if see_through else h):  # nothing to key out when the backdrop is already clear
        for x in range(w):
            r, g, b, a = px[x, y]  # type: ignore[misc]
            d = abs(r - bg[0]) + abs(g - bg[1]) + abs(b - bg[2])
            if d < 40:
                px[x, y] = (r, g, b, 0 if d < 12 else int(a * (d - 12) / 28))
    buf = io.BytesIO()
    img.save(buf, "PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def _buy(carts: CartFiles, plan: StorePlan | None) -> str:
    """The Buy tab: one card per store (its add-to-cart form), the stores without a button, the parts elsewhere."""
    ship = plan.shipping if plan else 0.0
    cards = []
    for b in carts.buttons:
        cur = html.escape(b.currency)
        cards.append(f'<article class="store" data-store="{html.escape(b.store)}"><div class="store-head">'
                     f'<h3>{html.escape(b.store)}</h3><span class="done-mark" aria-hidden="true">&#10003;</span></div>'
                     f'<p class="store-meta"><b>{b.parts}</b> parts · <b>{b.cost:.2f}</b> {cur}'
                     + (f" · shipping about {ship:.0f} {cur}" if ship else "")
                     + f'</p>{button_form(b)}<p class="opened-note">Cart opened. Press again to reopen it.</p>'
                     "</article>")
    for s in carts.fallback:
        file = carts.fallback_files.get(s)
        where = (f"<code>carts/{html.escape(file)}</code>" if file
                 else "its wanted list from the <code>carts</code> folder")
        cards.append(f'<article class="store fallback"><h3>{html.escape(s)}</h3><p>No button for this store: import '
                     f"{where} into a Brick Owl wishlist, then buy it from {html.escape(s)}.</p></article>")
    if carts.buy_elsewhere:
        cards.append('<article class="store fallback"><h3>Not on Brick Owl</h3><p>Some parts can\'t be bought at '
                     "these stores: see <code>carts/buy-elsewhere.csv</code>.</p></article>")
    return "".join(cards) + f'<script type="application/json" id="kitsmith-lots">{_json(carts.lots)}</script>'


def write_kit_page(path: Path, *, name: str, manual: ManualResult, lib: Path, carts: CartFiles | None,
                   notices: list[Notice], downloads: dict[str, Path], showcase: bool = False,
                   plan: StorePlan | None = None) -> Path:
    """Write the page to `path`. `downloads`: label -> file; links are relative to the page (a showcase copies the
    files next to it, so its folder can be hosted as it is). `plan` gives the totals on the Buy tab."""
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
    seen: dict[str, str] = {}

    def clear(uri: str) -> str:
        if uri and uri not in seen:
            seen[uri] = _clear(base64.b64decode(uri.split(",", 1)[1]))
        return seen.get(uri, "")

    parts = manual.pieces or sum(p.qty for s in manual.steps for p in s)  # the same count as the manual cover
    buying = carts is not None and not showcase
    stores = (len(carts.buttons) + len(carts.fallback)) if carts is not None and buying else 0
    data = {
        "name": name, "parts": parts, "showcase": showcase,
        # the step of each part, from Python: three.js counts two `0 STEP` lines in a row (an empty step) as one
        "stepOf": manual.placement_steps,
        "steps": [[{"pic": clear(p.pic), "qty": p.qty, "name": p.name, "colour": p.colour} for p in s]
                  for s in manual.steps],
        # small step pictures for the step strip, then the finished build
        "thumbs": [_clear(f.read_bytes(), 240) for f in manual.step_images]
                  + ([_clear(manual.hero.read_bytes(), 240)] if manual.hero else []),
        "bags": manual.step_bags,
        "view": {"az": manual.view[0], "el": manual.view[1]},  # the start view: the manual's picture angle
        "notices": [{"what": n.what, "where": n.where, "why": n.why} for n in notices],
        "summary": {
            "pieces": parts, "steps": len(manual.steps),
            **({"studs": f"{manual.mosaic[0]} x {manual.mosaic[1]}",
                "plates": manual.mosaic[0] * manual.mosaic[1] // 256}
               if manual.mosaic else {}), "bags": max(manual.step_bags or [1]), "stores": stores,
            "partsTotal": round(plan.parts_total, 2) if plan and stores else 0,
            "shipping": round(plan.shipping * len(plan.stores), 2) if plan and stores else 0,
            "total": plan.total if plan and stores else 0, "currency": plan.currency if plan else "",
            "estimate": bool(plan and plan.converted),
        },
    }
    values = {
        "title": html.escape(name),
        "font": font_face(),
        "importmap": _import_map(),
        "logo": logo_svg(),
        "icon": icon_uri(),
        "cta": (f'<a class="cta" href="{REPO}" target="_blank" rel="noopener">Make your own kit</a>'
                if showcase else ""),
        "buy": _buy(carts, plan) if buying and carts is not None else "",
        "downloads": "".join(f'<a class="btn ghost" href="{html.escape(h)}" target="_blank" rel="noopener">'
                             f"{html.escape(t)}</a>" for t, h in links),
        "footer": FOOTER,
        "data": _json(data),
        "model": _raw(model),
        "ldconfig": _raw((lib / "LDConfig.ldr").read_text(encoding="utf-8", errors="replace")),
    }
    template = resources.files("kitsmith.companion").joinpath("page.html").read_text(encoding="utf-8")
    page = re.sub(r"\{\{(\w+)\}\}", lambda m: values[m.group(1)], template)  # one pass: inserted text stays as is
    path.write_text(page, encoding="utf-8")
    return path
