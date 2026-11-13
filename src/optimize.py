"""Walk-forward grid search over (n_holdings, lookback_months, stop, market_filter).

build_grid    : backtest every configuration once (one YearPath per year and configuration)
past_scores   : score every configuration for year Y on returns up to the decision close of Y-1
run_selection : each year, trade the top-k configurations by past score with equal capital
"""
from __future__ import annotations

import itertools

import numpy as np
import pandas as pd

from .backtest import Schedule, eligible, market_regime, rank_momentum, stitch, year_paths
from .data import MarketData
from .metrics import score


def config_name(c) -> str:
    n, L, s, f = c
    return f"N{n}_L{L}_S{'none' if s is None else int(round(s * 100))}_F{f if isinstance(f, str) else int(f)}"


def build_grid(md: MarketData, sched: Schedule, grid: dict, uni: dict, cost_bp: float,
               sma_days: int, extra_regimes: dict | None = None):
    """extra_regimes (optional experiments): extra market-filter value -> its risk_on array.
    The grid's configurations come first, in grid order, then those with the extra filters."""
    extra_regimes = extra_regimes or {}
    cost = cost_bp / 1e4
    Ns, Ls, Ss = grid["n_holdings"], grid["lookback_months"], grid["stop"]
    Fs = [*grid["market_filter"], *extra_regimes]
    configs = list(itertools.product(Ns, Ls, Ss, grid["market_filter"])) + \
        list(itertools.product(Ns, Ls, Ss, extra_regimes))
    risk_on, month_end = market_regime(md, sma_days)
    regimes = {False: None, True: (risk_on, month_end),
               **{f: (r, month_end) for f, r in extra_regimes.items()}}
    results: dict = {"sched": sched, "paths": {}, "picks": {}}
    for y in sched.years:
        elig = eligible(md, sched.d0[y], uni["min_valid_returns"], uni["window_days"])
        yr, pk = {}, {}
        for L in Ls:
            order = rank_momentum(md, sched.d0[y], L, elig)
            for n in Ns:
                pk[(n, L)] = order[:n]
                for f in Fs:
                    for s, p in year_paths(md, sched, y, order[:n], Ss, cost, regimes[f]).items():
                        yr[(n, L, s, f)] = p
        results["paths"][y], results["picks"][y] = yr, pk
    y0, y1 = sched.years[0], sched.years[-1]
    R = pd.DataFrame({config_name(c): stitch(md, sched, {y: [results["paths"][y][c]] for y in sched.years},
                                             cost, y0, y1) for c in configs})
    return configs, results, R


def past_scores(md: MarketData, sched: Schedule, R: pd.DataFrame, rf: pd.Series, configs: list,
                years: list, objective: str, window: str, rolling_years: int) -> pd.DataFrame:
    """scores.loc[Y, config]: score of the config on daily returns dated <= decision close for Y."""
    cols = [config_name(c) for c in configs]
    ex = R[cols].sub(rf.reindex(R.index).fillna(0.0), axis=0)
    rows = {}
    for y in years:
        hi = md.dates[sched.d0[y]]
        lo = R.index[0] if window == "expanding" else pd.Timestamp(f"{y - rolling_years}-01-01")
        if objective == "sharpe":
            x = ex.loc[lo:hi]
            rows[y] = (x.mean() / x.std(ddof=1) * np.sqrt(252)).to_numpy()
        else:
            x = R[cols].loc[lo:hi]
            rows[y] = np.array([score(x[c], rf, objective) for c in cols])
    return pd.DataFrame.from_dict(rows, orient="index",
                                  columns=pd.Index(configs, tupleize_cols=False))


def neighbour_scores(scores: pd.DataFrame, grid: dict) -> pd.DataFrame:
    """Average score over the neighbourhood in grid-index space (+-1 step in each dimension,
    edges clipped). 'No stop' is placed after the widest stop, since it acts like a 100% stop."""
    Ns, Ls, Fs = grid["n_holdings"], grid["lookback_months"], grid["market_filter"]
    Ss = sorted(grid["stop"], key=lambda s: np.inf if s is None else s)
    pos = {c: (Ns.index(c[0]), Ls.index(c[1]), Ss.index(c[2]), Fs.index(c[3])) for c in scores.columns}
    inv = {v: k for k, v in pos.items()}
    out = pd.DataFrame(index=scores.index, columns=scores.columns, dtype=float)
    steps = (-1, 0, 1)
    for c, (i, j, k, f) in pos.items():
        nb = [inv[q] for q in itertools.product(*[(x + d for d in steps) for x in (i, j, k, f)]) if q in inv]
        out[c] = scores[nb].mean(axis=1)
    return out


def top_k(row: pd.Series, k: int) -> list:
    """Best k configurations; ties broken by grid order (stable sort)."""
    vals = row.to_numpy(dtype=float)
    vals = np.where(np.isfinite(vals), vals, -np.inf)
    order = np.argsort(-vals, kind="stable")[:k]
    return [row.index[i] for i in order]


# Optional experiments (02_develop.py --experiments ...): flag -> candidate name. None was
# selected; they are never part of the delivered system.
EXPERIMENTS = {"beige": "Full grid + Beige Book", "beige_change": "Full grid + Beige Book change",
               "vol_target": "Full-grid ensemble, vol-targeted"}


def selection_methods(wf: dict, n_configs: int, experiments=()) -> dict:
    """name -> (score kind, k). Fixed in config.yaml before any result is seen."""
    out = {}
    for k in wf["candidate_k"]:
        kk = n_configs if k == "all" else int(k)
        name = "Best-1" if kk == 1 else ("Full-grid ensemble" if k == "all" else f"Ensemble top-{kk}")
        out[name] = ("plain", kk)
    out["Neighbourhood best"] = ("neighbour", 1)
    # k = None: the original grid plus only the named extra filter's configurations.
    for e in experiments:
        out[EXPERIMENTS[e]] = ("vol_target" if e == "vol_target" else f"extended:{e}", None)
    return out


def run_selection(md: MarketData, results: dict, sc: pd.DataFrame, k: int, cost_bp: float,
                  y0: int, y1: int):
    sched: Schedule = results["sched"]
    chosen = {y: top_k(sc.loc[y], k) for y in sched.years if y0 <= y <= y1 and y in sc.index}
    paths = {y: [results["paths"][y][c] for c in cs] for y, cs in chosen.items()}
    return chosen, stitch(md, sched, paths, cost_bp / 1e4, y0, y1)
