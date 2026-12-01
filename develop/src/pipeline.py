"""Walk-forward run shared by 02_develop.py and 03_final_test.py."""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from .backtest import Schedule, make_schedule, market_regime, stitch
from .beige import beige_regime, load_labels
from .data import MarketData
from .optimize import (EXPERIMENTS, build_grid, config_name, neighbour_scores, past_scores,
                       run_selection, selection_methods)
from .voltarget import vol_target


@dataclass
class WalkForward:
    sched: Schedule
    configs: list
    results: dict
    R: pd.DataFrame                 # daily returns of every static configuration
    scores: pd.DataFrame            # past score per (year, configuration)
    chosen: dict                    # method -> {year: [configurations]}
    series: dict                    # method -> daily returns
    rf: pd.Series
    bench: pd.Series
    vol_target: pd.DataFrame | None = None   # full-history "return" and "exposure" of the vol-targeted ensemble


def full_history(md: MarketData, sched: Schedule, results: dict, configs: list, cost: float) -> pd.Series:
    """Equal capital in fixed configurations from the first backtest year: no past scores are
    needed, so the series starts in min_train_start."""
    return stitch(md, sched, {y: [results["paths"][y][c] for c in configs] for y in sched.years},
                  cost, sched.years[0], sched.years[-1])


def run_walk_forward(md: MarketData, cfg: dict, methods: list[str] | None = None,
                     experiments=()) -> WalkForward:
    """experiments: keys of optimize.EXPERIMENTS to add as candidates (default: none)."""
    assert set(experiments) <= set(EXPERIMENTS), experiments
    wf, uni = cfg["walk_forward"], cfg["universe"]
    cost = cfg["execution"]["cost_bp_per_trade"]
    last_year = int(md.dates[-1].year)
    sched = make_schedule(md, wf["min_train_start"], last_year)
    rf = pd.Series(md.rf_daily, index=md.dates)
    bench = pd.Series(md.bench_ret, index=md.dates)

    bb = cfg["beige_book"]
    extra_regimes = {f: beige_regime(md, load_labels(b), bb["publication_lag_days"], b["risk_off_label"])
                     for f, b in {"beige": bb, "beige_change": bb["change"]}.items() if f in experiments}
    configs, results, R = build_grid(md, sched, wf["grid"], uni, cost, cfg["market_filter"]["sma_days"],
                                     extra_regimes)
    years = [y for y in sched.years if y >= wf["first_oos_year"]]
    scores = past_scores(md, sched, R, rf, configs, years, wf["objective"], wf["window"], wf["rolling_years"])
    base = scores.loc[:, [c[3] in wf["grid"]["market_filter"] for c in configs]]   # the original grid only
    nscores = neighbour_scores(base, wf["grid"])
    score_sets = {"plain": base, "neighbour": nscores,
                  **{f"extended:{f}": scores.loc[:, [c[3] in wf["grid"]["market_filter"] or c[3] == f
                                                      for c in configs]] for f in extra_regimes}}

    chosen, series, vt = {}, {}, None
    for name, (kind, k) in selection_methods(wf, base.shape[1], experiments).items():
        if methods is not None and name not in methods:
            continue
        if kind == "vol_target":
            # the full grid's returns from the first year, so the estimate has history in years[0]
            r = full_history(md, sched, results, list(base.columns), cost / 1e4)
            month_end = market_regime(md, cfg["market_filter"]["sma_days"])[1][md.dates.get_indexer(r.index)]
            vt = pd.DataFrame(dict(zip(["return", "exposure"], vol_target(
                r, month_end, cfg["vol_target"]["window_days"], cost / 1e4))))
            chosen[name] = {y: list(base.columns) for y in years}
            series[name] = vt["return"].loc[str(years[0]):]
            continue
        sc = score_sets[kind]
        chosen[name], series[name] = run_selection(md, results, sc, k, cost, years[0], last_year)
    start = next(iter(series.values())).index[0]
    ref = cfg["reference_rule"]
    ref_c = (ref["n_holdings"], ref["lookback_months"], ref["stop"], ref["market_filter"])
    series["Reference Top3/12m/35%"] = R[config_name(ref_c)].loc[start:]
    series["Benchmark"] = bench.loc[start:]
    return WalkForward(sched, configs, results, R, scores, chosen, series, rf, bench, vt)
