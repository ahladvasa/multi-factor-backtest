"""Generates a one-page PDF tearsheet summarizing the final backtest:
headline stats, growth-of-$1 vs. SPY, drawdown, and three takeaways.

Usage: python scripts/make_tearsheet_pdf.py
"""

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import yaml

from factorlab.analytics import tearsheet
from factorlab.factors import DATA_DIR, get_month_end_values

REPORTS_DIR = Path(__file__).resolve().parents[1] / "reports"


def main():
    with open("config.yaml") as f:
        config = yaml.safe_load(f)

    result = pd.read_parquet(DATA_DIR / "processed" / "final_backtest_results.parquet")
    month_ends = result.index

    spy = pd.read_parquet(DATA_DIR / "processed" / "spy.parquet")
    rf = pd.read_parquet(DATA_DIR / "processed" / "risk_free_rate.parquet")
    spy_close = spy["Close"]["SPY"]
    spy_monthly_close = get_month_end_values(spy_close.to_frame("SPY"), month_ends)
    spy_return = spy_monthly_close["SPY"].pct_change()
    rf_monthly = rf["RF"].copy()
    rf_monthly.index = rf_monthly.index + pd.offsets.MonthEnd(0)
    rf_monthly = rf_monthly.reindex(month_ends)

    stats = tearsheet(
        result["net_return"],
        spy_return,
        rf_monthly,
        turnover=result["turnover"],
        gross_returns=result["gross_return"],
    )

    strategy_growth = (1 + result["net_return"].fillna(0)).cumprod()
    spy_growth = (1 + spy_return.fillna(0)).cumprod()
    drawdown = strategy_growth / strategy_growth.cummax() - 1

    fig = plt.figure(figsize=(8.5, 11))
    gs = fig.add_gridspec(4, 1, height_ratios=[1.3, 2, 1.3, 1.2], hspace=0.6)

    fig.suptitle(
        "Multi-Factor S&P 500 Strategy -- Tearsheet",
        fontsize=16,
        fontweight="bold",
        y=0.99,
    )
    fig.text(
        0.5,
        0.94,
        f"{config['start_date']} to {config['end_date']}  |  "
        f"Top {int(config['top_quantile'] * 100)}% composite, {config['rebalance']} rebalance, "
        f"{config['cost_bps_one_way']}bps one-way cost",
        ha="center",
        fontsize=9,
        color="gray",
    )
    fig.subplots_adjust(top=0.90)

    # Stats table
    ax_table = fig.add_subplot(gs[0])
    ax_table.axis("off")
    pct_metrics = {
        "CAGR",
        "Annualized Volatility",
        "Max Drawdown",
        "Tracking Error",
        "Hit Rate",
        "Avg Monthly Turnover",
        "Annual Cost Drag",
    }
    labels = list(stats.index)
    cell_text = []
    for i in range(0, len(labels), 4):
        row_labels = labels[i : i + 4]
        row_vals = [
            f"{stats[l]:.2%}" if l in pct_metrics else f"{stats[l]:.2f}"
            for l in row_labels
        ]
        cell_text.append(row_labels)
        cell_text.append(row_vals)
    table = ax_table.table(cellText=cell_text, loc="center", cellLoc="center")
    table.auto_set_font_size(False)
    table.set_fontsize(9)
    table.scale(1, 1.6)
    for (r, _c), cell in table.get_celld().items():
        if r % 2 == 0:
            cell.set_text_props(fontweight="bold")
            cell.set_facecolor("#f0f0f0")

    # Growth of $1
    ax_growth = fig.add_subplot(gs[1])
    ax_growth.plot(
        strategy_growth.index,
        strategy_growth.values,
        label="Strategy (net)",
        linewidth=1.5,
    )
    ax_growth.plot(
        spy_growth.index, spy_growth.values, label="SPY", linewidth=1.5, linestyle="--"
    )
    ax_growth.set_title("Growth of $1", fontsize=11)
    ax_growth.legend(fontsize=8)
    ax_growth.grid(alpha=0.3)

    # Drawdown
    ax_dd = fig.add_subplot(gs[2])
    ax_dd.fill_between(drawdown.index, drawdown.values, 0, color="firebrick", alpha=0.5)
    ax_dd.set_title("Drawdown", fontsize=11)
    ax_dd.grid(alpha=0.3)

    # Takeaways
    ax_text = fig.add_subplot(gs[3])
    ax_text.axis("off")
    takeaways = [
        (
            f"Delivered {stats['CAGR']:.1%} CAGR and a {stats['Sharpe']:.2f} Sharpe over the full "
            f"2010-2025 sample, with volatility ({stats['Annualized Volatility']:.1%}) in line with "
            "typical large-cap equity risk."
        ),
        (
            f"Tracked the market closely (beta {stats['Beta']:.2f}) but did not clearly add value "
            f"net of costs: Information Ratio was negative ({stats['Information Ratio']:.2f}) and the "
            f"monthly hit rate against SPY was below 50% ({stats['Hit Rate']:.1%})."
        ),
        (
            f"Turnover and cost drag were modest at quarterly rebalance ({stats['Avg Monthly Turnover']:.1%} "
            f"avg monthly turnover, {stats['Annual Cost Drag']:.2%} annual cost drag) -- the weak relative "
            "performance is a signal/timing story, not a trading-cost story."
        ),
    ]
    ax_text.text(0, 1, "Key takeaways:", fontweight="bold", fontsize=10, va="top")
    ax_text.text(
        0,
        0.75,
        "\n\n".join(f"- {t}" for t in takeaways),
        fontsize=8.5,
        va="top",
        wrap=True,
    )

    REPORTS_DIR.mkdir(exist_ok=True)
    out_path = REPORTS_DIR / "tearsheet.pdf"
    fig.savefig(out_path, bbox_inches="tight")
    print(f"Saved {out_path}")


if __name__ == "__main__":
    main()
