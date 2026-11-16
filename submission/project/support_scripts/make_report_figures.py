"""Figures of docs/report.tex, built from the saved results. Run from the repository root:

    python support_scripts/make_report_figures.py

The equity curves rerun the final system (about 20 s), exactly as 03_final_test.py does.
"""
import json
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", str(Path(tempfile.gettempdir()) / "report-mpl"))
import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.ticker import FuncFormatter, PercentFormatter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.data import load_config, load_market_data  # noqa: E402
from src.pipeline import run_walk_forward  # noqa: E402

FIGURES = ROOT / "docs" / "figures"
RES = ROOT / "data" / "results"
STRAT, SPY, WARN, INK, GRID = "#176b85", "#e07b39", "#b5532a", "#202b34", "#dce2e6"

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 9.5, "axes.titlesize": 10.5, "axes.titleweight": "bold",
    "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": "#88939c",
    "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK, "text.color": INK,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True,
    "legend.frameon": False, "savefig.dpi": 240,
})


def save(fig, name):
    fig.savefig(FIGURES / name)
    plt.close(fig)


def timeline():
    fig, ax = plt.subplots(figsize=(10, 2.5))
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 26)
    ax.axis("off")
    ax.annotate("", xy=(98, 13), xytext=(2, 13), arrowprops=dict(arrowstyle="->", lw=1.5, color=INK))
    points = [(7, "Last close of December", "DECIDE\nrank the stocks,\nread the market filter", STRAT),
              (25, "First close of January", "TRADE\nbuy the picks,\npay 10 bp", STRAT),
              (48, "Every close", "STOP CHECK\nif hit, sell\nat the next close", WARN),
              (71, "Every month-end close", "FILTER CHECK\nif it switches, trade\nat the next close", "#6a5acd"),
              (92, "Next January", "REBALANCE\ninto the\nnew picks", STRAT)]
    for x, top, bottom, colour in points:
        ax.plot([x], [13], "o", ms=9, color=colour, zorder=3)
        ax.text(x, 16.5, top, ha="center", va="bottom", fontsize=9.5)
        ax.text(x, 9.5, bottom, ha="center", va="top", fontsize=9, color=colour, fontweight="bold")
    fig.tight_layout()
    save(fig, "timeline.png")


def rank_weights():
    ns = [2, 3, 4, 5, 7, 10, 20]
    ranks = list(range(1, 23))
    weight = [sum(1 / n for n in ns if n >= r) / 28 for r in ranks]
    fig, ax = plt.subplots(figsize=(7.2, 2.5), layout="constrained")
    ax.bar(ranks, weight, color=STRAT, width=0.75)
    for r, v in zip(ranks, weight):
        if r in (1, 2, 3, 4, 5, 6, 8, 11):
            ax.text(r, v + 0.0012, f"{v:.1%}", ha="center", fontsize=8)
    ax.set_xticks(ranks)
    ax.set(xlabel="Rank of the stock in one of the four rankings", ylabel="Weight received", ylim=(0, 0.066))
    ax.yaxis.set_major_formatter(PercentFormatter(xmax=1, decimals=0))
    ax.grid(axis="x", visible=False)
    save(fig, "rank_weights.png")


def stability():
    """The 392 configurations in five groups by train Sharpe: the best group before is the worst after."""
    s = pd.read_csv(RES / "02_development" / "static_configs.csv")
    group = pd.qcut(s.train_sharpe.rank(method="first"), 5, labels=False)
    m = s.groupby(group)[["train_sharpe", "valid_sharpe"]].mean()
    x = np.arange(5)
    fig, ax = plt.subplots(figsize=(5.2, 4.0), layout="constrained")
    for k, (col, colour, label) in enumerate([("train_sharpe", "#9fb4bd", "Sharpe in train, 1972-2000"),
                                              ("valid_sharpe", STRAT, "same versions in validation, 2001-2018")]):
        bars = ax.bar(x + (k - 0.5) * 0.38, m[col], width=0.38, color=colour, label=label)
        for b, v in zip(bars, m[col]):
            ax.text(b.get_x() + b.get_width() / 2, v + 0.012, f"{v:.2f}", ha="center", fontsize=8.5)
    ax.set_xticks(x, ["Worst\nfifth", "2nd", "3rd", "4th", "Best\nfifth"])
    ax.set(xlabel="The 392 versions, grouped by their Sharpe in train", ylabel="Average Sharpe", ylim=(0, 0.76))
    ax.grid(axis="x", visible=False)
    fig.legend(*ax.get_legend_handles_labels(), fontsize=8.5, loc="outside lower center", ncols=1)
    save(fig, "stability.png")


def methods():
    """Walk-forward Sharpe of the candidate selection methods."""
    sel = json.loads((RES / "02_development" / "selected_method.json").read_text())["candidate_sharpe"]
    order = ["Best-1", "Neighbourhood best", "Ensemble top-5", "Ensemble top-10", "Ensemble top-20",
             "Full-grid ensemble"]
    labels = ["Best 1", "Best\nneighbourhood", "Top 5", "Top 10", "Top 20", "All 392\n(selected)"]
    vals = [sel[k] for k in order]
    fig, ax = plt.subplots(figsize=(5.6, 4.0), layout="constrained")
    bars = ax.bar(labels, vals, color=["#9fb4bd"] * 5 + [STRAT], width=0.65)
    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width() / 2, v + 0.012, f"{v:.2f}", ha="center", fontsize=9, fontweight="bold")
    ax.set(ylabel="Sharpe, 1985-2018", ylim=(0, 0.76))
    ax.grid(axis="x", visible=False)
    save(fig, "methods.png")


def equity(r):
    return 100 * (1 + r).cumprod()


def _money(ax):
    ax.set_yscale("log")
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}"))
    ax.yaxis.set_minor_formatter(FuncFormatter(lambda v, _: ""))


def equity_in_sample(strat, spy):
    s, b = equity(strat.loc["1995":"2018"]), equity(spy.loc["1995":"2018"])
    fig, ax = plt.subplots(figsize=(7.2, 3.1), layout="constrained")
    ax.axvspan(pd.Timestamp("2001-01-01"), s.index[-1], color=STRAT, alpha=0.06, lw=0)
    ax.plot(s.index, s, color=STRAT, lw=1.4, label="Strategy")
    ax.plot(b.index, b, color=SPY, lw=1.2, label="SPY")
    for series, colour in [(s, STRAT), (b, SPY)]:
        ax.annotate(f"{series.iloc[-1]:,.0f}", (series.index[-1], series.iloc[-1]), xytext=(5, 0),
                    textcoords="offset points", va="center", color=colour, fontweight="bold", fontsize=9)
    _money(ax)
    ax.set_yticks([100, 200, 500, 1000, 2000])
    ax.text(pd.Timestamp("1995-06-01"), 2600, "Train", fontsize=9, color="#52616c")
    ax.text(pd.Timestamp("2001-06-01"), 2600, "Validation", fontsize=9, color="#52616c")
    ax.set(ylabel="Value (start = 100, log scale)", xlim=(s.index[0], pd.Timestamp("2020-06-01")))
    ax.legend(loc="lower right", ncols=2)
    save(fig, "equity_in_sample.png")


def equity_test(strat, spy):
    rs, rb = strat.loc["2019":], spy.loc["2019":]
    s, b = equity(rs), equity(rb)
    fig, (ax, dd) = plt.subplots(2, 1, figsize=(7.2, 4.6), sharex=True, layout="constrained",
                                 gridspec_kw={"height_ratios": [2.3, 1]})
    ax.plot(s.index, s, color=STRAT, lw=1.4, label="Strategy")
    ax.plot(b.index, b, color=SPY, lw=1.2, label="SPY")
    for series, colour in [(s, STRAT), (b, SPY)]:
        ax.annotate(f"{series.iloc[-1]:,.0f}", (series.index[-1], series.iloc[-1]), xytext=(5, 0),
                    textcoords="offset points", va="center", color=colour, fontweight="bold", fontsize=9)
    _money(ax)
    ax.set_yticks([100, 200, 400, 800])
    ax.set(ylabel="Value (start = 100, log scale)")
    ax.legend(loc="upper right" if len(y) > 12 else "upper left", ncols=2)
    for series, colour in [(s, STRAT), (b, SPY)]:
        draw = series / series.cummax() - 1
        dd.plot(draw.index, draw, color=colour, lw=1.0)
        dd.fill_between(draw.index, draw, 0, color=colour, alpha=0.10, lw=0)
    dd.yaxis.set_major_formatter(PercentFormatter(xmax=1, decimals=0))
    dd.set(ylabel="Drawdown", ylim=(-0.45, 0.01), xlim=(s.index[0], pd.Timestamp("2027-04-01")))
    dd.xaxis.set_major_locator(mdates.YearLocator())
    dd.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    save(fig, "equity_test.png")


def _yearly_bars(y, labels, name, ylim, width=7.2):
    x = np.arange(len(y))
    fig, ax = plt.subplots(figsize=(width, 2.7), layout="constrained")
    for k, (col, colour, label) in enumerate(zip(y.columns, [STRAT, SPY], ["Strategy", "SPY"])):
        bars = ax.bar(x + (k - 0.5) * 0.38, y[col], width=0.38, color=colour, label=label)
        dense = len(y) > 12  # many bars: vertical labels so they do not overlap
        for b, v in zip(bars, y[col]):
            ax.text(b.get_x() + b.get_width() / 2, v + (0.02 if v >= 0 else -0.02), f"{v:+.0%}",
                    ha="center", va="bottom" if v >= 0 else "top", fontsize=6.5 if dense else 7.5,
                    rotation=90 if dense else 0)
    ax.axhline(0, color=INK, lw=0.8)
    ax.set_xticks(x, labels, fontsize=8 if len(y) > 12 else None)
    ax.yaxis.set_major_formatter(PercentFormatter(xmax=1, decimals=0))
    ax.set(ylabel="Return in the year", ylim=ylim)
    ax.grid(axis="x", visible=False)
    ax.legend(loc="upper right" if len(y) > 12 else "upper left", ncols=2)
    save(fig, name)


def yearly():
    """Returns by calendar year: test (2019+), and the two in-sample periods against SPY."""
    y = pd.read_csv(RES / "03_final_test" / "yearly_returns_test.csv", index_col="year").iloc[:, :2]
    labels = [str(i) if i != y.index[-1] else f"{i}*" for i in y.index]
    _yearly_bars(y, labels, "yearly_returns.png", (-0.32, 1.15))
    d = pd.read_csv(RES / "02_development" / "yearly_returns_development.csv", index_col="year").iloc[:, :2]
    train, valid = d.loc[1995:2000], d.loc[2001:2018]
    _yearly_bars(train, [str(i) for i in train.index], "yearly_returns_train.png", (-0.25, 0.95))
    _yearly_bars(valid, [str(i) for i in valid.index], "yearly_returns_validation.png", (-0.55, 0.85))


def heatmaps():
    """Appendix: Sharpe of the single rule by N and stop (12-month lookback, filter off), train vs validation."""
    from matplotlib.colors import LinearSegmentedColormap
    cmap = LinearSegmentedColormap.from_list("report", ["#ffffff", "#9fc6d2", STRAT, "#0b3a49"])
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.0), layout="constrained")
    for ax, period, title in zip(axes, ("train", "validation"), ("Train, 1972-2000", "Validation, 2001-2018")):
        h = pd.read_csv(RES / "02_development" / f"heatmap_{period}_N_x_stop_L12_filter0.csv", index_col=0)
        im = ax.imshow(h.values, cmap=cmap, aspect="auto")
        for r in range(h.shape[0]):
            for c in range(h.shape[1]):
                v = h.values[r, c]
                dark = (v - h.values.min()) / (h.values.max() - h.values.min()) > 0.42
                ax.text(c, r, f"{v:.2f}", ha="center", va="center", fontsize=7,
                        color="white" if dark else INK, fontweight="bold" if v == h.values.max() else None)
        ax.set_xticks(range(h.shape[1]), [c if c == "none" else c for c in h.columns], fontsize=8)
        ax.set_yticks(range(h.shape[0]), h.index, fontsize=8)
        ax.set(title=title, xlabel="Portfolio stop", ylabel="N, number of stocks" if period == "train" else None)
        ax.grid(False)
        for sp in ax.spines.values():
            sp.set_visible(False)
        fig.colorbar(im, ax=ax, shrink=0.85, pad=0.02).ax.tick_params(labelsize=7)
    save(fig, "heatmaps.png")


def main():
    FIGURES.mkdir(parents=True, exist_ok=True)
    heatmaps()
    timeline()
    rank_weights()
    stability()
    methods()
    yearly()
    cfg = load_config()
    final = json.loads((RES / "02_development" / "selected_method.json").read_text())["selected_method"]
    w = run_walk_forward(load_market_data(cfg), cfg, methods=[final])
    equity_in_sample(w.series[final], w.bench)
    equity_test(w.series[final], w.bench)
    print("figures written to", FIGURES)


if __name__ == "__main__":
    main()
