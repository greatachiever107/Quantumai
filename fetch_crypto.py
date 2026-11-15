"""Download daily crypto prices (and the Fear & Greed index) to data/crypto.csv.

Run from the project folder:
    python fetch_crypto.py
Needs:  pip install yfinance

Same approach as fetch_stocks.py: one coin at a time, retries, per-coin cache in cache_crypto/.
Prices come from Yahoo Finance (unofficial, private/research use only). Daily bars are UTC days; the
current, still-open day is dropped so the model never trains or forecasts from a half-finished bar.
The Fear & Greed index (alternative.me, free, history from Feb 2018) is saved to data/crypto_fng.csv;
if that download fails the rest still works.
"""
import json
import os
import time
import urllib.request
from datetime import datetime, timezone

import pandas as pd

COINS = {"BTC": "BTC-USD", "ETH": "ETH-USD", "BNB": "BNB-USD", "XRP": "XRP-USD", "SOL": "SOL-USD",
         "ADA": "ADA-USD", "DOGE": "DOGE-USD", "LINK": "LINK-USD", "LTC": "LTC-USD", "TRX": "TRX-USD"}
RETRIES = 4
CACHE = "cache_crypto"


def fetch(sym, yf_symbol):
    import yfinance as yf
    path = os.path.join(CACHE, f"{sym}.csv")
    if os.path.exists(path):
        return pd.read_csv(path)
    for attempt in range(1, RETRIES + 1):
        try:
            d = yf.Ticker(yf_symbol).history(period="max", interval="1d", auto_adjust=False)
            if d is not None and len(d) > 400:
                d = d.reset_index()[["Date", "Open", "High", "Low", "Close", "Volume"]]
                d["Date"] = pd.to_datetime(d["Date"]).dt.tz_localize(None).dt.normalize()
                d.to_csv(path, index=False)
                return d
        except Exception as e:
            print(f"  {sym}: attempt {attempt} error: {e}")
        time.sleep(3 * attempt)
    return None


def fetch_fng():
    """Fear & Greed index: daily 0-100 value. Returns None on any failure."""
    try:
        with urllib.request.urlopen("https://api.alternative.me/fng/?limit=0&format=json", timeout=30) as r:
            data = json.load(r)["data"]
        f = pd.DataFrame({"Date": [datetime.fromtimestamp(int(x["timestamp"]), timezone.utc).date() for x in data],
                          "value": [float(x["value"]) for x in data]})
        return f.sort_values("Date")
    except Exception as e:
        print(f"Fear & Greed download failed ({e}); continuing without it.")
        return None


if __name__ == "__main__":
    os.makedirs(CACHE, exist_ok=True)
    os.makedirs("data", exist_ok=True)
    today = pd.Timestamp(datetime.now(timezone.utc).date())
    frames, missing = [], []
    for sym, ys in COINS.items():
        print(f"Fetching {sym} ...")
        d = fetch(sym, ys)
        if d is None:
            missing.append(sym)
            continue
        d = d.copy()
        d["Date"] = pd.to_datetime(d["Date"])
        d = d[d["Date"] < today]                                   # drop the still-open UTC day
        d = d.dropna(subset=["Open", "High", "Low", "Close"])
        d = d[(d["Close"] > 0) & (d["High"] >= d["Low"])]
        d["Ticker"] = sym
        d["daily_return_pct"] = d["Close"].pct_change() * 100
        frames.append(d)
        time.sleep(1)
    if frames:
        out = pd.concat(frames).dropna(subset=["daily_return_pct"])
        out.to_csv("data/crypto.csv", index=False)
        print(f"\nSaved data/crypto.csv: {len(out)} rows, {out['Ticker'].nunique()} coins, last day {out['Date'].max().date()}")
    f = fetch_fng()
    if f is not None:
        f.to_csv("data/crypto_fng.csv", index=False)
        print(f"Saved data/crypto_fng.csv: {len(f)} days")
    if missing:
        print(f"STILL MISSING: {missing} -> wait a few minutes and run again (cache_crypto/ keeps the good ones).")
    elif frames:
        print("All coins downloaded.")
