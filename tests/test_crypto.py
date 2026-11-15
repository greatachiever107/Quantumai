"""Tests for the crypto layer. Run from the project folder:  python -m pytest -q"""
import numpy as np
import pandas as pd

from crypto_lab import HORIZONS
from crypto_lab.events import event_study, tag_headline
from crypto_lab.features import BASE_FEATURES, build_panel
from crypto_lab.service import CryptoStore
from crypto_lab.synthetic import make_prices
from crypto_lab.validate import Gate, direction_oof, make_folds, score_direction


def test_features_use_only_the_past():
    px = make_prices(seed=1, n=900, coins=("BTC", "ETH"))
    a = build_panel(px)
    cut = pd.Timestamp("2019-09-01")
    changed = px.copy()
    m = changed["Date"] > cut
    changed.loc[m, ["Open", "High", "Low", "Close"]] *= 3.0              # rewrite the future
    b = build_panel(changed)
    fa = a[a["Date"] <= cut].set_index(["Ticker", "Date"])[BASE_FEATURES]
    fb = b[b["Date"] <= cut].set_index(["Ticker", "Date"])[BASE_FEATURES]
    pd.testing.assert_frame_equal(fa, fb)                                  # features at t never see t+1


def test_targets_are_nan_where_future_unknown():
    p = build_panel(make_prices(seed=2, n=700, coins=("BTC",)))
    last = p.sort_values("Date").iloc[-1]
    assert np.isnan(last["up30"]) and np.isnan(last["vt7"]) and not np.isnan(last["ret7"])
    assert p.sort_values("Date").iloc[-35]["up30"] in (0.0, 1.0)            # known once 30 days have passed


def test_folds_leave_a_gap_of_one_horizon_and_do_not_overlap():
    dates = pd.Series(pd.date_range("2015-01-01", "2025-12-31"))
    for h in (1, 7, 30):
        folds = make_folds(dates, h)
        assert len(folds) == 5
        prev_end = None
        for train_end, t_start, t_end in folds:
            assert (t_start - train_end).days > h                          # labels of the last train row end before the test
            assert prev_end is None or t_start > prev_end
            prev_end = t_end


def test_gate_rejects_random_walks():
    g, fails = Gate(n_tests=6), 0
    for seed in range(4):
        panel = build_panel(make_prices(seed=40 + seed, n=2300))
        for h in HORIZONS.values():
            s = score_direction(direction_oof(panel, BASE_FEATURES, h, "logit"), h, g)
            fails += bool(s["validated"])
    assert fails == 0                                                       # no free lunch in noise


def test_gate_detects_a_planted_edge():
    panel = build_panel(make_prices(seed=5, n=2600, signal=0.012))   # needs >= 3 walk-forward folds
    s = score_direction(direction_oof(panel, BASE_FEATURES, 1, "logit"), 1, Gate(n_tests=6))
    assert s["validated"] and s["acc_vs_major_lo"] > 0


def test_event_study_sees_a_planted_shock_and_skips_unusable_events():
    px = make_prices(seed=3, n=900, coins=("BTC",))
    day = px["Date"].iloc[500]
    px.loc[px["Date"] == day, "Close"] *= 0.8                              # -20% day
    px.loc[px["Date"] > day, ["Open", "High", "Low", "Close"]] *= 0.8
    ev = pd.DataFrame({"date": [day, pd.Timestamp("2010-01-01"), px["Date"].iloc[-2]],
                       "event": ["shock", "too early", "too late"], "category": ["macro_shock"] * 3})
    detail, summary = event_study(px, ev, coins=("BTC",))
    assert len(detail) == 1 and detail.iloc[0]["ret_d0_pct"] < -10
    assert summary.iloc[0]["n_events"] == 1 and not summary.iloc[0]["enough_events"]


def test_headline_tags():
    t = tag_headline("SEC sues exchange as Bitcoin plunges")
    assert "regulation" in t["topics"] and t["tone"] == "Negative"
    assert tag_headline("Quiet day in markets")["topics"] == []


def _write_outputs(root, validated=False):
    px = make_prices(seed=9, n=800, coins=("BTC", "ETH"))
    (root / "data").mkdir(parents=True)
    (root / "output/crypto").mkdir(parents=True)
    px.assign(daily_return_pct=0.0).to_csv(root / "data/crypto.csv", index=False)
    rows = []
    for t in ("BTC", "ETH"):
        for n, h in HORIZONS.items():
            rows.append({"Ticker": t, "as_of": "2020-03-10", "close": 1.0, "horizon": n, "horizon_days": h,
                         "direction_validated": validated, "p_up": 0.6 if validated else np.nan, "direction_model": None,
                         "hist_up_share_pct": 51.0, "vol_forecast_ann_pct": 60.0, "recent_vol_ann_pct": 55.0,
                         "typical_move_pct": 3.0 * h ** 0.5, "move_lo_pct": 1.5, "move_hi_pct": 6.0,
                         "range_oos_coverage_pct": 80.0, "regime": "Normal"})
    pd.DataFrame(rows).to_csv(root / "output/crypto/crypto_forecast.csv", index=False)


def test_service_never_invents_data(tmp_path):
    s = CryptoStore(tmp_path)
    assert s.overview()["data_mode"] == "none" and s.validation()["data_mode"] == "none"
    assert s.candles("BTC", "1Y") is None and s.event_study()["items"] == []
    _write_outputs(tmp_path)
    o = s.overview()
    assert o["data_mode"] == "live-data" and o["items"][0]["ticker"] == "BTC"
    h = o["items"][0]["horizons"]["7d"]
    assert h["p_up"] is None and h["direction_validated"] is False         # no probability without validation


def test_service_shows_probability_only_when_validated(tmp_path):
    _write_outputs(tmp_path, validated=True)
    h = CryptoStore(tmp_path).overview()["items"][0]["horizons"]["30d"]
    assert h["direction_validated"] is True and h["p_up"] == 0.6


def test_context_and_analogs(tmp_path):
    _write_outputs(tmp_path)
    c = CryptoStore(tmp_path).context("ETH")
    assert c["trend"] in {"Uptrend", "Downtrend", "Mixed"} and 0 <= c["vol_percentile"] <= 100
    for a in c["analogs"]:
        assert a["effective_n"] <= a["days"] and 0 <= a["up_share_pct"] <= 100
    assert CryptoStore(tmp_path).context("NOPE") is None


def test_yearly_is_descriptive_only(tmp_path):
    (tmp_path / "output/crypto").mkdir(parents=True)
    pd.DataFrame({"Ticker": ["BTC"] * 3, "year": [2021, 2022, 2023], "return_pct": [60.0, -64.0, 155.0],
                  "days": [365, 365, 365], "partial": [False] * 3}).to_csv(tmp_path / "output/crypto/crypto_yearly.csv", index=False)
    y = CryptoStore(tmp_path).yearly()
    assert y["stats"]["BTC"]["years_up"] == 2 and "not predicted" in y["note"]
