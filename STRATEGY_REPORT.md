# Extreme Momentum in the S&P 500: a Walk-Forward Ensemble

Data-Driven Models for Investment, mid-term project. Every number in this report is produced by
the scripts in this repository (see [README.md](README.md)).

## 1. Hypothesis

Stocks with the most extreme past returns in the S&P 500 keep outperforming over the next year.
The effect is concentrated in the extreme tail of the cross-section, so a portfolio of a few
top-ranked stocks should beat the index. Such a portfolio is very volatile and suffers deep
drawdowns in bear markets, so it needs risk management.

Two questions follow:

1. Which version of the rule should be traded? The choices are how many stocks, which lookback,
   what stop, and whether to use a market filter.
2. Can that choice be made from past data alone, without overfitting?

The project answers both with a walk-forward grid search over 392 rule configurations.

## 2. Data and validation

| Item | Choice |
|---|---|
| Prices | Daily adjusted closes (splits and dividends), 1968 to 2026-10-29, 1,895 tickers, from `Johnbrick123/sp500-data`. Pre-1996 history from CRSP. |
| Universe | Point-in-time S&P 500 members (`membership_intervals.parquet`, about 500 per day), so delisted and removed stocks are included and there is no survivorship bias. At the decision date a stock must be a member, tradeable, and have at least 200 valid daily returns in the last 252. |
| Risk-free | 3-month T-bill, FRED TB3MS, compounded daily. Used in every Sharpe ratio. |
| Benchmark | SPY total return (buy and hold), the investable S&P 500 that the strategy draws its stocks from. SPY returns are available from 1995, so **every comparison against SPY starts in 1995**. Before 1995 an equal-weight index of the point-in-time members is used only as the market-filter signal and, where shown, is labelled as such (see section 4). |
| Costs | 10 bp per trade on traded notional. Cash earns 0%. No leverage. |

`01_validate_data.py` checks that the prices are usable:

- No duplicate or missing adjusted prices.
- 1,651 raw-price moves of more than 40% disappear in the adjusted series (below 10%), so splits are adjusted.
- For 98% of long histories the adjusted total return exceeds the price return, so dividends are included.
- 99.99% of member-days have a price.
- The 675 adjusted daily moves above 50% were inspected. They are real events, such as Lehman, WorldCom, SVB and Signature Bank, so failures are in the data rather than lost to survivorship.

## 3. Sample split and timing

| Period | Years | Use |
|---|---|---|
| Train (in-sample) | 1972-2000 | Static analysis of the grid |
| Validation | 2001-2018 | Static analysis, and together with the walk-forward years it is used to choose the selection method |
| Walk-forward evaluation | 1985-2018 | Each year chosen using only earlier data; used to judge the candidate selection methods |
| **Test (out-of-sample)** | **2019 to 2026-10-29** | Run once by `03_final_test.py` after the system was fixed |

The test period covers different regimes: the 2020 crash and rebound, the 2022 bear market,
the 2023-2025 rally and the 2026 rally and correction. That is 7.8 years of daily data.

`02_develop.py` loads the data with a hard cutoff at 2018-12-31, so no choice can depend on
the test period. The final method is written to `selected_method.json` by a rule fixed in
`config.yaml`, and `03_final_test.py` only reads it.

**Execution timing.** Signals use closes up to the decision close and are executed at the next
close:

- The annual ranking is computed at the last close of December and traded at the first close of January.
- A stop breached at the close of day t is executed at the close of day t+1.
- The market filter is read at a month-end close and traded at the next close.

## 4. Why the sample starts in 1972, and why the older data are safe

**Why use data before 1995.**

1. **One decision per year.** The strategy rebalances once a year, so the sample size is the
   number of years, not of days. From 1972 there are 47 annual decisions before the test; from
   1995 there would be 22. With 392 configurations to compare, the walk-forward needs this
   history: from 1985 every choice is based on at least 13 years.
2. **Different market regimes.** The brief requires in-sample and out-of-sample periods with
   different regimes. The older data add the 1973-74 bear market, the high-inflation and
   high-rate years of 1979-82, the 1987 crash and the 1990 recession, on top of 2000-02 and 2008.
   A rule that only ever saw 1995-2018 would be tuned to two crashes.
3. **Statistical precision.** The standard error of an annual Sharpe ratio is roughly
   1/√years: about 0.15 with 47 years against 0.21 with 22. The longer sample is what makes
   differences between methods measurable (for example full grid vs Best-1, p = 0.036).

**Why the older data do not create problems.**

| Possible issue | Why it is handled |
|---|---|
| Data quality | Pre-1996 prices come from CRSP, the academic reference database. They pass the same checks as the rest (`01_validate_data.py`): adjusted for splits and dividends, no duplicates, 99.99% of member-days priced. |
| Survivorship | The point-in-time membership file covers the whole sample, so stocks that later failed or were removed are in the universe in the years they were members. |
| No SPY before 1995 | SPY is never replaced silently. (a) For **performance comparisons** we use SPY only from 1995. Train 1972-2000 is also shown against the equal-weight member index, labelled as such. That index is a harder benchmark than the S&P 500 in those decades because of the equal-weight premium, so the comparison is conservative. (b) For the **market filter** the equal-weight index is only a trend signal ("is the market above its 200-day average?"). It is computed each day from data available that day, so it adds no lookahead. |
| Different market structure (higher costs, no decimal prices before 2001) | All trades pay 10 bp. Real costs in the 1970s were higher. This affects only the in-sample years, not the test, and the system trades about once a year per position. It is listed as a limitation. |
| Leakage into the test | The older data are used only for training and validation. `02_develop.py` cannot load data after 2018, and each walk-forward year uses only earlier returns. |

**Robustness.** The final method (the full-grid ensemble) does not use past performance to
choose its holdings. Its trades are therefore identical whether the history starts in 1972 or
in 1995; the older data only serve to *select* it and to measure it.

## 5. The trading system

### Building block: one momentum rule

1. **Rank.** At the December close, rank eligible stocks by total return over the lookback
   window, L months = 21·L trading days. For a stock with a shorter history, use the first price
   in the window. This order is identical to ranking by the robust z-score of log excess
   returns, (r − median) / MAD.
2. **Pick.** Buy the top N at the next close with equal weights, and hold without rebalancing.
3. **Portfolio stop.** If the portfolio value closes at or below (1 − s) times the January entry
   value, sell everything at the next close and hold cash until January.
4. **Market filter (optional).** At every month-end close, compare the benchmark total-return
   index with its 200-day simple moving average. Below the average, sell the picks at the next
   close. Back above it, buy the same picks again at equal weights. A stopped portfolio stays
   in cash.

### The grid: 392 configurations

| Parameter | Values |
|---|---|
| N holdings | 2, 3, 4, 5, 7, 10, 20 (at least 2 assets) |
| Lookback L | 3, 6, 9, 12 months |
| Portfolio stop s | none, 10%, 15%, 20%, 25%, 35%, 50% |
| Market filter | off, on |

### The final system: the full-grid ensemble, step by step

The final system does not trade one configuration. It trades all 392 at once, each with the
same capital: think of 392 small sub-portfolios managed side by side.

**Each January (decision at the December close, trades at the next close):**

1. Compute the momentum ranking of the eligible S&P 500 stocks four times, once for each
   lookback (3, 6, 9 and 12 months).
2. Give each of the 392 sub-portfolios 1/392 of the capital. A sub-portfolio with lookback L and
   N holdings buys the top N of the L-month ranking with equal weights, so each of its stocks
   gets 1/(392·N) of the capital.
3. A stock's total weight is the sum over all sub-portfolios that buy it. Stocks that rank high
   on several lookbacks are bought by many sub-portfolios and get the most capital; a stock
   ranked 15th on one lookback is only in the N = 20 sub-portfolios and gets very little.
4. Sub-portfolios with the market filter on start in cash if the market index (SPY from 1995)
   is below its 200-day average at the December close.

**During the year:**

- Each sub-portfolio applies its own stop. A 10% stop exits early in a bad start; a 50% stop
  or no stop almost never exits.
- Each sub-portfolio with the filter on checks the market index (SPY from 1995) against its
  200-day average at every month-end. Half of the capital follows the market trend and half ignores it.
- The overall exposure therefore falls gradually as the portfolio loses value or the market
  turns down. There is no single all-or-nothing switch.

**Signal for each stock and each day:**

- **+1 (long)** if at least one sub-portfolio holds the stock at that close;
- **0 (flat)** otherwise.

There is no −1 (short) leg; the system is long-only by design. `03_final_test.py` writes the
daily signal and weight of every stock to `signals_test.csv.gz`.

**Example, January 2026.** SPY was above its 200-day average, so all sub-portfolios invested.
SanDisk ranked first on all four lookbacks, so every sub-portfolio bought it, for a weight of
22.5%. Western Digital (17.1%) and Micron (13.0%) ranked in the top five on at least three
of the four lookbacks. Then come Warner Bros. Discovery (8.6%), Albemarle (7.6%) and Seagate (7.0%). Below
those, about 35 more stocks, each weighted under 3%, come from the larger-N sub-portfolios.
Six stocks hold about 76% of the capital, so the portfolio stays concentrated in the extreme
tail, which is the source of the edge, while the larger-N sub-portfolios add diversification.

**Why an ensemble instead of the best configuration?** Section 6 shows that the configuration
that did best in the past does not do best next. The ensemble does not need to know which one
will work, and it is selected by the walk-forward because it generalised best.

## 6. Optimisation: walk-forward selection (development, data up to 2018)

### Method

Every January from 1985, each of the 392 configurations is scored by its Sharpe ratio on all
its returns up to the decision close (expanding window from 1972). Six selection methods are
compared, all fixed in `config.yaml` before any result was seen:

- trade the single best configuration (Best-1);
- trade an equal-capital ensemble of the top 5, 10 or 20;
- trade the configuration with the best average over its grid neighbourhood;
- trade all 392 (the full-grid ensemble).

The rule picks the method with the highest Sharpe over 1985-2018.

### Static picture: the best parameters are not stable

| Diagnostic (`static_configs.csv`) | Value |
|---|---|
| Correlation of configuration Sharpe, train vs validation | **−0.23** (Spearman −0.24) |
| Market filter, mean Sharpe train / validation | off 0.50 / 0.27, on 0.38 / 0.55 |
| Market filter, mean validation max drawdown | off −65%, on −36% |
| N holdings 2 → 20, mean validation max drawdown | −59% → −42% |

The configurations that did best in 1972-2000 did slightly *worse* than average in 2001-2018.
The parameter surface is mostly noise, so picking its maximum is overfitting.

The market filter is the clearest case. In the 1970s-1990s it cost return, because corrections
were short. In 2001-2018 it halved the drawdowns of 2000-2002 and 2008. A selection based on
the past alone does not see this in time: the walk-forward's top 10 contain almost no filtered
configurations before 2010 (`walk_forward_choices.csv`).

### Walk-forward results, 1985-2018

| Method | CAGR | Vol | Sharpe | Max DD |
|---|---:|---:|---:|---:|
| Best-1 | 11.3% | 20.9% | 0.46 | −64.9% |
| Ensemble top-5 | 13.8% | 22.2% | 0.55 | −62.3% |
| Ensemble top-10 | 13.7% | 22.8% | 0.54 | −65.0% |
| Ensemble top-20 | 14.7% | 23.4% | 0.56 | −65.2% |
| Neighbourhood best | 10.0% | 31.7% | 0.36 | −69.0% |
| **Full-grid ensemble (selected)** | **15.6%** | **20.4%** | **0.65** | **−46.6%** |
| *Reference: Top 3, 12 months, 35% stop* | 17.8% | 30.9% | 0.58 | −74.4% |
| Benchmark (EW members to 1994, SPY after) | 11.3% | 17.9% | 0.50 | −55.2% |

The full-grid ensemble beats picking the single best configuration (Sharpe +0.19, block
bootstrap one-sided p = 0.036) and the top-10 ensemble (+0.12, p = 0.050). Against the original
Top 3 rule it has a similar Sharpe with a drawdown 28 points smaller. Its comparison with SPY is
in section 7.

**What the optimisation found.** The walk-forward search does not pick a set of parameters;
it picks the method of choosing parameters. Because the best parameters are not stable over
time, the method that generalises is to diversify across the whole grid rather than bet on its
maximum. Other windows and objectives (rolling 10 and 15 years, Calmar) were checked on the
development data. One (rolling 15-year Sharpe, top 10) reached a slightly higher Sharpe (0.68) but with a much deeper drawdown (−61%), so the pre-registered setting was kept.

## 7. Results: train, validation and test against SPY

Final system (full-grid ensemble) against SPY buy and hold, costs included. Train and
validation are in-sample; the test was run once.

| Period | | $100 becomes | CAGR | Vol | Sharpe | Max DD | Profit factor | Sharpe diff (p) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| **Train** 1995-2000 | Strategy | 572 | 33.7% | 29.4% | **0.96** | −31.3% | 1.21 | +0.11 (0.34) |
| | SPY | 315 | 21.0% | 18.4% | 0.86 | **−19.0%** | 1.22 | |
| **Validation** 2001-2018 | Strategy | 495 | 9.3% | 17.7% | **0.52** | **−40.8%** | 1.11 | +0.20 (0.13) |
| | SPY | 269 | 5.7% | 19.0% | 0.31 | −55.2% | 1.08 | |
| **Test (OOS)** 2019-2026* | Strategy | 636 | 26.7% | 30.4% | **0.84** | −40.8% | 1.20 | +0.06 (0.39) |
| | SPY | 345 | 17.2% | 19.2% | 0.78 | **−33.7%** | 1.19 | |

\* To 2026-10-29. Sharpe diff: strategy minus SPY, paired block bootstrap (63-day blocks,
5,000 draws), one-sided p-value. Risk-free: 3-month T-bill.

The full train period 1972-2000 can only be compared with the equal-weight member index
before 1995: strategy CAGR 16.7%, Sharpe 0.54, max DD −38.4%, against 15.9%, 0.62, −43.8%
(`in_sample_vs_benchmark.csv`). Over 1995-2018 as a whole the strategy has Sharpe 0.66 against
0.45 for SPY (p = 0.088), with max DD −46.6% against −55.2%. Equity curves: `equity_train_validation.png`
(1972-2018), `equity_development.png` (1995-2018) and `equity_test.png` (test).

The strategy earns more than SPY in every period and has a higher Sharpe in every period, but
none of the differences is statistically significant on its own. Its drawdown is smaller than
SPY's in validation and larger in train and test.

### Test period in detail (2019 to 2026-10-29)

| | CAGR | Vol | Sharpe | Max DD | Calmar | Profit factor | Beta to SPY |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Full-grid ensemble** | **26.7%** | 30.4% | **0.84** | −40.8% | 0.66 | 1.20 | 0.81 |
| SPY | 17.2% | 19.2% | 0.78 | −33.7% | 0.51 | 1.19 | 1.00 |
| *Reference Top 3 / 12m / 35% (not selected)* | 71.3% | 49.1% | 1.29 | −46.9% | 1.52 | 1.28 | 1.53 |

$100 invested in January 2019 grows to $636, against $345 for SPY (`equity_test.png`).

| Year | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 YTD |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Ensemble | +17.9% | +24.9% | +54.3% | −13.1% | +6.9% | +34.4% | +12.2% | +99.6% |
| SPY | +31.2% | +18.4% | +28.7% | −18.2% | +26.2% | +24.9% | +17.7% | +13.7% |

**Statistical tests on the test period** (`tests.json`):

| Test | Result |
|---|---|
| Sharpe difference vs SPY, block bootstrap (63-day blocks, 5,000 draws) | +0.06, one-sided p = 0.39: not significant |
| Deflated Sharpe ratio (6 candidate methods) | 0.98 |
| Probabilistic Sharpe vs zero | 0.99 |

**Reading the results:**

- The strategy has real skill against zero (DSR 0.98) and beat SPY in return. Its risk-adjusted
  edge over SPY is small and not significant.
- Most of the excess return comes from 2026. Over the full years 2019-2025 the ensemble has
  Sharpe 0.76 against 0.77 for SPY, with a smaller drawdown (−30.0% vs −33.7%).
- The test's maximum drawdown (−40.8%, June-July 2026) came right after a +100% run in
  concentrated memory and storage stocks (SNDK, WDC, MU, STX). This is the tail risk of
  extreme momentum: the filter and the stops cannot react to a sharp reversal within a month.
- It falls in 2022 by less than SPY (−13% vs −18%) thanks to the market filter, and lags in
  narrow-leadership years (2019, 2023) when last year's extremes reverse.
- **Bonus (superior risk-adjusted performance): not achieved.** The Sharpe is higher but not
  significantly, and the max drawdown is deeper than SPY's.
- The rule selected in development gives up a large part of the return of the original Top 3
  rule. That is the cost of choosing a robust method on past data instead of the most
  concentrated rule. The development data did not favour the Top 3 rule (Sharpe 0.58 vs 0.65,
  drawdown −74%), and we report this rather than switch after seeing the test.

## 8. Pitfalls

| Pitfall | Treatment |
|---|---|
| Lookahead bias | Decide at close t, trade at close t+1, for the annual ranking, the stops and the filter. Walk-forward scores use only returns up to the decision close. `02_develop.py` cannot load data after 2018. |
| Benchmark before 1995 | SPY is used for all comparisons from 1995. The equal-weight member index before 1995 is labelled as such and is used only as a trend signal (section 4). |
| Survivorship bias | Point-in-time membership, including later-delisted stocks. Failures (Lehman, WorldCom, SVB) are in the data, and a delisted stock is held as cash at its last price. |
| Overfitting | Train/validation instability measured (−0.23); selection made at the method level and judged walk-forward; the selected method has no free parameters to tune; Deflated Sharpe reported. |
| Data snooping | Grid, candidate methods and selection rule written in `config.yaml` before results; test run once; results reported whether favourable or not, including the rule that was not selected. Every choice is made by code with a hard data cutoff at 2018. |
| Pretrained model leakage | No pretrained model is used. All parameters are estimated from this dataset. |
| Costs | 10 bp per trade, including stop exits and filter switches. |

## 9. Weaknesses

- The edge over SPY is not statistically significant out of sample. Volatility is about 1.5× SPY's.
- Returns are concentrated in a few years and a few stocks. One year (2026) drives most of the outperformance.
- The month-end filter is slow against sharp reversals. The portfolio stop only acts on the whole portfolio.
- Long-only: there is no −1 leg, so the system is not market-neutral (beta 0.81).
- Equal capital across configurations does not use any information on which ones work. A shrinkage weighting could be explored, at the risk of reintroducing the overfitting the ensemble avoids.
- Share classes of the same company (for example GOOG and GOOGL) can both be picked.
- Costs are a flat 10 bp. Real costs before the 2000s were higher, so in-sample returns of the early decades are somewhat overstated.

## 10. Compliance with the project brief

| Requirement | Where it is met |
|---|---|
| Full workflow: idea, data, validation, features, strategy, backtest, OOS validation, evaluation | Sections 1-7; scripts `01` to `03` |
| Prices adjusted for splits and dividends, validated | Section 2, `01_validate_data.py` |
| Frequency at least weekly; IS and OOS with different regimes; at least 4 years for daily data | Daily data; test 7.8 years with the 2020 crash, the 2022 bear market and the 2023-26 rallies; in-sample from 1972 (section 4) |
| Discrete +1 / 0 / −1 signal, explicit logic and thresholds | Section 5. Long-only: +1 / 0, no −1. Thresholds: top N, lookback, stop levels, 200-day SMA at month-ends |
| At least 2 assets | N ≥ 2 in every configuration; the ensemble buys about 40-50 stocks each January |
| At least one AI technique or optimisation method; ensembles encouraged | Walk-forward grid search over 392 configurations and six selection methods; the selected system is an ensemble (section 6) |
| Execution timing without lookahead | Section 3: decide at close t, trade at close t+1 |
| Transaction costs and position sizing stated | 10 bp per trade; equal capital per configuration, equal weight inside it; no leverage, cash at 0% |
| Tuning only on in-sample / validation or walk-forward; OOS used once | `02_develop.py` with a hard cutoff at 2018; selection rule in `config.yaml`; `03_final_test.py` evaluates once |
| Metrics IS and OOS against a justified benchmark | Section 7: CAGR, volatility, Sharpe (T-bill risk-free), max drawdown, profit factor, against SPY |
| Equity curve starting at 100 with the benchmark on the same chart | `equity_test.png`, `equity_development.png`, `equity_train_validation.png` |
| Pitfalls: overfitting, lookahead, survivorship, data snooping, pretrained leakage | Section 8 |
| Statistical test of the Sharpe difference (bonus) | Block bootstrap and Deflated Sharpe (section 7); bonus not claimed |
| Repository: scripts, shared code in `src/`, data and outputs included, single config, fixed seed, relative paths, environment, README | See [README.md](README.md), `config.yaml`, `requirements.txt` (Python 3.13) |
| Presentation: contribution statement and AI tools used | To be added to the slides |

## 11. Files

See [README.md](README.md) for setup, run order and layout. The plain-language specification
of the final system is in [strategies/default_strategy.yaml](strategies/default_strategy.yaml).
