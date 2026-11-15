"""Feature and target building for the crypto models.

Every feature at row t uses data up to the close of day t only. Targets look
forward and are NaN where the future is not known yet (those rows are the ones
we forecast from). Daily bars are UTC days.
"""
import numpy as np
import pandas as pd

from crypto_lab import HORIZONS

EPS = 1e-9
PRICE_COLS = ["Open", "High", "Low", "Close", "Volume"]

BASE_FEATURES = ["ret1", "ret7", "ret30", "ret90", "mom7z", "mom30z",
                 "lv7", "lv30", "lv90", "lpk7", "lpk30", "lpk90", "lewm",
                 "d_sma20", "d_sma50", "d_sma200", "trend_up", "rsi14", "dd365", "vol_ratio",
                 "btc_ret7", "btc_ret30", "btc_lv30", "rel30"]
FNG_FEATURES = ["fng", "fng_chg7"]


def _rsi(c: pd.Series, n: int = 14) -> pd.Series:
    d = c.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    rsi = 100 - 100 / (1 + up / dn.where(dn > 0))
    return rsi.where(dn > 0, 100.0).where(up.notna())


def coin_frame(d: pd.DataFrame) -> pd.DataFrame:
    """One coin: columns Open/High/Low/Close/Volume indexed by Date (sorted, unique)."""
    c, h, l = d["Close"], d["High"], d["Low"]
    r = np.log(c).diff()
    park = (np.log(h / l) ** 2 / (4 * np.log(2))).clip(lower=0)      # Parkinson variance per day
    lg = lambda s: np.log(s + EPS)
    f = pd.DataFrame(index=d.index)
    for n in (1, 7, 30, 90):
        f[f"ret{n}"] = np.log(c / c.shift(n))
    sd90 = r.rolling(90).std()
    f["mom7z"] = f["ret7"] / (sd90 * np.sqrt(7) + EPS)
    f["mom30z"] = f["ret30"] / (sd90 * np.sqrt(30) + EPS)
    for n in (7, 30, 90):
        f[f"lv{n}"] = lg(r.rolling(n).std())
        f[f"lpk{n}"] = lg(np.sqrt(park.rolling(n).mean()))
    f["lewm"] = lg(np.sqrt(park.ewm(alpha=0.06, adjust=False, min_periods=20).mean()))   # EWMA (lambda 0.94)
    for n in (20, 50, 200):
        f[f"d_sma{n}"] = np.log(c / c.rolling(n).mean())
    f["trend_up"] = (c.rolling(50).mean() > c.rolling(200).mean()).astype(float).where(c.rolling(200).mean().notna())
    f["rsi14"] = _rsi(c)
    f["dd365"] = np.log(c / c.rolling(365, min_periods=90).max())
    v = d["Volume"].where(d["Volume"] > 0)
    f["vol_ratio"] = np.log(v.rolling(7).mean() / v.rolling(90).mean())
    f["_park"] = park
    f["_close"] = c
    for name, h_ in HORIZONS.items():
        f[f"fwd{h_}"] = np.log(c.shift(-h_) / c)
        f[f"up{h_}"] = (f[f"fwd{h_}"] > 0).astype(float).where(f[f"fwd{h_}"].notna())
        # realised range-volatility over days t+1..t+h (log of daily sigma)
        f[f"vt{h_}"] = lg(np.sqrt(park.rolling(h_).mean().shift(-h_)))
    return f.replace([np.inf, -np.inf], np.nan)


def load_prices(path: str = "data/crypto.csv") -> pd.DataFrame:
    df = pd.read_csv(path, parse_dates=["Date"])
    need = {"Date", "Open", "High", "Low", "Close", "Volume", "Ticker"}
    if not need <= set(df.columns):
        raise ValueError(f"{path} is missing columns: {sorted(need - set(df.columns))}")
    return df.sort_values(["Ticker", "Date"]).drop_duplicates(["Ticker", "Date"])


def load_fng(path: str = "data/crypto_fng.csv") -> pd.DataFrame | None:
    try:
        f = pd.read_csv(path, parse_dates=["Date"])
    except FileNotFoundError:
        return None
    return f.sort_values("Date").drop_duplicates("Date").set_index("Date")["value"].astype(float)


def build_panel(prices: pd.DataFrame, fng: pd.Series | None = None) -> pd.DataFrame:
    """Long panel: one row per coin per day, with features and (where known) targets."""
    frames = {}
    for t, g in prices.groupby("Ticker"):
        g = g.set_index("Date").sort_index()
        g = g[~g.index.duplicated()]
        g = g.reindex(pd.date_range(g.index.min(), g.index.max(), freq="D"))   # crypto has no closed days
        g[["Open", "High", "Low", "Close"]] = g[["Open", "High", "Low", "Close"]].ffill(limit=2)
        if len(g.dropna(subset=["Close"])) < 400:
            continue
        frames[t] = coin_frame(g)
    if not frames:
        raise ValueError("No coin has the 400+ days of history needed.")
    btc = frames.get("BTC")
    out = []
    for t, f in frames.items():
        f = f.copy()
        ref = btc if btc is not None else next(iter(frames.values()))
        f["btc_ret7"] = ref["ret7"].reindex(f.index)
        f["btc_ret30"] = ref["ret30"].reindex(f.index)
        f["btc_lv30"] = ref["lv30"].reindex(f.index)
        f["rel30"] = f["ret30"] - f["btc_ret30"]
        if fng is not None:
            lagged = fng.reindex(f.index).shift(1)            # value known the morning AFTER the day: lag 1 for safety
            f["fng"] = lagged
            f["fng_chg7"] = lagged - lagged.shift(7)
        f["Ticker"] = t
        out.append(f.rename_axis("Date").reset_index())
    return pd.concat(out, ignore_index=True)


def usable(panel: pd.DataFrame, features: list[str]) -> pd.DataFrame:
    """Rows whose features are all present (training/testing needs targets too)."""
    return panel.dropna(subset=features)
