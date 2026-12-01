# Economy data: sources and notes

Reused from (+234) Money Matters (`naija-money-dashboard`), with its own cleaning code
(`pipeline/clean.py`) run on its raw CBN files by `pipeline/economy.py`.

| Series | Source | Raw file pulled | sha256 |
|---|---|---|---|
| inflation | https://www.cbn.gov.ng/api/GetAllInflationRates | 2026-11-23T18:01:06+00:00 | `48d262d2925dc734…` |
| money_market | https://www.cbn.gov.ng/api/GetAllMoneyMarketIndicators | 2026-11-23T18:01:06+00:00 | `bdb8412584d6bafb…` |
| exchange_rates | https://www.cbn.gov.ng/api/GetAllExchangeRates | 2026-11-23T18:01:06+00:00 | `dd9c79be136a66d9…` |

## Notes

- **Exchange rate:** the OFFICIAL CBN central rate, naira per US dollar, monthly average of
  daily rates. Not the street (parallel) rate, which this data does not have.
- **November 2026** averages the trading days up to 2026-11-12 only (`usd_days`).
- **Inflation** is year-on-year (headline, food, core). November 2026 is not published yet.
- **Food prices:** Money Matters has food *inflation*, not prices of single items. Charts use
  food inflation.
- **Rates** (T-bill, savings deposit, 12-month deposit, MPR) are CBN averages, % a year.

## Cleaning log

- June 2025 fix: June repeated May; interpolated headline to 25.50%.
- Policy rate: 11 zero MPR months replaced by the MRR.
- T-bill zeros treated as missing: ['2017-12', '2018-12'].
- One-month spikes treated as missing: ['primeLending 2025-09 (18.88 -> 11.90 -> 18.89)'].
- Exchange rate: daily -> monthly average; 6 duplicate days averaged; one-day typos removed: ['2003-12-09 (₦1,376.80 vs ₦136.80 nearby)', '2007-08-28 (₦74.52 vs ₦124.45 nearby)', '2008-08-01 (₦66.09 vs ₦116.09 nearby)'].
- Matches Money Matters panel.csv for every column, Jan 2025 to Sep 2026.
