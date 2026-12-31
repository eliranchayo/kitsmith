"""docs/images/kit-page.gif: the kit page in motion (the steps, the finished model, the Buy and Parts tabs).

    uv run python scripts/readme_gif.py examples/reading-corner

Run after `kitsmith build` on the example. Frames are screenshots, so the GIF shows the page as it really is.
"""

from __future__ import annotations

import io
import sys
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

OUT = Path("docs/images/kit-page.gif")
WIDTH = 880  # px wide in the GIF


def main(scene_dir: str) -> None:
    page = (Path(scene_dir) / "out" / "kit.html").resolve().as_uri()
    frames: list[tuple[Image.Image, int]] = []  # (frame, ms)
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1180, "height": 760}, device_scale_factor=1)
        pg.goto(page)
        pg.wait_for_function("window.kitsmithPage && kitsmithPage.ready", timeout=60_000)
        pg.evaluate("window.scrollTo(0, 0)")

        def grab(ms: int) -> None:
            im = Image.open(io.BytesIO(pg.screenshot())).convert("RGB")
            frames.append((im.resize((WIDTH, round(im.height * WIDTH / im.width)), Image.Resampling.LANCZOS), ms))

        steps = pg.evaluate("kitsmithPage.steps")
        for k in range(1, steps + 1):
            pg.evaluate(f"kitsmithPage.show({k})")
            pg.wait_for_timeout(900)  # the new parts drop in
            grab(650 if k < steps else 400)
        for _ in range(5):  # the finished model turns
            pg.wait_for_timeout(450)
            grab(220)
        for tab in ("buy", "parts"):
            pg.click(f"#tab-{tab}")
            if tab == "parts":
                for k in range(3):
                    pg.check(f"#partsList input >> nth={k}")
            pg.wait_for_timeout(300)
            grab(1800)
        b.close()
    pal = [f.quantize(colors=128, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE) for f, _ in frames]
    pal[0].save(OUT, save_all=True, append_images=pal[1:], duration=[ms for _, ms in frames], loop=0, optimize=True)
    print(f"wrote {OUT} ({OUT.stat().st_size // 1024} KB, {len(frames)} frames)")


if __name__ == "__main__":
    main(sys.argv[1])
