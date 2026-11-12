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


if __name__ == "__main__":
    main()
