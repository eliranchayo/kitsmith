"""Images for the README: renders and manual pages of an example scene, after `kitsmith build`.

    uv run python scripts/readme_images.py examples/reading-corner reading-corner

Writes docs/images/<name>-*.png (render, cover, sorting sheet, bag page, step pages, minifig, final page).
"""

import shutil
import sys
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

OUT = Path("docs/images")


def shrink(path: Path, width: int) -> None:
    im = Image.open(path)
    if im.width > width:
        im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
    im.save(path, optimize=True)


def main(scene_dir: str, name: str) -> None:
    out = Path(scene_dir) / "out"
    OUT.mkdir(parents=True, exist_ok=True)
    for view in ("front34", "right34"):
        dst = OUT / f"{name}-{view}.png"
        shutil.copy(out / "preview" / f"{view}.png", dst)
        shrink(dst, 720)
    html = (out / "manual" / "manual.html").resolve()
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1100, "height": 1500}, device_scale_factor=1)
        pg.goto(html.as_uri())
        pg.evaluate("document.body.className = 'print'")
        pages = pg.locator(".page")
        picks = {"cover": ".page.cover", "sorting": ".page.sorting.store", "bags": ".page.sorting.bags",
                 "labels": ".page.bag-labels", "minifig": ".page.figure", "bag": ".page.bag-open",
                 "final": ".page.final"}
        for label, sel in picks.items():
            loc = pg.locator(sel).first
            if loc.count():
                dst = OUT / f"{name}-page-{label}.png"
                loc.screenshot(path=str(dst))
                shrink(dst, 560)
        steps = pg.locator(".page.steps")  # one or two steps to a page
        for label, k in (("first", 0), ("last", steps.count() - 1)):
            dst = OUT / f"{name}-page-steps-{label}.png"
            steps.nth(k).screenshot(path=str(dst))
            shrink(dst, 560)
        print(f"{pages.count()} pages; wrote", sorted(x.name for x in OUT.glob(f"{name}-*")))
        b.close()


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
