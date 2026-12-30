"""docs/brand/social-preview.png (1280 x 640): the picture GitHub shows when the repo link is shared.

    uv run python scripts/social_preview.py

Uses the reading-corner example's see-through render (run `kitsmith build` on it first). Upload the file by hand in
the repo's Settings > General > Social preview (GitHub has no API for it).
"""

from __future__ import annotations

import base64
from pathlib import Path

from playwright.sync_api import sync_playwright

from kitsmith.brand import font_face, logo_svg

ROOT = Path(__file__).resolve().parents[1]
RENDER = ROOT / "examples" / "reading-corner" / "out" / "manual" / "images" / "front34.png"
OUT = ROOT / "docs" / "brand" / "social-preview.png"

CSS = """
body { margin: 0 }
.card { width: 1280px; height: 640px; box-sizing: border-box; position: relative; overflow: hidden;
  background: #2a2d33; border-bottom: 14px solid #e3000b; display: grid; grid-template-columns: 1fr 500px; gap: 40px;
  align-items: center; padding: 0 64px; font-family: 'Kitsmith Sans', sans-serif; color: #fff }
.card::before { content: ""; position: absolute; inset: 0;
  background-image: radial-gradient(circle at 12px 11px, #3a3e46 6px, transparent 6.5px),
    radial-gradient(circle at 12px 13px, #1c1e22 6px, transparent 6.5px);
  background-size: 32px 32px; mask-image: linear-gradient(90deg, transparent 25%, #000 80%);
  -webkit-mask-image: linear-gradient(90deg, transparent 25%, #000 80%) }
.card > * { position: relative }
.logo { height: 150px; width: auto; display: block; margin-bottom: 26px }
h1 { margin: 0; font-size: 50px; line-height: 1.08; font-weight: 800; letter-spacing: -.02em }
p { margin: 18px 0 0; font-size: 24px; line-height: 1.4; color: #c9ced8; font-weight: 600; max-width: 600px }
.model { width: 500px; height: auto; display: block }
"""


def main() -> None:
    model = "data:image/png;base64," + base64.b64encode(RENDER.read_bytes()).decode()
    html = (f"<style>{font_face()}{CSS}</style><div class='card'><div>{logo_svg()}"
            f"<h1>From an idea to a brick kit you can buy and build</h1>"
            f"<p>Your AI agent designs it. Kitsmith checks it, finds the parts in stock, fills the carts and "
            f"writes the manual.</p></div><img class='model' src='{model}' alt=''></div>")
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1280, "height": 640})
        pg.set_content(html)
        pg.wait_for_timeout(300)
        pg.locator(".card").screenshot(path=str(OUT))
        b.close()
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
