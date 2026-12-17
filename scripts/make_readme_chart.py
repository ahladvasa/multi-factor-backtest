"""Generates the growth-of-$1 chart (log scale) embedded in the README.

Usage: python scripts/make_readme_chart.py
"""

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

from factorlab.factors import DATA_DIR, get_month_end_values

REPORTS_DIR = Path(__file__).resolve().parents[1] / "reports"


def main():
    result = pd.read_parquet(DATA_DIR / "processed" / "final_backtest_results.parquet")
    month_ends = result.index

    spy = pd.read_parquet(DATA_DIR / "processed" / "spy.parquet")
    spy_close = spy["Close"]["SPY"]
    spy_monthly_close = get_month_end_values(spy_close.to_frame("SPY"), month_ends)
    spy_return = spy_monthly_close["SPY"].pct_change()

    strategy_growth = (1 + result["net_return"].fillna(0)).cumprod()
    spy_growth = (1 + spy_return.fillna(0)).cumprod()

    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.plot(
        strategy_growth.index,
        strategy_growth.values,
        label="Composite strategy (net)",
        linewidth=1.5,
    )
    ax.plot(
        spy_growth.index, spy_growth.values, label="SPY", linewidth=1.5, linestyle="--"
    )
    ax.set_yscale("log")
    ax.set_title("Growth of $1, 2010-2025 (log scale)")
    ax.legend()
    ax.grid(alpha=0.3, which="both")

    out_path = REPORTS_DIR / "growth_of_1.png"
    fig.savefig(out_path, dpi=150, bbox_inches="tight")
    print(f"Saved {out_path}")


if __name__ == "__main__":
    main()
