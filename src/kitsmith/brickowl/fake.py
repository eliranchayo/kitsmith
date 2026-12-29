"""In-memory Brick Owl for tests and offline runs: real id snapshots, made-up stores and stock."""

from __future__ import annotations

import json
from pathlib import Path

from ..config import Config
from .client import HttpBrickOwl, Offer, _Lookups


class FakeBrickOwl(_Lookups):
    def __init__(self, offers: list[Offer], extra_designs: dict[str, str] | None = None):
        self.catalog = HttpBrickOwl(Config(brickowl_key=None), cache=Path("/nonexistent-kitsmith-cache")).catalog
        self.offers = offers
        self.extra = {k.lower(): v for k, v in (extra_designs or {}).items()}
        self.calls: list[tuple[str, str]] = []

    def design_for(self, ldraw_id: str) -> str | None:
        return self.extra.get(ldraw_id.lower()) or super().design_for(ldraw_id)

    def availability(self, design: str, ship_to: str) -> list[Offer]:
        self.calls.append((design, ship_to))
        return [o for o in self.offers if o.design == design]

    @classmethod
    def from_json(cls, path: Path) -> FakeBrickOwl:
        """Offline fixture: {"offers": [Offer fields...]}."""
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls([Offer(**o) for o in data["offers"]], data.get("extra_designs"))
