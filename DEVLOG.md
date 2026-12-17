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

## Day 3 — [12/04/2026]

- Mapped our 762 membership tickers to SEC CIK numbers via SEC's
  company_tickers.json. Only 577 of 762 (75.7%) matched. The 185 misses
  are almost all companies acquired, merged, or delisted since being in
  the index (e.g. ABMD, ALXN, ATVI, BBBY) — SEC's ticker file only
  reflects current mappings, same root cause as the Day 2 price-download
  gaps, not a bug. Per the plan's own guidance for this day, kept the
  577 matched tickers and moved forward rather than chasing down every
  historical ticker's former CIK; noting this as a known coverage gap
  for the final report.
- Pulled point-in-time fundamentals from SEC EDGAR's companyfacts API for
  all 577 mapped CIKs (0 download failures), joined to month-ends via
  merge_asof(direction="backward") keyed on each filing's `filed` date
  (not period end) — this is what keeps it point-in-time.
- Bug found and fixed: when two filings share the same `filed` date (a
  10-Q and an unrelated 10-K/A amendment filed the same day), the join
  could pick the stale amendment instead of the fresh quarter's figure.
  Fixed by preferring the filing covering the more recent period on ties.
  Verified on AAPL (Jan 2010 revenue corrected from $42.9B to the real
  $15.7B Q1 figure).
- Revenue tag changed names over time (SalesRevenueNet pre-2018 ->
  Revenues -> RevenueFromContractWithCustomerExcludingAssessedTax
  post-ASC606); built a 3-tag fallback chain to cover the full history.
- Final coverage across the 9 required metrics (577 tickers x 192
  months): Assets/OperatingCashFlow ~90%, NetIncomeLoss/SharesOutstanding/
  StockholdersEquity ~86-87%, Liabilities 88.6% (derived via
  Assets - StockholdersEquity where the tag itself was missing, up from
  62.8%), Revenues 82.3%, OperatingIncomeLoss 72.8%, GrossProfit 62.1%
  (derived via Revenues - CostOfRevenue where missing, up from 44.1%).
  Verified the remaining gaps are mostly genuine "company wasn't a public
  filer yet" cases (late IPOs/spinoffs like ABNB in 2020, ANET in 2014,
  ABBV in 2013) rather than tag-matching bugs - correct point-in-time
  behavior, not a data quality issue. Noting GrossProfit/OperatingIncomeLoss
  as the weakest-covered metrics for the final report's limitations section.
- Day 3 done: fundamentals_pit.parquet saved (110,784 rows = 577 tickers
  x 192 month-ends).

## Day 4 — [12/12/2026]

- Found and fixed a significant bug in market cap calculation (needed
  for the Value factor): naively multiplying SharesOutstanding (from SEC,
  never split-adjusted) by our existing adjusted close prices (from
  yfinance, retroactively split-adjusted for all future splits) massively
  understated market cap for any company that split its stock during
  2010-2025. AAPL at end of 2010 came out to $8.8B instead of the real
  ~$300B (a ~28x understatement, exactly AAPL's cumulative 7:1 + 4:1
  split factor from its 2014 and 2020 splits).
- First fix attempt (re-downloading prices with auto_adjust=False)
  didn't work: Yahoo's "Close" price is split-adjusted at the source
  regardless of that flag — only dividend adjustment is optional.
- Correct fix: pulled each ticker's actual split history via yfinance
  and split-adjusted the SEC shares-outstanding figure to match the
  price's scale (multiply shares by the product of every split ratio
  still "in the future" relative to each date). Market cap is invariant
  to this as long as both sides are adjusted consistently. AAPL now
  shows ~$247.6B at end of 2010, correct order of magnitude.
- GICS sectors pulled from Wikipedia's current constituents table (still
  intact, unlike the historical changes table from Day 2) for
  sector-neutralizing factors. Only covers the 503 current constituents,
  same "current data only" limitation as before — older/delisted
  tickers won't have a sector.
- Built Value (book-to-market + earnings yield), Quality (gross
  profit/assets, ROE, -accruals, -leverage), Momentum (12-1 month),
  Low-Vol (-252-day daily return std), and an equal-weighted Composite,
  each winsorized at 1%/99%, z-scored, and sector-neutralized monthly.
  Moved the validated logic into src/factorlab/factors.py as a
  standalone module (`python src/factorlab/factors.py` regenerates
  factor_scores.parquet).
- Fixed a pandas 3.x incompatibility (`.stack(dropna=False)` removed)
  and a bug where fundamentals-only matrices (577 tickers) silently
  narrowed the full 762-ticker universe during merges — fixed by
  explicitly reindexing every fundamentals matrix onto the full ticker
  list before combining with price-based factors. Final
  factor_scores.parquet: (146304, 7) = 762 tickers x 192 months, with
  NaN only where a specific metric is genuinely missing for that
  ticker/date (e.g. no SEC fundamentals, or no price data at all).
- Wrote a look-ahead-bias test (tests/test_no_lookahead.py): perturbs
  all price/fundamentals data after a cutoff date and confirms no score
  on or before that date changes. Both tests pass. Day 4 complete.

## Day 5 — [12/14/2026]

- Computed monthly information coefficients (Spearman correlation,
  score vs next month's return) for all four factors and the
  composite. Results are weak across the board: Value -0.009 (t=-1.11),
  Momentum +0.010 (t=0.88), Quality +0.002 (t=0.29), Low-Vol -0.021
  (t=-1.84), Composite -0.003 (t=-0.33). None clear conventional
  significance (|t| > 1.96).
- IC decay (1/3/6/12 months) shows consistent, monotonic sign patterns
  rather than noise: Value and Low-Vol get more negative with horizon,
  Momentum strengthens with horizon. This is a real finding, not a
  construction bug — Value's negative sign matches its well-known weak
  2010-2020 decade, and Low-Vol's negative raw-return IC is consistent
  with the anomaly being a risk-adjusted (Sharpe), not raw-return,
  story.
- Factor correlation matrix: Value and Momentum are negatively
  correlated (-0.12), a known diversification benefit; the other pairs
  are close to independent (|corr| < 0.13 for all). The naive
  equal-weighted composite's near-zero IC comes from Momentum's weak
  positive signal partially canceling against Value's and Low-Vol's
  negative ones, not from an implementation error.
- Honest takeaway carried into the backtest: none of the four factors,
  nor the composite, show a statistically significant monthly IC in
  this sample. This will be reported as a genuine finding rather than
  tuned away. Day 5 complete.

## Day 6 — [12/14/2026]

- Built the portfolio/backtest engine: monthly quintile ranking
  (restricted to actual S&P 500 membership, not the full ever-member
  universe), equal- and cap-weighted schemes, long-only top-quintile
  and long-short Q5-Q1 construction. Weights are shifted forward one
  period inside run_backtest before being applied to returns, so a
  month's score only ever affects the NEXT month's realized return.
- Turnover (0.5 x sum|new weight - drifted old weight|) and cost
  (turnover x 2 x cost-per-trade) verified by hand on a toy 3-stock
  dataset (results matched a manual calculation to 6 decimal places),
  and locked in as a permanent pytest test
  (tests/test_backtest_engine.py) so the engine can't silently regress.
- Ran all 20 strategies (5 signals: value/momentum/quality/low_vol/
  composite x 2 weightings x 2 portfolio types) at 10bps one-way cost.
  Composite/equal/long-only: mean monthly gross return 1.02%, net
  0.97%, mean monthly turnover 25.7%. The gross-net gap (0.051%)
  reconciles exactly with turnover x 2 x 10bps, confirming the cost
  formula is wired correctly on real data, not just the toy example.
  Full results saved to backtest_results.parquet (3840 rows = 192
  months x 20 strategies). Day 6 complete; full performance analytics
  (Sharpe, drawdown, benchmark comparison) come on Day 7.

## Day 7 — [12/14/2026]

- Built tearsheet(returns, benchmark, rf, turnover, gross_returns) in
  src/factorlab/analytics.py: CAGR, annualized vol, Sharpe, Sortino,
  max drawdown, Calmar, beta, tracking error, information ratio, hit
  rate, avg turnover, and annual cost drag, all from one function
  call. Every component was validated individually in notebook 05
  before assembling (e.g. cost drag of 0.61%/yr reconciled exactly
  against turnover x 2 x 10bps x 12).
- Composite/equal/long-only results: CAGR 11.2% (SPY visibly higher
  over the same window), Sharpe 0.74, max drawdown -23.2%, Information
  Ratio -0.40, hit rate 46.9% vs SPY. Underperforms the benchmark on
  both an absolute and risk-adjusted basis.
- Quintile return bar chart (the plan's required diagnostic) does NOT
  show the expected monotonic Q1->Q5 increase: mean next-month return
  actually trends down from Q1 (1.27%) to Q4 (1.00%), ticking up only
  slightly at Q5 (1.10%). This matches Day 5's near-zero/slightly
  negative composite IC (-0.003, t=-0.33) -- an honest, consistent
  finding across two independent diagnostics, not a fluke.
- Rolling 36-month Sharpe shows a real regime shift: strong and
  SPY-tracking through ~2021 (Sharpe 1.5-2.0 in 2015-2019), then
  degrading sharply from 2022 onward (near zero by 2024-2025), visible
  as the growth-of-$1 lines diverging. Flagged for deeper
  investigation in Day 9 (robustness/sub-periods) and Day 11 (regime
  analysis) -- not yet explained, carried forward as an open question.
- Day 7 complete: minimum viable project reached (one function call
  produces a full tearsheet for any of the 20 strategies).

## Day 8 — [12/15/2026]

- Found and fixed a significant bug in SharesOutstanding (and therefore
  market cap and the Value factor, both of which divide by it): 24 of
  577 mapped tickers had impossible share counts in fundamentals_pit.parquet
  on a handful of filings, apparently from XBRL unit/scale errors --
  e.g. CB showing 3.4e14 shares (real: ~3e8), and a second, distinct
  pattern (PKG, off by ~1000x, likely a thousands-scale tag error)
  that only showed up as an impossible *market cap* ($10T-$17T) rather
  than an impossible raw share count. Fixed with two sanity filters in
  compute_market_cap: shares outside (0, 1e11), and a market-cap
  ceiling at $6e12 (comfortably above the real max in this dataset --
  NVDA's actual ~$4.9T peak -- and comfortably below PKG's corrupted
  $10T+ readings).
- Hit a new variant of the stale-cache gotcha from Day 6: a second
  back-to-back edit to factors.py wasn't picked up by a plain
  `python factors.py` run, because __pycache__/factors.cpython-312.pyc
  wasn't invalidated between the two edits. Confirmed by checking file
  mtimes (the output parquet's timestamp was older than the latest
  source edit) and fixed by deleting src/factorlab/__pycache__ before
  rerunning. Different root cause than Day 6's issue (that one was a
  live Jupyter kernel's sys.modules cache; this one was an on-disk
  bytecode cache for a plain script run) but the same lesson: when a
  fix doesn't seem to take effect, check timestamps before assuming
  the logic is wrong.
- Quantified impact: 120 corrupted (date, ticker) rows out of 146,304
  (0.08%), across 24 tickers. Re-ran factors.py, pytest (3/3 still
  pass), and the full 20-strategy backtest. Composite/equal/long-only
  results (the strategy used throughout Day 7) were essentially
  unchanged (mean net return 0.98%/month, turnover 25.6% -- matching
  Day 6/7's original numbers almost exactly), confirming the bug had
  negligible practical effect on equal-weighted analysis. Cap-weighted
  results did change as expected.
- Found a second, separate, pre-existing bug while checking the
  cap-weighted strategies post-rerun: compute_turnover's renormalization
  (dividing drifted weights by their total) assumes the portfolio's
  weights sum to ~1, true for long-only books but not for long-short
  dollar-neutral ones (which sum to ~0). Long-short turnover/net-return
  numbers are consequently nonsensical (turnover readings over 60,000,
  "returns" over 1,000,000%). Not introduced by today's market-cap fix
  -- it was already present in the original Day 6 backtest, just never
  surfaced, since Day 6/7 only scrutinized the equal/long-only
  composite strategy. Doesn't affect anything used so far (Day 8 only
  touches the long-only composite), but needs a real fix before Day 9's
  sensitivity grids or any other long-short analysis -- logged here so
  it isn't lost.
- Fama-French 5 + momentum (UMD) attribution, composite/equal/long-only,
  Newey-West (HAC, 6 lags) standard errors: R-squared 0.79, alpha
  -1.17%/yr (t=-0.73, p=0.47, not significant), Mkt-RF beta 0.83
  (t=9.73), RMW (profitability) beta 0.30 (t=4.34) -- the only other
  significant loading. The RMW result is the most informative finding
  of the day: our hand-built Quality factor (gross-profit-to-assets,
  ROE, -accruals, -leverage) is statistically close to just buying the
  standard academic profitability factor. Combined with Day 5's weak
  ICs and Day 7's non-monotonic quintile spread, this is a third
  independent diagnostic saying the same thing -- the composite mostly
  re-derives known factor exposures rather than adding distinct alpha.
- Sector-weight check (portfolio vs. cap-weighted benchmark, averaged
  over the full sample): most sectors land within 1-3 percentage
  points of the benchmark, consistent with sector-neutralization
  working as intended. The clear exception is Financials, underweighted
  by 11.2pp (1.8% of the portfolio vs. 13.0% of the benchmark) -- likely
  a structural mismatch in the Quality factor's leverage penalty, which
  treats high leverage as universally bad even though it's inherent to
  how banks/insurers operate, not something sector-demeaning can fix.
  Communication Services is also underweighted (-8.3pp), more likely a
  data-coverage artifact (GICS only created this sector in 2018; our
  sector map applies that classification retroactively, and the
  benchmark's actual weight in it only becomes substantial from ~2016).
- Day 8 complete: attribution table (alpha, betas, t-stats, R-squared)
  and sector-weight chart done, both with honest interpretation. Two
  bugs found and the more urgent one (market cap) fixed; the long-short
  turnover bug is logged for Day 9.

## Day 9 — [12/15/2026]

- Sub-period split (2010-2014, 2015-2019, 2020; holdout still sealed):
  performance degrades monotonically on every metric -- Sharpe 1.41 ->
  0.71 -> 0.43, Information Ratio -0.05 -> -0.39 -> -1.17, hit rate vs.
  SPY 56.7% -> 46.7% -> 25.0%. Not noise: a steady one-directional trend
  across three non-overlapping windows. 2020 (COVID volatility, the
  well-documented factor crash of that year) looks like an acceleration
  of a decline already underway in 2015-2019, not an isolated shock --
  consistent with Day 7's flagged 2022-onward regime shift, suggesting
  the strategy's edge is concentrated early in the sample.
- Added two generalized portfolio functions (src/factorlab/portfolio.py)
  to support the sensitivity grid: build_top_fraction_weights (continuous
  top-pct% selection, since quintiles can only express 20% cutoffs) and
  apply_rebalance_frequency (freezes target weights between every Nth
  rebalance instead of retargeting monthly).
- Sensitivity grid 1 (holdings 10%/20%/30% x cost 5-50bps, monthly
  rebalance): net Sharpe ranges 0.44-0.76. Top 20% beats both top 10%
  and top 30% at every cost level -- concentration isn't monotonically
  better, consistent with Day 7/8's non-monotonic quintile findings.
- Sensitivity grid 2 (monthly vs. quarterly rebalance x cost 5-50bps,
  top 20%): quarterly beats monthly at every cost level, and the gap
  widens with cost (0.01 at 5bps, 0.09 at 50bps) -- the extra monthly
  turnover was buying nothing and costing something.
- Net Sharpe stayed positive across all 30 grid cells -- the strategy's
  basic direction (net positive, after costs) is robust to these
  choices, even though its magnitude is not (0.44-0.77 range).
- Bootstrapped the composite/equal/long-only monthly returns 5,000
  times (i.i.d. resampling, 191 months): Sharpe 0.745 point estimate,
  95% CI [0.25, 1.28] -- wide, confirming a single-strategy Sharpe isn't
  tightly pinned down by ~16 years of monthly data. Active return (vs.
  SPY) -2.74%/yr point estimate, 95% CI [-6.12%, +0.66%] -- almost
  entirely negative, so we can be fairly confident the strategy has
  lagged SPY, though the interval's top edge means we can't completely
  rule out flat/slightly-positive active return either.
- Counted the trials: at least 44 distinct strategy/parameter
  combinations run this week (20 from Day 6's factor x weighting x
  portfolio-type grid, plus 24 from today's two sensitivity grids).
  Noted (per the plan) that Bailey and Lopez de Prado's deflated Sharpe
  ratio exists exactly to correct for this -- the more variants tried,
  the more likely one clears a given Sharpe bar by chance alone, so a
  headline Sharpe of 0.74-0.77 should be read as optimistic, not a
  reliable forward estimate. Did not implement DSR itself (out of
  scope today), but stated the conclusion it would point to.
- Day 9 complete: what holds up -- net-positive Sharpe everywhere in
  the grid, quarterly-beats-monthly and top20%-beats-10%/30% as
  consistent directional findings, and the sub-period decay as a trend
  not an artifact. What depends on one choice -- the exact Sharpe
  magnitude (0.44-0.77 depending on holdings/frequency/cost) and
  whether true performance sits nearer the bootstrap CI's low or high
  end.

## Day 10 — [12/15/2026]

- Built a constrained optimizer (notebooks/08_optimizer.ipynb): Ledoit-Wolf
  shrinkage (sklearn) on 252 trading days of daily returns, then cvxpy
  maximizes the portfolio's composite score subject to long-only, fully
  invested, 5% max per stock, sector weights within +/-5% of the
  cap-weighted benchmark (restricted to that month's eligible, complete-
  history universe), a 4% annualized tracking-error cap, and a 30%
  one-way turnover cap (chosen to roughly match the simple strategy's
  historical turnover, so the comparison is about risk controls, not an
  arbitrarily tighter trading budget).
- Two solver issues hit while looping over all 192 months (neither was a
  bug in the optimization setup itself):
  1. The default solver (CLARABEL) threw SolverError outright on one
     month after several "solution may be inaccurate" warnings. Fixed
     with a solver fallback chain (CLARABEL -> SCS -> ECOS), accepting
     both "optimal" and "optimal_inaccurate" status.
  2. Separately, cvxpy's own automatic PSD certification for the
     tracking-error quad_form (an iterative ARPACK eigenvalue check,
     not the solve itself) failed to converge on some months' Sigma
     matrices. Fixed with cp.psd_wrap(Sigma_ann) -- LedoitWolf output is
     PSD by construction, so skipping cvxpy's fragile auto-check (per
     the library's own suggested fix) is safe here.
- Outcome: 180/192 months solved (174 optimal, 6 optimal_inaccurate), 12
  early months (2010-2011) failed on too few eligible stocks with a
  complete 252-day price history -- the same early-years data-coverage
  limitation flagged since Day 2, not a new issue.
- Compared the optimized portfolio against the simple top-quintile one
  over the same 180 valid months: optimizer adds a modestly higher
  Sharpe (0.79 vs. 0.77) and a noticeably better Information Ratio
  (-0.12 vs. -0.30) and hit rate (51.1% vs. 48.3%), but costs a deeper
  max drawdown (-26.0% vs. -23.2%) and slightly higher beta/vol --
  explainable since the tracking-error constraint controls risk
  *relative to the benchmark*, not absolute risk. Turnover and cost drag
  came out essentially identical (the turnover cap wasn't meaningfully
  binding here). Net takeaway: the optimizer's main value-add was
  risk-discipline (tighter active return) rather than a return boost.
- Day 10 complete: one comparison table showing what the risk controls
  cost (deeper drawdown, higher beta/vol) and add (better IR, hit rate,
  modestly better Sharpe).

## Day 11 — [12/15/2026]

- Locked in "final settings" for the holdout test using only in-sample
  (2010-2020) evidence, per the holdout protocol decided on Day 1: composite
  factor, equal-weighted, top 20%, quarterly rebalance, 10bps cost -- the
  two choices (quarterly > monthly, top20% > 10%/30%) that Day 9's
  sensitivity grids showed held up consistently.
- Opened the 2021-2025 holdout for the first time. Sharpe fell from 0.89
  (in-sample) to 0.49 (holdout); Information Ratio worsened from -0.20 to
  -0.69; hit rate fell from 50.0% to 43.3%. CAGR fell from 12.6% to 9.6%.
  Max drawdown and cost drag were essentially unchanged between the two
  periods, so this is a decay in the signal's edge itself, not a risk-
  control story. Consistent with (and extending) Day 7's flagged
  2022-onward regime shift and Day 9's declining sub-period Sharpes.
  Reported as-is, per the plan's "report it whatever it shows."
- Regime study with economic reasoning, not just charts:
  - COVID (Feb-Apr 2020): value crashed hardest in March (-29.2%, vs.
    -14.4%/-12.1%/-17.7% for momentum/quality/low-vol) -- its tilt toward
    cyclical, levered "old economy" names that the pandemic hit hardest.
    Value also rebounded hardest in April (+17.3%), while momentum's
    rebound was smallest (+11.9%) -- the long-only signature of the
    academically-documented momentum crash (its 12-1-month lookback was
    still built on pre-crash winners, exactly the names that lagged the
    bounce in the hardest-hit, fastest-recovering stocks).
  - 2022 rate shock (full-year totals): quality -20.9% (worse than SPY's
    -18.2%), momentum -10.7%, low-vol -8.9%, value -7.1% (best). Ties
    directly to Day 8's finding that our Quality factor is statistically
    close to the academic profitability factor (RMW) -- which in 2022's
    rapid Fed hiking cycle meant exposure to richly-valued, longer-
    duration cash flows that got hit hardest by rising discount rates.
    Value benefited from the rotation away from those names plus 2022's
    energy windfall.
- Value/momentum correlation check -- a genuine, slightly counterintuitive
  finding: their raw signals are mildly negatively correlated (-0.12, Day
  5), but the realized RETURNS of their resulting portfolios are strongly
  POSITIVELY correlated (0.81), because both remain long-only equity books
  dominated by the same market beta (~0.9-1.0 each). Score-level
  diversification doesn't automatically become return-level
  diversification. Composite volatility (4.04%) is still modestly below
  the simple average of the four factors' volatilities (4.58%), so there
  is some benefit, just far smaller than Day 5's score correlation alone
  would suggest -- and it isn't driven by value/momentum specifically
  (composite correlates most with momentum alone, 0.95).
- Compared all four single-factor portfolios against their real ETF
  counterparts (VLUE/MTUM/QUAL/USMV, 2013/2011 inception): correlations
  0.92-0.96 across the board, strong validation that the factor
  construction captures the right exposure. But every one of our
  factors visibly lags its ETF, with the gap widening from ~2021 onward
  -- the same window where everything else in this project shows decay.
  High correlation + widening gap reads as "right exposure, less
  efficient execution" (narrower universe, simpler optimizer, S&P-500-
  only coverage) rather than a flawed premise.
- Wrote a full Discussion section (notebooks/09_holdout_and_regimes.ipynb)
  synthesizing all of the above. Bottom line: the strategy doesn't look
  deployable as-is, but the project demonstrates a complete, correctly
  point-in-time factor research pipeline with no look-ahead bias, honest
  cost accounting, proper in-sample/holdout separation, and a willingness
  to report a negative result plainly. Day 11 complete.

## Day 12 — [12/15/2026]

- The dashboard can't call any API at runtime (per the plan), which rules
  out reading the full daily prices.parquet (~100MB, gitignored as "bulk
  raw data" per the plan's own data-licensing guidance). Added
  scripts/export_app_data.py to derive a small, committed bundle
  (app_data/: factor_scores, market_cap, membership, and a monthly
  return matrix instead of daily prices, plus spy/rf monthly series) --
  ~6.3MB total, all small derived files, no raw bulk data.
- Built app.py (Streamlit): sidebar sliders for the four factor weights
  (custom-weighted composite, built fresh from value/momentum/quality/
  low_vol sub-scores -- missing a sub-score still propagates to NaN,
  matching factors.py's original composite definition rather than
  silently treating it as zero), cost per trade, number of holdings
  (an actual stock count, not a percentage -- different from Day 9's
  top-X% framing, to match the plan's "holdings count" wording), and a
  date range. Backtest always runs over the full 2010-2025 history
  first, then results are sliced to the selected date range for display
  -- same reasoning as Day 9's sub-period analysis, so turnover at the
  start of a narrowed window isn't artificially inflated.
- Bug found via manual spot-check (comparing the dashboard's tearsheet
  against known Day 9-11 numbers for the same equal-weighted composite):
  Sharpe/Sortino/Calmar/Beta/Information Ratio displayed as percentages
  (e.g. "73.31%" for a Sharpe of 0.73) because the display formatting
  used a magnitude heuristic (`abs(x) < 10`) instead of checking which
  metric it actually was. Fixed by formatting explicitly per metric name
  instead of by value size. The underlying numbers were correct the
  whole time -- this was a display-only bug, caught precisely because
  the known-good numbers from six prior days of work gave something
  concrete to sanity-check against.
- Deployment detour worth logging: searching GitHub Marketplace directly
  for "streamlit" surfaced an unrelated, misleadingly-named listing
  ("Crisis-Alpha-AI-Portfolio-Allocator" under a "Deploy to Streamlit"
  title) instead of the real app. Avoided installing it. The correct,
  safe path was to let share.streamlit.io's own "Continue with GitHub"
  sign-in trigger the authorization redirect -- confirmed legitimate by
  the "Streamlit by Streamlit" publisher name and the redirect target
  (https://share.streamlit.io) shown on GitHub's own consent screen.
  Lesson: for connecting any third-party service to a GitHub repo,
  initiate from the service's own site and let it redirect to GitHub,
  rather than searching GitHub's Marketplace independently and picking
  a result by name.
- Deployed to Streamlit Community Cloud. Public URL confirmed working on
  both laptop and phone. Day 12 complete.
 
## Day 13 — [12/17/2026]

- Added a GitHub Actions CI workflow (`.github/workflows/tests.yml`,
  runs `pytest` on every push/PR to main) and fixed `config.yaml`,
  which still said `rebalance: monthly` despite Day 9/11 validating
  quarterly as the better setting.
- Built a single reproducible entry point, `src/factorlab/run.py`
  (`python -m factorlab.run --config config.yaml`), driven entirely by
  config.yaml. Deliberately scoped to assume the raw processed parquet
  files already exist: checked `factors.py`'s loaders directly, and
  only `load_sector_map` has a live-fetch fallback, so reproducing
  Days 1-3's raw data acquisition from scratch was out of scope for a
  polish day; documented in the README instead.
- Hit `ModuleNotFoundError: No module named 'factorlab'` running the
  new entry point -- `factorlab` was never installed as an actual
  package, only reachable via notebook `sys.path` hacks and pytest's
  own `pythonpath` setting. Fixed properly with `pyproject.toml` (src
  layout) + `pip install -e .`, rather than a fragile PYTHONPATH
  workaround -- permanently fixes imports everywhere, not just for
  this command.
- First full pipeline run succeeded end-to-end: CAGR 11.68%, Sharpe
  0.76, Max Drawdown -22.04%, Information Ratio -0.34 (full
  2010-2025 sample, final spec). Recomputing the same tearsheet split
  by in-sample/holdout and gross/net confirmed Day 11's numbers
  exactly (in-sample Sharpe 0.89 -> holdout 0.49) and added the
  missing gross-side comparison: gross-net gap is small in both
  periods (~0.4-0.5pp CAGR), confirming costs aren't what separates
  this strategy from the benchmark -- the signal itself decayed.
- Built the one-page PDF tearsheet (`scripts/make_tearsheet_pdf.py` ->
  `reports/tearsheet.pdf`): stats table, growth-of-$1, drawdown, and
  three takeaways written directly from the computed stats so they
  can't drift out of sync with the numbers. Also built
  `scripts/make_readme_chart.py` for a standalone log-scale
  growth-of-$1 PNG to embed in the README.
- Wrote `REPORT.md`, the full investment-committee-memo write-up
  (executive summary through a recommendation), synthesized entirely
  from this DEVLOG plus the in-sample/holdout/gross/net numbers above
  -- no new analysis. Bottom line: wouldn't recommend allocating
  capital to this strategy as-is (negative IR in both periods,
  insignificant alpha after FF5+momentum controls, decaying edge), but
  the project demonstrates a complete, honestly-reported, point-in-time
  research pipeline.
- Rewrote `README.md` in the plan's prescribed order: headline result,
  growth chart + badges (tests/dashboard/report/tearsheet), headline
  stats table, methodology bullets, reproduction steps (one-time data
  notebooks + three commands), repo structure, limitations, dashboard
  link.
- Deleted two empty, never-used stub files left over from Day 1's
  planned layout (`src/factorlab/data.py`, `src/factorlab/plots.py` --
  0 lines each; data loading and plotting both ended up living
  elsewhere).
- Added type hints to every public function across `factors.py` (12),
  `portfolio.py` (5), `backtest.py` (2), and `analytics.py` (1) --
  pure annotations, no logic changes. Ran `ruff format` + `ruff check
  --fix --unsafe-fixes` across `src/`, `tests/`, and `scripts/`;
  reviewed every suggested diff before accepting (import sorting,
  `dict()` -> `{}` literals, wrapping concatenated f-strings in
  parens -- none changed behavior). Left one intentional broad
  `except Exception: continue` in `get_split_factors` with an
  explicit `# noqa` comment explaining why, rather than narrowing it
  or silencing it without explanation.
- All 3 pytest tests still pass after every change. Day 13 complete:
  someone cloning the repo can now reproduce the full result from the
  README alone.
  
## Day 14 — [12/17/2026]

- Cloned the repo fresh into a sibling folder, set up a brand-new venv,
  and ran the Day 1-3 data notebooks with "Run All" (not cell-by-cell
  by hand) to genuinely test "reproduce from the README alone."
- Caught a real latent bug this way: `02_fundamentals_pit.ipynb`'s
  CIK-mapping cell used the variable `mapped` before the line that
  defined it, further down the same cell. Only ever worked originally
  because cells were run out of order by hand on Day 3, leaving
  `mapped` already in memory -- a clean top-to-bottom "Run All" was
  what finally exposed it. Fixed the ordering, and removed a harmless
  duplicated save/print block left in the same cell.
- Re-ran the fixed notebook, then `python -m factorlab.run --config
  config.yaml` and `pytest`, in the fresh clone. Results matched the
  original run almost exactly (CAGR 11.77% vs. 11.68%, Sharpe 0.77 vs.
  0.76, Max Drawdown -22.04% identical) -- the small drift reflects a
  day of new live data, not a reproducibility problem. All 3 tests
  passed. Confirms Day 13's "done when" criterion for real: a fresh
  clone, following only the README, reproduces the project end to end.