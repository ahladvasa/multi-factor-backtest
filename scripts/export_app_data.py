"""Exports small, derived files needed by the Streamlit dashboard (app.py)
so it never calls an API or reads the full (bulky, gitignored) daily
prices.parquet at runtime. Re-run after any change to the data pipeline:
python scripts/export_app_data.py"""

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

import pandas as pd

from factorlab.factors import get_month_end_values

DATA_DIR = Path(__file__).resolve().parent.parent / "data" / "processed"
APP_DATA_DIR = Path(__file__).resolve().parent.parent / "app_data"
APP_DATA_DIR.mkdir(exist_ok=True)

membership = pd.read_parquet(DATA_DIR / "membership.parquet")
scores = pd.read_parquet(DATA_DIR / "factor_scores.parquet")
market_cap_long = pd.read_parquet(DATA_DIR / "market_cap.parquet")
prices = pd.read_parquet(DATA_DIR / "prices.parquet")
spy = pd.read_parquet(DATA_DIR / "spy.parquet")
rf = pd.read_parquet(DATA_DIR / "risk_free_rate.parquet")

month_ends = pd.to_datetime(sorted(scores["date"].unique()))
close = prices.xs("Close", axis=1, level="Price")
monthly_close = get_month_end_values(close, month_ends)
monthly_return = monthly_close.pct_change()

spy_close = spy["Close"]["SPY"]
spy_monthly_close = get_month_end_values(spy_close.to_frame("SPY"), month_ends)
spy_return = spy_monthly_close["SPY"].pct_change()

rf_monthly = rf["RF"].copy()
rf_monthly.index = rf_monthly.index + pd.offsets.MonthEnd(0)
rf_monthly = rf_monthly.reindex(month_ends)

membership.to_parquet(APP_DATA_DIR / "membership.parquet", index=False)
scores.to_parquet(APP_DATA_DIR / "factor_scores.parquet", index=False)
market_cap_long.to_parquet(APP_DATA_DIR / "market_cap.parquet", index=False)
monthly_return.to_parquet(APP_DATA_DIR / "monthly_return.parquet")
spy_return.to_frame("spy_return").to_parquet(APP_DATA_DIR / "spy_return.parquet")
rf_monthly.to_frame("rf").to_parquet(APP_DATA_DIR / "rf_monthly.parquet")

for f in sorted(APP_DATA_DIR.glob("*.parquet")):
    print(f.name, f"{f.stat().st_size / 1024:.1f} KB")
