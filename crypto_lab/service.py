"""Read the crypto outputs and build API payloads. Pure pandas (no web framework), so it is easy to test.

Nothing here invents numbers: a missing file gives data_mode "none" and an explanation.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from crypto_lab import HORIZONS
from crypto_lab.events import CATEGORY_LABELS, MIN_EVENTS

RANGES = {"1M": 30, "3M": 90, "6M": 180, "1Y": 365, "5Y": 1825, "ALL": None}
HNAME = {1: "Daily", 7: "Weekly", 30: "Monthly"}


def _read(path: Path):
    return pd.read_csv(path) if path.exists() else None


def _records(df):
    return json.loads(df.to_json(orient="records")) if df is not None else []


class CryptoStore:
    def __init__(self, root: Path):
        self.root = Path(root)
        self.out = self.root / "output/crypto"

    # ---- raw inputs
    def prices(self):
        f = self.root / "data/crypto.csv"
        return pd.read_csv(f, parse_dates=["Date"]).sort_values(["Ticker", "Date"]) if f.exists() else None

    def fng(self):
        f = self.root / "data/crypto_fng.csv"
        return pd.read_csv(f, parse_dates=["Date"]).sort_values("Date") if f.exists() else None

    def meta(self):
        f = self.out / "crypto_meta.json"
        return json.loads(f.read_text()) if f.exists() else None

    # ---- payloads
    def candles(self, ticker: str, rng: str):
        px = self.prices()
        if px is None:
            return None
        d = px[px["Ticker"] == ticker].sort_values("Date")
        if d.empty:
            return None
        if RANGES[rng]:
            d = d.tail(RANGES[rng])
        return [{"date": r.Date.strftime("%Y-%m-%d"), "open": r.Open, "high": r.High, "low": r.Low, "close": r.Close,
                 "volume": None if pd.isna(r.Volume) or r.Volume <= 0 else r.Volume} for r in d.itertuples()]

    def overview(self):
        px, fc = self.prices(), _read(self.out / "crypto_forecast.csv")
        if px is None:
            return {"data_mode": "none", "note": "No crypto data yet. Run: python fetch_crypto.py && python model_crypto.py"}
        items = []
        for t, g in px.groupby("Ticker"):
            c = g.sort_values("Date")["Close"].reset_index(drop=True)
            if len(c) < 31:
                continue
            ch = lambda n: round((float(c.iloc[-1]) / float(c.iloc[-1 - n]) - 1) * 100, 2) if len(c) > n else None
            row = {"ticker": t, "close": float(c.iloc[-1]), "date": str(g["Date"].max().date()),
                   "ret_1d_pct": ch(1), "ret_7d_pct": ch(7), "ret_30d_pct": ch(30), "ret_365d_pct": ch(365),
                   "trend": "Uptrend" if len(c) >= 200 and c.iloc[-1] > c.tail(50).mean() > c.tail(200).mean()
                   else "Downtrend" if len(c) >= 200 and c.iloc[-1] < c.tail(50).mean() < c.tail(200).mean() else "Mixed",
                   "horizons": {}}
            if fc is not None:
                for r in fc[fc["Ticker"] == t].itertuples():
                    row["horizons"][r.horizon] = {
                        "p_up": None if pd.isna(r.p_up) else round(float(r.p_up), 3),
                        "direction_validated": bool(r.direction_validated),
                        "hist_up_share_pct": None if pd.isna(r.hist_up_share_pct) else round(float(r.hist_up_share_pct), 1),
                        "typical_move_pct": round(float(r.typical_move_pct), 2),
                        "move_lo_pct": None if pd.isna(r.move_lo_pct) else round(float(r.move_lo_pct), 2),
                        "move_hi_pct": None if pd.isna(r.move_hi_pct) else round(float(r.move_hi_pct), 2),
                        "vol_forecast_ann_pct": round(float(r.vol_forecast_ann_pct), 1),
                        "recent_vol_ann_pct": round(float(r.recent_vol_ann_pct), 1)}
                    row["regime"] = None if pd.isna(r.regime) else r.regime
            items.append(row)
        f = self.fng()
        fng = None if f is None or f.empty else {"value": float(f["value"].iloc[-1]), "date": str(f["Date"].iloc[-1].date())}
        meta = self.meta()
        return {"data_mode": "live-data", "as_of": str(px["Date"].max().date()), "frequency": "end-of-day (UTC daily bars)",
                "source": "Yahoo Finance via yfinance (private use only)", "fear_greed": fng,
                "forecasts_ready": fc is not None, "generated_at": meta and meta.get("generated_at"),
                "validated_horizons": (meta or {}).get("validated_horizons", []),
                "note": "Volatility forecasts describe the SIZE of moves. A direction probability is shown only for a "
                        "horizon whose walk-forward test beat simple baselines; otherwise none is shown.",
                "items": sorted(items, key=lambda x: x["ticker"] != "BTC")}

    def validation(self):
        d, v = _read(self.out / "crypto_direction_validation.csv"), _read(self.out / "crypto_vol_validation.csv")
        if d is None and v is None:
            return {"data_mode": "none", "direction": [], "volatility": [], "calibration": []}
        return {"data_mode": "live-data",
                "note": "Walk-forward: models are trained only on the past and scored on later periods. Direction counts as validated "
                        "only if it beats the majority-class and momentum baselines with a bootstrap margin (Bonferroni-adjusted) "
                        "and a better Brier score, consistently across folds. Coins move together, so this is far fewer "
                        "independent samples than the row counts suggest.",
                "direction": _records(d), "volatility": _records(v),
                "calibration": _records(_read(self.out / "crypto_calibration.csv"))}

    def yearly(self):
        y = _read(self.out / "crypto_yearly.csv")
        if y is None:
            return {"data_mode": "none", "items": []}
        full = y[~y["partial"]]
        stats = {}
        for t, g in full.groupby("Ticker"):
            stats[t] = {"full_years": int(len(g)), "years_up": int((g["return_pct"] > 0).sum()),
                        "best_pct": round(float(g["return_pct"].max()), 1), "worst_pct": round(float(g["return_pct"].min()), 1)}
        return {"data_mode": "live-data",
                "note": "Yearly direction is not predicted. Each coin has only a handful of independent calendar years, "
                        "far too few to validate any model; the history below is descriptive only.",
                "stats": stats, "items": _records(y)}

    def context(self, ticker: str):
        px = self.prices()
        if px is None:
            return None
        d = px[px["Ticker"] == ticker].sort_values("Date").reset_index(drop=True)
        if len(d) < 220:
            return None
        c, r = d["Close"], np.log(d["Close"]).diff()
        sma = {n: float(c.tail(n).mean()) for n in (20, 50, 200)}
        last = float(c.iloc[-1])
        from backend.indicators import compute          # reuse the stock project's indicators
        ind = compute(c, d["High"], d["Low"])
        v30 = r.rolling(30).std().dropna()
        vol_pct = float((v30 < v30.iloc[-1]).mean() * 100)
        high365 = float(c.tail(365).max())
        btc = px[px["Ticker"] == "BTC"].sort_values("Date")["Close"].reset_index(drop=True)
        rel = None
        if ticker != "BTC" and len(btc) > 30:
            rel = round((last / float(c.iloc[-31]) - float(btc.iloc[-1]) / float(btc.iloc[-31])) * 100, 1)
        state = ("Uptrend" if last > sma[50] > sma[200] else "Downtrend" if last < sma[50] < sma[200] else "Mixed")
        f = self.fng()
        return {"data_mode": "live-data", "ticker": ticker, "as_of": str(d["Date"].max().date()),
                "note": "Descriptive summaries of past prices. They are not trading signals.",
                "trend": state, "vs_sma20_pct": round((last / sma[20] - 1) * 100, 1),
                "vs_sma50_pct": round((last / sma[50] - 1) * 100, 1), "vs_sma200_pct": round((last / sma[200] - 1) * 100, 1),
                "drawdown_from_365d_high_pct": round((last / high365 - 1) * 100, 1),
                "vol_percentile": round(vol_pct), "rsi14": ind["rsi14"], "rsi_zone": ind["rsi_zone"],
                "macd_state": ind["macd_state"], "relative_30d_vs_btc_pct": rel,
                "fear_greed": None if f is None or f.empty else float(f["value"].iloc[-1]),
                "analogs": self.analogs(d, state)}

    @staticmethod
    def analogs(d: pd.DataFrame, state: str):
        """What followed past days in the same trend state? Overlapping windows: effective n is about days / horizon."""
        c = d["Close"]
        s50, s200 = c.rolling(50).mean(), c.rolling(200).mean()
        st = pd.Series(np.where((c > s50) & (s50 > s200), "Uptrend", np.where((c < s50) & (s50 < s200), "Downtrend", "Mixed")),
                       index=d.index).where(s200.notna())
        out = []
        for name, h in HORIZONS.items():
            fwd = np.log(c.shift(-h) / c)
            ok = fwd.notna() & st.notna()
            m = ok & (st == state)
            if m.sum() < 60 or (~m & ok).sum() < 60:
                continue
            out.append({"horizon": name, "state": state, "days": int(m.sum()), "effective_n": int(m.sum() // h),
                        "up_share_pct": round(float((fwd[m] > 0).mean() * 100), 1),
                        "median_return_pct": round(float((np.exp(fwd[m].median()) - 1) * 100), 2),
                        "all_days_up_share_pct": round(float((fwd[ok] > 0).mean() * 100), 1)})
        return out

    def event_study(self, coin: str | None = None):
        s = _read(self.out / "crypto_event_study.csv")
        if s is None:
            return {"data_mode": "none", "items": [], "note": "Run: python event_study_crypto.py"}
        if coin:
            s = s[s["coin"] == coin]
        s = s.assign(label=s["category"].map(lambda c: CATEGORY_LABELS.get(c, c)))
        det = _read(self.out / "crypto_event_detail.csv")
        recent = []
        if det is not None:
            dd = det[det["coin"] == (coin or "BTC")].sort_values("date", ascending=False).head(12)
            recent = _records(dd)
        return {"data_mode": "live-data", "min_events": MIN_EVENTS, "items": _records(s), "recent_events": recent,
                "note": "Historical average reaction by event type (day-0 log return, range vs the coin's normal day). "
                        "Event dates are hand-curated; categories are subjective; small counts are flagged. "
                        "This is what past events did on average, not a forecast for any new headline."}
