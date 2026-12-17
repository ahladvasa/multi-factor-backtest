"""Backtest engine: turns target portfolio weights into gross and net
return series, accounting for turnover and transaction costs."""

import numpy as np
import pandas as pd


def compute_turnover(weights: pd.DataFrame, returns: pd.DataFrame) -> pd.Series:
    """Turnover at date t: how much of the portfolio had to be traded to
    move from the prior rebalance's DRIFTED weights to the new target
    weights at t. 'Drifted' means the prior weights grown by realized
    returns since the prior rebalance, then renormalized -- you don't
    rebalance daily, so weights drift with relative performance between
    rebalances."""
    prev_weights = weights.shift(1).fillna(0)
    grown = prev_weights * (1 + returns.fillna(0))
    grown_total = grown.sum(axis=1).replace(0, np.nan)
    drifted = grown.div(grown_total, axis=0).fillna(0)
    turnover = 0.5 * (weights - drifted).abs().sum(axis=1)
    return turnover


def run_backtest(
    weights: pd.DataFrame, returns: pd.DataFrame, cost_bps: float = 10
) -> pd.DataFrame:
    """weights: target weights decided at date t (one row per rebalance
    date). returns: ordinary period return realized ending at date t.
    Weights are shifted forward one period before being multiplied by
    returns, so date t's weights only ever affect the return realized
    at t+1 -- this is the explicit no-look-ahead shift the plan asks
    for."""
    held_weights = weights.shift(1)
    gross_return = (held_weights * returns).sum(axis=1)

    turnover = compute_turnover(weights, returns)
    cost_rate = cost_bps / 10000
    cost = turnover * 2 * cost_rate
    # Cost is incurred at the rebalance; it reduces the return of the
    # NEXT holding period, not the one that just ended.
    net_return = gross_return - cost.shift(1).fillna(0)

    return pd.DataFrame(
        {
            "gross_return": gross_return,
            "net_return": net_return,
            "turnover": turnover,
        }
    )
