"""Experiment: does adding the VIX improve the volatility forecast?

    python fetch_vix.py          # once, to download market_data/vix.csv
    python experiment_vix.py     # about 1-2 minutes

Same walk-forward test as model_volatility_v3.py (5 time periods, nothing from
the future), run twice on identical rows: the current features, then the
current features + VIX features. Nothing in your project is changed.

The rule for "worth adopting" is fixed BEFORE looking at results, so we cannot
talk ourselves into a result that is only noise:
    ensemble error at least 1.0% lower overall
    AND better in at least 4 of the 5 time periods
    AND the second score (QLIKE) not worse.
"""
import os
import sys
import warnings
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.model_selection import TimeSeriesSplit
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

import volfeatures as vf

warnings.filterwarnings("ignore")
lv, H = vf.lv, vf.HORIZON
VIX_FILE = "market_data/vix.csv"
if not os.path.exists(VIX_FILE):
    sys.exit("Run  python fetch_vix.py  first.")

panel, _, F, tickers = vf.build_panel(verbose=False)

# ---- VIX features. Each uses only values known at the close of day t. ----
vx = pd.read_csv(VIX_FILE, parse_dates=["Date"]).sort_values("Date").set_index("Date")
f = pd.DataFrame(index=vx.index)
f["vix_lv"] = lv(vx["vix"] / np.sqrt(252))              # implied daily vol, same units as lv20
f["vix_chg5"] = np.log(vx["vix"] / vx["vix"].shift(5))   # is fear rising or falling?
if "vix3m" in vx.columns and vx["vix3m"].notna().mean() > 0.9:
    f["vix_term"] = np.log(vx["vix3m"] / vx["vix"])      # >0 calm, <0 stressed (curve inverted)
p = panel.merge(f.reset_index(), on="Date", how="left")
p["vix_gap"] = p["vix_lv"] - p["mkt_lv20"]               # implied vs recently realised (market)
VIXF = [c for c in ["vix_lv", "vix_chg5", "vix_term", "vix_gap"] if c in p.columns]

match = p["vix_lv"].notna().mean() * 100
print(f"VIX features: {', '.join(VIXF)}")
print(f"VIX matched to {match:.1f}% of panel rows.")
if match < 95:
    print("WARNING: low match rate, check market_data/vix.csv dates.")
lab = p.dropna(subset=VIXF + ["y"]).reset_index(drop=True)
print(f"Testing on {len(lab)} labelled rows, {lab['Date'].min().date()} to {lab['Date'].max().date()}\n")


def fit_predict(model, a, y, b, feats):
    model.fit(a[feats], lv(y))
    scale = float(np.mean(y / np.exp(model.predict(a[feats]))))   # same bias correction as production
    return np.exp(model.predict(b[feats])) * scale


def walk(feats):
    dates = np.array(sorted(lab["Date"].unique()))
    out = []
    for k, (tr, te) in enumerate(TimeSeriesSplit(n_splits=5, gap=H).split(dates), 1):
        a = lab[lab["Date"].isin(dates[tr])]
        b = lab[lab["Date"].isin(dates[te])].copy()
        b["fold"] = k
        b["ridge"] = fit_predict(make_pipeline(StandardScaler(), Ridge(alpha=10.0)), a, a["y"], b, feats)
        b["gbm"] = fit_predict(HistGradientBoostingRegressor(
            max_depth=3, learning_rate=0.05, max_iter=250, min_samples_leaf=100,
            l2_regularization=1.0, random_state=0), a, a["y"], b, feats)
        b["ens"] = (b["ewma"] + b["ridge"] + b["gbm"]) / 3
        out.append(b)
    return pd.concat(out)


def mae(res, col, mask=None):
    r = res if mask is None else res[mask]
    return float((r[col] - r["y"]).abs().groupby(r["Ticker"]).mean().mean())   # avg of per-stock MAE


def qlike(res, col):
    r = (res["y"] / res[col]) ** 2
    return float((r - np.log(r) - 1).mean())


base, vix = walk(F), walk(F + VIXF)
assert len(base) == len(vix)

print(f"{'':26s}{'current':>10s}{'+ VIX':>10s}{'change':>10s}")
rows = [("ridge error (MAE)", mae(base, "ridge"), mae(vix, "ridge")),
        ("gbm error (MAE)", mae(base, "gbm"), mae(vix, "gbm")),
        ("ENSEMBLE error (MAE)", mae(base, "ens"), mae(vix, "ens")),
        ("ensemble QLIKE", qlike(base, "ens"), qlike(vix, "ens"))]
earn = base["earn_next5"] > 0 if "earn_next5" in base.columns else pd.Series(False, index=base.index)
rows += [("ens MAE, earnings weeks", mae(base, "ens", earn.values), mae(vix, "ens", earn.values)),
         ("ens MAE, normal weeks", mae(base, "ens", ~earn.values), mae(vix, "ens", ~earn.values))]
for n, a, b in rows:
    print(f"{n:26s}{a:10.4f}{b:10.4f}{(b / a - 1) * 100:+9.2f}%")

print("\nBy time period (ensemble error; lower is better):")
wins = 0
for k in range(1, 6):
    m = (base["fold"] == k).values
    a, b = mae(base, "ens", m), mae(vix, "ens", m)
    wins += b < a
    print(f"  period {k}: current {a:.4f}   + VIX {b:.4f}   {'better' if b < a else 'worse'}")

ridge = make_pipeline(StandardScaler(), Ridge(alpha=10.0)).fit(lab[F + VIXF], lv(lab["y"]))
coef = pd.Series(ridge[-1].coef_[len(F):], index=VIXF)
print("\nWhat the linear model does with each VIX clue (bigger = leans on it more):")
print(coef.round(3).to_string())

d_mae = mae(vix, "ens") / mae(base, "ens") - 1
d_ql = qlike(vix, "ens") - qlike(base, "ens")
print("\n=== DECISION (rule fixed in advance) ===")
print(f"  error improvement >= 1.0%   : {'YES' if d_mae <= -0.01 else 'no'}  ({d_mae * 100:+.2f}%)")
print(f"  better in >= 4 of 5 periods : {'YES' if wins >= 4 else 'no'}  ({wins}/5)")
print(f"  QLIKE not worse             : {'YES' if d_ql <= 0 else 'no'}  ({d_ql:+.4f})")
ok = d_mae <= -0.01 and wins >= 4 and d_ql <= 0
print("  ->", "WORTH ADOPTING" if ok else "NOT WORTH ADOPTING (keep the current model)")
