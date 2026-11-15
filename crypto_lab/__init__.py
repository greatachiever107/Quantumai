"""Crypto analysis layer for Python Data Lab (daily data, 24/7 markets).

Design rule inherited from the stock project: only claim what survives an honest
out-of-sample test. Volatility (size of moves) is forecast; direction is shown
only for horizons where a walk-forward test beats simple baselines.
"""
HORIZONS = {"1d": 1, "7d": 7, "30d": 30}      # daily, weekly, monthly
YEAR_DAYS = 365                                  # yearly: described, never predicted (too few independent samples)
ANN = 365 ** 0.5                                 # crypto trades every day
