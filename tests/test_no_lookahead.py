"""Look-ahead-bias test: a score at month-end t must not change if data
dated strictly after t is altered."""

import numpy as np
import pandas as pd

from factorlab import factors as factors_module
from factorlab.factors import compute_factor_scores, get_month_end_values


def test_get_month_end_values_ignores_future_data():
    daily_index = pd.date_range("2020-01-01", "2020-02-05", freq="D")
    daily = pd.DataFrame({"X": range(len(daily_index))}, index=daily_index)
    month_ends = pd.to_datetime(["2020-01-31"])

    before = get_month_end_values(daily, month_ends).loc["2020-01-31", "X"]

    daily.loc["2020-02-01":, "X"] = 999999.0
    after = get_month_end_values(daily, month_ends).loc["2020-01-31", "X"]

    assert before == after


def _build_synthetic_inputs():
    tickers = ["TICK1", "TICK2"]
    daily_index = pd.bdate_range("2010-01-01", "2012-06-30")
    rng = np.random.default_rng(0)

    price_data = {}
    for ticker in tickers:
        walk = 100 + rng.normal(0, 1, size=len(daily_index)).cumsum()
        price_data[(ticker, "Close")] = walk
    prices = pd.DataFrame(price_data, index=daily_index)
    prices.columns = pd.MultiIndex.from_tuples(
        prices.columns, names=["Ticker", "Price"]
    )

    month_ends = pd.date_range("2010-01-31", "2012-06-30", freq="ME")
    membership = pd.DataFrame(
        [(date, ticker) for date in month_ends for ticker in tickers],
        columns=["date", "ticker"],
    )

    fundamentals_rows = []
    base_values = {
        "TICK1": {
            "SharesOutstanding": 1_000_000.0,
            "StockholdersEquity": 5_000_000.0,
            "NetIncomeLoss": 500_000.0,
            "Assets": 10_000_000.0,
            "Liabilities": 5_000_000.0,
            "GrossProfit": 2_000_000.0,
            "OperatingCashFlow": 600_000.0,
        },
        "TICK2": {
            "SharesOutstanding": 2_000_000.0,
            "StockholdersEquity": 8_000_000.0,
            "NetIncomeLoss": 300_000.0,
            "Assets": 15_000_000.0,
            "Liabilities": 9_000_000.0,
            "GrossProfit": 1_500_000.0,
            "OperatingCashFlow": 400_000.0,
        },
    }
    for date in month_ends:
        for ticker in tickers:
            row = {"date": date, "ticker": ticker}
            row.update(base_values[ticker])
            fundamentals_rows.append(row)
    fundamentals_pit = pd.DataFrame(fundamentals_rows)

    sector_map = pd.DataFrame({"ticker": tickers, "sector": ["Tech", "Tech"]})

    return membership, prices, fundamentals_pit, sector_map


def test_factor_scores_unaffected_by_future_data(monkeypatch):
    monkeypatch.setattr(
        factors_module,
        "get_split_factors",
        lambda tickers, month_ends, columns: pd.DataFrame(
            1.0, index=month_ends, columns=columns
        ),
    )

    membership, prices, fundamentals_pit, sector_map = _build_synthetic_inputs()
    cutoff = pd.Timestamp("2011-06-30")

    scores_before, _ = compute_factor_scores(
        membership, prices, fundamentals_pit, sector_map
    )

    perturbed_prices = prices.copy()
    perturbed_prices.loc[perturbed_prices.index > cutoff, :] = 999999.0

    perturbed_fundamentals = fundamentals_pit.copy()
    future_rows = perturbed_fundamentals["date"] > cutoff
    numeric_cols = perturbed_fundamentals.columns.difference(["date", "ticker"])
    perturbed_fundamentals.loc[future_rows, numeric_cols] = 999999.0

    scores_after, _ = compute_factor_scores(
        membership, perturbed_prices, perturbed_fundamentals, sector_map
    )

    before = (
        scores_before[scores_before["date"] <= cutoff]
        .sort_values(["date", "ticker"])
        .reset_index(drop=True)
    )
    after = (
        scores_after[scores_after["date"] <= cutoff]
        .sort_values(["date", "ticker"])
        .reset_index(drop=True)
    )

    pd.testing.assert_frame_equal(before, after)
    assert before.drop(columns=["date", "ticker"]).notna().any().any()
