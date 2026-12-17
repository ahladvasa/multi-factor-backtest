"""Factor construction: value, momentum, quality, low-volatility, and composite scores."""

from io import StringIO
from pathlib import Path

import numpy as np
import pandas as pd
import requests
import yfinance as yf

DATA_DIR = Path(__file__).resolve().parents[2] / "data"


def load_membership() -> pd.DataFrame:
    return pd.read_parquet(DATA_DIR / "processed" / "membership.parquet")


def load_prices() -> pd.DataFrame:
    return pd.read_parquet(DATA_DIR / "processed" / "prices.parquet")


def load_fundamentals() -> pd.DataFrame:
    return pd.read_parquet(DATA_DIR / "processed" / "fundamentals_pit.parquet")


def load_sector_map() -> pd.DataFrame:
    path = DATA_DIR / "processed" / "sector_map.parquet"
    if path.exists():
        return pd.read_parquet(path)
    headers = {"User-Agent": "Mozilla/5.0 (research project)"}
    url = "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies"
    resp = requests.get(url, headers=headers)
    resp.raise_for_status()
    sp500_table = pd.read_html(StringIO(resp.text))[0]
    sector_map = sp500_table[["Symbol", "GICS Sector"]].rename(
        columns={"Symbol": "ticker", "GICS Sector": "sector"}
    )
    sector_map["ticker"] = sector_map["ticker"].str.replace(".", "-", regex=False)
    sector_map.to_parquet(path, index=False)
    return sector_map


def pivot_metric(df: pd.DataFrame, col: str) -> pd.DataFrame:
    return df.pivot(index="date", columns="ticker", values=col)


def get_month_end_values(
    series_df: pd.DataFrame, month_ends: pd.DatetimeIndex
) -> pd.DataFrame:
    """Align a daily-indexed wide DataFrame onto month-ends, using only the
    last known value at or before each month-end (point-in-time, no
    look-ahead)."""
    all_dates = series_df.index.union(month_ends).sort_values()
    return series_df.reindex(all_dates).ffill().reindex(month_ends)


def get_split_factors(
    tickers: list[str], month_ends: pd.DatetimeIndex, columns: pd.Index
) -> pd.DataFrame:
    """For each ticker/month-end, the cumulative product of every stock-split
    ratio that occurs AFTER that date -- the retroactive adjustment Yahoo's
    close prices already bake in. Used to scale SEC shares-outstanding onto
    the same adjusted basis as the price series, so market cap = price x
    shares comes out correct for companies that split during the window.
    """
    records = []
    for t in tickers:
        try:
            s = yf.Ticker(t).splits
        except Exception:  # noqa: BLE001, S112 -- any failure here means "skip this ticker," not a bug to narrow
            continue
        if s is None or s.empty:
            continue
        for date, ratio in s.items():
            records.append({"ticker": t, "date": date, "ratio": ratio})

    factor_matrix = pd.DataFrame(1.0, index=month_ends, columns=columns)
    splits_df = pd.DataFrame(records)
    if splits_df.empty:
        return factor_matrix

    splits_df["date"] = pd.to_datetime(splits_df["date"]).dt.tz_localize(None)
    for ticker, grp in splits_df.groupby("ticker"):
        if ticker not in factor_matrix.columns:
            continue
        grp = grp.sort_values("date")
        total = grp["ratio"].prod()
        cum_before = grp["ratio"].cumprod().values
        split_dates = grp["date"].values
        idx = np.searchsorted(split_dates, month_ends.values, side="right") - 1
        factor_matrix[ticker] = np.where(idx < 0, total, total / cum_before[idx])
    return factor_matrix


def process_signal(
    df: pd.DataFrame,
    sector_lookup: pd.Series,
    lower: float = 0.01,
    upper: float = 0.99,
) -> pd.DataFrame:
    """Winsorize at [lower, upper], z-score across stocks each month, then
    subtract the sector mean (sector-neutral). Applied identically to every
    raw factor signal, per the project plan."""
    out = df.copy()
    for date in out.index:
        row = out.loc[date].dropna()
        if row.empty:
            continue
        lo, hi = row.quantile([lower, upper])
        winsorized = row.clip(lo, hi)
        z = (winsorized - winsorized.mean()) / winsorized.std()
        sectors = sector_lookup.reindex(z.index)
        sector_means = z.groupby(sectors, dropna=False).transform("mean")
        out.loc[date, z.index] = z - sector_means
    return out


def _to_long(df: pd.DataFrame, name: str) -> pd.DataFrame:
    out = df.stack().rename(name).reset_index()
    out.columns = ["date", "ticker", name]
    return out


def compute_market_cap(
    fundamentals_pit: pd.DataFrame,
    monthly_close: pd.DataFrame,
    tickers: list[str],
    month_ends: pd.DatetimeIndex,
) -> pd.DataFrame:
    """Split-adjusted market cap = split-adjusted SharesOutstanding x
    month-end close. See get_split_factors for why shares need
    adjusting to match Yahoo's always-split-adjusted close prices."""
    shares = pivot_metric(fundamentals_pit, "SharesOutstanding").reindex(
        columns=tickers
    )
    # A handful of SEC filings report impossible share counts (likely an
    # XBRL unit/tag error on that specific filing) -- e.g. CB showing
    # 3.4e14 shares against a real count near 3e8. No real company has
    # ever had >100B shares outstanding, so treat anything beyond that
    # (and any non-positive value) as missing rather than a real figure.
    shares = shares.where((shares > 0) & (shares < 1e11))
    factor_matrix = get_split_factors(tickers, month_ends, shares.columns)
    adjusted_shares = shares * factor_matrix
    market_cap = adjusted_shares * monthly_close
    # A second, smaller cluster of bad filings (e.g. PKG, off by ~1000x --
    # a units/scale error) survives the shares-only filter since their raw
    # share count is still under 1e11. Caught instead by a market-cap
    # ceiling: no S&P 500 constituent exceeded ~$5T in 2010-2025 (NVDA's
    # real peak, ~$4.9T, is the highest actual value in this dataset) --
    # PKG's corrupted rows show $10T-$17T, several times higher.
    return market_cap.where(market_cap < 6e12)


def compute_factor_scores(
    membership: pd.DataFrame,
    prices: pd.DataFrame,
    fundamentals_pit: pd.DataFrame,
    sector_map: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Build the value, momentum, quality, low-volatility, and composite
    factor scores panel. Every score at month-end t uses only data dated
    on or before t (point-in-time, no look-ahead)."""
    month_ends = pd.to_datetime(sorted(membership["date"].unique()))
    tickers = sorted(membership["ticker"].unique())
    sector_lookup = sector_map.set_index("ticker")["sector"]

    close = prices.xs("Close", axis=1, level="Price")
    monthly_close = get_month_end_values(close, month_ends)

    momentum_raw = monthly_close.shift(1) / monthly_close.shift(12) - 1

    daily_ret = close.pct_change()
    vol_252 = daily_ret.rolling(252).std()
    monthly_vol = get_month_end_values(vol_252, month_ends)
    low_vol_raw = -1 * monthly_vol

    stockholders_equity = pivot_metric(fundamentals_pit, "StockholdersEquity").reindex(
        columns=tickers
    )
    net_income = pivot_metric(fundamentals_pit, "NetIncomeLoss").reindex(
        columns=tickers
    )
    assets = pivot_metric(fundamentals_pit, "Assets").reindex(columns=tickers)
    liabilities = pivot_metric(fundamentals_pit, "Liabilities").reindex(columns=tickers)
    gross_profit = pivot_metric(fundamentals_pit, "GrossProfit").reindex(
        columns=tickers
    )
    operating_cash_flow = pivot_metric(fundamentals_pit, "OperatingCashFlow").reindex(
        columns=tickers
    )

    market_cap = compute_market_cap(
        fundamentals_pit, monthly_close, tickers, month_ends
    )

    book_to_market = stockholders_equity / market_cap
    earnings_yield = net_income / market_cap
    gross_profit_to_assets = gross_profit / assets
    roe = net_income / stockholders_equity
    accruals = (net_income - operating_cash_flow) / assets
    leverage = liabilities / assets

    value_score = (
        process_signal(book_to_market, sector_lookup)
        + process_signal(earnings_yield, sector_lookup)
    ) / 2
    quality_score = (
        process_signal(gross_profit_to_assets, sector_lookup)
        + process_signal(roe, sector_lookup)
        + process_signal(-accruals, sector_lookup)
        + process_signal(-leverage, sector_lookup)
    ) / 4
    momentum_score = process_signal(momentum_raw, sector_lookup)
    lowvol_score = process_signal(low_vol_raw, sector_lookup)

    composite = (value_score + momentum_score + quality_score + lowvol_score) / 4

    panel = _to_long(value_score, "value")
    for df, name in [
        (momentum_score, "momentum"),
        (quality_score, "quality"),
        (lowvol_score, "low_vol"),
        (composite, "composite"),
    ]:
        panel = panel.merge(_to_long(df, name), on=["date", "ticker"])
    return panel, market_cap


def main() -> None:
    membership = load_membership()
    prices = load_prices()
    fundamentals_pit = load_fundamentals()
    sector_map = load_sector_map()

    scores, market_cap = compute_factor_scores(
        membership, prices, fundamentals_pit, sector_map
    )

    scores_path = DATA_DIR / "processed" / "factor_scores.parquet"
    scores.to_parquet(scores_path, index=False)
    print(f"Saved {scores.shape} to {scores_path}")

    market_cap_long = market_cap.stack().rename("market_cap").reset_index()
    market_cap_long.columns = ["date", "ticker", "market_cap"]
    market_cap_path = DATA_DIR / "processed" / "market_cap.parquet"
    market_cap_long.to_parquet(market_cap_path, index=False)
    print(f"Saved {market_cap_long.shape} to {market_cap_path}")


if __name__ == "__main__":
    main()
