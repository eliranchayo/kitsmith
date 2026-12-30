"""The Kitsmith brand: the logo and the tab icon (brand/logo.svg and brand/icon.png, built by scripts/make_logo.py) and
the page typeface."""

from __future__ import annotations

from importlib import resources


def logo_svg(cls: str = "logo") -> str:
    """The logo as inline SVG markup with `class="<cls>"`."""
    svg = resources.files("kitsmith.brand").joinpath("logo.svg").read_text(encoding="utf-8").strip()
    return svg.replace("<svg ", f'<svg class="{cls}" ', 1)


def icon_uri() -> str:
    """The tab icon (the anvil alone, 64 x 64 PNG) as a data URI, so pages work offline."""
    import base64

    png = resources.files("kitsmith.brand").joinpath("icon.png").read_bytes()
    return "data:image/png;base64," + base64.b64encode(png).decode()


def font_face(family: str = "Kitsmith Sans") -> str:
    """@font-face for Plus Jakarta Sans (SIL Open Font License), inlined so pages work offline."""
    import base64

    ttf = resources.files("kitsmith.brand").joinpath("PlusJakartaSans-subset.ttf").read_bytes()
    return (f"@font-face{{font-family:'{family}';font-weight:200 800;font-display:swap;"
            f"src:url(data:font/ttf;base64,{base64.b64encode(ttf).decode()}) format('truetype')}}")
