"""Performance analytics: the tearsheet function and its component
statistics (CAGR, Sharpe, drawdown, benchmark-relative metrics, and
cost/turnover drag)."""

import numpy as np
import pandas as pd


def tearsheet(
    returns: pd.Series,
    benchmark: pd.Series,
    rf: pd.Series,
    turnover: pd.Series | None = None,
    gross_returns: pd.Series | None = None,
) -> pd.Series:
    """One-call performance summary for a monthly return series.

    returns, benchmark, rf: monthly series aligned to the same
    month-end dates. turnover and gross_returns are optional -- when
    given, the turnover and cost-drag stats are included; otherwise
    they're left out of the result.
    """
    n_months = returns.count()
    total_return = (1 + returns).prod() - 1
    cagr = (1 + total_return) ** (12 / n_months) - 1
    ann_vol = returns.std() * np.sqrt(12)

    excess_return = returns - rf
    sharpe = excess_return.mean() / excess_return.std() * np.sqrt(12)

    downside = excess_return[excess_return < 0]
    sortino = excess_return.mean() / downside.std() * np.sqrt(12)

    wealth = (1 + returns.fillna(0)).cumprod()
    drawdown = wealth / wealth.cummax() - 1
    max_drawdown = drawdown.min()

    calmar = cagr / abs(max_drawdown)

    active_return = returns - benchmark
    beta = returns.cov(benchmark) / benchmark.var()
    tracking_error = active_return.std() * np.sqrt(12)
    information_ratio = active_return.mean() / active_return.std() * np.sqrt(12)
    hit_rate = (returns > benchmark).mean()

    stats = {
        "CAGR": cagr,
        "Annualized Volatility": ann_vol,
        "Sharpe": sharpe,
        "Sortino": sortino,
        "Max Drawdown": max_drawdown,
        "Calmar": calmar,
        "Beta": beta,
        "Tracking Error": tracking_error,
        "Information Ratio": information_ratio,
        "Hit Rate": hit_rate,
    }

    if turnover is not None:
        stats["Avg Monthly Turnover"] = turnover.mean()
    if turnover is not None and gross_returns is not None:
        stats["Annual Cost Drag"] = (gross_returns - returns).mean() * 12

    return pd.Series(stats)
