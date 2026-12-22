# Multi-Factor S&P 500 Strategy — Research Report

**Author:** Ahlad Vasa · **Period covered:** January 2010 – December 2025 · **Repo:** [multi-factor-backtest](https://github.com/ahladvasa/multi-factor-backtest)

---

## Research Question

Does a sector-neutral composite of four classic factors — value, momentum, quality, and low volatility — deliver risk-adjusted outperformance over the S&P 500 after transaction costs? If so, is that outperformance true alpha, or just repackaged exposure to known Fama-French factors?

## Executive Summary

A long-only, sector-neutral composite of value, momentum, quality, and low-volatility signals, rebalanced quarterly on the top 20% of scored stocks with 10bps one-way transaction costs, returned a **12.6% CAGR with a 0.89 Sharpe ratio in-sample (2010–2020)**, but this decayed to a **9.6% CAGR and a 0.49 Sharpe in the untouched 2021–2025 holdout**. The strategy tracked the S&P 500 closely throughout (beta ≈ 0.87–0.89) but never clearly beat it on a risk-adjusted basis: the Information Ratio was negative in both periods (-0.20 in-sample, -0.69 in holdout), and the composite's return is largely explained by standard Fama-French factor exposures (R² = 0.79) rather than a statistically significant alpha (-1.2%/yr, t = -0.73).

This is an honest negative-to-mixed result, not a tuned-up success story. Five independent diagnostics across the project — a near-zero information coefficient, a non-monotonic quintile spread, an insignificant FF5+momentum alpha, declining sub-period Sharpes, and holdout decay — all point the same direction: **the composite mostly re-derives known factor exposures rather than adding distinct, persistent alpha**, and whatever edge existed was concentrated in the earlier part of the sample. The project's value lies in demonstrating a complete, correctly point-in-time factor research pipeline (no look-ahead bias, true historical membership, SEC-filing-dated fundamentals, realistic costs, and a pre-registered holdout) and in reporting that result plainly rather than hiding it.

## Data

| Source | Used for | Coverage / limitation |
| --- | --- | --- |
| Community-maintained S&P 500 constituents dataset (GitHub, `hanshof/sp500_constituents`) | Point-in-time index membership | Snapshots run to 2025-08-23; the final ~4 months of 2025 forward-fill the last known membership. Member counts per month-end range 444–503 (mean ~482), undercounting early constituents. |
| Yahoo Finance (`yfinance`) | Daily adjusted prices, SPY benchmark | 184 of 762 ever-member tickers (24.1%) returned no price data at all, mostly older de-listed/acquired names current Yahoo no longer resolves. 15.7% of membership-months have no matching price. |
| SEC EDGAR XBRL `companyfacts` API | Point-in-time fundamentals (revenue, profitability, balance sheet, shares outstanding) | 577 of 762 tickers (75.7%) mapped to a current SEC CIK; unmapped names are almost all pre-2026 acquisitions/delistings. Coverage across the 9 required tags ranges 62%–90%, weakest for GrossProfit and OperatingIncomeLoss. |
| Ken French Data Library (`pandas-datareader`) | Monthly risk-free rate; Fama-French 5 + momentum factors for attribution | Complete, no issues. |
| Wikipedia current constituents table | GICS sector classification | Reflects only *current* sector assignments, applied retroactively; historical/delisted tickers have no sector. |

All fundamentals are joined to month-ends with `merge_asof(direction="backward")` keyed on each filing's **`filed` date**, not its period-end date — this is what makes the panel genuinely point-in-time rather than silently using information before it was public.

## Methodology

**Universe.** Historical S&P 500 membership at each month-end, not today's list — this avoids survivorship bias.

**Factors**, each winsorized at the 1st/99th percentile, cross-sectionally z-scored, and sector-demeaned every month:

- **Value** — average z-score of book-to-market and earnings yield.
- **Momentum** — 12-month return skipping the most recent month, to avoid short-term reversal.
- **Quality** — gross profit/assets, ROE, −accruals, −leverage.
- **Low volatility** — negative trailing 252-day daily return volatility.
- **Composite** — equal-weighted average of the four factor z-scores.

**Portfolio construction.** Each month-end, member stocks are ranked by composite score; the final spec holds an equal-weighted long-only book of the top 20%. Target weights set at month *t* are shifted forward one period before being applied to returns at *t*+1 — an explicit no-look-ahead shift, locked in with a dedicated pytest test.

**Costs.** Turnover = 0.5 × Σ|new weight − drifted old weight|, where "drifted" weights are the prior rebalance's weights grown by realized returns and renormalized. Cost = turnover × 2 × 10bps, charged against the *next* holding period's return.

**Holdout protocol.** Per the Day 1 design decision, final settings (composite, equal-weighted, top 20%, quarterly rebalance, 10bps cost) were locked in using **only** 2010–2020 evidence (Day 11), before the 2021–2025 window was ever evaluated.

## Results

### Headline performance, in-sample vs. holdout, gross vs. net

| Metric | In-sample (2010-01 – 2020-12), Net | In-sample, Gross | Holdout (2021-01 – 2025-12), Net | Holdout, Gross |
| --- | --- | --- | --- | --- |
| CAGR | 12.64% | 13.04% | 9.62% | 10.06% |
| Annualized Volatility | 13.90% | 13.91% | 14.74% | 14.75% |
| Sharpe | 0.89 | 0.92 | 0.49 | 0.51 |
| Sortino | 1.16 | 1.20 | 0.82 | 0.86 |
| Max Drawdown | -22.04% | -21.96% | -21.11% | -20.83% |
| Calmar | 0.57 | 0.59 | 0.46 | 0.48 |
| Beta | 0.87 | 0.87 | 0.89 | 0.89 |
| Tracking Error | 7.16% | 7.18% | 6.28% | 6.29% |
| Information Ratio | -0.20 | -0.15 | -0.69 | -0.62 |
| Hit Rate vs. SPY | 50.0% | 51.5% | 43.3% | 45.0% |

(132 in-sample months, 60 holdout months. Full definitions in `src/factorlab/analytics.py`.)

The gross-net gap is small (≈0.4–0.5pp of CAGR, ≈0.03–0.04 of Sharpe) in both periods — turnover under quarterly rebalancing (~15–17% average monthly) keeps cost drag modest (~0.4%/yr). **Costs are not what separates this strategy from the benchmark; the signal itself decayed.**

See `reports/tearsheet.pdf` for the full-period (2010–2025) one-page summary with growth-of-$1 and drawdown charts.

### Quintile spread and information coefficient

The plan's required diagnostic — mean next-month return by composite-score quintile — does **not** show the expected monotonic Q1→Q5 increase: returns actually trend *down* from Q1 (1.27%/mo) to Q4 (1.00%/mo), ticking up only slightly at Q5 (1.10%/mo). This matches the composite's monthly information coefficient (Spearman correlation between score and next-month return) of -0.003 (t = -0.33) — statistically indistinguishable from zero. None of the four individual factors cleared conventional significance either (|t| < 1.96 for all): Value -0.009 (t=-1.11), Momentum +0.010 (t=0.88), Quality +0.002 (t=0.29), Low-Vol -0.021 (t=-1.84).

## Attribution

Regressing the composite's excess monthly returns on the Fama-French 5 factors plus momentum (UMD), with Newey-West (HAC, 6-lag) standard errors:

| | Estimate | t-stat |
| --- | --- | --- |
| Alpha (annualized) | -1.17% | -0.73 |
| Mkt-RF (beta) | 0.83 | 9.73 |
| RMW (profitability) | 0.30 | 4.34 |
| R² | 0.79 | — |

Alpha is **not** statistically significant, and the only other significant loading is on RMW (profitability). This is the most informative single result in the project: our hand-built Quality factor (gross-profit/assets, ROE, −accruals, −leverage) is statistically close to just buying the academic profitability factor. Combined with the near-zero IC and non-monotonic quintile spread above, three independent diagnostics agree — **the composite mostly re-derives known factor exposures rather than adding distinct alpha.**

Sector-weight checks confirm the sector-neutralization mechanism itself worked as designed (most sectors within 1–3pp of the cap-weighted benchmark); the one structural exception is Financials, underweighted by 11.2pp, because the Quality factor's leverage penalty treats high leverage as universally bad even though it's structurally inherent to how banks and insurers operate.

## Robustness

**Sub-period decay (2010–2014, 2015–2019, 2020, in-sample only).** Performance degrades monotonically on every metric across three non-overlapping windows — Sharpe 1.41 → 0.71 → 0.43; Information Ratio -0.05 → -0.39 → -1.17; hit rate vs. SPY 56.7% → 46.7% → 25.0%. This is a steady, one-directional trend, not noise from a single bad window, and it's consistent with (and now confirmed by) the full 2021–2025 holdout decay above.

**Sensitivity grids (in-sample only).** Net Sharpe stayed positive across all 30 grid cells tested (holdings at 10%/20%/30% × costs 5–50bps; monthly vs. quarterly rebalance × costs 5–50bps) — the strategy's basic direction (net-positive after costs) is robust. But the magnitude is not: net Sharpe ranged 0.44–0.77 depending on choices. Top 20% beat both top 10% and top 30% at every cost level tested (concentration isn't monotonically better), and quarterly rebalancing beat monthly at every cost level, with the gap widening as costs rose (0.01 Sharpe at 5bps, 0.09 at 50bps) — the extra monthly turnover was buying nothing and costing something.

**Bootstrap confidence intervals (5,000 resamples, in-sample monthly returns).** Sharpe point estimate 0.745, 95% CI [0.25, 1.28] — wide, confirming a single-strategy Sharpe isn't tightly pinned down by this much monthly data. Active return vs. SPY: -2.74%/yr point estimate, 95% CI [-6.12%, +0.66%] — almost entirely negative, though the upper edge means flat-to-slightly-positive active return can't be completely ruled out.

**Multiple-testing caveat.** At least 44 distinct strategy/parameter combinations were run across this project (20 factor × weighting × portfolio-type variants, plus 24 sensitivity-grid cells). Bailey and López de Prado's deflated Sharpe ratio exists precisely to correct a headline Sharpe for exactly this kind of search — the more variants tried, the more likely one clears a given bar by chance alone. The deflated Sharpe ratio was not implemented here (out of scope), but the conclusion it would point to is clear: a reported Sharpe of 0.74–0.92 in this sample should be read as optimistic, not as a reliable forward estimate.

## Risk-Controlled Portfolio (Ledoit-Wolf / cvxpy)

A constrained optimizer — Ledoit-Wolf shrinkage covariance (252 trading days), maximizing composite score subject to long-only, fully-invested, 5% max position, sector weights within ±5% of benchmark, a 4% annualized tracking-error cap, and a 30% turnover cap — was compared against the simple top-quintile portfolio over the 180/192 months it solved successfully (the other 12, in 2010–2011, failed on too few eligible stocks with a complete 252-day history).

| | Simple top-quintile | Optimized |
| --- | --- | --- |
| Sharpe | 0.77 | 0.79 |
| Information Ratio | -0.30 | -0.12 |
| Hit Rate | 48.3% | 51.1% |
| Max Drawdown | -23.2% | -26.0% |

The optimizer's main value-add was **risk discipline** (tighter tracking error, better IR and hit rate), not a return boost — and it came at the cost of a deeper max drawdown, since the tracking-error constraint controls risk *relative to the benchmark*, not absolute risk.

## Holdout Test and Regime Analysis

The 2021–2025 holdout (opened only once, after all settings above were locked) showed Sharpe falling from 0.89 to 0.49, Information Ratio worsening from -0.20 to -0.69, and hit rate falling from 50.0% to 43.3% (see headline table above). Max drawdown and cost drag were essentially unchanged between the two periods — **this is signal decay, not a risk-control or cost story.**

Two regime episodes stand out, each explained by economics rather than just the chart shape:

- **COVID (Feb–Apr 2020).** Value crashed hardest in March (-29.2%, vs. -14.4%/-12.1%/-17.7% for momentum/quality/low-vol) — its tilt toward cyclical, leveraged "old economy" names the pandemic hit hardest — then rebounded hardest in April (+17.3%), while momentum's rebound was smallest (+11.9%): the textbook long-only signature of the momentum crash, since a 12-1-month lookback was still built on pre-crash winners.
- **2022 rate shock.** Quality fell -20.9% (worse than SPY's -18.2%), the worst of the four factors — directly tying back to the attribution finding that Quality is statistically close to the academic profitability (RMW) factor, which in a rapid Fed hiking cycle meant exposure to richly-valued, longer-duration cash flows hit hardest by rising discount rates. Value, by contrast, benefited from the rotation away from those names plus the energy windfall of that year (-7.1%, the best of the four).

A further, slightly counterintuitive finding: value and momentum's raw **signals** are mildly negatively correlated (-0.12), a textbook diversification setup — but the realized **returns** of their resulting long-only portfolios are strongly positively correlated (0.81), because both remain equity books dominated by the same market beta (~0.9–1.0 each). Score-level diversification did not translate one-for-one into return-level diversification; composite volatility (4.04%/mo) came out modestly below the simple average of the four factors' volatilities (4.58%/mo), but the effect is far smaller than the score correlation alone would suggest.

Comparing all four single-factor portfolios against their real commercial ETF counterparts (VLUE, MTUM, QUAL, USMV) shows correlations of 0.92–0.96 across the board — strong validation that the hand-built factors capture the right exposures — but every one of our factors visibly lags its ETF, with the gap widening from ~2021 onward, the same window where everything else in this report shows decay. High correlation plus a widening gap reads as "right exposure, less efficient execution" (a narrower S&P-500-only universe and simpler optimizer than a commercial fund), not a flawed premise.

## What Didn't Work

- **The naive quintile spread was flat-to-inverted, not monotonic.** The plan's required Q1→Q5 diagnostic should rise steadily if the signal works; here it trended down from Q1 to Q4 before a small uptick at Q5 — an honest, repeated finding (also visible in the near-zero IC), not tuned away.
- **The equal-weighted composite added little beyond known factor betas.** FF5+momentum attribution found an insignificant alpha (t = -0.73) and a dominant, significant RMW loading — the composite is largely repackaged profitability-factor exposure, not something distinct.
- **Risk controls cost more than they added.** The Ledoit-Wolf/cvxpy optimizer improved the Information Ratio but at the cost of a deeper max drawdown — there's no free lunch from adding constraints here.
- **The edge was front-loaded and decayed.** Sub-period analysis (in-sample) and the holdout confirm the same one-directional story: whatever worked, worked best in 2010–2014 and has been getting weaker since.

## Limitations

- **Survivorship/coverage gaps in the free data sources.** 24.1% of ever-member tickers have no Yahoo price history at all; 24.3% of tickers never mapped to an SEC CIK. Both gaps are concentrated in older, acquired/delisted names and shrink over the sample (e.g. 26.6% of 2010 membership-months affected by missing prices, vs. 3.4% by 2025) — this likely understates factor coverage and portfolio diversification more in the earlier years than the later ones.
- **Fundamentals coverage is uneven across tags.** GrossProfit (62.1%) and OperatingIncomeLoss (72.8%) are the weakest-covered of the nine SEC XBRL tags pulled, even after derived fallbacks (e.g. GrossProfit via Revenues − CostOfRevenue where the tag itself is missing).
- **Historical membership data stops short of the stated period end.** The community-maintained constituents dataset's snapshots run to 2025-08-23; the final ~4 months of 2025 forward-fill the last known membership, so any index changes in that window are missed.
- **GICS sector classification is applied retroactively from today's table.** Historical/delisted tickers have no sector label, and the Communication Services sector (created in 2018) is applied to the full sample, contributing to its measured underweight in the sector-neutrality check.
- **Two known bugs, documented and scoped rather than silently fixed away.** A market-cap calculation bug from un-adjusted SEC share counts (fixed, see `DEVLOG.md` Day 4/8) and a turnover-calculation bug specific to long-short (not long-only) portfolios (found, documented, intentionally left unfixed since this report doesn't rely on long-short results).
- **Free-data execution gap vs. commercial ETFs.** The ~0.92–0.96 correlation to VLUE/MTUM/QUAL/USMV with a widening performance gap from 2021 suggests some of the holdout decay may reflect execution quality (narrower universe, simpler risk model) rather than the pure factor premium disappearing.
- **Deflated Sharpe ratio not implemented.** Given ≥44 variants were tried across the project, the headline Sharpe figures above should be read as optimistic point estimates, not corrected-for-search ones.

## The Role of AI in This Project

This project was built through close, sustained collaboration with Claude (Anthropic's AI coding assistant), used heavily for two distinct things: the engineering (structuring the `factorlab` package, writing and debugging notebooks and modules, designing the test suite, building the CI pipeline and packaging) and parts of the financial analysis itself (interpreting diagnostics, structuring and drafting this report, synthesizing sixteen days of findings into a coherent narrative). This was one of the project's explicit goals from the outset: to see firsthand how far AI assistance can carry a point-in-time, institutionally-rigorous research workflow, and what that implies for how investment management work gets done.

In practice, the collaboration had a clear division of labor. Every piece of code was proposed by the AI but typed, run, and verified line-by-line by me; every number in this report was checked against my own execution of the pipeline, not taken on faith from a generated output. The AI's main contributions were speed and breadth — proposing a point-in-time SEC-filing join, generating sensitivity grids and bootstrap routines in minutes rather than hours, and catching subtle but real issues along the way (a market-cap scaling bug from un-adjusted SEC share counts on Day 4/8, and a notebook cell-ordering bug that only surfaced when the whole pipeline was run fresh on Day 14). The judgment calls — what the holdout protocol should be, whether a weak quintile spread was a real finding or a construction bug, whether to report a negative Information Ratio plainly rather than keep searching for a better-looking parameter set — were mine throughout, informed by AI-generated diagnostics but not delegated to them.

What this suggests for investment management going forward is a mix of real promise and a real caution. The promise: AI assistance meaningfully lowers the cost of doing research the *right* way — point-in-time data discipline, historical membership, proper holdout separation, and honest reporting of weak results are all labor-intensive to build correctly by hand, and AI collaboration made it practical to build all of them in roughly the time a less rigorous, survivorship-biased backtest would normally take. That is a genuine lever for smaller teams and individual researchers to compete with institutional research quality. The caution: AI-generated code and AI-generated interpretation are both fluent and confident regardless of whether they are correct, and this project's own bug log is the evidence — a plausible-looking market-cap calculation and a plausible-looking notebook cell order both looked entirely normal until they were independently tested and traced by hand. The discipline that catches those errors (toy-dataset validation, a dedicated look-ahead test, a genuinely fresh clone-and-rerun before calling anything reproducible) is exactly the discipline that has to remain human-owned, not outsourced to the tool that is also writing the code being tested. AI changes the economics of doing rigorous research; it does not change the need for someone accountable to have actually checked it.

## What I Would Do With Institutional Data

- **Replace the free fundamentals pipeline with a licensed point-in-time database** (e.g. Compustat/CRSP point-in-time snapshots or a Bloomberg/FactSet feed) to close the GrossProfit/OperatingIncomeLoss coverage gaps and remove the SEC-CIK mapping loss entirely.
- **Extend the universe beyond the S&P 500** — a Russell 3000 or global developed-markets universe would both increase breadth (directly improving the fundamental law of active management's IR ≈ IC × √breadth) and let the value/momentum/quality/low-vol tilts work with a wider opportunity set than 500 large caps.
- **Use true historical (not retroactively-applied) GICS sector history**, available from the same commercial data vendors, to remove the Communications Services and Financials sector-neutrality artifacts.
- **Implement the deflated Sharpe ratio** given the number of variants tried, and extend the optimizer's tracking-error/turnover framework with a proper multi-period transaction-cost model (e.g. square-root market impact) rather than a flat per-trade bps assumption, which is realistic for large caps but not necessarily at larger AUM.
- **Test a shorter factor-decay-aware rebalance scheme** — e.g. a turnover buffer (buy only below the top 20% score threshold, sell only below a looser top 30% threshold) — which the project plan flags as a common practical cost-control technique not yet implemented here.

## Recommendation

As built, with free data and a 2010–2025 S&P-500-only universe: **I would not recommend allocating client capital to this strategy as-is.** The Information Ratio is negative in both the in-sample and holdout periods, the alpha is statistically indistinguishable from zero once standard factor exposures are controlled for, and the edge that did exist in 2010–2014 has visibly decayed since. The risk-discipline value the optimizer adds (better IR, tighter tracking error) is real but incremental, not something that changes the overall conclusion.

What the project does demonstrate is a correctly-built, point-in-time, cost-aware factor research pipeline: no look-ahead bias (filing-date joins, an explicit one-period weight shift, and a dedicated test that fails if any score uses future data), true historical index membership (not today's survivor-biased list), a holdout locked in before it was ever opened, and — throughout — a willingness to report a weak or negative finding plainly rather than keep searching parameter space until something looked better. If I were presenting this to an investment committee, the ask would not be "allocate capital here," but "fund the next iteration with licensed point-in-time data and a wider universe," since the biggest limitations identified above are data-coverage problems this free-data build cannot fully solve, not flaws in the research design itself.

## References

- Fama, E. F., & French, K. R. (1993). *Common risk factors in the returns on stocks and bonds.*
- Fama, E. F., & French, K. R. (2015). *A five-factor asset pricing model.*
- Jegadeesh, N., & Titman, S. (1993). *Returns to buying winners and selling losers: Implications for stock market efficiency.*
- Asness, C. S., Moskowitz, T. J., & Pedersen, L. H. (2013). *Value and momentum everywhere.*
- Novy-Marx, R. (2013). *The other side of value: The gross profitability premium.*
- Frazzini, A., & Pedersen, L. H. (2014). *Betting against beta.*
- Bailey, D. H., & López de Prado, M. (2014). *The deflated Sharpe ratio: Correcting for selection bias, backtest overfitting, and non-normality.*