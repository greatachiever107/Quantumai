"""News and event impact for crypto.

Two honest pieces:
  1. EVENT STUDY - for dated events (curated crypto events + FOMC/NFP from events/events.csv) measure how
     coins moved around them versus their own normal behaviour. Output is a historical average per category
     with a bootstrap interval and the event count. Small counts are flagged, not hidden.
  2. HEADLINE TAGGING - live headlines get keyword topic tags that map onto those categories, so the page can
     show "what events of this type did historically". It does NOT predict what a given headline will do.
"""
import re

import numpy as np
import pandas as pd

CATEGORY_LABELS = {
    "geopolitical": "Geopolitical (wars, elections, tariffs)", "regulation": "Regulation & legal",
    "macro_shock": "Macro / banking shocks", "scheduled_macro": "Scheduled macro (FOMC, jobs report)",
    "adoption": "Institutional & corporate adoption", "supply_event": "Supply / protocol events",
    "market_failure": "Collapses & insolvencies", "security": "Hacks & security",
}
MIN_EVENTS = 8            # below this a category is shown as "too few events to conclude"

TOPIC_WORDS = {
    "geopolitical": r"\b(war|wars|sanction\w*|missile\w*|invasion|invade\w*|ceasefire|tariff\w*|trade war|iran|israel|russia|"
                    r"ukraine|china|taiwan|election\w*|geopolitic\w*|military|strike[sd]?|nato|conflict|trump|biden|putin)\b",
    "regulation": r"\b(sec|cftc|regulat\w*|lawsuit\w*|sues?|sued|ban[ns]?|banned|bill|congress|senate|legislat\w*|"
                  r"compliance|court|ruling|crackdown|licen[cs]e\w*|mica|stablecoin act|genius act)\b",
    "macro_shock": r"\b(fed|federal reserve|fomc|rate (cut|hike)s?|inflation|cpi|recession|yields?|treasur\w*|dollar|"
                   r"jobs report|payrolls?|unemployment|bank (run|collapse|failure)|banking crisis|powell)\b",
    "adoption": r"\b(etf\w*|blackrock|fidelity|institution\w*|adopt\w*|treasury reserve|strategic (bitcoin )?reserve|"
                r"microstrategy|strategy inc|approv\w*|launch\w*|partnership)\b",
    "supply_event": r"\b(halving|upgrade|hard fork|merge|unlock\w*|token burn|emission)\b",
    "market_failure": r"\b(insolven\w*|bankrupt\w*|depeg\w*|collapse[sd]?|withdrawals? (halt|freeze|frozen)|liquidations?|"
                      r"contagion|default\w*)\b",
    "security": r"\b(hack\w*|exploit\w*|stolen|theft|breach\w*|drain\w*|rug ?pull|phishing|vulnerab\w*)\b",
}
_TOPIC_RE = {k: re.compile(v, re.I) for k, v in TOPIC_WORDS.items()}

POS = set("surge surges soar soars jump jumps rally rallies gain gains rise rises record approval approved adopt adopts "
          "bullish inflow inflows breakout recover recovers upgrade high highs win wins".split())
NEG = set("plunge plunges crash crashes drop drops fall falls slump slumps tumble tumbles selloff outflow outflows "
          "bearish hack hacked lawsuit sues ban bans fraud collapse liquidation liquidations fear warning warns low lows".split())


def tag_headline(title: str) -> dict:
    """Topic tags and a crude tone from wording. Describes the headline, not the future."""
    topics = [k for k, rx in _TOPIC_RE.items() if rx.search(title or "")]
    w = re.findall(r"[a-z]+", (title or "").lower())
    p, n = sum(x in POS for x in w), sum(x in NEG for x in w)
    tone = "Positive" if p > n else "Negative" if n > p else "Neutral"
    return {"topics": topics, "tone": tone, "tone_score": round((p - n) / (p + n), 2) if p + n else 0.0}


def load_events(crypto_path="events/crypto_events.csv", macro_path="events/events.csv") -> pd.DataFrame:
    parts = []
    try:
        c = pd.read_csv(crypto_path, parse_dates=["date"])
        parts.append(c[["date", "event", "category"]])
    except FileNotFoundError:
        pass
    try:
        m = pd.read_csv(macro_path, parse_dates=["date"])
        m = m[m["event"].isin(["FOMC", "NFP"])].assign(category="scheduled_macro")
        parts.append(m[["date", "event", "category"]])
    except FileNotFoundError:
        pass
    if not parts:
        return pd.DataFrame(columns=["date", "event", "category"])
    return pd.concat(parts, ignore_index=True).sort_values("date").reset_index(drop=True)


def _coin_study(g: pd.DataFrame, events: pd.DataFrame, est_start=120, est_end=31) -> pd.DataFrame:
    """Per event reaction for one coin. g: Date-indexed Close/High/Low. Estimation window = days -120..-31."""
    c = g["Close"].astype(float)
    r = np.log(c).diff()
    pk = np.sqrt((np.log(g["High"] / g["Low"]) ** 2 / (4 * np.log(2))).clip(lower=0))
    idx = g.index
    rows = []
    for e in events.itertuples():
        d = pd.Timestamp(e.date)
        if d not in idx:
            continue
        i = idx.get_loc(d)
        if i - est_start < 1 or i + 7 >= len(idx):
            continue
        win = r.iloc[i - est_start:i - est_end + 1].dropna()
        if len(win) < 60:
            continue
        mu, sd = float(win.mean()), float(win.std())
        norm_range = float(pk.iloc[i - est_start:i - est_end + 1].median())
        r0 = float(r.iloc[i])
        rows.append({"date": d, "event": e.event, "category": e.category,
                     "ret_d0_pct": r0 * 100, "z_d0": (r0 - mu) / sd if sd > 0 else np.nan,
                     "car_1d_pct": (float(r.iloc[i:i + 2].sum()) - 2 * mu) * 100,
                     "car_7d_pct": (float(r.iloc[i:i + 8].sum()) - 8 * mu) * 100,
                     "range_multiple": float(pk.iloc[i]) / norm_range if norm_range > 0 else np.nan})
    return pd.DataFrame(rows)


def event_study(prices: pd.DataFrame, events: pd.DataFrame, coins=("BTC", "ETH")) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Returns (detail per event and coin, summary per category and coin)."""
    det = []
    for t in coins:
        g = prices[prices["Ticker"] == t].set_index("Date").sort_index()
        g = g[~g.index.duplicated()]
        if len(g) < 300:
            continue
        s = _coin_study(g, events)
        if len(s):
            det.append(s.assign(coin=t))
    if not det:
        return pd.DataFrame(), pd.DataFrame()
    detail = pd.concat(det, ignore_index=True)
    rng = np.random.default_rng(11)
    out = []
    for (coin, cat), g in detail.groupby(["coin", "category"]):
        n = len(g)
        x = g["ret_d0_pct"].values
        lo = hi = np.nan
        if n >= 3:
            bs = rng.choice(x, size=(4000, n), replace=True).mean(axis=1)
            lo, hi = np.quantile(bs, [0.05, 0.95])
        out.append({"coin": coin, "category": cat, "n_events": n,
                    "mean_ret_d0_pct": float(x.mean()), "median_ret_d0_pct": float(np.median(x)),
                    "ci90_lo": float(lo), "ci90_hi": float(hi), "share_down_pct": float((x < 0).mean() * 100),
                    "median_abs_ret_d0_pct": float(np.median(np.abs(x))),
                    "median_range_multiple": float(g["range_multiple"].median()),
                    "mean_car_7d_pct": float(g["car_7d_pct"].mean()),
                    "enough_events": bool(n >= MIN_EVENTS)})
    return detail, pd.DataFrame(out).sort_values(["coin", "n_events"], ascending=[True, False]).reset_index(drop=True)
