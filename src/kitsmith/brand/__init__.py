"""The Kitsmith logo (brand/logo.svg, built by scripts/make_logo.py), inlined wherever it is shown."""

from __future__ import annotations

from importlib import resources


def logo_svg(cls: str = "logo") -> str:
    """The logo as inline SVG markup with `class="<cls>"`."""
    svg = resources.files("kitsmith.brand").joinpath("logo.svg").read_text(encoding="utf-8").strip()
    return svg.replace("<svg ", f'<svg class="{cls}" ', 1)
