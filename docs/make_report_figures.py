"""Prepare report images from saved results; run from the repository root."""

import os
from pathlib import Path
import shutil
import tempfile

os.environ.setdefault("MPLCONFIGDIR", str(Path(tempfile.gettempdir()) / "tech-report-mpl"))
import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
FIGURES = ROOT / "docs" / "figures"


def main():
    FIGURES.mkdir(parents=True, exist_ok=True)
    shutil.copy2(
        ROOT / "data/results/03_final_test/equity_test.png",
        FIGURES / "equity_test.png",
    )
    exposure = pd.read_csv(
        ROOT / "data/results/02_development_experiments/vol_target_exposure.csv",
        parse_dates=["date"],
        index_col="date",
    ).loc["1985":"2018", "exposure"]
    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "font.size": 10.5,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.edgecolor": "#88939c",
        "axes.labelcolor": "#263744",
        "xtick.color": "#263744",
        "ytick.color": "#263744",
    })
    fig, ax = plt.subplots(figsize=(6.7, 1.9), layout="constrained")
    ax.plot(exposure.index, exposure, color="#176b85", linewidth=1.1)
    ax.fill_between(exposure.index, exposure, 0, color="#176b85", alpha=0.08)
    ax.set(xlabel="Year", ylabel="Exposure", ylim=(0, 1.05))
    ax.set_xlim(pd.Timestamp("1985-01-01"), pd.Timestamp("2018-12-31"))
    ax.set_yticks([0, 0.5, 1])
    ax.yaxis.set_major_formatter(PercentFormatter(xmax=1, decimals=0))
    ax.xaxis.set_major_locator(mdates.YearLocator(5))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax.grid(axis="y", color="#dce2e6", linewidth=0.6)
    ax.set_axisbelow(True)
    fig.savefig(FIGURES / "vol_target_exposure.png", dpi=240)
    plt.close(fig)
    timeline()
    rank_weights()


def timeline():
    """Yearly decision and execution timeline (docs/report.tex)."""
    fig, ax = plt.subplots(figsize=(10, 2.6), dpi=220)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 26)
    ax.axis("off")
    ax.annotate("", xy=(98, 13), xytext=(2, 13), arrowprops=dict(arrowstyle="->", lw=1.5, color="#202b34"))
    points = [(7, "Last close of Dec. (Y-1)", "DECIDE\nrank stocks,\nread market filter", "#176b85"),
              (24, "First close of Jan. (Y)", "EXECUTE\nbuy picks,\npay 10 bp", "#176b85"),
              (47, "Every close", "STOP CHECK\nper configuration,\nsell at next close", "#b5532a"),
              (71, "Every month-end close", "FILTER CHECK\nfilter-on configurations,\ntrade at next close", "#6a5acd"),
              (92, "First close of Jan. (Y+1)", "REBALANCE\ninto the\nnew picks", "#176b85")]
    for x, top, bottom, colour in points:
        ax.plot([x], [13], "o", ms=8, color=colour, zorder=3)
        ax.text(x, 16.5, top, ha="center", va="bottom", fontsize=8.5, color="#202b34")
        ax.text(x, 9.5, bottom, ha="center", va="top", fontsize=8, color=colour, fontweight="bold")
    fig.tight_layout()
    fig.savefig(FIGURES / "timeline.png")
    plt.close(fig)


def rank_weights():
    """Entry weight a stock receives from one lookback ranking in the full-grid ensemble."""
    ns = [2, 3, 4, 5, 7, 10, 20]
    ranks = list(range(1, 23))
    weight = [sum(1 / n for n in ns if n >= r) / 28 for r in ranks]
    fig, ax = plt.subplots(figsize=(7.2, 2.4), layout="constrained")
    ax.bar(ranks, weight, color="#176b85", width=0.75)
    for r, v in zip(ranks, weight):
        if r in (1, 3, 4, 5, 6, 8, 11):
            ax.text(r, v + 0.0012, f"{v:.1%}", ha="center", fontsize=7.5)
    ax.set_xticks(ranks)
    ax.set(xlabel="Rank of the stock in one lookback ranking", ylabel="Entry weight", ylim=(0, 0.066))
    ax.yaxis.set_major_formatter(PercentFormatter(xmax=1, decimals=0))
    ax.grid(axis="y", color="#dce2e6", linewidth=0.6)
    ax.set_axisbelow(True)
    fig.savefig(FIGURES / "rank_weights.png", dpi=240)
    plt.close(fig)


if __name__ == "__main__":
    main()
