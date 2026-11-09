"""Walk-forward run shared by 02_develop.py and 03_final_test.py."""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from .backtest import Schedule, make_schedule
from .data import MarketData
from .optimize import (build_grid, config_name, neighbour_scores, past_scores, run_selection,
                       selection_methods)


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


def run_walk_forward(md: MarketData, cfg: dict, methods: list[str] | None = None) -> WalkForward:
    wf, uni = cfg["walk_forward"], cfg["universe"]
    cost = cfg["execution"]["cost_bp_per_trade"]
    last_year = int(md.dates[-1].year)
    sched = make_schedule(md, wf["min_train_start"], last_year)
    rf = pd.Series(md.rf_daily, index=md.dates)
    bench = pd.Series(md.bench_ret, index=md.dates)

    configs, results, R = build_grid(md, sched, wf["grid"], uni, cost, cfg["market_filter"]["sma_days"])
    years = [y for y in sched.years if y >= wf["first_oos_year"]]
    scores = past_scores(md, sched, R, rf, configs, years, wf["objective"], wf["window"], wf["rolling_years"])
    nscores = neighbour_scores(scores, wf["grid"])

    chosen, series = {}, {}
    for name, (kind, k) in selection_methods(wf, len(configs)).items():
        if methods is not None and name not in methods:
            continue
        sc = scores if kind == "plain" else nscores
        chosen[name], series[name] = run_selection(md, results, sc, k, cost, years[0], last_year)
    start = next(iter(series.values())).index[0]
    ref = cfg["reference_rule"]
    ref_c = (ref["n_holdings"], ref["lookback_months"], ref["stop"], ref["market_filter"])
    series["Reference Top3/12m/35%"] = R[config_name(ref_c)].loc[start:]
    series["Benchmark"] = bench.loc[start:]
    return WalkForward(sched, configs, results, R, scores, chosen, series, rf, bench)
