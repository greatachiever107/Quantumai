"""Download the VIX (the options market's own forecast of near-term volatility)
and the 3-month VIX, and save them to market_data/vix.csv.

Run from the project folder:
    python fetch_vix.py
Needs:  pip install yfinance   (you already have it)

It is kept in market_data/ (not data/) so main.py never analyses it.
Each download is cached in cache_prices/, so if one fails just run it again.
"""
import os
import time
import pandas as pd
import yfinance as yf

PERIOD, RETRIES, CACHE = "10y", 4, "cache_prices"
SERIES = {"vix": "^VIX", "vix3m": "^VIX3M"}     # column name -> Yahoo symbol

os.makedirs(CACHE, exist_ok=True)
os.makedirs("market_data", exist_ok=True)


def fetch(col, symbol):
    path = os.path.join(CACHE, f"{col.upper()}.csv")
    if os.path.exists(path):
        return pd.read_csv(path, parse_dates=["Date"])
    for attempt in range(1, RETRIES + 1):
        try:
            d = yf.Ticker(symbol).history(period=PERIOD, auto_adjust=True)
            if d is not None and len(d) > 200:
                d = d.reset_index()[["Date", "Close"]].rename(columns={"Close": col})
                d["Date"] = pd.to_datetime(d["Date"]).dt.tz_localize(None).dt.normalize()
                d.to_csv(path, index=False)
                return d
        except Exception as e:
            print(f"  {symbol}: attempt {attempt} error: {e}")
        wait = 3 * attempt
        print(f"  {symbol}: attempt {attempt} failed, waiting {wait}s")
        time.sleep(wait)
    return None


out = None
for col, sym in SERIES.items():
    print(f"Fetching {sym} ...")
    d = fetch(col, sym)
    if d is None:
        print(f"  could not get {sym}" + ("  (the test can still run without it)" if col != "vix" else ""))
        continue
    out = d if out is None else out.merge(d, on="Date", how="outer")
    time.sleep(1)

if out is None or "vix" not in out.columns:
    raise SystemExit("\nNo VIX data downloaded. Wait a few minutes and run again.")
out = out.sort_values("Date").dropna(subset=["vix"])
out.to_csv("market_data/vix.csv", index=False)
print(f"\nSaved market_data/vix.csv: {len(out)} rows, "
      f"{out['Date'].min().date()} to {out['Date'].max().date()}")
print(out.tail(3).to_string(index=False))
