# Updating the Kenya key rates

The Central Bank Rate and the inflation figures on the Kenya page are **entered by hand** in
`backend/kenya_indicators.json`. Neither the Central Bank of Kenya (CBK) nor KNBS offers a data feed, and we do not
scrape their sites, so a person updates the file when a new figure is published. This costs nothing and takes a few minutes.

## When to update
| Figure | How often | Where to look |
|---|---|---|
| Central Bank Rate (CBR) | About every two months, after each Monetary Policy Committee (MPC) meeting | centralbank.go.ke, "MPC press release" for the meeting |
| Inflation | Monthly, around the end of the month | knbs.or.ke (CPI release); CBK lists the same figures on its "Inflation Rates" page |

The page warns visitors by itself that a newer figure may exist: 55 days after the last MPC decision and 33 days after the last
inflation release. Update the file before that warning appears.

## How to update
1. Open the official release and copy the numbers and the exact link to the document.
2. Edit `backend/kenya_indicators.json`:
   - `cbr`: `value_pct`, `decision` (Held / Cut / Raised), `decided_on`, `last_change` (only when the rate changed), `source_name`, `source_url`.
   - `inflation`: `month` (YYYY-MM), `overall_pct`, `previous_pct`, `core_pct`, `non_core_pct` (and their `previous_` values), `released_on`.
   - Set `updated` to today's date.
3. Run the tests: `python -m pytest backend -q`. They check the file's structure, that dates parse, that the numbers are sane, and that links point to official sites.
4. Publish: `.\publish.ps1 "Update Kenya rates"`.

## Rules
- Use official sources only (centralbank.go.ke, knbs.or.ke). News articles are for cross-checking, not as the source link.
- Never estimate or round a figure to "fill a gap". If you do not have the new number, leave the old one: the page flags it as possibly outdated.
