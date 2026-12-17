"""Portfolio construction: quintile ranking and weight schemes
(equal-weighted / cap-weighted, long-only top quintile and
long-short Q5-Q1) built from a panel of factor scores."""

import pandas as pd


def assign_quintiles(df: pd.DataFrame, factor_col: str) -> pd.DataFrame:
    """Rank stocks into quintiles (1=lowest, 5=highest) by factor_col,
    separately within each month. Stocks with a missing score get a
    missing quintile and are excluded from ranking that month."""
    out = df.copy()
    out["quintile"] = out.groupby("date")[factor_col].transform(
        lambda x: pd.qcut(x, 5, labels=False, duplicates="drop") + 1
    )
    return out


def build_weights(
    ranked_df: pd.DataFrame, weighting: str = "equal"
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Given a frame with a 'quintile' column, return (long_only, long_short)
    weight tables: one row per (date, ticker), with a 'weight' column.
    long_only holds quintile 5 only, weights summing to 1 each month.
    long_short holds quintile 5 (positive) and quintile 1 (negative),
    weights summing to +1 and -1 respectively (dollar-neutral)."""
    df = ranked_df.dropna(subset=["quintile"]).copy()
    df["quintile"] = df["quintile"].astype(int)

    def _weight_within(group_df):
        if weighting == "equal":
            return pd.Series(1.0 / len(group_df), index=group_df.index)
        cap = group_df["market_cap"]
        return cap / cap.sum()

    top = df[df["quintile"] == 5].copy()
    top["weight"] = top.groupby("date", group_keys=False).apply(_weight_within)
    long_only = top[["date", "ticker", "weight"]]

    bottom = df[df["quintile"] == 1].copy()
    bottom["weight"] = -bottom.groupby("date", group_keys=False).apply(_weight_within)
    long_short = pd.concat(
        [top[["date", "ticker", "weight"]], bottom[["date", "ticker", "weight"]]]
    )

    return long_only, long_short


def pivot_weights(
    weight_df: pd.DataFrame, tickers: list[str], month_ends: pd.DatetimeIndex
) -> pd.DataFrame:
    """Reshape a long (date, ticker, weight) table into a wide date x
    ticker matrix aligned to the full universe, filling non-holdings
    with 0 (required for the backtest engine's turnover math)."""
    wide = weight_df.pivot(index="date", columns="ticker", values="weight")
    return wide.reindex(index=month_ends, columns=tickers).fillna(0)


def build_top_fraction_weights(
    df: pd.DataFrame, factor_col: str, pct: float = 0.2, weighting: str = "equal"
) -> pd.DataFrame:
    """Like build_weights, but selects the top pct of available stocks by
    factor_col each month (continuous threshold) instead of a fixed
    quintile -- needed for the "top 10%/20%/30%" sensitivity grid, since
    20% is the only cutoff a quintile split can express."""
    out = df.dropna(subset=[factor_col]).copy()
    out["rank_pct"] = out.groupby("date")[factor_col].rank(pct=True, ascending=True)
    selected = out[out["rank_pct"] > 1 - pct].copy()

    def _weight_within(group_df):
        if weighting == "equal":
            return pd.Series(1.0 / len(group_df), index=group_df.index)
        cap = group_df["market_cap"]
        return cap / cap.sum()

    selected["weight"] = selected.groupby("date", group_keys=False).apply(
        _weight_within
    )
    return selected[["date", "ticker", "weight"]]


def apply_rebalance_frequency(
    wide_weights: pd.DataFrame, freq_months: int = 1
) -> pd.DataFrame:
    """Hold the target weights from every freq_months-th rebalance date
    constant until the next one, instead of re-targeting every month.
    Turnover between rebalances is then naturally zero, since
    compute_turnover compares against an unchanged target."""
    if freq_months == 1:
        return wide_weights
    rebalance_dates = wide_weights.index[::freq_months]
    return wide_weights.loc[rebalance_dates].reindex(wide_weights.index).ffill()
