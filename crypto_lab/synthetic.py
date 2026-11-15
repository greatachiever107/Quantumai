"""Synthetic coin prices for TESTS ONLY. The app never calls this: demo numbers are never shown as real."""
import numpy as np
import pandas as pd


def make_prices(seed=0, n=2600, coins=("BTC", "ETH", "SOL", "ADA", "XRP", "LTC"), signal=0.0, start="2018-01-01"):
    """Random-walk coins sharing a market factor. signal>0 plants next-day momentum (a real, detectable edge)."""
    rng = np.random.default_rng(seed)
    dates = pd.date_range(start, periods=n)
    mkt = rng.normal(0, 0.03, n)
    frames = []
    for c in coins:
        r = 0.7 * mkt + rng.normal(0, 0.025, n)
        if signal:
            r = r + signal * np.sign(pd.Series(r).rolling(7).sum().shift(1).fillna(0).values)
        close = 100 * np.exp(np.cumsum(r))
        op = np.r_[close[0], close[:-1]]
        hi = np.maximum(op, close) * (1 + np.abs(rng.normal(0, 0.01, n)))
        lo = np.minimum(op, close) * (1 - np.abs(rng.normal(0, 0.01, n)))
        frames.append(pd.DataFrame({"Date": dates, "Open": op, "High": hi, "Low": lo, "Close": close,
                                    "Volume": rng.integers(1_000_000, 5_000_000, n).astype(float), "Ticker": c}))
    return pd.concat(frames, ignore_index=True)
