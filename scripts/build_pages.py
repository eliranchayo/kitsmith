"""Build the GitHub Pages site: every example built offline, its showcase kit page (no carts) at /<example>/, and an
index page that links them.

    uv run python scripts/build_pages.py _site

The pages workflow (.github/workflows/pages.yml) runs this on every push to main.
"""

from __future__ import annotations

import html
import json
import shutil
import sys
from pathlib import Path

from kitsmith.brand import font_face, icon_uri, logo_svg
from kitsmith.cli import main as cli

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"
REPO = "https://github.com/eliranchayo/kitsmith"
ORDER = ["kitsmith-logo", "kitsmith-logo-mosaic", "reading-corner", "bus-stop", "bench", "sunset-mosaic"]
BLURB = {
    "kitsmith-logo": "The Kitsmith anvil as a standing brick sign, traced from the logo",
    "kitsmith-logo-mosaic": "The logo with its name, as an 80 x 48 tile mosaic",
    "reading-corner": "A cosy reading corner with a seated minifig",
    "bus-stop": "A bus stop with a minifig waiting",
    "bench": "A park bench and a street lamp",
    "sunset-mosaic": "A pixel-art sunset, 32 x 32 tiles",
}

CSS = """
:root { --bg:#f4f5f7; --card:#fff; --ink:#1b2229; --muted:#5d6670; --line:#e1e4e8; --red:#c8102e }
@media (prefers-color-scheme: dark) { :root { --bg:#14171c; --card:#1d2128; --ink:#eef0f3; --muted:#a3abb5;
  --line:#2c323b } }
* { box-sizing:border-box }
body { margin:0; background:var(--bg); color:var(--ink); font:16px/1.5 'Kitsmith Sans', system-ui, sans-serif }
main { max-width:1080px; margin:0 auto; padding:40px max(16px, env(safe-area-inset-left, 0px)) 64px }
header { display:flex; flex-wrap:wrap; align-items:center; gap:24px; margin-bottom:32px }
header .logo { height:96px; width:auto }
h1 { font-size:28px; margin:0 0 6px; text-wrap:balance }
header p { margin:0; color:var(--muted); max-width:60ch }
.grid { display:grid; grid-template-columns:repeat(auto-fill, minmax(300px, 1fr)); gap:20px }
.card { background:var(--card); border:1px solid var(--line); border-radius:16px; padding:20px; min-width:0 }
.card h2 { font-size:19px; margin:0 0 4px }
.card p { margin:0 0 12px; color:var(--muted) }
.chips { display:flex; flex-wrap:wrap; gap:6px; margin-bottom:14px }
.chips span { border:1px solid var(--line); border-radius:99px; padding:2px 10px; font-size:13px }
.card a.open { display:inline-block; background:var(--red); color:#fff; text-decoration:none; font-weight:700;
  padding:8px 16px; border-radius:99px }
.card a.pdf { margin-left:12px; color:var(--ink); font-size:14px }
footer { margin-top:40px; color:var(--muted); font-size:13px }
footer a { color:inherit }
"""


def build(example: Path) -> dict:
    """Build an example offline and return the kit page's summary (pieces, steps...)."""
    code = cli(["build", str(example), "--offline-fixtures", str(example / "offline-stock.json"),
                "--accept-buy-elsewhere"])
    if code != 0:
        raise SystemExit(f"{example.name}: build exited {code}")
    page = (example / "out" / "showcase" / "kit.html").read_text(encoding="utf-8")
    start = page.index('"summary": ') + len('"summary": ')
    summary, _ = json.JSONDecoder().raw_decode(page, start)
    return summary


def card(name: str, title: str, summary: dict) -> str:
    chips = [f"{summary['pieces']} pieces"]
    if "studs" in summary:
        chips += [f"{summary['studs']} studs", f"{summary['plates']} plates"]
    else:
        chips += [f"{summary['steps']} steps", f"{summary['bags']} bag{'s' if summary['bags'] > 1 else ''}"]
    return (f'<article class="card"><h2>{html.escape(title)}</h2><p>{html.escape(BLURB.get(name, ""))}</p>'
            f'<div class="chips">{"".join(f"<span>{c}</span>" for c in chips)}</div>'
            f'<a class="open" href="{name}/kit.html">Open the kit page</a>'
            f'<a class="pdf" href="{name}/manual-print-A4.pdf">Manual (PDF)</a></article>')


def main(out_dir: str) -> None:
    out = Path(out_dir)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    cards = []
    for name in ORDER:
        ex = EXAMPLES / name
        summary = build(ex)
        shutil.copytree(ex / "out" / "showcase", out / name)
        title = next(line.split("=", 1)[1].strip().strip('"') for line in (ex / "kit.toml").read_text(
            encoding="utf-8").splitlines() if line.startswith("name"))
        cards.append(card(name, title, summary))
    page = (f'<!doctype html><html lang="en"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width, initial-scale=1">'
            f'<title>Kitsmith examples</title><link rel="icon" type="image/png" href="{icon_uri()}">'
            f"<style>{font_face()}{CSS}</style></head><body><main><header>{logo_svg()}<div>"
            f"<h1>Example kits</h1><p>Each one was designed with Kitsmith and built offline from made-up example "
            f"stores. Open a kit page to turn the model in 3D and step through the build.</p></div></header>"
            f'<section class="grid">{"".join(cards)}</section>'
            f'<footer><a href="{REPO}">Kitsmith on GitHub</a>. LEGO&reg; is a trademark of the LEGO Group, which does '
            f"not sponsor, authorize, or endorse this project.</footer></main></body></html>\n")
    (out / "index.html").write_text(page, encoding="utf-8")
    print(f"wrote {out} ({len(cards)} kits)")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "_site")
