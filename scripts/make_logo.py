"""Build the brand files from docs/brand/logo-master.png, the brick anvil sticker with "Kitsmith" on it (see-through
around the yellow rim):

- src/kitsmith/brand/logo.svg: the sticker as an inlined picture, for the kit page and the manual
- docs/brand/logo.png: the README header
- src/kitsmith/brand/icon.png: the browser tab icon, the sticker without the name (too small to read at 64 x 64)

Usage: uv run python scripts/make_logo.py
"""

from __future__ import annotations

import base64
import io
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
MASTER = ROOT / "docs" / "brand" / "logo-master.png"
OUT = ROOT / "src" / "kitsmith" / "brand" / "logo.svg"
PNG = ROOT / "docs" / "brand" / "logo.png"
ICON = ROOT / "src" / "kitsmith" / "brand" / "icon.png"
W = 640  # the inlined picture's width: sharp at header and print size, light enough to inline
README_W = 720
NAME_BOX = (0.24, 0.17, 0.86, 0.53)  # where the name sits, as parts of the width and height
BODY = (0.53, 0.62)  # a point on the red body, its colour paints the name out of the icon


def _png(im: Image.Image, colours: int) -> bytes:
    small = im.quantize(colors=colours, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
    buf = io.BytesIO()
    small.save(buf, "PNG", optimize=True)
    return buf.getvalue()


def write_icon(master: Image.Image) -> None:
    """The sticker with the name painted over in body red, centred on a see-through 64 x 64 square."""
    im = master.copy()
    red = im.getpixel((round(BODY[0] * im.width), round(BODY[1] * im.height)))
    x0, y0, x1, y1 = (round(f * s) for f, s in zip(NAME_BOX, (im.width, im.height) * 2, strict=True))
    im.paste(Image.new("RGBA", (x1 - x0, y1 - y0), red), (x0, y0))  # type: ignore[arg-type]
    k = 62 / max(im.size)
    im = im.resize((round(im.width * k), round(im.height * k)), Image.Resampling.LANCZOS)
    sq = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    sq.alpha_composite(im, ((64 - im.width) // 2, (64 - im.height) // 2))
    sq.save(ICON, optimize=True)
    print(f"wrote {ICON}")


def main() -> None:
    master = Image.open(MASTER).convert("RGBA")
    write_icon(master)
    h = round(master.height * W / master.width)
    pic = master.resize((W, h), Image.Resampling.LANCZOS)
    uri = "data:image/png;base64," + base64.b64encode(_png(pic, 128)).decode()
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {h}" role="img" aria-label="Kitsmith">'
           f'<title>Kitsmith</title><image href="{uri}" width="{W}" height="{h}"/></svg>\n')
    OUT.write_text(svg, encoding="utf-8")
    print(f"wrote {OUT} ({len(svg)} bytes)")
    readme = master.resize((README_W, round(master.height * README_W / master.width)), Image.Resampling.LANCZOS)
    PNG.write_bytes(_png(readme, 192))
    print(f"wrote {PNG}")


if __name__ == "__main__":
    main()
