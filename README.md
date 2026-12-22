# Multi-Factor S&P 500 Backtest

[![Tests](https://github.com/ahladvasa/multi-factor-backtest/actions/workflows/tests.yml/badge.svg)](https://github.com/ahladvasa/multi-factor-backtest/actions/workflows/tests.yml)
[![Live Dashboard](https://img.shields.io/badge/dashboard-live-brightgreen)](https://multi-factor-backtest-4ef6xehtelmmhzxuc8mdm5.streamlit.app/)
[![Report](https://img.shields.io/badge/report-full%20writeup-blue)](REPORT.md)
[![Tearsheet](https://img.shields.io/badge/tearsheet-PDF-blue)](reports/tearsheet.pdf)

A point-in-time, sector-neutral multi-factor equity strategy on the S&P 500 (2010–2025): a composite of value, momentum, quality and low-volatility signals earned a **0.89 Sharpe in-sample (2010–2020)**, but that edge decayed to a **0.49 Sharpe in the untouched 2021–2025 holdout**, with a negative Information Ratio in both periods — an honest negative-to-mixed result, not a tuned-up success story. See [REPORT.md](REPORT.md) for the full write-up.

![Growth of $1 vs SPY](reports/growth_of_1.png)

## Headline results

| Metric | In-sample Net | In-sample Gross | Holdout Net | Holdout Gross |
| --- | --- | --- | --- | --- |
| Period | 2010-01 – 2020-12 | 2010-01 – 2020-12 | 2021-01 – 2025-12 | 2021-01 – 2025-12 |
| CAGR | 12.64% | 13.04% | 9.62% | 10.06% |
| Sharpe | 0.89 | 0.92 | 0.49 | 0.51 |
| Max Drawdown | -22.04% | -21.96% | -21.11% | -20.83% |
| Information Ratio | -0.20 | -0.15 | -0.69 | -0.62 |
| Hit Rate vs. SPY | 50.0% | 51.5% | 43.3% | 45.0% |

Final spec: composite factor (equal-weighted value/momentum/quality/low-vol), top 20% of scored stocks, equal-weighted, quarterly rebalance, 10bps one-way cost. Holdout settings were locked in using only 2010–2020 evidence, before 2021–2025 was ever evaluated.

## Methodology

- **Universe:** historical S&P 500 membership at each month-end, not today's list — avoids survivorship bias.
- **Factors:** value (book-to-market + earnings yield), momentum (12-1 month), quality (profitability/accruals/leverage), low volatility (-252d return vol) — each winsorized, cross-sectionally z-scored, and sector-demeaned monthly.
- **Point-in-time fundamentals:** joined to month-ends via `merge_asof` keyed on each SEC filing's **`filed` date**, not period end — the data a stock's score used was genuinely public at the time.
- **No look-ahead:** target weights decided at month *t* are shifted forward one period before being applied to returns at *t*+1, enforced by a dedicated test (`tests/test_no_lookahead.py`) that fails if any score uses data dated after its own month.
- **Costs:** turnover × 2 × 10bps, charged against the next holding period, validated against a hand-computed toy example (`tests/test_backtest_engine.py`).
- **Holdout discipline:** final settings chosen on 2010–2020 only; 2021–2025 opened once, reported as-is.

## A note on AI use

This project was built in close collaboration with Claude (Anthropic's AI assistant) — used heavily for both the coding (package structure, debugging, test design, CI setup) and parts of the financial analysis (interpreting diagnostics, drafting the report). Every step was executed and verified by me personally, but there may be inherent limitations baked into the research that have gone unnoticed by me and by Claude's AI assistant. Exploring how AI can facilitate portfolio research, and what that implies for investment management going forward, was one of this project's explicit goals — see the dedicated discussion in [REPORT.md](REPORT.md).

## Reproducing the results

The raw price/fundamentals/membership data (gitignored, several hundred MB) is not committed to this repo, per the project's own data-licensing policy. Reproducing from a fresh clone is a one-time data pull followed by three commands.

**One-time: pull and cache the raw data** (run once, in order; each writes its output to the gitignored `data/processed/` folder):

```
notebooks/01_data_universe.ipynb      # membership, prices, SPY, risk-free rate
notebooks/02_fundamentals_pit.ipynb   # SEC point-in-time fundamentals
notebooks/03_factors.ipynb            # sector map (cached; falls back to a live fetch if skipped)
```

**Then, reproduce the final backtest:**

```bash
pip install -r requirements.txt && pip install -e .
python -m factorlab.run --config config.yaml
pytest
```

`factorlab.run` prints the full tearsheet and saves `data/processed/final_backtest_results.parquet`. To regenerate the PDF tearsheet and README chart afterward:

```bash
python scripts/make_tearsheet_pdf.py
python scripts/make_readme_chart.py
```
## Repo structure
```
src/factorlab/       core package: factors, portfolio construction, backtest engine, analytics, entry point (run.py)
notebooks/           numbered prototyping notebooks, one per project day/topic
tests/               pytest suite: look-ahead-bias test, backtest engine validation
scripts/             export_app_data.py (dashboard data bundle), make_tearsheet_pdf.py, make_readme_chart.py
app.py               Streamlit dashboard (reads from app_data/, calls no APIs at runtime)
app_data/            small precomputed data bundle the dashboard reads (committed, ~6MB)
reports/             tearsheet.pdf, growth_of_1.png
config.yaml          the parameters run.py and the final backtest use
REPORT.md            full research write-up (executive summary through recommendation)
DEVLOG.md            day-by-day log of what was built, what broke, and what was decided
```

## Limitations (see REPORT.md for full detail)
Free data sources leave real coverage gaps: ~24% of ever-member tickers have no Yahoo price history (mostly older delisted/acquired names), ~24% never mapped to an SEC CIK, and fundamentals tag coverage ranges 62–90% across the nine metrics pulled. Historical index membership data stops at 2025-08-23 and is forward-filled through year end. GICS sectors are applied retroactively from today's classification table. A known bug in turnover calculation for long-short (not long-only) portfolios is documented but intentionally left unfixed, since this project's reported results are all long-only. Full details and what I'd do differently with institutional data are in [REPORT.md](REPORT.md).

## Live dashboard
[multi-factor-backtest-4ef6xehtelmmhzxuc8mdm5.streamlit.app](https://multi-factor-backtest-4ef6xehtelmmhzxuc8mdm5.streamlit.app/) — adjust factor weights, cost per trade, holdings count and date range interactively.