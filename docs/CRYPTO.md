# Crypto tab

Adds a **Crypto** page (BTC, ETH, BNB, XRP, SOL, ADA, DOGE, LINK, LTC, TRX) with daily, weekly and monthly outlooks,
market context, live headlines tagged by event type, and a historical event-impact table.

## What it does and does not claim

| Question | What the tab shows | Why |
|---|---|---|
| How big will the move be? (daily / weekly / monthly) | A **volatility forecast**: typical swing (1 sigma) and an 80% range, scored against a naive baseline | Volatility is predictable (it clusters). This is where the evidence is |
| Up or down? (daily / weekly / monthly) | A probability **only if that horizon passes the gate**. Otherwise "No validated edge" plus the historical share of up windows | Direction is close to a coin flip. The gate stops noise being presented as a signal |
| Up or down? (yearly) | **Never predicted.** Calendar-year history only | A coin has roughly 5-12 independent years. No model can be validated on that |
| What does news do? | Headlines tagged (geopolitical, regulation, macro, adoption, hack...) next to what **past events of that type did on average** | Honest, testable. It does not claim to know what a new headline will do |
| "Best strategy"? | Several descriptive lenses (trend, volatility regime, RSI/MACD, drawdown, relative strength vs BTC, Fear & Greed) plus "what followed past days in the same trend state" | There is no single proven strategy. Anything claiming one should show an out-of-sample test with costs |

## Run it (Windows PowerShell, inner project folder)

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe run_crypto.py          # fetch -> event study -> models (a few minutes)
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload
cd frontend; npm run dev                          # open http://localhost:3000/crypto
```

Individual steps: `fetch_crypto.py` (prices + Fear & Greed), `event_study_crypto.py`, `model_crypto.py`
(`--no-fng`, `--folds N`). `run_weekly.py` now also calls `run_crypto.py` (optional step).
For daily refreshes in CI see `.github/workflows/crypto_daily.yml`.

## Method

* **Data:** daily UTC candles from yfinance (unofficial, private use only: see `docs/DATA_SOURCES.md`); the still-open day is dropped.
* **Features (all use data up to day t only; a test rewrites the future to prove it):** multi-horizon returns, vol-scaled momentum,
  close-to-close and Parkinson (high-low) volatility, EWMA vol, distance to 20/50/200-day averages, RSI, drawdown from 365-day high,
  volume ratio, BTC market factor, relative strength vs BTC, Fear & Greed level and weekly change (lagged one day).
* **Direction models:** regularised logistic regression and a shallow gradient-boosting classifier, pooled across coins,
  with and without Fear & Greed (so you can see if sentiment adds anything).
* **Volatility models:** EWMA, ridge, gradient boosting and their average, vs a naive trailing-30-day estimate.
  The 80% range comes from out-of-fold residual quantiles and its out-of-sample coverage is reported.
* **Walk-forward:** up to 5 yearly test blocks, training stops `horizon + 1` days before each block (no label overlap),
  imputers/scalers are fitted on training rows only.
* **The gate (direction):** validated only if the model beats **both** the majority-class and the momentum baseline on accuracy
  with a bootstrap lower bound above zero, improves the Brier score, and wins at least 80% of folds. Intervals use a circular block bootstrap over
  dates (coins averaged per date) and are Bonferroni-adjusted for the number of models tested.
* **Verified on synthetic data in this build:** 0 of 72 random-walk tests passed the gate; a planted momentum edge was detected.
* **Event study:** day-0 log return, 2- and 8-day cumulative abnormal return and high-low range, versus the coin's own days -120..-31.
  Categories with fewer than 8 events are marked descriptive only. FOMC and NFP dates come from `events/events.csv` (large n).

## Things you must know

1. **First run is yours.** The build environment had no internet, so no real coin data was downloaded and no real result exists yet.
   All numbers above come from synthetic tests; the first `run_crypto.py` produces the real scorecard. Expect most or all
   direction horizons to say "No validated edge". That is the system working, not failing.
2. **Verify the event list.** `events/crypto_events.csv` (32 events) was written from memory, not checked against sources.
   Check dates, add your own (`date,event,category`), and remember categories are subjective and each category has few events.
3. **Backtest of any trading rule is not included.** If you add one, include fees and slippage (crypto spreads and fees are material).
4. **Crypto coins are highly correlated** and the sample contains survivors (today's top coins). Both flatter results.
5. **API tests** (`backend/test_crypto_api.py`) need fastapi/httpx installed; they were not run in the build environment.
   The pure-Python tests (`tests/test_crypto.py`) were run and pass; the frontend passes `tsc --noEmit`.
6. **News:** uses Finnhub's crypto news category if `FINNHUB_API_KEY` is set, otherwise CryptoCompare's keyless news feed.
   Verify both against their current docs before relying on them. Tone/topics are keyword matches, not a language model.
7. Not financial advice.

## Extending it

* More coins: edit `COINS` in `fetch_crypto.py` (the 400-day minimum applies).
* On-chain / derivatives data (funding rates, open interest, ETF flows): add as features in `crypto_lab/features.py`,
  then let the gate decide whether they help. Only features with a historical archive can be tested.
* Historical news archive: without timestamps going back years, a news-sentiment feature cannot be walk-forward tested; this is why the
  event study and the Fear & Greed index are used instead.
