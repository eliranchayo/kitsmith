import io
import json
import urllib.error

import pytest

from kitsmith.brickowl.client import HttpBrickOwl, Offer, parse_offers
from kitsmith.config import Config, Secret, load_config, save_key
from kitsmith.errors import KitsmithError

KEY = "abc123SECRETkey"


def test_key_never_in_repr_or_str():
    s = Secret(KEY)
    assert KEY not in repr(s) and KEY not in str(s)
    assert KEY not in repr(Config(brickowl_key=s))
    assert s.reveal() == KEY


def test_save_and_load_key(tmp_path, monkeypatch):
    monkeypatch.setenv("KITSMITH_CONFIG", str(tmp_path))
    save_key(KEY)
    assert load_config().brickowl_key.reveal() == KEY
    assert (tmp_path / "config.toml").exists()


def test_missing_key_message(tmp_path, monkeypatch):
    monkeypatch.setenv("KITSMITH_CONFIG", str(tmp_path))
    monkeypatch.delenv("KITSMITH_BRICKOWL_KEY", raising=False)
    with pytest.raises(KitsmithError, match="kitsmith setup"):
        HttpBrickOwl(load_config(), cache=tmp_path / "c").availability("1", "IL")


def test_bad_key_message_hides_key(tmp_path, monkeypatch, capsys):
    def boom(req, timeout=0):
        raise urllib.error.HTTPError(req.full_url, 401, "Unauthorized", {}, io.BytesIO(b'{"error":"bad key"}'))

    monkeypatch.setattr("urllib.request.urlopen", boom)
    client = HttpBrickOwl(Config(brickowl_key=Secret(KEY)), cache=tmp_path / "c")
    with pytest.raises(KitsmithError) as e:
        client.availability("158788", "IL")
    assert "Brick Owl rejected the key. Run: kitsmith setup" in str(e.value)
    assert KEY not in str(e.value) and KEY not in repr(e.value)
    out = capsys.readouterr()
    assert KEY not in out.out + out.err


def test_cache_hit_skips_network(tmp_path, monkeypatch):
    calls = []

    class Resp(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def fake(req, timeout=0):
        calls.append(req.full_url)
        assert KEY not in req.full_url  # key goes in a header, never the URL
        return Resp(json.dumps([]).encode())

    monkeypatch.setattr("urllib.request.urlopen", fake)
    client = HttpBrickOwl(Config(brickowl_key=Secret(KEY)), cache=tmp_path / "c")
    client.availability("158788", "IL")
    client.availability("158788", "IL")
    assert len(calls) == 2  # local + worldwide, then both from the cache


def test_availability_parses_offers():
    raw = {"0": {"boid": "158788-92", "store_id": "31037", "store_name": "Meir's Collection", "country": "IL",
                 "price": "0.136", "qty": "7", "con": "used", "base_currency": "ILS", "minimum_order": "20.00",
                 "open": True},
           "1": {"boid": "158788-92", "store_id": "9", "store_name": "Closed", "country": "IL", "price": "1",
                 "qty": "1", "con": "new", "base_currency": "ILS", "open": False}}
    offers = parse_offers(raw)
    assert offers == [Offer(boid="158788-92", design="158788", color_id="92", store_id="31037",
                            store_name="Meir's Collection", country="IL", price=0.136, qty=7, condition="used",
                            currency="ILS", minimum_order=20.0)]


def test_snapshot_maps_ldraw_ids_offline(tmp_path):
    client = HttpBrickOwl(Config(brickowl_key=None), cache=tmp_path / "c")
    assert client.design_for("3001") is not None
    assert client.colour_for(4) is not None  # LDraw 4 = Red


def test_availability_asks_home_country_and_world(tmp_path, monkeypatch):
    seen = []

    class Resp(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def lot(lot_id, country, cur):
        return {"lot_id": lot_id, "boid": "763649-1", "store_id": lot_id, "store_name": f"S{lot_id}",
                "country": country, "price": "1", "qty": "5", "con": "new", "base_currency": cur, "open": True}

    def fake(req, timeout=0):
        seen.append(req.full_url)
        if "store_country=IL" in req.full_url:
            return Resp(json.dumps({"0": lot("1", "IL", "ILS")}).encode())
        return Resp(json.dumps({"0": lot("2", "NL", "EUR"), "1": lot("1", "IL", "ILS")}).encode())

    monkeypatch.setattr("urllib.request.urlopen", fake)
    offers = HttpBrickOwl(Config(brickowl_key=Secret(KEY)), cache=tmp_path / "c").availability("763649", "IL")
    assert len(seen) == 2 and any("store_country=IL" in u for u in seen)
    assert sorted(o.store_id for o in offers) == ["1", "2"]  # merged, the IL lot only once


def test_forbidden_call_is_not_called_a_bad_key(tmp_path, monkeypatch):
    def forbidden(req, timeout=0):
        raise urllib.error.HTTPError(req.full_url, 403, "Forbidden", {}, io.BytesIO(b"{}"))

    monkeypatch.setattr("urllib.request.urlopen", forbidden)
    client = HttpBrickOwl(Config(brickowl_key=Secret(KEY)), cache=tmp_path / "c")
    with pytest.raises(KitsmithError) as e:
        client._get("catalog/lookup", "x", boid="1")
    assert "does not allow catalog/lookup" in str(e.value) and "rejected" not in str(e.value)
    assert KEY not in str(e.value)


def test_order_id_must_be_digits(tmp_path, monkeypatch):
    """An order id goes into a cache file name, so "../x" must never reach the file system."""
    def no_network(req, timeout=0):
        raise AssertionError("must not call Brick Owl")

    monkeypatch.setattr("urllib.request.urlopen", no_network)
    client = HttpBrickOwl(Config(brickowl_key=Secret(KEY)), cache=tmp_path / "c")
    for bad in ("../../x", "12/34", "", "1 2"):
        with pytest.raises(KitsmithError, match="order number"):
            client.order_items(bad)
    assert not any(tmp_path.rglob("*x.json"))
