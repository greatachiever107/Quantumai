"""Independent checks on the crypto tab's data and numbers.

    python verify_crypto.py                 # run from the project folder (or from snapshot/)
    python verify_crypto.py --second-source # also compare a few prices with CoinGecko (free public API, may rate-limit)
Re-computes recent volatility from the raw candles with separate code and audits the honesty rules
(no up/down probability shown unless validated; the 80% range brackets the point estimate and its
out-of-sample coverage is sane). Exit code 1 if any check FAILS. Educational tool.
"""
import json
import os
import sys
import time
import urllib.request

import numpy as np
import pandas as pd

COINS = ["BTC", "ETH", "BNB", "XRP", "SOL", "ADA", "DOGE", "LINK", "LTC", "TRX"]
COINGECKO = {"BTC": "bitcoin", "ETH": "ethereum", "SOL": "solana"}
ANN = 365 ** 0.5
rows = []


def check(name, status, detail=""):
    rows.append((status, name, detail))


def find(*cands):
    return next((p for p in cands if os.path.exists(p)), None)


dpath = find("data/crypto.csv")
fpath = find("output/crypto/crypto_forecast.csv")
if not dpath or not fpath:
    sys.exit("Run from the project folder or from snapshot/ (needs data/crypto.csv and output/crypto/crypto_forecast.csv).")
px = pd.read_csv(dpath, parse_dates=["Date"]).sort_values(["Ticker", "Date"])
fc = pd.read_csv(fpath)

# ---------- 1. raw candle sanity ----------
missing = sorted(set(COINS) - set(px["Ticker"]))
check("All 10 coins present", "PASS" if not missing else "FAIL", f"missing: {missing}" if missing else "10 coins")
bad = px[["Open", "High", "Low", "Close"]].isna().any(axis=1).sum() + (px["Close"] <= 0).sum()
check("No missing or non-positive prices", "PASS" if bad == 0 else "FAIL", f"{bad} bad rows")
tol = 1e-9 * px["Close"]
viol = ((px["High"] + tol < px["Low"]) | (px["Close"] > px["High"] + tol) | (px["Close"] < px["Low"] - tol)).sum()
check("High >= Low and Close inside the day's range", "PASS" if viol == 0 else "FAIL", f"{viol} rows violate")
dups = px.duplicated(["Date", "Ticker"]).sum()
check("No duplicate (date, coin) rows", "PASS" if dups == 0 else "FAIL", f"{dups} duplicates")
latest = px["Date"].max()
age = (pd.Timestamp.now().normalize() - latest).days
check("Candles are recent (<= 3 days old)", "PASS" if age <= 3 else "WARN", f"latest {latest.date()} ({age} days ago)")
behind = [t for t, d in px.groupby("Ticker")["Date"].max().items() if d != latest]
check("Every coin reaches the same latest day", "PASS" if not behind else "FAIL", f"behind: {behind}")
recent = px[px["Date"] > latest - pd.Timedelta(days=365)]
gap = {t: int(g["Date"].diff().dt.days.max() or 0) for t, g in recent.groupby("Ticker")}
check("No gaps over 2 days in the last year (crypto trades daily)", "PASS" if max(gap.values()) <= 2 else "WARN", f"largest gap {max(gap.values())} days")
rec = px.groupby("Ticker")["Close"].pct_change() * 100
diff = (rec - px["daily_return_pct"]).abs().max()
check("Stored daily returns match prices", "PASS" if diff < 1e-6 else "FAIL", f"max difference {diff:.2e}")
big = px.loc[px["daily_return_pct"].abs() > 50, ["Date", "Ticker", "daily_return_pct"]]
check("Extreme one-day moves (>50%) reviewed", "PASS" if big.empty else "WARN",
      "none" if big.empty else "; ".join(f"{r.Ticker} {r.Date.date()} {r.daily_return_pct:.0f}%" for r in big.head(5).itertuples()))

# ---------- 2. recent volatility vs an independent Parkinson calculation ----------
wrong = []
for t, g in fc.groupby("Ticker"):
    as_of = pd.Timestamp(g["as_of"].iloc[0])
    d = px[(px["Ticker"] == t) & (px["Date"] <= as_of)].tail(30)
    park = (np.log(d["High"] / d["Low"]) ** 2 / (4 * np.log(2))).clip(lower=0)
    mine = float(np.sqrt(park.mean()) * ANN * 100)
    site = float(g["recent_vol_ann_pct"].iloc[0])
    if abs(mine - site) > 0.2:
        wrong.append(f"{t}: site {site:.1f} vs recomputed {mine:.1f}")
check("30-day volatility matches an independent Parkinson calculation", "PASS" if not wrong else "FAIL", "; ".join(wrong[:4]) or f"{fc['Ticker'].nunique()} coins")

# ---------- 3. forecast table integrity ----------
bad_move = fc[(fc["typical_move_pct"] - fc["vol_forecast_ann_pct"] / ANN * np.sqrt(fc["horizon_days"])).abs() > 1e-6 * fc["typical_move_pct"].abs().clip(lower=1)]
check("Typical move = annualized forecast scaled to the horizon", "PASS" if bad_move.empty else "FAIL", f"{len(bad_move)} rows inconsistent")
has_rng = fc.dropna(subset=["move_lo_pct", "move_hi_pct"])
outside = has_rng[(has_rng["move_lo_pct"] > has_rng["typical_move_pct"]) | (has_rng["typical_move_pct"] > has_rng["move_hi_pct"])]
check("The 80% range brackets the point estimate", "PASS" if outside.empty else "FAIL", f"{len(outside)} rows outside" if len(outside) else f"{len(has_rng)} rows")
sane = fc["vol_forecast_ann_pct"].between(5, 1000).all() and fc["typical_move_pct"].gt(0).all()
check("Forecast volatilities are positive and plausible (5%-1000% a year)", "PASS" if sane else "FAIL",
      f"range {fc['vol_forecast_ann_pct'].min():.0f}%-{fc['vol_forecast_ann_pct'].max():.0f}%")
cov = fc["range_oos_coverage_pct"].dropna()
if len(cov):
    ok = cov.between(70, 90).all()
    check("80% range out-of-sample coverage is near 80% (70-90%)", "PASS" if ok else "WARN", f"coverage {cov.min():.0f}%-{cov.max():.0f}%")

# ---------- 4. honesty gate: no direction probability unless validated ----------
leak = fc[(~fc["direction_validated"].astype(bool)) & fc["p_up"].notna()]
check("No up/down probability is shown for an unvalidated horizon", "PASS" if leak.empty else "FAIL", f"{len(leak)} leaking rows")
vpath = find("output/crypto/crypto_direction_validation.csv")
if vpath:
    v = pd.read_csv(vpath)
    shown = fc[fc["direction_validated"].astype(bool)]["horizon"].unique()
    unbacked = [h for h in shown if not ((v["horizon"] == h) & v["validated"].astype(bool)).any()]
    check("Every horizon that shows a direction has a validated model behind it", "PASS" if not unbacked else "FAIL",
          f"unbacked: {unbacked}" if unbacked else f"{len(shown)} horizon(s) shown; {int(v['validated'].astype(bool).sum())} of {len(v)} models validated")
else:
    check("Direction validation file", "WARN", "crypto_direction_validation.csv not found")

# ---------- 5. event calendar ----------
epath = find("events/crypto_events.csv", "../events/crypto_events.csv")
if epath:
    ev = pd.read_csv(epath)
    dcol = next((c for c in ev.columns if c.lower() == "date"), None)
    okd = pd.to_datetime(ev[dcol], errors="coerce") if dcol else None
    check("Event calendar dates all parse and are unique", "PASS" if dcol and okd.notna().all() and not ev.duplicated().any() else "FAIL", f"{len(ev)} events")

# ---------- 6. optional second source ----------
if "--second-source" in sys.argv:
    off = []
    for sym, gid in COINGECKO.items():
        try:
            day = latest + pd.Timedelta(days=1)       # CoinGecko's price at 00:00 UTC of D+1 ~ the close of day D
            url = f"https://api.coingecko.com/api/v3/coins/{gid}/history?date={day.strftime('%d-%m-%Y')}&localization=false"
            q = json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "QuantumAI-verify"}), timeout=20))
            other = q["market_data"]["current_price"]["usd"]
            mine = float(px[(px["Ticker"] == sym) & (px["Date"] == latest)]["Close"].iloc[0])
            if abs(other / mine - 1) > 0.01:
                off.append(f"{sym}: CoinGecko {other:,.2f} vs ours {mine:,.2f}")
        except Exception as e:                                       # noqa
            off.append(f"{sym}: lookup failed ({str(e)[:40]})")
        time.sleep(3)
    check("Latest close vs CoinGecko (second source, within 1%)", "PASS" if not off else "WARN", "; ".join(off) or "BTC, ETH, SOL agree")
else:
    check("Second-source price check", "WARN", "skipped: run with --second-source to enable")

width = max(len(n) for _, n, _ in rows)
for s, n, d in rows:
    print(f"[{s}] {n.ljust(width)}  {d}")
fails = sum(s == "FAIL" for s, _, _ in rows)
print(f"\n{sum(s == 'PASS' for s, _, _ in rows)} passed, {sum(s == 'WARN' for s, _, _ in rows)} warnings, {fails} failed")
sys.exit(1 if fails else 0)
