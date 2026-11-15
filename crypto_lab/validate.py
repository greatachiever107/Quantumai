"""Walk-forward validation with an honest gate for direction claims.

Rules (same spirit as the stock project):
  * chronological folds, training ends `horizon` days before each test block (no label overlap),
  * imputers/scalers are fitted on training rows only (they live inside the sklearn pipeline),
  * baselines are always scored: majority class (from training data) and trailing momentum,
  * overlapping labels and correlated coins make naive p-values meaningless, so confidence
    intervals come from a circular block bootstrap over DATES (coins averaged within a date),
  * six models x horizons are tested, so the interval level is Bonferroni-adjusted,
  * a direction model is "validated" only if it beats BOTH baselines with a lower bound above zero,
    improves the Brier score over the training base rate, and wins in most folds.
"""
from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

SEED = 7


def make_folds(dates: pd.Series, horizon: int, n_folds: int = 5, test_days: int = 365,
               min_train_days: int = 3 * 365) -> list[tuple[pd.Timestamp, pd.Timestamp, pd.Timestamp]]:
    """[(train_end, test_start, test_end)] - train rows have date <= train_end = test_start - horizon days - 1."""
    first, last = dates.min(), dates.max()
    folds = []
    for k in range(n_folds):
        t_end = last - pd.Timedelta(days=(n_folds - 1 - k) * test_days)
        t_start = t_end - pd.Timedelta(days=test_days - 1)
        train_end = t_start - pd.Timedelta(days=horizon + 1)
        if (train_end - first).days >= min_train_days:
            folds.append((train_end, t_start, t_end))
    return folds


def clf(kind: str):
    if kind == "logit":
        return make_pipeline(SimpleImputer(strategy="median"), StandardScaler(),
                             LogisticRegression(C=0.05, max_iter=500))
    return HistGradientBoostingClassifier(max_depth=3, learning_rate=0.03, max_iter=150, min_samples_leaf=100,
                                          l2_regularization=2.0, random_state=SEED)


def reg(kind: str):
    if kind == "ridge":
        return make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), Ridge(alpha=50.0))
    return HistGradientBoostingRegressor(max_depth=3, learning_rate=0.04, max_iter=150, min_samples_leaf=100,
                                         l2_regularization=2.0, random_state=SEED)


def block_bootstrap_ci(x: np.ndarray, block: int, level: float, n_boot: int = 3000, seed: int = SEED):
    """Circular block bootstrap CI for the mean of a time series."""
    x = np.asarray(x, float)
    n = len(x)
    if n < 3 * block:
        return float("nan"), float("nan")
    rng = np.random.default_rng(seed)
    nb = int(np.ceil(n / block))
    starts = rng.integers(0, n, size=(n_boot, nb))
    idx = (starts[:, :, None] + np.arange(block)[None, None, :]) % n
    means = x[idx.reshape(n_boot, -1)[:, :n]].mean(axis=1)
    a = (1 - level) / 2
    return float(np.quantile(means, a)), float(np.quantile(means, 1 - a))


@dataclass
class Gate:
    n_tests: int = 6                  # 3 horizons x 2 models
    alpha: float = 0.05
    min_fold_share: float = 0.8

    @property
    def level(self) -> float:
        return 1 - self.alpha / self.n_tests


def direction_oof(panel: pd.DataFrame, features: list[str], h: int, kind: str, n_folds=5, test_days=365,
                  min_train_days=3 * 365) -> pd.DataFrame:
    """Out-of-fold predictions for one horizon and model. Columns: Date, Ticker, fold, y, p, base, mom."""
    d = panel.dropna(subset=features + [f"up{h}"]).copy()
    rows = []
    for k, (train_end, t_start, t_end) in enumerate(make_folds(d["Date"], h, n_folds, test_days, min_train_days)):
        tr = d[d["Date"] <= train_end]
        te = d[(d["Date"] >= t_start) & (d["Date"] <= t_end)]
        if len(tr) < 500 or len(te) == 0 or tr[f"up{h}"].nunique() < 2:
            continue
        m = clf(kind).fit(tr[features], tr[f"up{h}"])
        p = m.predict_proba(te[features])[:, 1]
        rows.append(pd.DataFrame({"Date": te["Date"].values, "Ticker": te["Ticker"].values, "fold": k,
                                  "y": te[f"up{h}"].values, "p": p, "base": float(tr[f"up{h}"].mean()),
                                  "mom": (te[f"ret{h}"] > 0).astype(float).values}))
    return pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()


def score_direction(oof: pd.DataFrame, h: int, gate: Gate) -> dict:
    """Metrics + the validation verdict for one horizon/model."""
    if oof.empty:
        return {"n_test": 0, "validated": False, "reason": "not enough history for walk-forward folds"}
    y, p = oof["y"].values, oof["p"].values
    pred, major = (p >= 0.5).astype(float), (oof["base"].values >= 0.5).astype(float)
    mom = oof["mom"].values
    acc_m, acc_b, acc_mom = (pred == y).astype(float), (major == y).astype(float), (mom == y).astype(float)
    brier_m, brier_b = (p - y) ** 2, (oof["base"].values - y) ** 2
    per = pd.DataFrame({"Date": oof["Date"], "d_major": acc_m - acc_b, "d_mom": acc_m - acc_mom,
                        "d_brier": brier_b - brier_m}).groupby("Date").mean().sort_index()
    block = max(2 * h, 10)
    ci = {k: block_bootstrap_ci(per[k].values, block, gate.level) for k in ("d_major", "d_mom", "d_brier")}
    folds_won = int((oof.assign(a=acc_m, b=acc_b).groupby("fold")[["a", "b"]].mean().eval("a > b")).sum())
    n_folds = oof["fold"].nunique()
    pos, neg = y == 1, y == 0
    out = {
        "n_test": len(oof), "n_dates": int(oof["Date"].nunique()), "n_folds": n_folds,
        "accuracy": float(acc_m.mean()), "acc_majority": float(acc_b.mean()), "acc_momentum": float(acc_mom.mean()),
        "balanced_acc": float((pred[pos].mean() + (1 - pred[neg]).mean()) / 2) if pos.any() and neg.any() else None,
        "auc": float(roc_auc_score(y, p)) if len(np.unique(y)) > 1 else None,
        "brier_skill": float(1 - brier_m.mean() / brier_b.mean()),
        "acc_vs_major": float(per["d_major"].mean()), "acc_vs_major_lo": ci["d_major"][0], "acc_vs_major_hi": ci["d_major"][1],
        "acc_vs_mom": float(per["d_mom"].mean()), "acc_vs_mom_lo": ci["d_mom"][0], "acc_vs_mom_hi": ci["d_mom"][1],
        "brier_gain": float(per["d_brier"].mean()), "brier_gain_lo": ci["d_brier"][0], "brier_gain_hi": ci["d_brier"][1],
        "folds_won": folds_won, "ci_level": gate.level,
    }
    ok = (out["acc_vs_major_lo"] > 0 and out["acc_vs_mom_lo"] > 0 and out["brier_gain_lo"] > 0
          and n_folds >= 3 and folds_won >= np.ceil(gate.min_fold_share * n_folds))
    out["validated"] = bool(ok)
    out["reason"] = ("beats majority and momentum baselines out-of-sample with a margin the bootstrap cannot explain by chance"
                     if ok else "does not clear every gate (accuracy vs majority, vs momentum, Brier gain, fold consistency)")
    return out


def calibration_table(oof: pd.DataFrame, bins: int = 5) -> pd.DataFrame:
    q = pd.qcut(oof["p"], bins, duplicates="drop")
    g = oof.groupby(q, observed=True).agg(n=("y", "size"), mean_p=("p", "mean"), actual_up=("y", "mean"))
    return g.reset_index(drop=True)


# ------------------------------------------------------------------ volatility
def vol_oof(panel: pd.DataFrame, features: list[str], h: int, n_folds=5, test_days=365, min_train_days=3 * 365):
    """Out-of-fold log-volatility forecasts: naive, EWMA, ridge, GBM and their ensemble."""
    d = panel.dropna(subset=features + [f"vt{h}", "lpk30", "lewm"]).copy()
    rows = []
    for k, (train_end, t_start, t_end) in enumerate(make_folds(d["Date"], h, n_folds, test_days, min_train_days)):
        tr = d[d["Date"] <= train_end]
        te = d[(d["Date"] >= t_start) & (d["Date"] <= t_end)]
        if len(tr) < 500 or len(te) == 0:
            continue
        p_r = reg("ridge").fit(tr[features], tr[f"vt{h}"]).predict(te[features])
        p_g = reg("gbm").fit(tr[features], tr[f"vt{h}"]).predict(te[features])
        # EWMA and trailing vol are biased low/high for the horizon; remove the training-period average gap
        ew = te["lewm"].values + float((tr[f"vt{h}"] - tr["lewm"]).mean())
        nv = te["lpk30"].values + float((tr[f"vt{h}"] - tr["lpk30"]).mean())
        rows.append(pd.DataFrame({"Date": te["Date"].values, "Ticker": te["Ticker"].values, "fold": k,
                                  "y": te[f"vt{h}"].values, "naive": nv, "ewma": ew, "ridge": p_r, "gbm": p_g,
                                  "ensemble": (ew + p_r + p_g) / 3}))
    return pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()


def score_vol(oof: pd.DataFrame) -> list[dict]:
    if oof.empty:
        return []
    out = []
    naive_mae = (oof["naive"] - oof["y"]).abs().mean()
    for m in ("naive", "ewma", "ridge", "gbm", "ensemble"):
        err = (oof[m] - oof["y"]).abs()
        per_fold = oof.assign(e=err, n=(oof["naive"] - oof["y"]).abs()).groupby("fold")[["e", "n"]].mean()
        out.append({"model": m, "n_test": len(oof), "mae_log_vol": float(err.mean()),
                    "vs_naive_pct": float((1 - err.mean() / naive_mae) * 100),
                    "folds_better_than_naive": int((per_fold["e"] < per_fold["n"]).sum()), "n_folds": int(len(per_fold))})
    return out


def interval_quantiles(oof: pd.DataFrame, model: str = "ensemble", lo: float = 0.10, hi: float = 0.90):
    """Residual quantiles of log vol (actual - forecast) learned from out-of-fold errors."""
    e = oof["y"] - oof[model]
    return float(e.quantile(lo)), float(e.quantile(hi))


def interval_coverage(oof: pd.DataFrame, model: str = "ensemble") -> float | None:
    """Out-of-sample coverage of the 80% range: quantiles from earlier folds, scored on the next fold."""
    hits, tot = 0, 0
    for k in sorted(oof["fold"].unique())[1:]:
        q_lo, q_hi = interval_quantiles(oof[oof["fold"] < k], model)
        te = oof[oof["fold"] == k]
        e = te["y"] - te[model]
        hits += int(((e >= q_lo) & (e <= q_hi)).sum())
        tot += len(te)
    return None if tot == 0 else hits / tot * 100
