"""Brick Owl API v1 (read-only calls), cached on disk. The key goes in a header and never prints.

Spike 2 (28.12.26): `catalog/id_list?type=Part&id_type=ldraw` maps LDraw ids to BOIDs directly;
`catalog/color_list` carries LDraw colour codes. Snapshots of both ship in kitsmith/data.
"""

from __future__ import annotations

import gzip
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from functools import cached_property
from importlib import resources
from pathlib import Path
from typing import Protocol

from ..config import Config
from ..errors import KitsmithError
from ..paths import cache_dir

API = "https://api.brickowl.com/v1"
DAY = 86_400


@dataclass(frozen=True)
class Offer:
    boid: str  # design-colour, e.g. 158788-92
    design: str
    color_id: str
    store_id: str
    store_name: str
    country: str  # the store's country
    price: float  # each, in `currency` (the store's base currency)
    qty: int
    condition: str
    currency: str
    minimum_order: float = 0.0
    lot_id: str = ""
    store_url: str = ""  # https://<store>.brickowl.com, where the add-to-cart form goes


def parse_offers(raw: object) -> list[Offer]:
    lots = list(raw.values()) if isinstance(raw, dict) else list(raw or [])  # type: ignore[union-attr]
    out = []
    for lot in lots:
        if not isinstance(lot, dict) or not lot.get("open"):
            continue
        boid = str(lot.get("boid", ""))
        design, _, colour = boid.partition("-")
        out.append(Offer(boid=boid, design=design, color_id=colour, store_id=str(lot.get("store_id", "")),
                         store_name=str(lot.get("store_name", "")), country=str(lot.get("country", "")),
                         price=float(lot.get("price") or 0), qty=int(float(lot.get("qty") or 0)),
                         condition=str(lot.get("con", "")), currency=str(lot.get("base_currency", "")),
                         minimum_order=float(lot.get("minimum_order") or 0),
                         lot_id=str(lot.get("lot_id", "")), store_url=str(lot.get("store_url", "") or "")))
    return out


def _load_gz(name: str) -> object:
    with resources.files("kitsmith.data").joinpath(name).open("rb") as f:
        return json.loads(gzip.decompress(f.read()).decode("utf-8"))


class BrickOwlClient(Protocol):
    def design_for(self, ldraw_id: str) -> str | None: ...
    def colour_for(self, ldraw_color: int) -> str | None: ...
    def availability(self, design: str, ship_to: str) -> list[Offer]: ...
    def ldraw_colour_for(self, bo_colour: str) -> int | None: ...
    def bricklink_ids(self, design: str, bo_colour: str) -> tuple[str, str] | None: ...


class _Catalog:
    """LDraw -> Brick Owl id maps from the shipped snapshot (or a refreshed copy in the cache)."""

    def __init__(self, cache: Path):
        self.cache = cache

    def _json(self, name: str) -> object:
        p = self.cache / name.removesuffix(".gz")
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else _load_gz(name)

    @cached_property
    def designs(self) -> dict[str, str]:
        out: dict[str, str] = {}
        for boid, ids in self._json("bo_idlist_ldraw.json.gz")["boids"].items():  # type: ignore[index]
            if "-" in boid:
                continue
            for i in ids:
                out.setdefault(str(i).lower(), boid)
        return out

    @cached_property
    def colours(self) -> dict[int, str]:
        out: dict[int, str] = {}
        for c in self._json("bo_color_list.json.gz").values():  # type: ignore[union-attr]
            for code in c.get("ldraw_ids") or []:
                if str(code).lstrip("-").isdigit():
                    out.setdefault(int(code), str(c["id"]))
        return out


    @cached_property
    def colours_back(self) -> dict[str, int]:
        return {bo: ld for ld, bo in sorted(self.colours.items(), reverse=True)}

    @cached_property
    def bl_parts(self) -> dict[str, str]:
        return {d: ids[0] for d, ids in self._json("bo_idlist_bl.json.gz").items() if ids}  # type: ignore[union-attr]

    @cached_property
    def bl_colours(self) -> dict[str, str]:
        out = {}
        for c in self._json("bo_color_list.json.gz").values():  # type: ignore[union-attr]
            ids = [b for b in (c.get("bl_ids") or []) if b is not None]
            if ids:
                out[str(c["id"])] = str(ids[0])
        return out


class _Lookups:
    """Catalog lookups shared by the real and the fake client."""

    catalog: _Catalog

    def design_for(self, ldraw_id: str) -> str | None:
        return self.catalog.designs.get(ldraw_id.lower())

    def colour_for(self, ldraw_color: int) -> str | None:
        return self.catalog.colours.get(int(ldraw_color))

    def ldraw_colour_for(self, bo_colour: str) -> int | None:
        return self.catalog.colours_back.get(str(bo_colour))

    def bricklink_ids(self, design: str, bo_colour: str) -> tuple[str, str] | None:
        part, colour = self.catalog.bl_parts.get(design), self.catalog.bl_colours.get(str(bo_colour))
        return (part, colour) if part and colour else None


class HttpBrickOwl(_Lookups):
    def __init__(self, config: Config, cache: Path | None = None, ttl: int = DAY):
        self._key = config.brickowl_key
        self.cache = Path(cache) if cache else cache_dir() / "brickowl"
        self.ttl = ttl
        self.catalog = _Catalog(self.cache)

    def availability(self, design: str, ship_to: str) -> list[Offer]:
        """Stores in the ship-to country first (the worldwide list is capped at 300 lots and rarely reaches them,
        live run 28.12.26), merged with the worldwide list for the "other countries" fallback."""
        local = parse_offers(self._get("catalog/availability", f"avail_{design}_{ship_to}_local", boid=design,
                                       country=ship_to, store_country=ship_to, limit=300))
        world = parse_offers(self._get("catalog/availability", f"avail_{design}_{ship_to}_world", boid=design,
                                       country=ship_to, limit=300))
        seen, out = set(), []
        for o in local + world:
            k = o.lot_id or (o.store_id, o.boid, o.price, o.qty)
            if k not in seen:
                seen.add(k)
                out.append(o)
        return out

    def list_orders(self) -> list[dict]:
        """The user's own purchases (buyer side). Never cached for long: orders change."""
        raw = self._get("order/list", "orders_customer", list_type="customer", _ttl=300)
        return list(raw.values()) if isinstance(raw, dict) else list(raw or [])  # type: ignore[arg-type]

    def order_items(self, order_id: str) -> object:
        # The id becomes part of a cache file name: digits only, so "../x" can't leave the cache.
        if not str(order_id).isdigit():
            raise KitsmithError(f"{order_id!r} is not a Brick Owl order number (digits only).")
        return self._get("order/items", f"order_items_{order_id}", order_id=order_id, list_type="customer", _ttl=300)

    def _get(self, path: str, name: str, _ttl: int | None = None, **params) -> object:
        self.cache.mkdir(parents=True, exist_ok=True)
        fn = self.cache / f"{name}.json"
        if fn.exists() and time.time() - fn.stat().st_mtime < (self.ttl if _ttl is None else _ttl):
            return json.loads(fn.read_text(encoding="utf-8"))
        if self._key is None:
            raise KitsmithError("No Brick Owl key yet. Run: kitsmith setup")
        url = f"{API}/{path}?{urllib.parse.urlencode(params)}"
        req = urllib.request.Request(url, headers={"Authorization": f"Bearer {self._key.reveal()}",
                                                   "User-Agent": "kitsmith"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                data = json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code == 401:
                raise KitsmithError("Brick Owl rejected the key. Run: kitsmith setup") from None
            if e.code == 403:
                raise KitsmithError(f"Brick Owl does not allow {path} for this key (HTTP 403). The key itself works; "
                                    "this one call is not open to it.") from None
            raise KitsmithError(f"Brick Owl {path} failed: HTTP {e.code}") from None
        except urllib.error.URLError as e:
            raise KitsmithError(f"Can't reach Brick Owl ({e.reason}). Check the connection and try again.") from None
        fn.write_text(json.dumps(data), encoding="utf-8")
        time.sleep(0.15)  # far below the 600 calls/minute limit
        return data
