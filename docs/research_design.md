# Research Design

## Research question

Does a sector-neutral composite of four classic factors — value, momentum,
quality and low-volatility — deliver risk-adjusted outperformance over the
S&P 500 after transaction costs? Is that outperformance true alpha, or
exposure to known Fama-French factors?

## Factor hypotheses

| Factor | Signal | Hypothesis | Likely source |
| --- | --- | --- | --- |
| Value | Book-to-market, earnings yield (E/P), EBIT/EV | Cheap stocks outperform over the long run | Compensation for distress/cyclical risk, and/or behavioral overreaction to growth narratives |
| Momentum | Return from t-12 to t-1 | Stocks with strong recent (ex. latest month) returns keep outperforming over the next few months | Underreaction to news and behavioral herding; known to reverse at longer horizons |
| Quality | Gross profit/assets, ROE, low accruals, low leverage | Profitable, low-accrual, conservatively financed firms outperform | Market underprices quality/accounting conservatism — more a mispricing than a risk-based story |
| Low volatility | Negative trailing 252-day return volatility | Low-volatility stocks earn higher risk-adjusted returns than CAPM predicts | Leverage/leverage-aversion constraints on investors ("betting against beta") |

The composite is an equal-weighted average of the four factors' sector-neutral
z-scores. If the composite's alpha is insignificant after controlling for the
Fama-French 5 + momentum factors, that is still a valid finding: it means the
composite repackages known risk premia rather than adding something new.

## Design decisions (fixed before any data work)

| Decision | Choice |
| --- | --- |
| Universe | Historical S&P 500 members at each month-end (point-in-time, no survivorship bias) |
| Period | Jan 2010 – Dec 2025 |
| In-sample / holdout | Design and iterate on 2010–2020 only. 2021–2025 is a holdout, opened once, at the end, with settings already fixed |
| Rebalance | Monthly; weights set at month t trade at month t's close, applied to returns over month t+1 |
| Benchmark | SPY total return; risk-free = Ken French RF |
| Costs | 10 bps per one-way trade; sensitivity shown at 5 / 20 / 50 bps |
| Portfolios | Long-only top quintile vs. benchmark, and long-short Q5 − Q1 |

## Holdout rule

The 2021–2025 period is not touched — not viewed, not used to pick
parameters, not used to decide which variant to report — until every design
choice above is locked and the full pipeline (data, factors, backtest,
diagnostics, robustness checks) is complete and run end-to-end on 2010–2020.
It is then opened exactly once, with the already-fixed settings, and the
result is reported whatever it shows. Any variant tried before that point
gets logged in `DEVLOG.md`, so the number of attempts behind the final result
stays honest.

This file is committed before any data is downloaded, so its timestamp is
evidence the rules were set first.