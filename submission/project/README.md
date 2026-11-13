# Extreme momentum in the S&P 500

Mid-term project for Data-Driven Models for Investment, by Edoardo Cocciò, Mattia Sebastiani,
Simone Filosofi and Matteo Perrucci. Each January the system buys the
S&P 500 stocks with the most extreme past returns. The holdings come from an ensemble of 392
momentum rules with portfolio stops and a market-trend filter, chosen by walk-forward
validation. The report is [docs/report.pdf](docs/report.pdf). Longer methodology notes are in
[STRATEGY_REPORT.md](STRATEGY_REPORT.md).

## Setup

You need Python 3.13.

```bash
python3.13 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

All data are in `data/`, so the scripts download nothing. Every setting is in `config.yaml`.
Paths are relative to the repository root. The bootstrap is the only random component and it
uses `seed` from the config.

## Run

Run the three scripts from the repository root, in this order:

```bash
python 01_validate_data.py
python 02_develop.py
python 03_final_test.py
```

| Step | Script | What it does | Time | Outputs |
|---|---|---|---|---|
| 1 | `01_validate_data.py` | Checks adjusted prices (splits, dividends), duplicates, membership coverage, and risk-free and benchmark coverage | ~15 s | `data/results/01_data_validation/` |
| 2 | `02_develop.py` | Loads data up to 2018-12-31 only, backtests the 392 configurations, runs the walk-forward and selects the final method | ~20 s | `data/results/02_development/` |
| 3 | `03_final_test.py` | Runs the method selected in step 2 on the full data and evaluates the out-of-sample test, 2019 to 2026-10-29 | ~15 s | `data/results/03_final_test/` |

Step 3 reads `selected_method.json` written by step 2, so step 2 must run first. The saved
outputs of all steps are already in the repository, and rerunning reproduces the same numbers.

## Optional experiments

Three additions were tested in development and lost to the full-grid ensemble. They are off
by default. To run any subset:

```bash
python 02_develop.py --experiments beige beige_change vol_target
```

| Flag | Candidate added to the contest |
|---|---|
| `beige` | Full grid plus 196 configurations filtered by the Beige Book activity level, as labelled by the Jev decision model |
| `beige_change` | The same, filtered by the change in tone against the previous Beige Book |
| `vol_target` | Full-grid ensemble, scaled down when its realised volatility is above its own average |

With the flag, outputs go to `data/results/02_development_experiments/`. The results of the
three main steps, and the method step 3 reads, stay as they are. The experiment settings are
under `beige_book` and `vol_target` in `config.yaml`.

Checks for the experiment code:

```bash
python -m src.beige                  # Beige Book labels and their timing
python -m src.voltarget              # volatility-targeting rule
python -m unittest discover tests    # Jev request helper
```

### Rebuilding the Beige Book labels

You do not need this to run anything above. The experiments read the saved labels in
`data/beige_book/`. `support_scripts/experiment_build_beige_book.py` produced them once by downloading the summaries
and asking the Jev decision model to label each one. Jev's answers vary between calls, so a
rerun may change a few labels. The script reads the API key from the environment variable
`TYPESAFE_API_KEY`. To rerun it, delete the saved files, then:

```bash
cp .env.example .env                 # then replace the placeholder in .env with your key
set -a && source .env && set +a      # load the key into the environment
python support_scripts/experiment_build_beige_book.py
```

`.env` is ignored by git. Do not commit it or include it in the submission.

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
src/beige.py                experiment: Beige Book labels, regime filters, word-count baseline, self-check
src/voltarget.py            experiment: volatility targeting of a return series, self-check
src/jev.py                  request helper for the Jev decision model (used by support_scripts/experiment_build_beige_book.py only)
support_scripts/experiment_build_beige_book.py   rebuilds the Beige Book labels (network and API key)
support_scripts/make_report_figures.py           builds the report figures in docs/figures/ from the saved results
.env.example                placeholder for the API key used by support_scripts/experiment_build_beige_book.py
tests/                      unit tests of the request helper
strategies/default_strategy.yaml   plain-language specification of the final system
data/prices/                daily prices (five parquet parts, read together)
data/membership_intervals.parquet  point-in-time S&P 500 membership
data/no_trade_days.csv      days on which a stock could not be traded
data/TB3MS.csv              3-month T-bill (FRED), risk-free rate
data/beige_book/            Beige Book national summaries and their Jev labels
data/results/               outputs of every step
docs/                       final report (report.pdf, source report.tex) and its figures, rebuilt from the
                            saved results by: python support_scripts/make_report_figures.py
```

## Data sources

- Prices: `Johnbrick123/sp500-data` (GitHub release). Adjusted closes, with pre-1996 history from CRSP according to the dataset README.
- Risk-free rate: FRED TB3MS.
- Beige Book summaries: Hugging Face dataset `incrediblecrab/us-federal-reserve-beige-book`
  (pinned revision in `config.yaml`). The text is by the Board of Governors of the Federal
  Reserve System; 107 of the older summaries are transcriptions by the Federal Reserve Bank of
  Minneapolis. Used here for research purposes.
