"""Run from the project folder:  python -m pytest backend -q   (needs fastapi + httpx installed)"""
import importlib
import os

import pandas as pd
from fastapi.testclient import TestClient

from crypto_lab.synthetic import make_prices


def client(project_dir):
    os.environ["PROJECT_DIR"] = str(project_dir)
    os.environ.pop("ACCESS_KEY", None)
    import backend.main as m
    importlib.reload(m)
    return TestClient(m.app), m


def test_crypto_empty_state_is_honest(tmp_path):
    c, _ = client(tmp_path)
    assert c.get("/api/v1/crypto/overview").json()["data_mode"] == "none"
    assert c.get("/api/v1/crypto/validation").json()["direction"] == []
    assert c.get("/api/v1/crypto/candles/BTC").status_code == 404
    assert c.get("/api/v1/health").json()["crypto_data"] is False


def test_crypto_endpoints_and_validation_rules(tmp_path):
    (tmp_path / "data").mkdir()
    (tmp_path / "output/crypto").mkdir(parents=True)
    make_prices(seed=2, n=500, coins=("BTC",)).to_csv(tmp_path / "data/crypto.csv", index=False)
    c, _ = client(tmp_path)
    j = c.get("/api/v1/crypto/candles/btc?range=3M").json()
    assert j["ticker"] == "BTC" and len(j["candles"]) == 90
    assert c.get("/api/v1/crypto/candles/BTC?range=9Y").status_code == 422
    assert c.get("/api/v1/crypto/candles/ZZZ").status_code == 404
    assert c.get("/api/v1/crypto/events?coin=BTC").json()["data_mode"] == "none"
    assert c.get("/api/v1/crypto/events?coin=BAD COIN").status_code == 422
    ctx = c.get("/api/v1/crypto/context/BTC").json()
    assert ctx["trend"] in {"Uptrend", "Downtrend", "Mixed"}


def test_crypto_news_never_invents_headlines(tmp_path):
    c, m = client(tmp_path)
    import backend.crypto_api as ca
    ca._news.update(at=0.0, src="", items=[])
    ca._cryptocompare = lambda: (_ for _ in ()).throw(RuntimeError("offline"))
    r = c.get("/api/v1/crypto/news").json()
    assert r["data_mode"] == "none" and r["items"] == []
    ca._cryptocompare = lambda: [{"title": "SEC sues exchange as Bitcoin plunges", "url": "https://example.com/a",
                                  "publisher": "x", "published_at": "2026-01-01T00:00:00+00:00"}]
    ca._news.update(at=0.0, src="", items=[])
    r = c.get("/api/v1/crypto/news").json()
    assert r["items"][0]["topics"] == ["regulation"] and "BTC" in r["items"][0]["coins"]
