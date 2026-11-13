"""Step 2: development (strategy design and walk-forward optimisation) on data up to 2018.

The market data are loaded with a hard cutoff at periods.development_end, so nothing after
2018 can influence any result of this script.

1. Backtest every configuration of the grid (n_holdings x lookback x stop x market filter).
2. Static analysis: Sharpe of every configuration on train (1972-2000) and validation
   (2001-2018), heatmaps, effect of each dimension, train/validation rank stability.
3. Walk-forward: each January, score every configuration on its past returns only and trade
   the top-k (k = 1, 5, 10, 20, all) or the best neighbourhood.
4. Choose the final selection method mechanically: highest Sharpe over walk_forward.judge_on.
   The choice is saved to selected_method.json and read by 03_final_test.py.

Outputs in data/results/02_development/.

Optional experiments, tested and not selected (settings in config.yaml):
    python 02_develop.py --experiments beige beige_change vol_target
adds them as candidates (full grid plus the Beige Book level / change filter configurations;
full grid vol-targeted) and writes to data/results/02_development_experiments/ instead, so the
delivered results and the method read by 03_final_test.py are never touched.
"""
from __future__ import annotations

import argparse
import json

import numpy as np
import pandas as pd

from src.beige import label_agreement
from src.data import ROOT, load_config, load_market_data
from src.metrics import block_bootstrap_sharpe_diff, perf, sharpe, max_drawdown
from src.optimize import EXPERIMENTS, config_name
from src.pipeline import full_history, run_walk_forward
from src.plots import drawdown_chart, equity_chart, heatmap

cfg = load_config()
np.random.seed(cfg["seed"])
ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
ap.add_argument("--experiments", nargs="+", choices=list(EXPERIMENTS), default=[])
EXP = ap.parse_args().experiments
OUT = ROOT / cfg["data"]["results_dir"] / ("02_development_experiments" if EXP else "02_development")
OUT.mkdir(parents=True, exist_ok=True)
per, wf, bs = cfg["periods"], cfg["walk_forward"], cfg["bootstrap"]
TR, VA = [str(x) for x in per["train"]], [str(x) for x in per["validation"]]
J = [str(x) for x in wf["judge_on"]]

print(f"loading data up to {per['development_end']} ...")
md = load_market_data(cfg, end=per["development_end"])
assert md.dates[-1] <= pd.Timestamp(per["development_end"])

print("backtesting the grid and running the walk-forward ...")
w = run_walk_forward(md, cfg, experiments=EXP)
rf = w.rf

# ------------------------------------------------------------------ static analysis
rows = []
for c in w.configs:
    r = w.R[config_name(c)]
    rows.append({"config": config_name(c), "n_holdings": c[0], "lookback_months": c[1],
                 "stop": "none" if c[2] is None else f"{int(c[2] * 100)}%", "market_filter": c[3],
                 "train_sharpe": sharpe(r.loc[TR[0]:TR[1]], rf),
                 "valid_sharpe": sharpe(r.loc[VA[0]:VA[1]], rf),
                 "train_max_dd": max_drawdown(r.loc[TR[0]:TR[1]]),
                 "valid_max_dd": max_drawdown(r.loc[VA[0]:VA[1]])})
static = pd.DataFrame(rows)
static.to_csv(OUT / "static_configs.csv", index=False)
# stability and the effects of n, lookback and stop are measured on the original grid only;
# the filter effect also shows the extra Beige Book values when those experiments are on
grid0 = static[static.market_filter.isin(wf["grid"]["market_filter"])]
stability = {
    "pearson_train_vs_valid_sharpe": float(grid0.train_sharpe.corr(grid0.valid_sharpe)),
    "spearman_train_vs_valid_sharpe": float(grid0.train_sharpe.corr(grid0.valid_sharpe, method="spearman")),
}
eff_cols = ["train_sharpe", "valid_sharpe", "valid_max_dd"]
effects = pd.concat({**{d: grid0.groupby(d)[eff_cols].mean() for d in ["n_holdings", "lookback_months", "stop"]},
                     "market_filter": static.groupby("market_filter", sort=False)[eff_cols].mean()})
effects.to_csv(OUT / "dimension_effects.csv")

HL = wf["heatmap_lookback_months"]
stop_order = ["none"] + [f"{int(s * 100)}%" for s in wf["grid"]["stop"] if s is not None]
filter_label = {False: "off", True: "on", "beige": "Beige Book", "beige_change": "Beige Book change"}
for col, lab, filt in [("train_sharpe", "train", False), ("valid_sharpe", "validation", False),
                       ("valid_sharpe", "validation", True),
                       *[("valid_sharpe", "validation", e) for e in EXP if e != "vol_target"]]:
    h = static[(static.lookback_months == HL) & (static.market_filter == filt)] \
        .pivot(index="n_holdings", columns="stop", values=col)[stop_order]
    name = f"heatmap_{lab}_N_x_stop_L{HL}_filter{filt if isinstance(filt, str) else int(filt)}"
    h.to_csv(OUT / f"{name}.csv")
    span = TR if lab == "train" else VA
    heatmap(h, OUT / f"{name}.png",
            f"Sharpe {span[0]}-{span[1]}, {HL}-month lookback, market filter {filter_label[filt]}",
            "portfolio stop")

# ------------------------------------------------------------------ walk-forward results
SPY0 = str(per["spy_from"])
periods = {f"{J[0]}-{J[1]} (judge; benchmark = EW members before {SPY0})": (J[0], J[1]),
           f"{SPY0}-{TR[1]} (train, vs SPY)": (SPY0, TR[1]),
           f"{VA[0]}-{VA[1]} (validation, vs SPY)": (VA[0], VA[1]),
           f"{SPY0}-{VA[1]} (vs SPY)": (SPY0, VA[1])}
perf_df = pd.DataFrame([{"period": p, "series": s, **perf(r.loc[a:b], rf)}
                        for p, (a, b) in periods.items() for s, r in w.series.items()])
perf_df.to_csv(OUT / "walk_forward_performance.csv", index=False)

candidates = {m: sharpe(w.series[m].loc[J[0]:J[1]], rf) for m in w.chosen}
final = max(candidates, key=candidates.get)
n_days = len(w.series[final].loc[J[0]:J[1]])
(OUT / "selected_method.json").write_text(json.dumps({
    "selected_method": final,
    "rule": f"highest Sharpe over {J[0]}-{J[1]} among the candidate methods",
    "candidate_sharpe": candidates,
    "judge_days": n_days,
    "grid_size": len(grid0),
    "train_valid_stability": stability,
}, indent=2))

tests = []
for other in [m for m in w.series if m != final]:
    for p, (a, b) in periods.items():
        dd, pv = block_bootstrap_sharpe_diff(w.series[final].loc[a:b], w.series[other].loc[a:b], rf,
                                             seed=cfg["seed"], n_boot=bs["n_boot"], block=bs["block_days"])
        tests.append({"period": p, "final": final, "vs": other, "sharpe_diff": dd, "p_value": pv})
pd.DataFrame(tests).to_csv(OUT / "sharpe_tests.csv", index=False)

# in-sample and validation performance of the final method against the benchmark.
# The full-grid ensemble does not use past scores, so it can be computed from the first year.
cost = cfg["execution"]["cost_bp_per_trade"] / 1e4
if final == EXPERIMENTS["vol_target"]:
    final_full = w.vol_target["return"]
elif final.startswith("Full"):      # the same configurations every year, kept in grid order
    held = set(w.chosen[final][int(J[0])])
    final_full = full_history(md, w.sched, w.results, [c for c in w.configs if c in held], cost)
else:
    final_full = w.series[final]
is_periods = {f"Train {TR[0]}-{TR[1]} (benchmark: EW S&P 500 members to {int(SPY0) - 1}, SPY after)": (TR[0], TR[1]),
              f"Train {SPY0}-{TR[1]} (vs SPY)": (SPY0, TR[1]),
              f"Validation {VA[0]}-{VA[1]} (vs SPY)": (VA[0], VA[1]),
              f"{SPY0}-{VA[1]} (vs SPY)": (SPY0, VA[1])}
is_rows = []
for p, (a, b) in is_periods.items():
    fr, br = final_full.loc[a:b], w.bench.loc[a:b]
    dd, pv = block_bootstrap_sharpe_diff(fr, br, rf, seed=cfg["seed"], n_boot=bs["n_boot"], block=bs["block_days"])
    for s, r in [(final, fr), ("Benchmark", br)]:
        is_rows.append({"period": p, "series": s, **perf(r, rf),
                        "sharpe_diff_vs_benchmark": dd if s == final else np.nan,
                        "p_value": pv if s == final else np.nan})
is_df = pd.DataFrame(is_rows)
is_df.to_csv(OUT / "in_sample_vs_benchmark.csv", index=False)
yr_f = (1 + final_full).groupby(final_full.index.year).prod() - 1
yr_b = (1 + w.bench.loc[final_full.index]).groupby(final_full.index.year).prod() - 1
pd.DataFrame({final: yr_f, "Benchmark": yr_b, "difference": yr_f - yr_b}).rename_axis("year") \
    .to_csv(OUT / "yearly_returns_development.csv")

# choices of the walk-forward per year (Best-1 and the share of filtered configs in the top 10)
ch = pd.DataFrame({
    "best_1": {y: config_name(cs[0]) for y, cs in w.chosen["Best-1"].items()},
    "top10_share_filter_on": {y: np.mean([c[3] is True for c in cs]) for y, cs in w.chosen["Ensemble top-10"].items()},
    "top10_median_N": {y: np.median([c[0] for c in cs]) for y, cs in w.chosen["Ensemble top-10"].items()},
})
ch.index.name = "year"
ch.to_csv(OUT / "walk_forward_choices.csv")
pd.DataFrame(w.series).to_parquet(OUT / "walk_forward_returns.parquet")
if w.vol_target is not None:
    w.vol_target["exposure"].rename_axis("date").to_csv(OUT / "vol_target_exposure.csv")
if "beige" in EXP:
    # leak-free check of the labels: Jev against counts of expansion / contraction words, on the
    # editions up to the development cutoff
    label_agreement(cfg, md.dates[-1]).to_csv(OUT / "beige_labels_vs_keywords.csv")

# ------------------------------------------------------------------ charts
show = list(dict.fromkeys([final, "Best-1", "Reference Top3/12m/35%", "Benchmark"]))
sub = {(s if s != "Benchmark" else "SPY"): w.series[s].loc[SPY0:VA[1]] for s in show}
equity_chart(sub, OUT / "equity_development.png",
             f"Development {SPY0}-{VA[1]}: walk-forward methods vs SPY (start = 100)")
drawdown_chart(sub, OUT / "drawdown_development.png", f"Drawdowns {SPY0}-{VA[1]}")
equity_chart({final: final_full.loc[TR[0]:VA[1]],
              f"Benchmark (EW S&P 500 members to {int(SPY0) - 1}, SPY after)": w.bench.loc[final_full.index[0]:VA[1]]},
             OUT / "equity_train_validation.png",
             f"Train {TR[0]}-{TR[1]} and validation {VA[0]}-{VA[1]} (start = 100)",
             shade=(f"{VA[0]}-01-01", f"{VA[1]}-12-31", "validation"))

# ------------------------------------------------------------------ summary
pd.set_option("display.width", 180)
print("\nTrain/validation stability across the grid:", {k: round(v, 2) for k, v in stability.items()})
print("\nMean Sharpe by dimension:\n", effects.round(2).to_string())
print("\nWalk-forward performance:\n", perf_df.round(3).to_string(index=False))
print("\nCandidate Sharpe over the judge period:", {k: round(v, 3) for k, v in candidates.items()})
print(f"\nSELECTED METHOD: {final}")
print("\nFinal method vs benchmark, train and validation:\n", is_df.round(3).to_string(index=False))
print("\nSharpe-difference tests (final minus other, one-sided p):\n",
      pd.DataFrame(tests).round(3).to_string(index=False))
