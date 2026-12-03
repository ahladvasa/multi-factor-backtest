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