"""Kitsmith logo mosaic, made by `kitsmith mosaic picture.png ... --width 80 --colours 5`. Tiles in mosaic.json."""

from pathlib import Path

from kitsmith.mosaic import load_mosaic


def build():
    return load_mosaic(Path(__file__).with_name("mosaic.json"))
