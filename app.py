import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent / "src"))

import numpy as np
import pandas as pd
import streamlit as st
import matplotlib.pyplot as plt

from factorlab.portfolio import pivot_weights
from factorlab.backtest import run_backtest
from factorlab.analytics import tearsheet

APP_DATA_DIR = Path(__file__).resolve().parent / "app_data"

st.set_page_config(page_title="Multi-Factor Backtest Explorer", layout="wide")


@st.cache_data
def load_data():
    membership = pd.read_parquet(APP_DATA_DIR / "membership.parquet")
    scores = pd.read_parquet(APP_DATA_DIR / "factor_scores.parquet")
    market_cap_long = pd.read_parquet(APP_DATA_DIR / "market_cap.parquet")
    monthly_return = pd.read_parquet(APP_DATA_DIR / "monthly_return.parquet")
    spy_return = pd.read_parquet(APP_DATA_DIR / "spy_return.parquet")["spy_return"]
    rf_monthly = pd.read_parquet(APP_DATA_DIR / "rf_monthly.parquet")["rf"]

    universe = membership.merge(scores, on=["date", "ticker"], how="left")
    universe = universe.merge(market_cap_long, on=["date", "ticker"], how="left")
    tickers = sorted(membership["ticker"].unique())
    month_ends = pd.to_datetime(sorted(scores["date"].unique()))
    return universe, monthly_return, spy_return, rf_monthly, tickers, month_ends


def select_top_n(df, score_col, n):
    out = df.dropna(subset=[score_col]).copy()
    out["rank"] = out.groupby("date")[score_col].rank(ascending=False, method="first")
    selected = out[out["rank"] <= n].copy()
    selected["weight"] = 1.0 / selected.groupby("date")["ticker"].transform("count")
    return selected[["date", "ticker", "weight"]]


universe, monthly_return, spy_return, rf_monthly, tickers, month_ends = load_data()

st.title("Multi-Factor Backtest Explorer")
st.caption("Point-in-time S&P 500 factor strategy, 2010-2025. All data precomputed -- no live API calls.")

st.sidebar.header("Strategy Settings")

st.sidebar.subheader("Factor weights")
w_value = st.sidebar.slider("Value", 0.0, 1.0, 0.25, 0.05)
w_momentum = st.sidebar.slider("Momentum", 0.0, 1.0, 0.25, 0.05)
w_quality = st.sidebar.slider("Quality", 0.0, 1.0, 0.25, 0.05)
w_lowvol = st.sidebar.slider("Low Volatility", 0.0, 1.0, 0.25, 0.05)

cost_bps = st.sidebar.slider("Cost per trade (bps, one-way)", 0, 50, 10, 1)
n_holdings = st.sidebar.slider("Number of holdings", 10, 100, 40, 5)

date_range = st.sidebar.slider(
    "Date range",
    min_value=month_ends.min().to_pydatetime(),
    max_value=month_ends.max().to_pydatetime(),
    value=(month_ends.min().to_pydatetime(), month_ends.max().to_pydatetime()),
    format="YYYY-MM",
)

weight_sum = w_value + w_momentum + w_quality + w_lowvol
if weight_sum == 0:
    st.sidebar.error("At least one factor weight must be greater than 0.")
    st.stop()

universe = universe.copy()
universe["custom_score"] = (
    w_value * universe["value"]
    + w_momentum * universe["momentum"]
    + w_quality * universe["quality"]
    + w_lowvol * universe["low_vol"]
) / weight_sum

weights_long = select_top_n(universe, "custom_score", n_holdings)
weights_wide = pivot_weights(weights_long, tickers, month_ends)
result = run_backtest(weights_wide, monthly_return, cost_bps=cost_bps)

start, end = pd.Timestamp(date_range[0]), pd.Timestamp(date_range[1])
mask = (result.index >= start) & (result.index <= end)

stats = tearsheet(
    result.loc[mask, "net_return"], spy_return.loc[mask], rf_monthly.loc[mask],
    turnover=result.loc[mask, "turnover"], gross_returns=result.loc[mask, "gross_return"],
)

col1, col2 = st.columns([1, 2])

with col1:
    st.subheader("Tearsheet")
    percent_metrics = {
        "CAGR", "Annualized Volatility", "Max Drawdown", "Tracking Error",
        "Hit Rate", "Avg Monthly Turnover", "Annual Cost Drag",
    }
    formatted = pd.Series({
        name: (f"{val:.2%}" if name in percent_metrics else f"{val:.2f}")
        for name, val in stats.items()
    }, name="Value")
    st.dataframe(formatted.to_frame())
with col2:
    wealth = (1 + result.loc[mask, "net_return"].fillna(0)).cumprod()
    spy_wealth = (1 + spy_return.loc[mask].fillna(0)).cumprod()

    fig1, ax1 = plt.subplots(figsize=(8, 3))
    wealth.plot(ax=ax1, label="Strategy")
    spy_wealth.plot(ax=ax1, label="SPY")
    ax1.set_title("Growth of $1")
    ax1.legend()
    st.pyplot(fig1)

    drawdown = wealth / wealth.cummax() - 1
    fig2, ax2 = plt.subplots(figsize=(8, 2.5))
    drawdown.plot(ax=ax2, color="firebrick")
    ax2.set_title("Drawdown")
    ax2.fill_between(drawdown.index, drawdown.values, 0, color="firebrick", alpha=0.3)
    st.pyplot(fig2)