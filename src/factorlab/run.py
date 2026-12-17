"""Single reproducible entry point for the factor-construction and
backtest pipeline, driven entirely by config.yaml. Assumes the raw
processed inputs (membership, prices, fundamentals, sector map) already
exist in data/processed/ -- see README for how to produce them once.

Usage: python -m factorlab.run --config config.yaml
"""

import argparse

import pandas as pd
import yaml

from factorlab.analytics import tearsheet
from factorlab.backtest import run_backtest
from factorlab.factors import (
    DATA_DIR,
    compute_factor_scores,
    get_month_end_values,
    load_fundamentals,
    load_membership,
    load_prices,
    load_sector_map,
)
from factorlab.portfolio import (
    apply_rebalance_frequency,
    build_top_fraction_weights,
    pivot_weights,
)


def load_config(config_path: str) -> dict:
    with open(config_path) as f:
        return yaml.safe_load(f)


def run_pipeline(config: dict) -> pd.Series:
    membership = load_membership()
    prices = load_prices()
    fundamentals_pit = load_fundamentals()
    sector_map = load_sector_map()

    scores, market_cap = compute_factor_scores(
        membership, prices, fundamentals_pit, sector_map
    )

    market_cap_long = market_cap.stack().rename("market_cap").reset_index()
    market_cap_long.columns = ["date", "ticker", "market_cap"]

    close = prices.xs("Close", axis=1, level="Price")
    month_ends = pd.to_datetime(sorted(scores["date"].unique()))
    monthly_close = get_month_end_values(close, month_ends)
    monthly_return = monthly_close.pct_change()

    universe = membership.merge(scores, on=["date", "ticker"], how="left")
    universe = universe.merge(market_cap_long, on=["date", "ticker"], how="left")
    tickers = sorted(membership["ticker"].unique())

    freq_months = 3 if config["rebalance"] == "quarterly" else 1
    weights_long = build_top_fraction_weights(
        universe, "composite", pct=config["top_quantile"], weighting="equal"
    )
    weights_wide = pivot_weights(weights_long, tickers, month_ends)
    weights_wide = apply_rebalance_frequency(weights_wide, freq_months=freq_months)

    result = run_backtest(
        weights_wide, monthly_return, cost_bps=config["cost_bps_one_way"]
    )

    spy = pd.read_parquet(DATA_DIR / "processed" / "spy.parquet")
    rf = pd.read_parquet(DATA_DIR / "processed" / "risk_free_rate.parquet")
    spy_close = spy["Close"]["SPY"]
    spy_monthly_close = get_month_end_values(spy_close.to_frame("SPY"), month_ends)
    spy_return = spy_monthly_close["SPY"].pct_change()
    rf_monthly = rf["RF"].copy()
    rf_monthly.index = rf_monthly.index + pd.offsets.MonthEnd(0)
    rf_monthly = rf_monthly.reindex(month_ends)

    output_path = DATA_DIR / "processed" / "final_backtest_results.parquet"
    result.to_parquet(output_path)
    print(f"Saved {result.shape} to {output_path}\n")

    stats = tearsheet(
        result["net_return"],
        spy_return,
        rf_monthly,
        turnover=result["turnover"],
        gross_returns=result["gross_return"],
    )
    print(stats)
    return stats


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run the final multi-factor backtest pipeline."
    )
    parser.add_argument(
        "--config", default="config.yaml", help="Path to the YAML config file."
    )
    args = parser.parse_args()

    config = load_config(args.config)
    run_pipeline(config)


if __name__ == "__main__":
    main()
