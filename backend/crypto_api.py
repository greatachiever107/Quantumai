"""Crypto endpoints under /api/v1/crypto (mounted from backend/main.py).

Reads the files written by fetch_crypto.py, model_crypto.py and event_study_crypto.py.
News is fetched live (Finnhub crypto category if FINNHUB_API_KEY is set, else CryptoCompare's keyless news feed).
"""
import re
import time
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Query

from crypto_lab.events import tag_headline
from crypto_lab.service import RANGES, CryptoStore

_news = {"at": 0.0, "src": "", "items": []}
COIN_WORDS = {"BTC": r"bitcoin|\bbtc\b", "ETH": r"ethereum|\beth\b|ether\b", "SOL": r"solana|\bsol\b", "XRP": r"\bxrp\b|ripple",
              "BNB": r"\bbnb\b|binance coin", "ADA": r"cardano|\bada\b", "DOGE": r"dogecoin|\bdoge\b",
              "LINK": r"chainlink", "LTC": r"litecoin|\bltc\b", "TRX": r"\btron\b|\btrx\b"}


def _finnhub(key):
    import httpx
    r = httpx.get("https://finnhub.io/api/v1/news", params={"category": "crypto"}, headers={"X-Finnhub-Token": key}, timeout=20)
    r.raise_for_status()
    out = []
    for a in r.json() if isinstance(r.json(), list) else []:
        if a.get("headline") and a.get("url"):
            try:
                when = datetime.fromtimestamp(int(a["datetime"]), timezone.utc).isoformat()
            except (KeyError, TypeError, ValueError, OSError):
                when = None
            out.append({"title": a["headline"], "url": a["url"], "publisher": a.get("source"), "published_at": when})
    return out


def _cryptocompare():
    import httpx
    r = httpx.get("https://min-api.cryptocompare.com/data/v2/news/", params={"lang": "EN"}, timeout=20)
    r.raise_for_status()
    out = []
    for a in (r.json().get("Data") or []):
        if a.get("title") and a.get("url"):
            try:
                when = datetime.fromtimestamp(int(a["published_on"]), timezone.utc).isoformat()
            except (KeyError, TypeError, ValueError, OSError):
                when = None
            out.append({"title": a["title"], "url": a["url"], "publisher": a.get("source"), "published_at": when})
    return out


def make_router(root, finnhub_key: str = "") -> APIRouter:
    store = CryptoStore(root)
    router = APIRouter(prefix="/api/v1/crypto", tags=["crypto"])

    @router.get("/overview")
    def overview():
        return store.overview()

    @router.get("/candles/{ticker}")
    def candles(ticker: str, range: str = Query("1Y", pattern="^(1M|3M|6M|1Y|5Y|ALL)$")):
        t = ticker.upper()
        c = store.candles(t, range)
        if c is None:
            raise HTTPException(404, f"No crypto price data for {t}")
        return {"data_mode": "live-data", "ticker": t, "frequency": "end-of-day (UTC daily bars)",
                "source": "Yahoo Finance via yfinance (private use only)", "candles": c}

    @router.get("/context/{ticker}")
    def context(ticker: str):
        c = store.context(ticker.upper())
        if c is None:
            raise HTTPException(404, f"Not enough history for {ticker.upper()}")
        return c

    @router.get("/validation")
    def validation():
        return store.validation()

    @router.get("/yearly")
    def yearly():
        return store.yearly()

    @router.get("/events")
    def events(coin: str = Query("BTC", pattern="^[A-Za-z]{2,6}$")):
        return store.event_study(coin.upper())

    @router.get("/news")
    def news(symbol: str | None = Query(None, pattern="^[A-Za-z]{2,6}$"), limit: int = Query(40, ge=1, le=100)):
        src = "Finnhub crypto news" if finnhub_key else "CryptoCompare news feed"
        stale = False
        if time.time() - _news["at"] > 900 or _news["src"] != src:
            try:
                _news.update(at=time.time(), src=src, items=_finnhub(finnhub_key) if finnhub_key else _cryptocompare())
            except Exception as e:                       # serve the last good copy, never invent headlines
                if not _news["items"]:
                    return {"data_mode": "none", "source": src, "items": [], "note": f"News provider unavailable ({str(e)[:120]})."}
                stale = True
        evs = {r["category"]: r for r in (store.event_study("BTC").get("items") or [])}
        items = []
        for a in _news["items"]:
            tg = tag_headline(a["title"])
            coins = [k for k, rx in COIN_WORDS.items() if re.search(rx, a["title"], re.I)]
            if symbol and symbol.upper() not in coins and coins:
                continue
            hist = [{"category": c, "n_events": int(evs[c]["n_events"]), "median_ret_d0_pct": round(float(evs[c]["median_ret_d0_pct"]), 2),
                     "share_down_pct": round(float(evs[c]["share_down_pct"]), 0), "median_range_multiple": round(float(evs[c]["median_range_multiple"]), 2),
                     "enough_events": bool(evs[c]["enough_events"])} for c in tg["topics"] if c in evs]
            items.append({**a, "coins": coins, "topics": tg["topics"], "tone": tg["tone"], "history": hist})
        items.sort(key=lambda i: i["published_at"] or "", reverse=True)
        return {"data_mode": "live-data", "source": src, "stale": stale, "items": items[:limit],
                "fetched_at": datetime.fromtimestamp(_news["at"], timezone.utc).isoformat(),
                "note": "Topic tags and tone come from keyword matching on the headline (approximate, English only). "
                        "'History' is what past events of that type did to BTC on average; it is not a prediction for this headline."}

    return router
