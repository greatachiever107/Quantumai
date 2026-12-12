"""StockAI API v0.1 - serves the existing pipeline's results.

Run from the PROJECT folder (the one with main.py and output/):
    python -m uvicorn backend.main:app --reload
Docs: http://127.0.0.1:8000/docs
Every response says whether it is real project data ("live-data") or labelled
DEMO sample data ("demo"). Demo data is never mixed with real data.
Access: set SUPABASE_URL + SUPABASE_ANON_KEY to require a signed-in user (Bearer token) on every /api/v1 call except /health;
otherwise ACCESS_KEY (shared key) applies; with neither set the API is open (local use only).
"""
import json
import logging
import os
import collections
import html
import re
import secrets
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import httpx
import pandas as pd
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from backend import auth as sbauth
from backend import indicators as ind
from backend.crypto_api import make_router
from backend.sources import SOURCES

ROOT = Path(os.getenv("PROJECT_DIR", Path(__file__).resolve().parent.parent))
P, T = ROOT / "output/processed", ROOT / "output/tracking"
WL_FILE = ROOT / "backend/watchlist.json"
FUNDS = {"QQQ", "SPY"}                       # ETFs: not stocks (no earnings, excluded from portfolio sizing)
DEFAULT_WL = ["AAPL", "MSFT", "NVDA", "AMZN", "TSLA", "JPM", "V", "WMT", "XOM", "JNJ"]
RANGES = {"1M": 21, "3M": 63, "6M": 126, "1Y": 252, "5Y": 1260, "ALL": None}

log = logging.getLogger("quantora.api")
ACCESS_KEY = os.getenv("ACCESS_KEY", "")      # legacy shared key (used only when Supabase auth is not configured)
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
# Interactive docs list every endpoint, so they are on only for open local use (or ENABLE_DOCS=1).
_docs_on = os.getenv("ENABLE_DOCS") == "1" or not (sbauth.enabled() or ACCESS_KEY)
app = FastAPI(title="QUANTORA API", version="0.1.0",
              docs_url="/docs" if _docs_on else None, redoc_url=None, openapi_url="/openapi.json" if _docs_on else None)


async def gate(request: Request, call_next):
    """Every /api/v1 call except /health (and any PUBLIC_ENDPOINTS) needs a signed-in user, or the shared ACCESS_KEY."""
    path = request.url.path
    guarded = (request.method != "OPTIONS" and path.startswith("/api/v1") and path != "/api/v1/health"
               and path not in sbauth.public_paths())
    if guarded and sbauth.enabled():
        token = sbauth.bearer(request.headers.get("authorization"))
        try:
            user = await sbauth.verify(token) if token else None
        except sbauth.AuthUnavailable:
            return JSONResponse({"detail": "auth service unavailable"}, status_code=503)
        if not user:
            return JSONResponse({"detail": "locked"}, status_code=401)
        request.state.user, request.state.token = user, token
    elif guarded and ACCESS_KEY:
        if not secrets.compare_digest(request.headers.get("x-access-key", ""), ACCESS_KEY):
            return JSONResponse({"detail": "locked"}, status_code=401)
    return await call_next(request)


RATE_LIMIT = int(os.getenv("RATE_LIMIT_PER_MIN", "240"))          # per client IP; 0 turns it off
_hits: dict[str, collections.deque] = {}


def _client_ip(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "unknown")


def _allow(ip: str) -> bool:
    """Sliding one-minute window. In-memory, which suits a single small instance."""
    limit = int(os.getenv("RATE_LIMIT_PER_MIN", str(RATE_LIMIT)))
    if limit <= 0:
        return True
    now = time.time()
    if len(_hits) > 5000:
        _hits.clear()
    q = _hits.setdefault(ip, collections.deque())
    while q and q[0] < now - 60:
        q.popleft()
    if len(q) >= limit:
        return False
    q.append(now)
    return True


async def hardening(request: Request, call_next):
    """Rate limit, log failures and slow calls (never tokens or query strings) and add security headers."""
    start, path = time.perf_counter(), request.url.path
    if path.startswith("/api/v1") and path != "/api/v1/health" and request.method != "OPTIONS" and not _allow(_client_ip(request)):
        return JSONResponse({"detail": "too many requests"}, status_code=429, headers={"Retry-After": "60"})
    resp = await call_next(request)
    ms = (time.perf_counter() - start) * 1000
    if resp.status_code >= 500 or ms > 2000:
        log.warning("%s %s -> %s in %.0f ms", request.method, path, resp.status_code, ms)
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Referrer-Policy"] = "no-referrer"
    if path.startswith("/api/v1"):
        resp.headers["Cache-Control"] = "no-store"
    return resp


app.middleware("http")(gate)
app.middleware("http")(hardening)               # added BEFORE CORS so CORS headers also reach 401 replies
app.add_middleware(CORSMiddleware,
                   allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(","),
                   allow_methods=["GET", "PUT"], allow_headers=["*"])


def read(path):
    return pd.read_csv(path) if Path(path).exists() else None


class Forecast(BaseModel):
    ticker: str
    recent_vol_ann_pct: float
    forecast_vol_ann_pct: float
    change_pct: float
    typical_daily_move_pct: float
    earnings_in_window: bool
    next_earnings: str | None = None
    regime: str | None = None          # Calm / Normal / Elevated / High (vs the stock's own history)
    is_fund: bool = False


class ForecastsResponse(BaseModel):
    frequency: str = "end-of-day"
    price_source: str = "Yahoo Finance via yfinance (private use only)"
    data_mode: str
    as_of: str | None
    horizon_trading_days: int = 5
    note: str
    items: list[Forecast]


class Candle(BaseModel):
    date: str
    open: float
    high: float
    low: float
    close: float
    volume: float | None = None


class CandlesResponse(BaseModel):
    frequency: str = "end-of-day"
    source: str = "Yahoo Finance via yfinance (private use only)"
    data_mode: str
    ticker: str
    candles: list[Candle]


_px_cache: dict = {"key": None, "df": None}


def prices():
    """Daily price history. Parsed once and reused until the file changes. Callers must not modify the frame in place."""
    f = ROOT / "data/stocks.csv"
    if not f.exists():
        return None
    key = (str(f), f.stat().st_mtime_ns)
    if _px_cache["key"] != key:
        _px_cache.update(key=key, df=pd.read_csv(f, parse_dates=["Date"]))
    return _px_cache["df"]


def regime(ticker, daily_vol, px):
    """Where today's forecast sits in the stock's own history of 20-day volatility."""
    if px is None:
        return None
    r = px[px["Ticker"] == ticker].sort_values("Date")["daily_return_pct"].rolling(20).std().dropna()
    if len(r) < 100:
        return None
    pct = float((r < daily_vol).mean() * 100)
    return "Calm" if pct < 25 else "Normal" if pct < 75 else "Elevated" if pct < 90 else "High"


def demo_series(ticker, n=300):
    rng = np.random.default_rng(sum(ord(c) for c in ticker))
    close = 100 * np.exp(np.cumsum(rng.normal(0.0004, 0.015, n)))
    op = np.r_[close[0], close[:-1]]
    hi, lo = np.maximum(op, close) * 1.005, np.minimum(op, close) * 0.995
    return pd.DataFrame({"Date": pd.bdate_range(end="2026-01-02", periods=n).strftime("%Y-%m-%d"),
                         "Open": op, "High": hi, "Low": lo, "Close": close,
                         "Volume": rng.integers(1_000_000, 5_000_000, n).astype(float)})


def _files_found() -> dict:
    return {"forecast": (P / "volatility_forecast.csv").exists(),
            "prices": (ROOT / "data/stocks.csv").exists(),
            "tracking": (T / "tracking_summary.csv").exists(),
            "model_summary": (P / "model_volatility_v3_summary.csv").exists()}


@app.get("/api/v1/health")
def health():
    """Public liveness check (used by the host). Deliberately minimal: no paths or configuration."""
    return {"status": "ok", "mode": "live-data" if _files_found()["forecast"] else "demo",
            "crypto_data": (ROOT / "output/crypto/crypto_forecast.csv").exists()}


@app.get("/api/v1/status")
def status():
    """Detailed system status for signed-in users. Never includes server paths."""
    files = _files_found()
    return {"status": "ok", "mode": "live-data" if files["forecast"] else "demo", "files_found": files,
            "news_configured": bool(NEWS_KEY or FINNHUB_KEY)}


@app.get("/api/v1/forecasts", response_model=ForecastsResponse)
def forecasts():
    f = read(P / "volatility_forecast.csv")
    if f is None:
        rng = np.random.default_rng(1)
        items = []
        for t in ["AAPL", "MSFT", "NVDA", "AMZN", "TSLA"]:
            rec = float(rng.uniform(15, 35))
            fc = rec * float(rng.uniform(0.85, 1.3))
            items.append(Forecast(ticker=t, recent_vol_ann_pct=round(rec, 1),
                                  forecast_vol_ann_pct=round(fc, 1),
                                  change_pct=round((fc / rec - 1) * 100, 1),
                                  typical_daily_move_pct=round(fc / 15.87, 2),
                                  earnings_in_window=False, regime="Normal"))
        return ForecastsResponse(data_mode="demo", as_of=None, items=items, frequency="simulated", price_source="DEMO sample data",
                                 note="DEMO DATA: random sample values, not real forecasts. "
                                      "Run volatility_chart.py to see real ones.")
    px = prices()
    items = [Forecast(
        ticker=r["Ticker"], recent_vol_ann_pct=r["recent_20d_vol_ann_pct"],
        forecast_vol_ann_pct=r["forecast_5d_vol_ann_pct"], change_pct=r["forecast_vs_recent_pct"],
        typical_daily_move_pct=r["typical_daily_move_pct"],
        earnings_in_window=bool(r.get("earnings_in_window", False)),
        next_earnings=None if pd.isna(r.get("next_earnings")) else str(r["next_earnings"]),
        regime=regime(r["Ticker"], r["typical_daily_move_pct"], px), is_fund=r["Ticker"] in FUNDS)
        for _, r in f.iterrows()]
    as_of = str(px["Date"].max().date()) if px is not None else None
    return ForecastsResponse(
        data_mode="live-data", as_of=as_of, items=items,
        note="Forecasts the SIZE of price swings, not direction. Educational; not financial advice.")


@app.get("/api/v1/forecasts/{ticker}", response_model=Forecast)
def forecast_one(ticker: str):
    for it in forecasts().items:
        if it.ticker == ticker.upper():
            return it
    raise HTTPException(404, f"No forecast for {ticker.upper()}")


@app.get("/api/v1/candles/{ticker}", response_model=CandlesResponse)
def candles(ticker: str, range: str = Query("1Y", pattern="^(1M|3M|6M|1Y|5Y|ALL)$")):
    t, px = ticker.upper(), prices()
    if px is None:
        d, mode = demo_series(t), "demo"
    else:
        d = px[px["Ticker"] == t].sort_values("Date")
        if d.empty:
            raise HTTPException(404, f"No price data for {t}")
        d = d.assign(Date=d["Date"].dt.strftime("%Y-%m-%d"))
        mode = "live-data"
    if RANGES[range]:
        d = d.tail(RANGES[range])
    return CandlesResponse(data_mode=mode, ticker=t, frequency="simulated" if mode == "demo" else "end-of-day",
                           source="DEMO sample data" if mode == "demo" else "Yahoo Finance via yfinance (private use only)", candles=[
        Candle(date=r.Date, open=r.Open, high=r.High, low=r.Low, close=r.Close,
               volume=None if "Volume" not in d or pd.isna(r.Volume) else r.Volume)
        for r in d.itertuples()])


@app.get("/api/v1/tracking/summary")
def tracking_summary():
    s = read(T / "tracking_summary.csv")
    return {"data_mode": "live-data" if s is not None else "none",
            "note": "'live' = forecasts saved in real time; 'backfill' = rebuilt from past data (not a live record).",
            "items": [] if s is None else json.loads(s.to_json(orient="records"))}


@app.get("/api/v1/tracking/scored")
def tracking_scored(limit: int = Query(50, ge=1, le=500), offset: int = Query(0, ge=0)):
    s = read(T / "forecast_scored.csv")
    if s is None:
        return {"data_mode": "none", "total": 0, "items": []}
    s = s.sort_values("as_of", ascending=False)
    return {"data_mode": "live-data", "total": len(s),
            "items": json.loads(s.iloc[offset:offset + limit].to_json(orient="records"))}


@app.get("/api/v1/models/summary")
def models_summary():
    s = read(P / "model_volatility_v3_summary.csv")
    if s is None:
        return {"data_mode": "none", "items": []}
    s = s.rename(columns={s.columns[0]: "method"})
    return {"data_mode": "live-data", "note": "Walk-forward backtest; lower MAE/QLIKE is better.",
            "items": json.loads(s.to_json(orient="records"))}


@app.get("/api/v1/calendar")
def calendar(days: int = Query(30, ge=1, le=120)):
    today = pd.Timestamp.today().normalize()
    end = today + pd.Timedelta(days=days)
    out = []
    ev, er = read(ROOT / "events/events.csv"), read(ROOT / "events/earnings.csv")
    if ev is not None:
        ev["date"] = pd.to_datetime(ev["date"])
        out += [{"date": str(r.date.date()), "type": r.event, "ticker": None}
                for r in ev[(ev["date"] >= today) & (ev["date"] <= end)].itertuples()]
    if er is not None:
        er["date"] = pd.to_datetime(er["date"])
        out += [{"date": str(r.date.date()), "type": "EARNINGS", "ticker": r.Ticker}
                for r in er[(er["date"] >= today) & (er["date"] <= end)].itertuples()]
    return {"data_mode": "live-data" if out else "none",
            "items": sorted(out, key=lambda x: x["date"])}


@app.get("/api/v1/models/by-stock")
def models_by_stock():
    s = read(P / "model_volatility_v3_by_stock.csv")
    return {"data_mode": "none" if s is None else "live-data",
            "items": [] if s is None else json.loads(s.to_json(orient="records"))}


@app.get("/api/v1/backtest/sizing")
def backtest_sizing():
    """Risk-based position sizing backtest (run position_sizing.py to create it)."""
    res, eq = read(P / "position_sizing_results.csv"), read(P / "position_sizing_equity.csv")
    if res is None:
        return {"data_mode": "none", "results": [], "equity": {}}
    curves = {}
    if eq is not None:
        step = max(1, len(eq) // 600)                       # keep the payload small
        for c in eq.columns[1:]:
            curves[c] = [{"time": d, "value": float(v)} for d, v in zip(eq.iloc[::step, 0], eq[c].iloc[::step])]
    return {"data_mode": "live-data",
            "note": "Weekly rebalance, 5 bp cost per unit of turnover, walk-forward forecasts. "
                    "Stocks are today's large winners (survivorship bias), so absolute returns are flattered.",
            "results": json.loads(res.to_json(orient="records")), "equity": curves}


@app.get("/api/v1/quotes")
def quotes():
    px = prices()
    if px is None:
        return {"data_mode": "none", "items": []}
    last = px.sort_values("Date").groupby("Ticker").tail(1)
    return {"data_mode": "live-data", "note": "End-of-day closing prices (not real-time).",
            "items": [{"ticker": r.Ticker, "close": float(r.Close), "date": str(r.Date.date())}
                      for r in last.itertuples()]}


@app.get("/api/v1/overview")
def overview():
    """Market stress (SPY) plus forecast risk by sector, from the project's own results."""
    f, px = forecasts(), prices()
    if f.data_mode != "live-data" or px is None:
        return {"data_mode": "none"}
    sec = {}
    if "Sector" in px.columns:
        sec = px.drop_duplicates("Ticker").set_index("Ticker")["Sector"].to_dict()
    spy_vol = spy_reg = None
    spy = px[px["Ticker"] == "SPY"].sort_values("Date")["daily_return_pct"].rolling(20).std().dropna()
    if len(spy):
        spy_vol = round(float(spy.iloc[-1]) * 252 ** 0.5, 1)
        spy_reg = regime("SPY", float(spy.iloc[-1]), px)
    qqq = px[px["Ticker"] == "QQQ"].sort_values("Date")["daily_return_pct"].rolling(20).std().dropna()
    qqq_vol = round(float(qqq.iloc[-1]) * 252 ** 0.5, 1) if len(qqq) else None
    qqq_reg = regime("QQQ", float(qqq.iloc[-1]), px) if len(qqq) else None
    groups = {}
    for it in f.items:
        groups.setdefault(sec.get(it.ticker, "Other"), []).append(it)
    counts = {}
    for it in f.items:
        counts[it.regime or "Unknown"] = counts.get(it.regime or "Unknown", 0) + 1
    return {"data_mode": "live-data", "as_of": f.as_of, "spy_recent_vol_ann_pct": spy_vol, "spy_regime": spy_reg,
            "qqq_recent_vol_ann_pct": qqq_vol, "qqq_regime": qqq_reg,
            "regime_counts": counts, "rising": sum(i.change_pct > 0 for i in f.items),
            "falling": sum(i.change_pct <= 0 for i in f.items),
            "earnings_in_window": [i.ticker for i in f.items if i.earnings_in_window],
            "sectors": [{"sector": k, "stocks": len(v),
                         "avg_forecast_vol_ann_pct": round(sum(i.forecast_vol_ann_pct for i in v) / len(v), 1),
                         "avg_change_pct": round(sum(i.change_pct for i in v) / len(v), 1)}
                        for k, v in groups.items()]}


@app.get("/api/v1/trend")
def trend():
    """Descriptive trend context from past prices. NOT a forecast of direction."""
    px = prices()
    if px is None:
        return {"data_mode": "none", "items": []}
    items = []
    for t, g in px.sort_values("Date").groupby("Ticker"):
        c = g["Close"].reset_index(drop=True)
        if len(c) < 210:
            continue
        last, s50, s200 = float(c.iloc[-1]), float(c.tail(50).mean()), float(c.tail(200).mean())
        hi = float(c.tail(252).max())

        def ret(n):
            return round((last / float(c.iloc[-1 - n]) - 1) * 100, 1) if len(c) > n else None

        label = "Uptrend" if last > s50 > s200 else "Downtrend" if last < s50 < s200 else "Mixed"
        items.append({"ticker": t, "close": round(last, 2), "label": label,
                      "vs_sma50_pct": round((last / s50 - 1) * 100, 1),
                      "vs_sma200_pct": round((last / s200 - 1) * 100, 1),
                      "ret_1m_pct": ret(21), "ret_3m_pct": ret(63), "ret_12m_pct": ret(252),
                      "off_52w_high_pct": round((last / hi - 1) * 100, 1)})
    return {"data_mode": "live-data" if items else "none",
            "note": "Describes where the price has been. It is not a forecast of where it is going.",
            "items": items}


# ---------------------------------------------------------------- news & sentiment
NEWS_KEY = os.getenv("NEWS_API_KEY", "")            # Alpha Vantage (its news endpoint is premium-only now)
FINNHUB_KEY = os.getenv("FINNHUB_API_KEY", "")      # Finnhub: free plan includes company news
_news_cache = {"at": 0.0, "key": "", "items": []}

POS = set("""beat beats surge surges soar soars jump jumps rally rallies gain gains rise rises record upgrade upgrades
raise raises raised strong growth profit profits outperform bullish boost boosts win wins approval approved expands
expansion breakthrough higher tops topped climb climbs optimism""".split())
NEG = set("""miss misses missed fall falls drop drops plunge plunges slump slumps tumble tumbles decline declines cut cuts
downgrade downgrades lawsuit sue sues probe investigation recall fraud warning warns weak loss losses bearish slide
slides sink sinks lower layoffs layoff fined ban bans delay delays fears risk crash""".split())


def headline_tone(title):
    """Very simple keyword tone of a headline: approximate, English only."""
    words = re.findall(r"[a-z]+", title.lower())
    p, n = sum(w in POS for w in words), sum(w in NEG for w in words)
    score = round((p - n) / (p + n), 2) if p + n else 0.0
    return ("Positive" if p > n else "Negative" if n > p else "Neutral"), score


def finnhub_fetch(key, symbols):
    """Finnhub GET /company-news for each symbol (one symbol per call), last 7 days."""
    import httpx
    to = datetime.now(timezone.utc).date()
    out = {}
    with httpx.Client(timeout=20, headers={"X-Finnhub-Token": key}) as c:
        for sym in symbols:
            r = c.get("https://finnhub.io/api/v1/company-news",
                      params={"symbol": sym, "from": str(to - timedelta(days=7)), "to": str(to)})
            if r.status_code == 429:
                raise RuntimeError("rate limit reached")
            r.raise_for_status()
            data = r.json()
            out[sym] = data[:15] if isinstance(data, list) else []
    return out


def normalise_finnhub(data):
    merged = {}
    for sym, arts in data.items():
        for a in arts:
            url, title = a.get("url"), a.get("headline")
            if not url or not title:
                continue
            m = merged.get(url)
            if m is None:
                tone_, sc = headline_tone(title)
                try:
                    when = datetime.fromtimestamp(int(a["datetime"]), timezone.utc).isoformat()
                except (KeyError, TypeError, ValueError, OSError):
                    when = None
                m = merged[url] = {"title": title, "url": url, "publisher": a.get("source"), "published_at": when,
                                   "tickers": [], "sentiment": tone_, "score": sc}
            if all(t["ticker"] != sym for t in m["tickers"]):
                m["tickers"].append({"ticker": sym, "sentiment": m["sentiment"], "score": m["score"]})
    return list(merged.values())


def av_fetch(key):
    """One Alpha Vantage NEWS_SENTIMENT call (premium plans only)."""
    import httpx
    r = httpx.get("https://www.alphavantage.co/query",
                  params={"function": "NEWS_SENTIMENT", "apikey": key}, timeout=30)
    r.raise_for_status()
    return r.json()


def tone(label):
    s = (label or "").lower()
    return "Positive" if "bull" in s else "Negative" if "bear" in s else "Neutral"


def normalise_news(raw, watch):
    """Alpha Vantage: keep articles clearly about a watched stock (relevance >= 0.3). Headline + link only."""
    items = []
    for a in raw.get("feed", []) or []:
        hits = []
        for ts in a.get("ticker_sentiment", []) or []:
            try:
                rel = float(ts.get("relevance_score", 0))
                sc = float(ts.get("ticker_sentiment_score", 0))
            except (TypeError, ValueError):
                continue
            if ts.get("ticker") in watch and rel >= 0.3:
                hits.append({"ticker": ts["ticker"], "sentiment": tone(ts.get("ticker_sentiment_label")), "score": round(sc, 3)})
        if not hits or not a.get("title") or not a.get("url"):
            continue
        try:
            when = datetime.strptime(a["time_published"], "%Y%m%dT%H%M%S").replace(tzinfo=timezone.utc).isoformat()
        except (KeyError, ValueError):
            when = None
        try:
            overall = round(float(a.get("overall_sentiment_score")), 3)
        except (TypeError, ValueError):
            overall = None
        items.append({"title": a["title"], "url": a["url"], "publisher": a.get("source"), "published_at": when,
                      "tickers": hits, "sentiment": tone(a.get("overall_sentiment_label")), "score": overall})
    return items


def news_summary(items):
    """Rule-based summary computed locally from the headlines (no AI service)."""
    if not items:
        return "No headlines in the selected window."
    tones = {k: sum(i["sentiment"] == k for i in items) for k in ("Positive", "Negative", "Neutral")}
    counts = {}
    for i in items:
        for t in i["tickers"]:
            counts[t["ticker"]] = counts.get(t["ticker"], 0) + 1
    top = ", ".join(f"{k} ({v})" for k, v in sorted(counts.items(), key=lambda kv: -kv[1])[:3])
    return (f"{len(items)} headlines: {tones['Positive']} positive, {tones['Negative']} negative, {tones['Neutral']} neutral "
            f"(keyword estimate). Most covered: {top}.")


@app.get("/api/v1/news")
def news(ticker: str | None = None, sentiment: str | None = Query(None, pattern="^(Positive|Negative|Neutral)$"),
         limit: int = Query(40, ge=1, le=100)):
    prov = "finnhub" if FINNHUB_KEY else "alphavantage" if NEWS_KEY else None
    base = {"source": "Finnhub company news" if prov == "finnhub" else "Alpha Vantage News & Sentiment",
            "note": ("Tone is a simple keyword estimate from each headline's wording (approximate, English only). "
                     "It describes the wording of the headline, not where the price will go.") if prov == "finnhub" else
                    "Sentiment describes the tone of each article as scored by Alpha Vantage. It is not a price prediction."}
    if not prov:
        return {**base, "data_mode": "none", "items": [], "stale": False,
                "note": "No news key configured. Set FINNHUB_API_KEY (free at finnhub.io) to enable headlines."}
    watch = sorted(set(_shared_watchlist().tickers) | {i.ticker for i in forecasts().items})
    key = prov + ":" + ",".join(watch)
    ttl = 1800 if prov == "finnhub" else 3 * 3600
    stale = False
    if _news_cache["key"] != key or time.time() - _news_cache["at"] > ttl:
        try:
            if prov == "finnhub":
                fresh = normalise_finnhub(finnhub_fetch(FINNHUB_KEY, [t for t in watch if t != "SPY"][:15]))
            else:
                raw = av_fetch(NEWS_KEY)
                msg = raw.get("Information") or raw.get("Note") or raw.get("Error Message")
                if msg and "feed" not in raw:
                    raise RuntimeError(str(msg))
                fresh = normalise_news(raw, set(watch))
            _news_cache.update(at=time.time(), key=key, items=fresh)
        except Exception as e:                                   # rate limit / outage: serve the last good copy
            if not _news_cache["items"]:
                return {**base, "data_mode": "none", "items": [], "stale": False,
                        "note": f"News provider unavailable right now ({str(e)[:140]})."}
            stale = True
    items = _news_cache["items"]
    if ticker:
        t = ticker.upper()
        items = [{**i, "sentiment": next(x["sentiment"] for x in i["tickers"] if x["ticker"] == t),
                  "score": next(x["score"] for x in i["tickers"] if x["ticker"] == t)}
                 for i in items if any(x["ticker"] == t for x in i["tickers"])]
    if sentiment:
        items = [i for i in items if i["sentiment"] == sentiment]
    items = sorted(items, key=lambda i: i["published_at"] or "", reverse=True)[:limit]
    return {**base, "data_mode": "live-data", "stale": stale, "summary": news_summary(items),
            "fetched_at": datetime.fromtimestamp(_news_cache["at"], timezone.utc).isoformat(), "items": items}


# ---------------------------------------------------------------- indicators, sources, KES rates
@app.get("/api/v1/indicators/{ticker}")
def indicators_for(ticker: str):
    px = prices()
    t = ticker.upper()
    if px is None:
        return {"data_mode": "none", "ticker": t, "note": "No price data available."}
    d = px[px["Ticker"] == t].sort_values("Date")
    if len(d) < 60 or not {"High", "Low", "Close"} <= set(d.columns):
        raise HTTPException(404, f"Not enough price history for {t}")
    out = ind.compute(d["Close"].reset_index(drop=True), d["High"].reset_index(drop=True), d["Low"].reset_index(drop=True))
    return {"data_mode": "live-data", "ticker": t, "as_of": str(d["Date"].max().date()), "frequency": "end-of-day",
            "note": "Descriptive summaries of past prices computed locally. They are not trading signals.", **out}


@app.get("/api/v1/sources")
def sources():
    return {"note": "Where each piece of data comes from, its limits and whether it may be redistributed publicly.",
            "configured": {"finnhub": bool(FINNHUB_KEY), "alphavantage": bool(NEWS_KEY)}, "items": SOURCES}


KES_TTL = 6 * 3600
_kes = {"at": 0.0, "items": [], "raw": None}


def frankfurter_cbk():
    """Latest Central Bank of Kenya indicative rates through the free Frankfurter API."""
    import httpx
    r = httpx.get("https://api.frankfurter.dev/v2/providers/cbk/rates", timeout=20)
    r.raise_for_status()
    return r.json()


def parse_kes(raw):
    """KES per 1 unit of each foreign currency.

    The CBK feed (via Frankfurter) quotes every currency against the euro, e.g. 1 EUR = 143.73 KES and
    1 EUR = 1.106 USD, so we derive KES per USD = 143.73 / 1.106. Rows quoted directly against KES, and the
    older dict layout, are handled too. Tiny values are also given per 100 or 1000 units for readability."""
    if isinstance(raw, list):
        items = raw
    elif isinstance(raw, dict) and isinstance(raw.get("rates"), list):
        items = raw["rates"]
    elif isinstance(raw, dict) and isinstance(raw.get("rates"), dict):
        items = [{"date": raw.get("date"), "base": raw.get("base"), "quote": k, "rate": v}
                 for k, v in raw["rates"].items() if not isinstance(v, dict)]
    else:
        items = []
    by_base = {}
    for it in items:
        if not isinstance(it, dict):
            continue
        base = str(it.get("base") or "").upper()
        quote = str(it.get("quote") or it.get("target") or it.get("currency") or "").upper()
        try:
            rate = float(it.get("rate"))
        except (TypeError, ValueError):
            continue
        if base and quote and rate > 0:
            by_base.setdefault(base, {})[quote] = (rate, it.get("date"))
    out = {}

    def put(cur, kes, date):
        if cur != "KES" and cur not in out and kes > 0:
            unit = 1 if kes >= 1 else 100 if kes >= 0.1 else 1000
            out[cur] = {"currency": cur, "kes_per_unit": round(kes, 6), "unit": unit,
                        "kes_for_unit": round(kes * unit, 4), "date": date}

    for base, q in by_base.items():
        if base != "KES" and "KES" in q:                       # e.g. base EUR: 1 EUR = 143.73 KES
            kes_per_base, date = q["KES"]
            put(base, kes_per_base, date)
            for cur, (r, d) in q.items():
                put(cur, kes_per_base / r, d)                  # 1 cur = (KES per base) / (cur per base)
        elif base == "KES":                                    # direct: 1 KES = r units of cur
            for cur, (r, d) in q.items():
                put(cur, 1 / r, d)
    return sorted(out.values(), key=lambda x: x["currency"])


@app.get("/api/v1/fx/kes")
def fx_kes():
    base = {"source": "Central Bank of Kenya indicative rates via the Frankfurter API", "frequency": "end-of-day (daily indicative)",
            "note": "Indicative rates derived from the CBK feed (quoted against the euro), not executable broker quotes."}
    if time.time() - _kes["at"] > KES_TTL:
        try:
            raw = frankfurter_cbk()
            items = parse_kes(raw)
            if not items:
                raise RuntimeError("response format not recognised - see /api/v1/fx/kes/raw")
            _kes.update(at=time.time(), items=items, raw=raw)
        except Exception as e:
            if not _kes["items"]:
                return {**base, "data_mode": "none", "items": [], "note": f"KES rates unavailable right now ({str(e)[:120]})."}
            return {**base, "data_mode": "live-data", "stale": True, "items": _kes["items"]}
    return {**base, "data_mode": "live-data", "stale": False, "items": _kes["items"]}


@app.get("/api/v1/fx/kes/raw")
def fx_kes_raw():
    """Debug helper: the provider's raw response (truncated). Off unless ENABLE_DEBUG_ENDPOINTS=1."""
    if os.getenv("ENABLE_DEBUG_ENDPOINTS") != "1":
        raise HTTPException(404, "Not found")
    try:
        return {"raw": json.dumps(frankfurter_cbk())[:4000]}
    except Exception as e:
        return {"error": str(e)[:300]}


# ---------------------------------------------------------------- Kenya hub: headlines from public RSS feeds
# Default feeds come from a third-party directory and are NOT verified; override with KENYA_FEEDS_JSON
# (e.g. '[["Capital FM","https://www.capitalfm.co.ke/news/feed"]]'). We show headline + link + source only.
_DEFAULT_FEEDS = [["Capital FM", "https://www.capitalfm.co.ke/news/feed"], ["Nation Africa", "https://nation.africa/kenya/rss.xml"],
                  ["KBC", "https://www.kbc.co.ke/feed"], ["K24", "https://www.k24.digital/feed"]]
try:
    KENYA_FEEDS = json.loads(os.getenv("KENYA_FEEDS_JSON", "")) or _DEFAULT_FEEDS
except ValueError:
    KENYA_FEEDS = _DEFAULT_FEEDS
# Relevance filter: whole words only (so "response" never matches "nse"). A headline passes with one STRONG
# term or two WEAK ones.
STRONG_TERMS = ["nse", "nairobi securities exchange", "shilling", "cbk", "central bank", "inflation", "interest rate", "share price",
                "stock market", "dividend", "profit", "earnings", "treasury", "imf", "world bank", "economy", "economic", "gdp",
                "kra", "tax", "taxation", "revenue", "bond", "ipo", "bank", "banking", "loan", "forex", "exchange rate",
                "safaricom", "equity bank", "kcb", "eabl", "stanbic", "co-operative bank", "sacco", "shares"]
WEAK_TERMS = ["business", "market", "price", "fuel", "budget", "invest", "investment", "investor", "trade", "export", "import",
              "kenya power", "insurance", "debt", "growth", "company", "firm", "cost", "salary", "jobs"]
_STRONG_RE = re.compile(r"\b(?:%s)(?:s|es)?\b" % "|".join(re.escape(t) for t in STRONG_TERMS), re.I)
_WEAK_RE = re.compile(r"\b(?:%s)(?:s|es)?\b" % "|".join(re.escape(t) for t in WEAK_TERMS), re.I)
_kenya = {"at": 0.0, "items": [], "status": []}


def kenya_fetch(url):
    import httpx
    r = httpx.get(url, timeout=8, follow_redirects=True, headers={"User-Agent": "QUANTORA/0.1 (research dashboard)"})
    r.raise_for_status()
    return r.text[:2_000_000]


def parse_rss(xml_text, source):
    import xml.etree.ElementTree as ET
    from email.utils import parsedate_to_datetime
    out = []
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return out
    for it in root.iter("item"):
        title, link = (it.findtext("title") or "").strip(), (it.findtext("link") or "").strip()
        if not title or not link.startswith("http"):
            continue
        when = None
        if it.findtext("pubDate"):
            try:
                when = parsedate_to_datetime(it.findtext("pubDate")).astimezone(timezone.utc).isoformat()
            except (TypeError, ValueError):
                pass
        out.append({"title": html.unescape(re.sub(r"\s+", " ", title)), "url": link, "publisher": source, "published_at": when})
    return out


def is_business(title):
    return bool(_STRONG_RE.search(title)) or len({m.group(0).lower() for m in _WEAK_RE.finditer(title)}) >= 2


@app.get("/api/v1/kenya/news")
def kenya_news(limit: int = Query(30, ge=1, le=100), business_only: bool = True):
    base = {"source": "Public RSS feeds of Kenyan publishers (headline + link only)",
            "note": "Headlines link to the original publisher. Business relevance is a simple keyword filter. Feeds can be unavailable."}
    if time.time() - _kenya["at"] > 1800:
        def one(feed):
            name, url = feed
            try:
                got = parse_rss(kenya_fetch(url), name)
                return got, {"name": name, "ok": bool(got), "count": len(got), "error": None if got else "no items found"}
            except Exception as e:                                   # one broken feed must not hide the others
                return [], {"name": name, "ok": False, "count": 0, "error": str(e)[:100]}
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=max(1, len(KENYA_FEEDS))) as pool:
            results = list(pool.map(one, KENYA_FEEDS))           # parallel, order preserved
        items = [i for got, _ in results for i in got]
        status = [st for _, st in results]
        seen, uniq = set(), []
        for i in sorted(items, key=lambda x: x["published_at"] or "", reverse=True):
            key = re.sub(r"\W+", "", i["title"].lower())
            if i["url"] not in seen and key not in seen:
                seen |= {i["url"], key}
                uniq.append(i)
        if uniq or not _kenya["items"]:
            _kenya.update(at=time.time(), items=uniq, status=status)
        else:
            _kenya["status"] = status                                # all feeds down: keep serving the last copy
    items = [i for i in _kenya["items"] if not business_only or is_business(i["title"])][:limit]
    if not _kenya["items"]:
        return {**base, "data_mode": "none", "items": [], "sources": _kenya["status"],
                "note": "No Kenyan feeds could be read right now. Check KENYA_FEEDS_JSON or try later."}
    return {**base, "data_mode": "live-data", "items": items, "sources": _kenya["status"]}


# ---------------------------------------------------------------- Kenya key rates (hand-maintained reference file)
KENYA_IND_FILE = Path(__file__).resolve().parent / "kenya_indicators.json"


def _age_days(iso):
    return (datetime.now(timezone.utc).date() - datetime.strptime(iso, "%Y-%m-%d").date()).days


@app.get("/api/v1/kenya/indicators")
def kenya_indicators():
    """Latest Central Bank Rate and inflation, entered by hand from official releases (no feed exists).
    Flags itself as possibly outdated when a newer MPC decision / CPI release is due."""
    try:
        d = json.loads(KENYA_IND_FILE.read_text(encoding="utf-8"))
        cbr, inf = d["cbr"], d["inflation"]
        cbr_age, inf_age = _age_days(cbr["decided_on"]), _age_days(inf["released_on"])
    except Exception as e:
        return {"data_mode": "none", "note": f"Kenya reference figures unavailable ({str(e)[:80]})."}
    lo, hi = inf["target_band_pct"]
    x = inf["overall_pct"]
    position = ("above the band" if x > hi else "within 0.5 points of the top of the band" if x >= hi - 0.5
                else "below the band" if x < lo else "inside the band")
    return {"data_mode": "manual-reference", "updated": d["updated"], "entered_by": d["entered_by"],
            "cbr": {**cbr, "age_days": cbr_age, "maybe_outdated": cbr_age > 55},           # MPC meets about every 2 months
            "inflation": {**inf, "age_days": inf_age, "maybe_outdated": inf_age > 33},      # KNBS publishes monthly
            "derived": {"cbr_minus_inflation_pts": round(cbr["value_pct"] - x, 2), "inflation_vs_target_band": position}}


class Watchlist(BaseModel):
    tickers: list[str]


def _shared_watchlist() -> Watchlist:
    """Server-wide list (also the news universe). Used directly when per-user auth is off."""
    if WL_FILE.exists():
        return Watchlist(tickers=json.loads(WL_FILE.read_text()))
    return Watchlist(tickers=DEFAULT_WL)


def _clean_tickers(w: Watchlist) -> list[str]:
    clean = []
    for t in w.tickers:
        t = t.strip().upper()
        if not re.fullmatch(r"[A-Z.\-]{1,6}", t):
            raise HTTPException(422, f"Invalid ticker: {t!r}")
        if t not in clean:
            clean.append(t)
    if len(clean) > 50:
        raise HTTPException(422, "Watchlist limited to 50 tickers")
    return clean


def _sb(request: Request, **kw):
    """Call Supabase PostgREST as the signed-in user, so row-level security limits access to their own row."""
    h = {"Authorization": f"Bearer {request.state.token}", "apikey": sbauth.anon_key(), "Content-Type": "application/json", **kw.pop("headers", {})}
    try:
        r = httpx.request(url=f"{sbauth.supabase_url()}/rest/v1/watchlists", headers=h, timeout=8, **kw)
        r.raise_for_status()
        return r.json()
    except httpx.HTTPError as e:
        log.warning("watchlist store error (%s)", type(e).__name__)
        raise HTTPException(502, "Watchlist service unavailable")


@app.get("/api/v1/watchlist", response_model=Watchlist)
def get_watchlist(request: Request):
    user = getattr(request.state, "user", None)
    if not user:
        return _shared_watchlist()
    rows = _sb(request, method="GET", params={"select": "tickers", "user_id": f"eq.{user['id']}"})
    return Watchlist(tickers=rows[0]["tickers"] if rows else DEFAULT_WL)


@app.put("/api/v1/watchlist", response_model=Watchlist)
def put_watchlist(w: Watchlist, request: Request):
    clean = _clean_tickers(w)
    user = getattr(request.state, "user", None)
    if user:
        _sb(request, method="POST", params={"on_conflict": "user_id"},
            headers={"Prefer": "resolution=merge-duplicates,return=minimal"},
            json={"user_id": user["id"], "tickers": clean, "updated_at": datetime.now(timezone.utc).isoformat()})
        return Watchlist(tickers=clean)
    WL_FILE.parent.mkdir(parents=True, exist_ok=True)
    WL_FILE.write_text(json.dumps(clean))
    return Watchlist(tickers=clean)


# ---------------------------------------------------------------- crypto tab (see crypto_lab/ and docs/CRYPTO.md)
app.include_router(make_router(ROOT, FINNHUB_KEY))
