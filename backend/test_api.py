"""Run from the project folder:  python -m pytest backend -q"""
import importlib
import json
import os

import pandas as pd
from fastapi.testclient import TestClient


def client(project_dir):
    os.environ["PROJECT_DIR"] = str(project_dir)
    import backend.main as m
    importlib.reload(m)
    return TestClient(m.app), m


def test_demo_mode_is_labelled(tmp_path):
    c, _ = client(tmp_path)
    r = c.get("/api/v1/forecasts").json()
    assert r["data_mode"] == "demo" and "DEMO" in r["note"] and r["as_of"] is None
    assert c.get("/api/v1/candles/AAPL").json()["data_mode"] == "demo"
    assert c.get("/api/v1/tracking/summary").json()["items"] == []      # never fabricated
    assert c.get("/api/v1/health").json()["mode"] == "demo"


def test_live_data_and_validation(tmp_path):
    (tmp_path / "output/processed").mkdir(parents=True)
    (tmp_path / "data").mkdir()
    pd.DataFrame({"Ticker": ["TSLA"], "recent_20d_vol_ann_pct": [30.0],
                  "forecast_5d_vol_ann_pct": [45.0], "forecast_vs_recent_pct": [50.0],
                  "typical_daily_move_pct": [2.8], "earnings_in_window": [True],
                  "next_earnings": ["2026-10-21"]}).to_csv(
        tmp_path / "output/processed/volatility_forecast.csv", index=False)
    d = pd.bdate_range("2025-01-01", periods=400)
    pd.DataFrame({"Date": d, "Open": 1.0, "High": 1.1, "Low": 0.9, "Close": 1.0, "Volume": 5,
                  "Ticker": "TSLA", "daily_return_pct": [0.1, -0.2] * 200}).to_csv(
        tmp_path / "data/stocks.csv", index=False)
    c, _ = client(tmp_path)
    f = c.get("/api/v1/forecasts").json()
    assert f["data_mode"] == "live-data" and f["items"][0]["earnings_in_window"] is True
    assert f["items"][0]["regime"] in {"Calm", "Normal", "Elevated", "High"}
    assert len(c.get("/api/v1/candles/TSLA?range=3M").json()["candles"]) == 63
    assert c.get("/api/v1/candles/ZZZZ").status_code == 404
    assert c.get("/api/v1/candles/TSLA?range=9Y").status_code == 422
    assert c.get("/api/v1/forecasts/TSLA").json()["ticker"] == "TSLA"


def test_watchlist_persists_and_validates(tmp_path):
    c, _ = client(tmp_path)
    assert c.put("/api/v1/watchlist", json={"tickers": ["aapl", "AAPL", "nvda"]}).json()["tickers"] == ["AAPL", "NVDA"]
    assert c.get("/api/v1/watchlist").json()["tickers"] == ["AAPL", "NVDA"]
    assert c.put("/api/v1/watchlist", json={"tickers": ["BAD TICKER!"]}).status_code == 422


def test_backtest_and_models_endpoints(tmp_path):
    (tmp_path / "output/processed").mkdir(parents=True)
    c, _ = client(tmp_path)
    assert c.get("/api/v1/backtest/sizing").json()["data_mode"] == "none"      # nothing invented
    assert c.get("/api/v1/models/by-stock").json()["items"] == []
    pd.DataFrame({"strategy": ["equal_weight"], "sharpe": [1.1]}).to_csv(
        tmp_path / "output/processed/position_sizing_results.csv", index=False)
    pd.DataFrame({"Date": ["2020-01-01", "2020-01-02"], "equal_weight": [1.0, 1.01]}).to_csv(
        tmp_path / "output/processed/position_sizing_equity.csv", index=False)
    j = c.get("/api/v1/backtest/sizing").json()
    assert j["data_mode"] == "live-data" and len(j["equity"]["equal_weight"]) == 2


def test_quotes_and_overview(tmp_path):
    c, _ = client(tmp_path)
    assert c.get("/api/v1/quotes").json()["data_mode"] == "none"
    assert c.get("/api/v1/overview").json()["data_mode"] == "none"
    (tmp_path / "output/processed").mkdir(parents=True)
    (tmp_path / "data").mkdir()
    pd.DataFrame({"Ticker": ["TSLA"], "recent_20d_vol_ann_pct": [30.0], "forecast_5d_vol_ann_pct": [45.0],
                  "forecast_vs_recent_pct": [50.0], "typical_daily_move_pct": [2.8],
                  "earnings_in_window": [True]}).to_csv(tmp_path / "output/processed/volatility_forecast.csv", index=False)
    d = pd.bdate_range("2025-01-01", periods=300)
    rows = [pd.DataFrame({"Date": d, "Open": 1.0, "High": 1.1, "Low": 0.9, "Close": 2.0, "Volume": 5, "Ticker": t,
                          "Sector": s, "daily_return_pct": [0.5, -0.4] * 150}) for t, s in [("TSLA", "Consumer"), ("SPY", "Benchmark")]]
    pd.concat(rows).to_csv(tmp_path / "data/stocks.csv", index=False)
    c, _ = client(tmp_path)
    assert c.get("/api/v1/quotes").json()["items"][0]["close"] == 2.0
    o = c.get("/api/v1/overview").json()
    assert o["data_mode"] == "live-data" and o["sectors"][0]["sector"] == "Consumer" and o["spy_recent_vol_ann_pct"] > 0


def test_trend_is_descriptive_and_correct(tmp_path):
    (tmp_path / "data").mkdir()
    n = 300
    pd.DataFrame({"Date": pd.bdate_range("2025-01-01", periods=n), "Open": 1.0, "High": 1.0, "Low": 1.0,
                  "Close": [100 + i for i in range(n)], "Volume": 1, "Ticker": "UP",
                  "daily_return_pct": 0.1}).to_csv(tmp_path / "data/stocks.csv", index=False)
    c, _ = client(tmp_path)
    j = c.get("/api/v1/trend").json()
    assert j["items"][0]["label"] == "Uptrend" and j["items"][0]["off_52w_high_pct"] == 0.0
    assert "not a forecast" in j["note"]


def test_access_key_gate(tmp_path, monkeypatch):
    monkeypatch.setenv("ACCESS_KEY", "s3cret")
    c, _ = client(tmp_path)
    assert c.get("/api/v1/forecasts").status_code == 401
    assert c.get("/api/v1/forecasts", headers={"x-access-key": "wrong"}).status_code == 401
    assert c.get("/api/v1/forecasts", headers={"x-access-key": "s3cret"}).status_code == 200
    assert c.get("/api/v1/health").status_code == 200                  # health stays open
    monkeypatch.delenv("ACCESS_KEY")
    c, _ = client(tmp_path)
    assert c.get("/api/v1/forecasts").status_code == 200               # no key set = open (local use)


RAW_NEWS = {"feed": [
    {"title": "Apple beats", "url": "https://x.test/a", "source": "Wire", "time_published": "20260102T153000",
     "overall_sentiment_score": 0.31, "overall_sentiment_label": "Somewhat-Bullish",
     "ticker_sentiment": [{"ticker": "AAPL", "relevance_score": "0.9", "ticker_sentiment_score": "0.4", "ticker_sentiment_label": "Bullish"}]},
    {"title": "Chip supply worries", "url": "https://x.test/b", "source": "Daily", "time_published": "20260103T090000",
     "overall_sentiment_score": -0.3, "overall_sentiment_label": "Somewhat-Bearish",
     "ticker_sentiment": [{"ticker": "NVDA", "relevance_score": "0.8", "ticker_sentiment_score": "-0.35", "ticker_sentiment_label": "Somewhat-Bearish"},
                          {"ticker": "MSFT", "relevance_score": "0.1", "ticker_sentiment_score": "0.0", "ticker_sentiment_label": "Neutral"}]},
    {"title": "Unrelated company", "url": "https://x.test/c", "source": "Daily", "time_published": "20260103T100000",
     "overall_sentiment_score": 0.0, "overall_sentiment_label": "Neutral",
     "ticker_sentiment": [{"ticker": "ZZZZ", "relevance_score": "0.9", "ticker_sentiment_score": "0", "ticker_sentiment_label": "Neutral"}]}]}


def test_news_none_without_key_and_normalised_with_key(tmp_path, monkeypatch):
    monkeypatch.delenv("NEWS_API_KEY", raising=False)
    monkeypatch.delenv("FINNHUB_API_KEY", raising=False)
    c, _ = client(tmp_path)
    j = c.get("/api/v1/news").json()
    assert j["data_mode"] == "none" and j["items"] == [] and "FINNHUB_API_KEY" in j["note"]      # never invented
    monkeypatch.setenv("NEWS_API_KEY", "k")
    c, m = client(tmp_path)
    monkeypatch.setattr(m, "av_fetch", lambda key: RAW_NEWS)
    j = c.get("/api/v1/news").json()
    titles = [i["title"] for i in j["items"]]
    assert titles == ["Chip supply worries", "Apple beats"]                    # newest first; irrelevant + low-relevance dropped
    assert j["items"][0]["tickers"] == [{"ticker": "NVDA", "sentiment": "Negative", "score": -0.35}]
    assert j["items"][1]["sentiment"] == "Positive" and j["items"][1]["published_at"].startswith("2026-01-02T15:30")
    assert [i["title"] for i in c.get("/api/v1/news?ticker=aapl").json()["items"]] == ["Apple beats"]
    assert [i["title"] for i in c.get("/api/v1/news?sentiment=Negative").json()["items"]] == ["Chip supply worries"]
    assert c.get("/api/v1/news?sentiment=Bogus").status_code == 422


def test_news_rate_limit_serves_stale_copy(tmp_path, monkeypatch):
    monkeypatch.delenv("FINNHUB_API_KEY", raising=False)
    monkeypatch.setenv("NEWS_API_KEY", "k")
    c, m = client(tmp_path)
    monkeypatch.setattr(m, "av_fetch", lambda key: RAW_NEWS)
    assert len(c.get("/api/v1/news").json()["items"]) == 2
    m._news_cache["at"] = 0                                                    # expire the cache
    monkeypatch.setattr(m, "av_fetch", lambda key: {"Information": "rate limit reached"})
    j = c.get("/api/v1/news").json()
    assert j["stale"] is True and len(j["items"]) == 2


def test_finnhub_news_merged_toned_and_ordered(tmp_path, monkeypatch):
    monkeypatch.setenv("FINNHUB_API_KEY", "k")
    c, m = client(tmp_path)
    same = {"headline": "Apple stock surges after strong results", "url": "https://x.test/1", "source": "Wire", "datetime": 1767367800}
    fake = {"AAPL": [same, {"headline": "Lawsuit risk grows for Apple", "url": "https://x.test/2", "source": "Daily", "datetime": 1767454200}],
            "MSFT": [same, {"headline": "Microsoft holds event", "url": "", "source": "Daily", "datetime": 1}]}   # no url -> dropped
    monkeypatch.setattr(m, "finnhub_fetch", lambda key, syms: fake)
    j = c.get("/api/v1/news").json()
    assert j["source"] == "Finnhub company news" and "keyword estimate" in j["note"]
    assert [i["title"] for i in j["items"]] == ["Lawsuit risk grows for Apple", "Apple stock surges after strong results"]
    top = {i["title"]: i for i in j["items"]}
    assert top["Apple stock surges after strong results"]["sentiment"] == "Positive"
    assert sorted(t["ticker"] for t in top["Apple stock surges after strong results"]["tickers"]) == ["AAPL", "MSFT"]   # merged, no duplicate
    assert top["Lawsuit risk grows for Apple"]["sentiment"] == "Negative"
    assert top["Apple stock surges after strong results"]["published_at"].startswith("2026-01-02")
    assert [i["title"] for i in c.get("/api/v1/news?ticker=MSFT").json()["items"]] == ["Apple stock surges after strong results"]


def test_funds_are_flagged(tmp_path):
    (tmp_path / "output/processed").mkdir(parents=True)
    pd.DataFrame({"Ticker": ["TSLA", "QQQ"], "recent_20d_vol_ann_pct": [30.0, 15.0], "forecast_5d_vol_ann_pct": [45.0, 17.0],
                  "forecast_vs_recent_pct": [50.0, 13.0], "typical_daily_move_pct": [2.8, 1.1],
                  "earnings_in_window": [True, False]}).to_csv(tmp_path / "output/processed/volatility_forecast.csv", index=False)
    c, _ = client(tmp_path)
    flags = {i["ticker"]: i["is_fund"] for i in c.get("/api/v1/forecasts").json()["items"]}
    assert flags == {"TSLA": False, "QQQ": True}


def test_indicators_math_and_endpoint(tmp_path):
    import numpy as np
    from backend import indicators as ind
    n = 120
    up = pd.Series([100.0 + i for i in range(n)])
    r = ind.compute(up, up + 1, up - 1)
    assert r["rsi14"] == 100.0 and r["macd_hist"] is not None and r["atr14"] == pytest_approx(2.0)
    assert r["sma20"] == pytest_approx(up.tail(20).mean(), 1e-6) and r["bollinger_pct_b"] > 0.9
    flat = pd.Series([50.0] * n)
    assert ind.compute(flat, flat, flat)["bollinger_pct_b"] is None            # zero-width bands: no divide-by-zero
    (tmp_path / "data").mkdir()
    pd.DataFrame({"Date": pd.bdate_range("2025-01-01", periods=n), "Open": up, "High": up + 1, "Low": up - 1,
                  "Close": up, "Volume": 1, "Ticker": "UP", "daily_return_pct": 0.1}).to_csv(tmp_path / "data/stocks.csv", index=False)
    c, _ = client(tmp_path)
    j = c.get("/api/v1/indicators/up").json()
    assert j["rsi14"] == 100.0 and "not trading signals" in j["note"] and j["frequency"] == "end-of-day"
    assert c.get("/api/v1/indicators/NOPE").status_code == 404


def pytest_approx(v, rel=1e-3):
    import pytest
    return pytest.approx(v, rel=rel)


def test_sources_and_labels(tmp_path):
    c, _ = client(tmp_path)
    j = c.get("/api/v1/sources").json()
    ids = {i["id"] for i in j["items"]}
    assert {"yfinance", "nse", "local"} <= ids
    assert next(i for i in j["items"] if i["id"] == "nse")["redistribution"].startswith("No")
    f = c.get("/api/v1/forecasts").json()
    assert f["frequency"] == "simulated" and "DEMO" in f["price_source"]       # demo is never labelled end-of-day


def test_kes_rates_parse_and_degrade(tmp_path, monkeypatch):
    c, m = client(tmp_path)
    listshape = [{"date": "2026-10-21", "base": "KES", "quote": "USD", "rate": 0.0077},
                 {"date": "2026-10-21", "base": "KES", "quote": "EUR", "rate": 0.0066}]
    monkeypatch.setattr(m, "frankfurter_cbk", lambda: listshape)
    j = c.get("/api/v1/fx/kes").json()
    usd = next(i for i in j["items"] if i["currency"] == "USD")
    assert j["data_mode"] == "live-data" and abs(usd["kes_per_unit"] - 129.8701) < 0.01
    assert m.parse_kes({"base": "USD", "date": "2026-10-21", "rates": {"KES": 129.0}})[0]["kes_per_unit"] == 129.0
    m._kes["at"] = 0
    monkeypatch.setattr(m, "frankfurter_cbk", lambda: (_ for _ in ()).throw(RuntimeError("down")))
    assert c.get("/api/v1/fx/kes").json()["stale"] is True                      # serves last good copy
    m._kes.update(at=0, items=[])
    assert c.get("/api/v1/fx/kes").json()["data_mode"] == "none"                # never invents a rate


def test_news_summary_is_rule_based():
    from backend.main import news_summary
    s = news_summary([{"sentiment": "Positive", "tickers": [{"ticker": "AAPL"}]}, {"sentiment": "Negative", "tickers": [{"ticker": "AAPL"}, {"ticker": "TSLA"}]}])
    assert "2 headlines: 1 positive, 1 negative" in s and "AAPL (2)" in s


def test_kes_derived_from_euro_based_cbk_feed():
    from backend.main import parse_kes
    eur = [{"date": "2026-11-13", "base": "EUR", "quote": q, "rate": r} for q, r in
           [("KES", 143.73), ("USD", 1.106), ("EUR", 1.0), ("GBP", 0.83608), ("JPY", 176.94), ("UGX", 4550.49), ("AED", 4.0625)]]
    got = {i["currency"]: i for i in parse_kes(eur)}
    assert abs(got["USD"]["kes_per_unit"] - 129.9548) < 0.001                 # 143.73 / 1.106
    assert abs(got["EUR"]["kes_per_unit"] - 143.73) < 1e-9 and "KES" not in got
    assert got["JPY"]["unit"] == 100 and abs(got["JPY"]["kes_for_unit"] - 81.2308) < 0.001   # per 100 JPY
    assert got["UGX"]["unit"] == 1000 and got["GBP"]["unit"] == 1
    assert got["USD"]["date"] == "2026-11-13"
    assert parse_kes([{"base": "EUR", "quote": "USD", "rate": 1.1}]) == []     # no KES row -> cannot derive, never guesses


RSS_OK = """<?xml version="1.0"?><rss version="2.0"><channel>
<item><title>NSE shares rally as   Safaricom gains</title><link>https://a.test/1</link><pubDate>Fri, 13 Nov 2026 10:00:00 +0300</pubDate></item>
<item><title>Rain expected in Nairobi</title><link>https://a.test/2</link><pubDate>Fri, 13 Nov 2026 09:00:00 +0300</pubDate></item>
<item><title>CBK holds interest rate</title><link>https://a.test/3</link><pubDate>Fri, 13 Nov 2026 11:00:00 +0300</pubDate></item>
<item><title>No link item</title><link></link></item></channel></rss>"""


def test_parse_rss_and_business_filter():
    from backend.main import parse_rss, is_business
    items = parse_rss(RSS_OK, "Test")
    assert [i["url"] for i in items] == ["https://a.test/1", "https://a.test/2", "https://a.test/3"]
    assert items[0]["title"] == "NSE shares rally as Safaricom gains"        # whitespace tidied
    assert items[0]["published_at"].startswith("2026-11-13T07:00")           # +03:00 converted to UTC
    assert parse_rss("not xml", "Test") == []
    assert is_business("CBK holds interest rate") and not is_business("Rain expected in Nairobi")


def test_kenya_news_survives_a_broken_feed(tmp_path, monkeypatch):
    c, m = client(tmp_path)
    monkeypatch.setattr(m, "KENYA_FEEDS", [["Good", "https://good.test/rss"], ["Bad", "https://bad.test/rss"], ["Dup", "https://dup.test/rss"]])

    def fake(url):
        if "bad" in url:
            raise RuntimeError("timeout")
        return RSS_OK
    monkeypatch.setattr(m, "kenya_fetch", fake)
    j = c.get("/api/v1/kenya/news").json()
    assert j["data_mode"] == "live-data" and [i["url"] for i in j["items"]] == ["https://a.test/3", "https://a.test/1"]   # business only, newest first, de-duplicated
    st = {s["name"]: s for s in j["sources"]}
    assert st["Good"]["ok"] and not st["Bad"]["ok"] and "timeout" in st["Bad"]["error"]
    assert len(c.get("/api/v1/kenya/news?business_only=false").json()["items"]) == 3
    m._kenya.update(at=0)
    monkeypatch.setattr(m, "kenya_fetch", lambda url: (_ for _ in ()).throw(RuntimeError("all down")))
    j = c.get("/api/v1/kenya/news").json()
    assert j["data_mode"] == "live-data" and len(j["items"]) == 2             # all feeds down: last copy still served


def test_kenya_news_none_when_nothing_ever_loaded(tmp_path, monkeypatch):
    c, m = client(tmp_path)
    monkeypatch.setattr(m, "KENYA_FEEDS", [["Bad", "https://bad.test/rss"]])
    monkeypatch.setattr(m, "kenya_fetch", lambda url: (_ for _ in ()).throw(RuntimeError("down")))
    j = c.get("/api/v1/kenya/news").json()
    assert j["data_mode"] == "none" and j["items"] == []                       # never invents headlines


def test_business_filter_rejects_the_false_positives_seen_live():
    from backend.main import is_business
    for bad in ["Inside China's E-plane that can fly with or without a pilot or fuel",
                "Kenya to push for infrastructure, AI investments after ITU re-election",
                "Ruto urges parliaments to strengthen legislation, budget for food security",
                "Residents appeal to Kenya Power to rescue cat stranded on electric pole for 3 days in Kahawa West",
                "Teachers respond to license row"]:                                   # 'response'/'license' must not match 'nse'
        assert not is_business(bad), bad
    for good in ["NSE shares rally as Safaricom gains", "Equity Bank profit rises 12 per cent", "Shilling steady against the dollar",
                 "Fuel prices rise as EPRA announces new pump rates", "CBK holds interest rate at 9 per cent"]:
        assert is_business(good), good


def test_kenya_indicators_file_is_valid_and_flags_staleness(tmp_path, monkeypatch):
    import json as _json
    from datetime import date, timedelta
    from pathlib import Path as _P
    real = _json.loads((_P(__file__).parent / "kenya_indicators.json").read_text(encoding="utf-8"))
    c0, m0 = client(tmp_path)
    for k in ("value_pct", "decided_on", "source_url"): assert k in real["cbr"]
    for k in ("overall_pct", "released_on", "target_band_pct", "source_url"): assert k in real["inflation"]
    assert real["inflation"]["target_band_pct"][0] < real["inflation"]["target_band_pct"][1]
    for u in (real["cbr"]["source_url"], real["cbr"]["change_source_url"]):
        assert u.startswith("https://www.centralbank.go.ke/")                 # official sources only
    assert real["inflation"]["source_url"].startswith(("https://www.centralbank.go.ke/", "https://www.knbs.or.ke/"))
    assert 0 < real["cbr"]["value_pct"] < 50 and -5 < real["inflation"]["overall_pct"] < 100
    date.fromisoformat(real["cbr"]["decided_on"]); date.fromisoformat(real["inflation"]["released_on"])
    j = c0.get("/api/v1/kenya/indicators").json()
    assert j["data_mode"] == "manual-reference" and "by hand" in j["entered_by"]
    assert j["derived"]["cbr_minus_inflation_pts"] == round(real["cbr"]["value_pct"] - real["inflation"]["overall_pct"], 2)
    # staleness: point the endpoint at a copy with old dates -> must warn
    old = _json.loads(_json.dumps(real)); old["cbr"]["decided_on"] = str(date.today() - timedelta(days=80))
    old["inflation"]["released_on"] = str(date.today() - timedelta(days=40))
    f = tmp_path / "old.json"; f.write_text(_json.dumps(old), encoding="utf-8")
    monkeypatch.setattr(m0, "KENYA_IND_FILE", f)
    j = c0.get("/api/v1/kenya/indicators").json()
    assert j["cbr"]["maybe_outdated"] and j["inflation"]["maybe_outdated"]
    fresh = _json.loads(_json.dumps(real)); fresh["cbr"]["decided_on"] = str(date.today()); fresh["inflation"]["released_on"] = str(date.today())
    f.write_text(_json.dumps(fresh), encoding="utf-8")
    j = c0.get("/api/v1/kenya/indicators").json()
    assert not j["cbr"]["maybe_outdated"] and not j["inflation"]["maybe_outdated"]
    f.write_text("not json", encoding="utf-8")
    assert c0.get("/api/v1/kenya/indicators").json()["data_mode"] == "none"    # broken file -> honest empty state


def test_inflation_band_wording():
    import json as _json
    from backend import main as m
    assert m.kenya_indicators()["derived"]["inflation_vs_target_band"] in {"above the band", "within 0.5 points of the top of the band", "inside the band", "below the band"}


# ------------------------------------------------------------------ Supabase auth (Phase 4b)
def _sb_env(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://x.supabase.co")
    monkeypatch.setenv("SUPABASE_ANON_KEY", "anon")
    monkeypatch.delenv("PUBLIC_ENDPOINTS", raising=False)


def test_supabase_gate_requires_valid_user(tmp_path, monkeypatch):
    _sb_env(monkeypatch)
    from backend import auth

    async def fake_verify(token):
        return {"id": "u1", "email": "a@b.co"} if token == "good" else None
    monkeypatch.setattr(auth, "verify", fake_verify)
    c, _ = client(tmp_path)
    assert c.get("/api/v1/forecasts").status_code == 401
    assert c.get("/api/v1/forecasts", headers={"Authorization": "Bearer bad"}).status_code == 401
    assert c.get("/api/v1/forecasts", headers={"x-access-key": "anything"}).status_code == 401
    assert c.get("/api/v1/forecasts", headers={"Authorization": "Bearer good"}).status_code == 200
    assert c.get("/api/v1/health").status_code == 200
    monkeypatch.setenv("PUBLIC_ENDPOINTS", "/api/v1/forecasts")                 # explicit opt-in only
    assert c.get("/api/v1/forecasts").status_code == 200
    assert c.get("/api/v1/watchlist").status_code == 401


def test_supabase_outage_fails_closed(tmp_path, monkeypatch):
    _sb_env(monkeypatch)
    from backend import auth

    async def boom(token):
        raise auth.AuthUnavailable
    monkeypatch.setattr(auth, "verify", boom)
    c, _ = client(tmp_path)
    assert c.get("/api/v1/forecasts", headers={"Authorization": "Bearer good"}).status_code == 503


def test_per_user_watchlist_uses_users_token_and_not_shared_file(tmp_path, monkeypatch):
    _sb_env(monkeypatch)
    from backend import auth

    async def fake_verify(token):
        return {"id": "u1", "email": "a@b.co"} if token == "good" else None
    monkeypatch.setattr(auth, "verify", fake_verify)
    calls = []

    class Resp:
        def __init__(self, data): self._d = data
        def raise_for_status(self): pass
        def json(self): return self._d

    def fake_request(**kw):
        calls.append(kw)
        return Resp([{"tickers": ["MSFT"]}] if kw["method"] == "GET" else None)
    c, m = client(tmp_path)
    monkeypatch.setattr(m.httpx, "request", fake_request)
    h = {"Authorization": "Bearer good"}
    assert c.get("/api/v1/watchlist", headers=h).json()["tickers"] == ["MSFT"]
    assert calls[0]["params"]["user_id"] == "eq.u1" and calls[0]["headers"]["Authorization"] == "Bearer good"
    assert c.put("/api/v1/watchlist", json={"tickers": ["aapl", "AAPL"]}, headers=h).json()["tickers"] == ["AAPL"]
    assert calls[1]["json"]["user_id"] == "u1" and calls[1]["json"]["tickers"] == ["AAPL"]
    assert c.put("/api/v1/watchlist", json={"tickers": ["BAD TICKER!"]}, headers=h).status_code == 422
    assert not (tmp_path / "backend/watchlist.json").exists()                    # shared file untouched


def test_auth_verify_caches_and_rejects(monkeypatch):
    import asyncio
    _sb_env(monkeypatch)
    from backend import auth
    auth._cache.clear()
    calls = []

    class Resp:
        def __init__(self, code): self.status_code = code
        def json(self): return {"id": "u1", "email": "a@b.co"}

    class FakeClient:
        def __init__(self, **k): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *a): return False
        async def get(self, url, headers):
            calls.append(headers["Authorization"])
            return Resp(200 if "good" in headers["Authorization"] else 401)
    monkeypatch.setattr(auth.httpx, "AsyncClient", FakeClient)
    assert asyncio.run(auth.verify("good")) == {"id": "u1", "email": "a@b.co"}
    asyncio.run(auth.verify("good"))
    assert len(calls) == 1                                                       # second call served from cache
    assert asyncio.run(auth.verify("bad")) is None
    assert auth.bearer("Bearer abc") == "abc" and auth.bearer("bearer  abc ") == "abc"
    assert auth.bearer("Basic abc") is None and auth.bearer("Bearer") is None and auth.bearer(None) is None


# ------------------------------------------------------------------ hardening (Phase 6)
def test_health_is_minimal_and_status_hides_server_paths(tmp_path, monkeypatch):
    monkeypatch.delenv("SUPABASE_URL", raising=False); monkeypatch.delenv("ACCESS_KEY", raising=False)
    c, _ = client(tmp_path)
    h = c.get("/api/v1/health").json()
    assert set(h) == {"status", "mode", "crypto_data"} and "project_dir" not in str(h) and str(tmp_path) not in str(h)
    s = c.get("/api/v1/status").json()
    assert "files_found" in s and str(tmp_path) not in str(s) and "project_dir" not in s


def test_debug_endpoint_is_off_unless_enabled(tmp_path, monkeypatch):
    monkeypatch.delenv("SUPABASE_URL", raising=False); monkeypatch.delenv("ACCESS_KEY", raising=False)
    c, m = client(tmp_path)
    monkeypatch.delenv("ENABLE_DEBUG_ENDPOINTS", raising=False)
    assert c.get("/api/v1/fx/kes/raw").status_code == 404
    monkeypatch.setenv("ENABLE_DEBUG_ENDPOINTS", "1")
    monkeypatch.setattr(m, "frankfurter_cbk", lambda: {"ok": 1})
    assert c.get("/api/v1/fx/kes/raw").status_code == 200


def test_docs_only_exposed_when_api_is_open(tmp_path, monkeypatch):
    monkeypatch.delenv("SUPABASE_URL", raising=False); monkeypatch.delenv("ENABLE_DOCS", raising=False)
    monkeypatch.setenv("ACCESS_KEY", "secret-passphrase")
    c, _ = client(tmp_path)
    assert c.get("/docs").status_code == 404 and c.get("/openapi.json").status_code == 404
    monkeypatch.delenv("ACCESS_KEY")
    c, _ = client(tmp_path)
    assert c.get("/docs").status_code == 200


def test_rate_limit_and_security_headers(tmp_path, monkeypatch):
    monkeypatch.delenv("SUPABASE_URL", raising=False); monkeypatch.delenv("ACCESS_KEY", raising=False)
    monkeypatch.setenv("RATE_LIMIT_PER_MIN", "3")
    c, _ = client(tmp_path)
    codes = [c.get("/api/v1/forecasts").status_code for _ in range(5)]
    assert codes[:3] == [200, 200, 200] and codes[3:] == [429, 429]
    r = c.get("/api/v1/forecasts")
    assert r.status_code == 429 and r.headers["retry-after"] == "60"
    ok = c.get("/api/v1/health")                                                # health is never rate limited
    assert ok.status_code == 200 and ok.headers["x-content-type-options"] == "nosniff"
    assert ok.headers["referrer-policy"] == "no-referrer"
