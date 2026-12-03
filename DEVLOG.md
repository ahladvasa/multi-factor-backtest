# Dev Log

## Day 1 — [11/30/2026]

- Set up repo structure, venv, requirements.txt, and research_design.md.
- Decided: holdout is 2021–2025, untouched until the full pipeline runs end-to-end on 2010–2020.
- Nothing broke today.

## Day 2 — [12/03/2026]

- Wikipedia's "List of S&P 500 companies" page no longer has the historical
  "Selected changes" table the plan assumed. Switched to a community-
  maintained dataset instead: hanshof/sp500_constituents on GitHub
  (date, tickers snapshots from 1996 to 2025-08-23).
- Data stops at 2025-08-23, ~4 months short of our Dec 2025 period end.
  Forward-filled the last snapshot through Sep-Dec 2025 (merge_asof,
  direction="backward") — any membership changes in that window are missed.
  Minor limitation, noted for the report.
- Member count per month-end ranges 444-503 (mean ~482), with the lowest
  counts concentrated in 2010-2012, gradually improving. This looks like a
  real limitation of the free dataset (undercounting early constituents),
  not a parsing bug — verified the raw strings are well-formed. Will note
  in the final report's limitations section.
- Downloaded daily adjusted prices (yfinance, 2008-01-01 to 2026-01-01) for
  all 762 unique tickers in the membership file. 184 of 762 tickers (75.9%
  coverage) returned zero price data, even after a slower single-threaded
  retry and single-ticker/period="max" checks to rule out a download bug.
  These are mostly well-known but now-defunct tickers (e.g. BK, EA, AVB,
  EQR, MMC, HES) — consistent with real corporate actions (mergers,
  acquisitions, delistings) that current Yahoo Finance no longer resolves
  under their historical ticker, not a code or environment issue.
- Quantified impact on the actual dataset: 14,551 of 92,490 membership
  rows (15.7%) have no matching price data. The gap is strongly
  concentrated in early years and shrinks steadily over time: 26.6% of
  2010 member-months affected, declining to 3.4% by 2025. This matches
  the expectation that older tickers have had more time to be acquired/
  delisted by the time we query live data (today: Dec 2026). Documented
  as a known limitation — price coverage, and therefore factor coverage,
  is weaker in the early part of the backtest window.
- Pulled SPY (benchmark) and the Ken French monthly risk-free rate
  (F-F_Research_Data_Factors, RF column) with no issues. 217 months of
  RF data, 2008-01 through current. Day 2 complete: membership, prices,
  SPY, and risk-free rate are all cached in data/processed/.