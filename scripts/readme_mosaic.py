"""README images for the mosaic example, after `kitsmith build examples/sunset-mosaic`.

    uv run python scripts/readme_mosaic.py

Writes docs/images/sunset-mosaic.png (the finished mosaic) and docs/images/sunset-mosaic-chart.png (the third
chart page: rows 9 to 12 of plate 1).
"""

from __future__ import annotations

import shutil
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "examples" / "sunset-mosaic" / "out" / "manual"
IMAGES = ROOT / "docs" / "images"


def main() -> None:
    shutil.copyfile(OUT / "images" / "mosaic.png", IMAGES / "sunset-mosaic.png")
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 900, "height": 1200})
        pg.goto((OUT / "manual.html").as_uri())
        pg.wait_for_timeout(300)
        pg.locator(".page.chart").nth(2).screenshot(path=str(IMAGES / "sunset-mosaic-chart.png"))
        b.close()
    print("wrote docs/images/sunset-mosaic.png and sunset-mosaic-chart.png")


if __name__ == "__main__":
    main()
