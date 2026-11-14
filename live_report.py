"""Breakdown of the LIVE forecast record, with honest uncertainty.

    python live_report.py
Run from the project folder or from snapshot/. Reads output/tracking/forecast_scored.csv and reports,
for forecasts saved in real time ("live") only: overall accuracy vs the naive rule, by week, by whether
earnings fell in the window, and by stock. Weeks are the unit that matters: stocks move together, so
10-11 forecasts in one week are one observation of the market, not ten.
"""
import os
import numpy as np
import pandas as pd

path = next((p for p in ["output/tracking/forecast_scored.csv", "snapshot/output/tracking/forecast_scored.csv"] if os.path.exists(p)), None)
if path is None:
    raise SystemExit("forecast_scored.csv not found - run from the project folder or from snapshot/")
sc = pd.read_csv(path, parse_dates=["as_of"])
live = sc[sc["source"] == "live"].copy()
if live.empty:
    raise SystemExit("No live forecasts scored yet.")
live["gain"] = live["naive_err"] - live["ens_err"]            # positive = model beat the naive rule


def block(g):
    return pd.Series({"n": len(g), "model_err": round(g["ens_err"].mean(), 3), "naive_err": round(g["naive_err"].mean(), 3),
                      "improvement_%": round((1 - g["ens_err"].mean() / g["naive_err"].mean()) * 100, 1),
                      "closer_than_naive_%": round((g["ens_err"] < g["naive_err"]).mean() * 100, 1)})


print(f"LIVE forecasts: {len(live)} across {live['as_of'].nunique()} weeks ({live['as_of'].min().date()} to {live['as_of'].max().date()})\n")
print("Overall");  print(block(live).to_string(), "\n")
print("By week (the real unit of evidence)")
wk = live.groupby(live["as_of"].dt.date).apply(block, include_groups=False)
print(wk.to_string(), "\n")
beat = int((live.groupby("as_of")["gain"].mean() > 0).sum())
print(f"Weeks where the model beat the naive rule on average: {beat} of {live['as_of'].nunique()}")
w = live.groupby("as_of")["gain"].mean().to_numpy()
if len(w) >= 3:
    rng = np.random.default_rng(0)
    boots = [rng.choice(w, len(w)).mean() for _ in range(5000)]
    lo, hi = np.percentile(boots, [5, 95])
    print(f"Average weekly gain {w.mean():+.3f} (90% range from resampling weeks: {lo:+.3f} to {hi:+.3f}) "
          f"-> {'range includes zero: not yet distinguishable from no edge' if lo <= 0 <= hi else 'range excludes zero'}\n")
if "earnings_in_window" in live:
    print("By whether the stock had earnings inside the 5-day window")
    print(live.groupby("earnings_in_window").apply(block, include_groups=False).to_string(), "\n")
print("By stock"); print(live.groupby("Ticker").apply(block, include_groups=False).to_string())
print("\nA small sample says little. Judge the record after 8-12 weeks, not after 3-4.")
