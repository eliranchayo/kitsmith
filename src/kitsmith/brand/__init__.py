"""The Kitsmith brand: the logo (brand/logo.svg, built by scripts/make_logo.py) and the page typeface."""

from __future__ import annotations

from importlib import resources


def logo_svg(cls: str = "logo") -> str:
    """The logo as inline SVG markup with `class="<cls>"`."""
    svg = resources.files("kitsmith.brand").joinpath("logo.svg").read_text(encoding="utf-8").strip()
    return svg.replace("<svg ", f'<svg class="{cls}" ', 1)


def font_face(family: str = "Kitsmith Sans") -> str:
    """@font-face for Plus Jakarta Sans (SIL Open Font License), inlined so pages work offline."""
    import base64

    ttf = resources.files("kitsmith.brand").joinpath("PlusJakartaSans-subset.ttf").read_bytes()
    return (f"@font-face{{font-family:'{family}';font-weight:200 800;font-display:swap;"
            f"src:url(data:font/ttf;base64,{base64.b64encode(ttf).decode()}) format('truetype')}}")
