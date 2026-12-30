"""Screenshots of an example's kit page (out/kit.html) for the README, after `kitsmith build`.

    uv run python scripts/readme_kitpage.py examples/reading-corner reading-corner

Writes docs/images/<name>-kit-*.png: the Build tab (light and dark), the Buy and Parts tabs, a phone, and the
picture the finished step saves.
"""

import base64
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
    page = (Path(scene_dir) / "out" / "kit.html").resolve().as_uri()
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch()

        def open_page(width: int, height: int, scheme: str = "light"):
            pg = b.new_page(viewport={"width": width, "height": height}, color_scheme=scheme, device_scale_factor=2)
            pg.goto(page)
            pg.wait_for_function("window.kitsmithPage && kitsmithPage.ready", timeout=60_000)
            return pg

        def shot(pg, label: str, width: int) -> None:
            dst = OUT / f"{name}-kit-{label}.png"
            pg.screenshot(path=str(dst))
            shrink(dst, width)

        pg = open_page(1280, 860)
        steps = pg.evaluate("kitsmithPage.steps")
        pg.evaluate(f"kitsmithPage.show({max(2, steps // 2)})")
        pg.wait_for_timeout(1500)
        shot(pg, "build", 1280)
        for tab in ("buy", "parts"):
            pg.click(f"#tab-{tab}")
            if tab == "parts":
                for k in range(3):
                    pg.check(f"#partsList input >> nth={k}")
            pg.wait_for_timeout(300)
            shot(pg, tab, 1280)
        pg.click("#tab-build")
        pg.evaluate(f"kitsmithPage.show({steps})")
        picture = pg.evaluate("kitsmithPage.picture()")
        dst = OUT / f"{name}-kit-picture.png"
        dst.write_bytes(base64.b64decode(picture.split(",", 1)[1]))
        shrink(dst, 800)
        pg = open_page(1280, 860, "dark")
        pg.evaluate(f"kitsmithPage.show({max(2, steps // 2) + 1})")
        pg.wait_for_timeout(1500)
        shot(pg, "dark", 1280)
        pg = open_page(400, 860)
        pg.evaluate("kitsmithPage.show(3)")
        pg.wait_for_timeout(1500)
        shot(pg, "phone", 400)
        b.close()
    print("wrote", sorted(x.name for x in OUT.glob(f"{name}-kit-*")))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
