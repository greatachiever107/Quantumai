"""Crypto walk-forward tests + latest forecasts (daily / weekly / monthly), honestly gated.

    python model_crypto.py              # needs data/crypto.csv from fetch_crypto.py
    python model_crypto.py --no-fng     # ignore the Fear & Greed index
    python model_crypto.py --folds 4

What it produces (output/crypto/):
  crypto_forecast.csv             latest per-coin, per-horizon numbers (volatility always; P(up) ONLY if validated)
  crypto_direction_validation.csv walk-forward scorecard for every direction model/horizon/feature set
  crypto_vol_validation.csv       volatility models vs the naive baseline
  crypto_calibration.csv          do predicted probabilities match outcomes? (best model per horizon)
  crypto_yearly.csv               calendar-year returns (descriptive; yearly prediction is not attempted)
  crypto_meta.json                run info, so the dashboard can show data age and settings
"""
import argparse
import json
import os
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from crypto_lab import ANN, HORIZONS
from crypto_lab.features import BASE_FEATURES, FNG_FEATURES, build_panel, load_fng, load_prices
from crypto_lab.validate import (Gate, calibration_table, clf, direction_oof, interval_coverage, interval_quantiles,
                                 reg, score_direction, score_vol, vol_oof)

ap = argparse.ArgumentParser()
ap.add_argument("--no-fng", action="store_true")
ap.add_argument("--folds", type=int, default=5)
args = ap.parse_args()
OUT = "output/crypto"
os.makedirs(OUT, exist_ok=True)


def regime(panel, ticker):
    s = panel.loc[panel["Ticker"] == ticker, "lpk30"].dropna()
    if len(s) < 200:
        return None
    pct = float((s < s.iloc[-1]).mean() * 100)
    return "Calm" if pct < 25 else "Normal" if pct < 75 else "Elevated" if pct < 90 else "High"


def main(panel, has_fng, folds=5):
    fsets = {"price": BASE_FEATURES}
    if has_fng:
        fsets["price+fng"] = BASE_FEATURES + FNG_FEATURES
    gate = Gate(n_tests=len(HORIZONS) * 2 * len(fsets))
    dir_rows, oofs = [], {}
    for name, h in HORIZONS.items():
        for fs_name, feats in fsets.items():
            for kind in ("logit", "gbm"):
                oof = direction_oof(panel, feats, h, kind, n_folds=folds)
                s = score_direction(oof, h, gate)
                dir_rows.append({"horizon": name, "horizon_days": h, "model": kind, "features": fs_name, **s})
                oofs[(h, kind, fs_name)] = oof
                print(f"  direction {name:>3} {kind:>5} {fs_name:<9} acc={s.get('accuracy', float('nan')):.3f} "
                      f"major={s.get('acc_majority', float('nan')):.3f} auc={s.get('auc') or float('nan'):.3f} "
                      f"validated={s['validated']}", flush=True)
    dirv = pd.DataFrame(dir_rows)
    dirv.to_csv(f"{OUT}/crypto_direction_validation.csv", index=False)

    # volatility
    vol_rows, vquant = [], {}
    for name, h in HORIZONS.items():
        oof = vol_oof(panel, BASE_FEATURES, h, n_folds=folds)
        for s in score_vol(oof):
            vol_rows.append({"horizon": name, "horizon_days": h, **s})
        if len(oof):
            q = interval_quantiles(oof)
            cov = interval_coverage(oof)
            vquant[h] = (q, cov)
            vol_rows.append({"horizon": name, "horizon_days": h, "model": "ensemble_80pct_range",
                             "n_test": len(oof), "oos_coverage_pct": cov})
            print(f"  volatility {name:>3}: ensemble vs naive "
                  f"{[r for r in vol_rows if r['horizon'] == name and r['model'] == 'ensemble'][0]['vs_naive_pct']:+.1f}%  "
                  f"range coverage {cov if cov is None else round(cov, 1)}", flush=True)
    pd.DataFrame(vol_rows).to_csv(f"{OUT}/crypto_vol_validation.csv", index=False)

    # final forecasts
    last_rows = {t: g.dropna(subset=BASE_FEATURES).iloc[-1] for t, g in panel.groupby("Ticker")
                 if g.dropna(subset=BASE_FEATURES).shape[0]}
    out, calib = [], []
    for name, h in HORIZONS.items():
        ok = dirv[(dirv["horizon_days"] == h) & (dirv["validated"])].sort_values("auc", ascending=False)
        pick = None if ok.empty else ok.iloc[0]
        best_any = dirv[dirv["horizon_days"] == h].dropna(subset=["auc"]).sort_values("auc", ascending=False)
        if len(best_any):
            b = best_any.iloc[0]
            o = oofs[(h, b["model"], b["features"])]
            if len(o):
                calib.append(calibration_table(o).assign(horizon=name, model=b["model"], features=b["features"],
                                                         validated=bool(b["validated"])))
        # fit once on all labelled rows
        model = None
        if pick is not None:
            feats = fsets[pick["features"]]
            lab = panel.dropna(subset=feats + [f"up{h}"])
            model = clf(pick["model"]).fit(lab[feats], lab[f"up{h}"])
        feats_v = BASE_FEATURES
        labv = panel.dropna(subset=feats_v + [f"vt{h}"])
        rr, gg = reg("ridge").fit(labv[feats_v], labv[f"vt{h}"]), reg("gbm").fit(labv[feats_v], labv[f"vt{h}"])
        ew_gap = float((labv[f"vt{h}"] - labv["lewm"]).mean())
        (q_lo, q_hi), cov = vquant.get(h, ((np.nan, np.nan), None))
        for t, r in last_rows.items():
            x = r[feats_v].to_frame().T.astype(float)
            lv = float((r["lewm"] + ew_gap + rr.predict(x)[0] + gg.predict(x)[0]) / 3)   # log daily sigma, ensemble
            sig = lambda lg: float(np.exp(lg)) * np.sqrt(h) * 100                         # 1-sigma move over h days, %
            hist = panel[(panel["Ticker"] == t) & panel[f"up{h}"].notna()].tail(3 * 365)
            p_up = None
            if model is not None:
                xf = r[fsets[pick["features"]]].to_frame().T.astype(float)
                if not xf.isna().any().any():
                    p_up = float(model.predict_proba(xf)[0, 1])
            out.append({"Ticker": t, "as_of": str(r["Date"].date()), "close": float(r["_close"]), "horizon": name, "horizon_days": h,
                        "direction_validated": pick is not None, "p_up": p_up,
                        "direction_model": None if pick is None else f"{pick['model']} ({pick['features']})",
                        "hist_up_share_pct": float(hist[f"up{h}"].mean() * 100) if len(hist) > 100 else None,
                        "vol_forecast_ann_pct": float(np.exp(lv) * ANN * 100),
                        "recent_vol_ann_pct": float(np.exp(r["lpk30"]) * ANN * 100),   # same estimator as the forecast
                        "typical_move_pct": sig(lv),
                        "move_lo_pct": None if np.isnan(q_lo) else sig(lv + q_lo),
                        "move_hi_pct": None if np.isnan(q_hi) else sig(lv + q_hi),
                        "range_oos_coverage_pct": cov, "regime": regime(panel, t)})
    fc = pd.DataFrame(out)
    fc.to_csv(f"{OUT}/crypto_forecast.csv", index=False)
    if calib:
        pd.concat(calib).to_csv(f"{OUT}/crypto_calibration.csv", index=False)
    return fc, dirv


def yearly(prices):
    rows = []
    for t, g in prices.groupby("Ticker"):
        g = g.sort_values("Date")
        for y, gy in g.groupby(g["Date"].dt.year):
            prev = g[g["Date"] < gy["Date"].min()]["Close"]
            start = float(prev.iloc[-1]) if len(prev) else float(gy["Close"].iloc[0])
            rows.append({"Ticker": t, "year": int(y), "return_pct": (float(gy["Close"].iloc[-1]) / start - 1) * 100,
                         "days": len(gy), "partial": bool(len(gy) < 360)})
    pd.DataFrame(rows).to_csv(f"{OUT}/crypto_yearly.csv", index=False)


if __name__ == "__main__":
    prices = load_prices()
    fng = None if args.no_fng else load_fng()
    print(f"{prices['Ticker'].nunique()} coins, {prices['Date'].min().date()} to {prices['Date'].max().date()}, "
          f"Fear&Greed {'on' if fng is not None else 'off'}")
    panel = build_panel(prices, fng)
    fc, dirv = main(panel, fng is not None, args.folds)
    yearly(prices)
    json.dump({"generated_at": datetime.now(timezone.utc).isoformat(), "as_of": str(prices["Date"].max().date()),
               "coins": sorted(prices["Ticker"].unique().tolist()), "fear_greed": fng is not None, "folds": args.folds,
               "validated_horizons": sorted(dirv[dirv["validated"]]["horizon"].unique().tolist())},
              open(f"{OUT}/crypto_meta.json", "w"), indent=1)
    print("\nDirection verdict per horizon:")
    for name in HORIZONS:
        v = dirv[(dirv["horizon"] == name) & (dirv["validated"])]
        print(f"  {name}: {'VALIDATED (' + v.iloc[0]['model'] + ')' if len(v) else 'no validated directional edge -> no probability shown'}")
    print("\nYearly (365d): not predicted - about one independent observation per year per coin.")
