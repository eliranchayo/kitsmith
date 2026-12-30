"""Sunset mosaic: a mosaic made by `kitsmith mosaic` from picture.png. The tiles are in mosaic.json."""

from pathlib import Path

from kitsmith.mosaic import load_mosaic


def build():
    return load_mosaic(Path(__file__).with_name("mosaic.json"))
