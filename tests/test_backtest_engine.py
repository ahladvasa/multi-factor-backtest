"""Hand-computable toy backtest: verifies run_backtest's turnover, gross
and net return math against values worked out manually."""

import numpy as np
import pandas as pd

from factorlab.backtest import run_backtest


def test_toy_three_stock_backtest():
    toy_dates = pd.to_datetime(["2020-01-31", "2020-02-29", "2020-03-31"])
    weights = pd.DataFrame(
        {"X": [0.5, 0.5, 1.0], "Y": [0.5, 0.5, 0.0], "Z": [0.0, 0.0, 0.0]},
        index=toy_dates,
    )
    returns = pd.DataFrame(
        {
            "X": [np.nan, 0.10, 0.20],
            "Y": [np.nan, -0.10, 0.05],
            "Z": [np.nan, 0.00, 0.00],
        },
        index=toy_dates,
    )

    result = run_backtest(weights, returns, cost_bps=10)

    expected = pd.DataFrame(
        {
            "gross_return": [0.0, 0.0, 0.125],
            "net_return": [0.0, -0.001, 0.1249],
            "turnover": [0.5, 0.05, 0.466667],
        },
        index=toy_dates,
    )

    pd.testing.assert_frame_equal(result, expected, atol=1e-6)
