"""Step 3: final out-of-sample evaluation (run once).

Reads the method fixed by 02_develop.py (selected_method.json), loads the full data and runs
the same walk-forward up to the last available date. Every January the system still decides
with data up to the previous December close only. Reports the test period (2019 to the last
date) against SPY, with the in-sample (development) figures for comparison, statistical tests,
equity curves, drawdowns, yearly returns and the daily +1/0 signal of every traded stock.

Outputs in data/results/03_final_test/.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from src.backtest import daily_signals
from src.data import ROOT, load_config, load_market_data
from src.metrics import beta_corr, block_bootstrap_sharpe_diff, deflated_sharpe, perf
from src.pipeline import run_walk_forward
from src.plots import drawdown_chart, equity_chart

cfg = load_config()
np.random.seed(cfg["seed"])
RES = ROOT / cfg["data"]["results_dir"]
OUT = RES / "03_final_test"
OUT.mkdir(parents=True, exist_ok=True)
per, wf, bs = cfg["periods"], cfg["walk_forward"], cfg["bootstrap"]

sel = json.loads((RES / "02_development" / "selected_method.json").read_text())
FINAL = sel["selected_method"]
print(f"final system (fixed in development): {FINAL}")

md = load_market_data(cfg)
w = run_walk_forward(md, cfg, methods=[FINAL])
rf, bench = w.rf, w.bench
strat = w.series[FINAL]
T0, T1 = str(per["test"][0]), str(per["test"][1])
J0, J1 = (str(x) for x in wf["judge_on"])
last = md.dates[-1].date()

# ------------------------------------------------------------------ performance
S0 = str(per["spy_from"])
periods = {f"Development {S0}-{J1} (vs SPY)": (S0, J1),
           f"Test {T0}-{last}": (T0, T1)}
series = {f"{FINAL} (final system)": strat, "SPY (benchmark)": bench.loc[strat.index[0]:],
          "Reference Top3/12m/35% (initial idea, not selected)": w.series["Reference Top3/12m/35%"]}
rows = []
for p, (a, b) in periods.items():
    for s, r in series.items():
        rr = r.loc[a:b]
        beta, corr = beta_corr(rr, bench)
        rows.append({"period": p, "series": s, **perf(rr, rf), "beta_to_spy": beta, "corr_to_spy": corr})
perf_df = pd.DataFrame(rows)
perf_df.to_csv(OUT / "performance.csv", index=False)

# ------------------------------------------------------------------ statistical tests
st, bt = strat.loc[T0:T1], bench.loc[T0:T1]
diff, pval = block_bootstrap_sharpe_diff(st, bt, rf, seed=cfg["seed"], n_boot=bs["n_boot"], block=bs["block_days"])
# Deflated Sharpe on the judge period, where the method was picked as the best of the trials:
# every method ever judged there counts, including the optional experiments (saved outputs).
# The test period had one trial only, so there the plain probabilistic Sharpe vs 0 applies.
trials = dict(sel["candidate_sharpe"])
exp = RES / "02_development_experiments" / "selected_method.json"
if exp.exists():
    trials.update(json.loads(exp.read_text())["candidate_sharpe"])
cand = np.array(list(trials.values()))
dsr = deflated_sharpe(strat.loc[J0:J1], rf, n_trials=len(cand), var_trials_annual=float(np.var(cand, ddof=1)))
dsr0 = deflated_sharpe(st, rf, n_trials=1, var_trials_annual=0.0)       # = probabilistic Sharpe vs 0
tests = {"sharpe_diff_vs_spy": diff, "p_value_one_sided": pval,
         "deflated_sharpe_development": dsr, "probabilistic_sharpe_vs_zero": dsr0["dsr"],
         "higher_sharpe_than_spy": bool(perf(st, rf)["sharpe"] > perf(bt, rf)["sharpe"]),
         "lower_max_dd_than_spy": bool(perf(st, rf)["max_dd"] > perf(bt, rf)["max_dd"])}
(OUT / "tests.json").write_text(json.dumps(tests, indent=2))

# ------------------------------------------------------------------ yearly returns
yr = pd.DataFrame({s: (1 + r.loc[T0:T1]).groupby(r.loc[T0:T1].index.year).prod() - 1
                   for s, r in list(series.items())[:2]})
yr["difference"] = yr.iloc[:, 0] - yr.iloc[:, 1]
yr.index.name = "year"
yr.to_csv(OUT / "yearly_returns_test.csv")

# ------------------------------------------------------------------ signals (+1 / 0 per stock)
# the first test day's return is still earned by the previous year's picks
test_years = {y: cs for y, cs in w.chosen[FINAL].items() if y >= int(T0) - 1}
sig = daily_signals(md, w.sched, w.results, test_years)
sig = sig[sig.date >= T0]
sig.to_csv(OUT / "signals_test.csv.gz", index=False)
latest = sig[sig.date == sig.date.max()].sort_values("weight", ascending=False)
latest.to_csv(OUT / "signals_latest.csv", index=False)
exposure = sig.groupby("date")["weight"].sum()

# ------------------------------------------------------------------ charts
two = dict(list(series.items())[:2])
equity_chart({k: v.loc[T0:T1] for k, v in two.items()}, OUT / "equity_test.png",
             f"Out-of-sample test {T0}-{last}: final system vs SPY (start = 100)", log=False)
drawdown_chart({k: v.loc[T0:T1] for k, v in two.items()}, OUT / "drawdown_test.png",
               f"Drawdowns in the test period {T0}-{last}")
equity_chart({k: v.loc[S0:] for k, v in two.items()}, OUT / "equity_full.png",
             f"{S0}-{last} vs SPY (start = 100); shaded: out-of-sample test",
             shade=(f"{T0}-01-01", str(last), "test period"))

pd.set_option("display.width", 200)
print("\nPerformance:\n", perf_df.round(3).to_string(index=False))
print("\nYearly returns in the test period:\n", yr.round(3).to_string())
print("\nTests:", json.dumps(tests, indent=1))
print(f"\nAverage invested share in the test period: {exposure.mean():.2f}")
print("\nLatest signals:\n", latest.round(4).to_string(index=False))
