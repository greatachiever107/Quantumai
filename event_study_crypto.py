"""How do BTC and ETH move around dated events (geopolitics, regulation, macro, hacks ...)?

    python event_study_crypto.py
Reads data/crypto.csv, events/crypto_events.csv (edit/extend it!) and FOMC/NFP from events/events.csv.
Writes output/crypto/crypto_event_study.csv (per category) and crypto_event_detail.csv (per event).
"""
import os

import pandas as pd

from crypto_lab.events import CATEGORY_LABELS, event_study, load_events
from crypto_lab.features import load_prices

os.makedirs("output/crypto", exist_ok=True)
prices, events = load_prices(), load_events()
detail, summary = event_study(prices, events)
if summary.empty:
    raise SystemExit("No events overlapped the price history.")
detail.to_csv("output/crypto/crypto_event_detail.csv", index=False)
summary.to_csv("output/crypto/crypto_event_study.csv", index=False)
print(f"{len(events)} events loaded, {detail['date'].nunique()} usable.\n")
show = summary.assign(category=summary["category"].map(lambda c: CATEGORY_LABELS.get(c, c)))
print(show[["coin", "category", "n_events", "median_ret_d0_pct", "share_down_pct", "median_range_multiple", "enough_events"]]
      .round(2).to_string(index=False))
print("\nCategories with fewer than 8 events are descriptive only. Event dates are hand-entered: verify before relying on them.")
