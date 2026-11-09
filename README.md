# Extreme momentum in the S&P 500

Data-Driven Models for Investment, mid-term project. Each January the system buys the S&P 500
stocks with the most extreme past returns. The holdings come from a walk-forward-validated
ensemble of 392 momentum rules, with portfolio stops and a market-trend filter. The full
methodology and results are in [STRATEGY_REPORT.md](STRATEGY_REPORT.md).

## Setup

Python 3.13.

```bash
python3.13 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

All data are in `data/`. Nothing is downloaded. All settings are in `config.yaml`, all paths
are relative to the repository root, and the only random component (the bootstrap) uses
`seed` from the config.

## Run, in order

| Step | Command | What it does | Time |
|---|---|---|---|
| 1 | `python 01_validate_data.py` | Checks adjusted prices (splits, dividends), duplicates, membership coverage, risk-free and benchmark coverage | ~15 s |
| 2 | `python 02_develop.py` | Loads data **up to 2018-12-31 only**, backtests the 392-configuration grid, runs the walk-forward and selects the final method automatically | ~20 s |
| 3 | `python 03_final_test.py` | Runs the fixed method on the full data and evaluates the out-of-sample test 2019 to 2026-10-29 once | ~15 s |

Outputs are written to `data/results/01_data_validation/`, `02_development/` and `03_final_test/`.

## Layout

```
config.yaml                 every setting (universe, costs, grid, split, selection rules, bootstrap)
01_validate_data.py         step 1
02_develop.py               step 2
03_final_test.py            step 3
src/data.py                 loading, point-in-time membership, risk-free, benchmark
src/backtest.py             annual Top-N backtest, portfolio stop, market filter, +1/0 signals
src/optimize.py             grid, walk-forward scoring and selection
src/pipeline.py             walk-forward run shared by steps 2 and 3
src/metrics.py              performance metrics, block bootstrap, Deflated Sharpe
src/plots.py                charts
strategies/default_strategy.yaml   plain-language specification of the final system
data/prices/                daily prices (five parquet parts, read together)
data/membership_intervals.parquet  point-in-time S&P 500 membership
data/no_trade_days.csv      days on which a stock could not be traded
data/TB3MS.csv              3-month T-bill (FRED), risk-free rate
data/results/               outputs of every step
docs/                       project instructions
```

## Data sources

- Prices: `Johnbrick123/sp500-data` (GitHub release). Adjusted closes, with pre-1996 history from CRSP according to the dataset README.
- Risk-free rate: FRED TB3MS.
