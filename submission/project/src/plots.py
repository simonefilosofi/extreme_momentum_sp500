"""Shared matplotlib style and chart helpers (static PNGs for the repo and the slides)."""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

# categorical slots in fixed order (validated reference palette, light mode)
SERIES = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"]
INK, INK2, GRID = "#0b0b0b", "#52514e", "#e4e3df"

plt.rcParams.update({
    "figure.facecolor": "#fcfcfb", "axes.facecolor": "#fcfcfb", "savefig.facecolor": "#fcfcfb",
    "axes.edgecolor": GRID, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.spines.top": False,
    "axes.spines.right": False, "axes.titlecolor": INK, "axes.titlesize": 12, "font.size": 9.5,
    "legend.frameon": False, "lines.linewidth": 1.6,
})


def equity_chart(series: dict, path: Path, title: str, log: bool = True, shade: tuple | None = None):
    """Equity curves starting at 100. series: label -> daily returns (same start)."""
    fig, ax = plt.subplots(figsize=(10, 5))
    for i, (name, r) in enumerate(series.items()):
        eq = 100 * (1 + r).cumprod()
        eq = pd.concat([pd.Series([100.0], index=[r.index[0] - pd.Timedelta(days=1)]), eq])
        ax.plot(eq, label=name, color=SERIES[i], lw=2.0 if i == 0 else 1.4)
        ax.annotate(f"{eq.iloc[-1]:,.0f}", (eq.index[-1], eq.iloc[-1]), xytext=(4, 0),
                    textcoords="offset points", va="center", fontsize=8.5, color=INK2)
    if log:
        ax.set_yscale("log")
    if shade:
        ax.axvspan(pd.Timestamp(shade[0]), pd.Timestamp(shade[1]), color=GRID, alpha=0.5, lw=0,
                   label=shade[2])
    ax.set_title(title, loc="left")
    ax.set_ylabel("value (start = 100" + (", log scale)" if log else ")"))
    ax.legend(loc="upper left")
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)


def drawdown_chart(series: dict, path: Path, title: str):
    fig, ax = plt.subplots(figsize=(10, 3.2))
    for i, (name, r) in enumerate(series.items()):
        eq = (1 + r).cumprod()
        ax.plot(100 * (eq / eq.cummax().clip(lower=1) - 1), label=name, color=SERIES[i], lw=1.4)
    ax.set_title(title, loc="left")
    ax.set_ylabel("drawdown (%)")
    ax.legend(loc="lower left")
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)


def heatmap(df: pd.DataFrame, path: Path, title: str, xlabel: str, ylabel: str = "N holdings"):
    fig, ax = plt.subplots(figsize=(7, 4.5))
    im = ax.imshow(df.values.astype(float), cmap="Blues", aspect="auto")
    ax.grid(False)
    ax.set_xticks(range(df.shape[1]), [str(c) for c in df.columns])
    ax.set_yticks(range(df.shape[0]), df.index)
    vmin, vmax = np.nanmin(df.values), np.nanmax(df.values)
    for i in range(df.shape[0]):
        for j in range(df.shape[1]):
            v = df.values[i, j]
            ax.text(j, i, f"{v:.2f}", ha="center", va="center", fontsize=8,
                    color="white" if (v - vmin) > 0.55 * (vmax - vmin) else INK)
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.set_title(title, loc="left")
    fig.colorbar(im, ax=ax, label="Sharpe")
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)
