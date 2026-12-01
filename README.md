# Extreme momentum in the S&P 500

Mid-term project for Data-Driven Models for Investment (Group 8), by Edoardo Cocciò, Mattia
Sebastiani, Simone Filosofi and Matteo Perrucci. November 2026.

Every January the system buys the S&P 500 stocks with the most extreme past returns. The
holdings come from a walk-forward ensemble of 392 momentum rules, each with a portfolio stop
and a market-trend filter. We built it on data up to 2018 and ran the 2019 to October 2026
test once.

| | Strategy | SPY |
|---|---|---|
| Annual return, test 2019 to Oct 2026 | **26.7%** | 17.2% |
| Sharpe ratio, test | **0.84** | 0.78 |
| Max drawdown, test | −40.8% | −33.7% |
| $100 invested, 1995 to 2018 | **$2,833** | $847 |

The full report is [submission/project/docs/report.pdf](submission/project/docs/report.pdf) and
the slides are [submission/presentation.pptx](submission/presentation.pptx).

![Out-of-sample test, 2019 to October 2026: $100 in the strategy against SPY (log scale) and drawdowns.](submission/project/docs/figures/equity_test.png)
*Out-of-sample test, 2019 to October 2026: $100 in the strategy against SPY (log scale) and drawdowns.*

## The idea

Momentum means that stocks that rose a lot tend to keep rising for some months. Our hypothesis
is that inside the S&P 500 the effect is strongest for the few stocks with the most extreme
past returns. So every January we buy a handful of them, with rules that cut the risk when the
portfolio or the market falls.

The rule has open settings: how many stocks to hold, how far back to look, when to stop out,
whether to step aside in a falling market. The second question is whether past data can
choose them reliably.

## Data

- Daily adjusted prices for 1,895 stocks over 59 years, 1968 to 2026 (12.3 million rows).
- Index membership as it was on each date, about 500 members a day, so companies that later
  failed (Lehman, WorldCom, SVB) are included.
- Checked before use: no duplicates or missing prices, 1,651 stock splits confirmed as
  corrected, dividends included in 98% of long histories.
- Benchmark: SPY with dividends reinvested. Risk-free rate: 3-month Treasury bill (FRED TB3MS).

| Period | Years | Role |
|---|---|---|
| Train | 1972 to 2000 | study the 392 versions |
| Validation | 2001 to 2018 | check they still work |
| Walk-forward | 1985 to 2018 | choose the system |
| Test | 2019 to Oct 2026 | run once |

## Method

**One rule, four settings.** At the last close of December, rank the index members by their
return over the last L months and buy the top N in equal amounts for the year. If the portfolio
falls s below its January value, sell everything and wait in cash until next January. With the
market filter on, at each month-end sell when SPY is below its 200-day average and buy again
when it is back above.

![One year of the rule: decide, trade, check the stop and the filter, rebalance next January.](submission/project/docs/figures/timeline.png)
*One year of the rule: decide, trade, check the stop and the filter, rebalance next January.*

| Setting | Values | Count |
|---|---|---|
| N, number of stocks | 2, 3, 4, 5, 7, 10, 20 | 7 |
| L, months of past return | 3, 6, 9, 12 | 4 |
| s, portfolio stop | none, 10%, 15%, 20%, 25%, 35%, 50% | 7 |
| Market filter | off, on | 2 |

7 × 4 × 7 × 2 = **392 versions** of the rule.

**Choosing among them.** We did not take the settings from one backtest. Every January from
1985 to 2018 we scored each version on its past returns only (Sharpe ratio), applied one of six
ways of choosing (best single version; best 5, 10 or 20; best neighbourhood in the grid; all
392 with equal capital) and recorded how the choice did the following year. The way of
choosing with the highest walk-forward Sharpe wins. Candidates and rule were fixed before any
result.

**Finding: past winners do not repeat.** The fifth of versions with the best Sharpe in train
(0.64) became the worst group in validation (0.28). Holding all 392 reached a Sharpe of 0.65,
above every method that tries to choose, with a maximum drawdown of −47% against −62% to −69%
for the others. So the final system holds every version.

![The 392 versions grouped by their train Sharpe: the best fifth in train became the worst in validation.](submission/project/docs/figures/stability.png)
*The 392 versions grouped by their train Sharpe: the best fifth in train became the worst in validation.*

![Walk-forward Sharpe of the six ways of choosing](submission/project/docs/figures/methods.png)
*Walk-forward Sharpe 1985 to 2018 for the six ways of choosing: holding all 392 wins.*

**The final system.** Each version gets 1/392 of the capital. A stock's signal is +1 when at
least one live version holds it and 0 otherwise; the system only buys. Decisions are made at
one close and traded at the next, with 10 bp per trade and no leverage. A stock at the top of
all four rankings can reach 22.5% of the portfolio; in January 2026 six stocks held about 76%.

## Results

**In sample, 1995 to 2018** (costs included):

| | Train 1995–2000 | | Validation 2001–2018 | |
|---|---|---|---|---|
| | Strategy | SPY | Strategy | SPY |
| Annual return | 33.7% | 21.0% | 9.3% | 5.7% |
| Sharpe ratio | 0.96 | 0.86 | 0.52 | 0.31 |
| Max drawdown | −31.3% | −19.0% | −40.8% | −55.2% |

Return and Sharpe beat SPY in both periods, but the Sharpe differences (+0.11, p = 0.34 and
+0.20, p = 0.13) are not statistically significant.

![In sample, 1995 to 2018: $100 grew to $2,833 against $847 for SPY.](submission/project/docs/figures/equity_in_sample.png)
*In sample, 1995 to 2018: $100 grew to $2,833 against $847 for SPY.*

**Out of sample, 2019 to October 2026**, run once: 26.7% a year against 17.2%, Sharpe 0.84
against 0.78, drawdown −40.8% against −33.7%. Most of the extra return came in 2026: until 2025
the two Sharpe ratios were the same (0.76 vs 0.77), then a few memory stocks doubled the
portfolio and caused its largest fall. The risk rules did help when the market fell: in the 31
months SPY fell, the strategy lost 1.7% on average against 3.8%.

![Return in each test year (2026 through October).](submission/project/docs/figures/yearly_returns.png)
*Return in each test year (2026 through October).*

## Additions tested, not selected

Tried after the system was fixed and judged on data up to 2018 only.

- **AI reading of the Beige Book.** A pretrained language model (Jev, TypeSafe AI) read 348
  Fed Beige Book summaries and labelled economic activity as expanding, flat or contracting.
  The market filter stepped out while the latest report said contracting. It arrived too late,
  because a report describes the previous weeks, and a plain word count agreed with the model on
  89% of reports.
- **Volatility targeting.** Scale exposure down when realised volatility is above target, with
  no leverage. Smaller drawdown, slightly lower Sharpe.

| Walk-forward 1985–2018 | Sharpe | Max DD |
|---|---|---|
| All 392 (selected) | **0.65** | −46.6% |
| + Beige Book, level of activity | 0.63 | −52.7% |
| + Beige Book, change in tone | 0.60 | −45.5% |
| + Volatility targeting | 0.63 | −35.2% |

The selection rule looks at Sharpe only, so we kept the original and did not rerun the test.
The final system uses no AI model.

## Pitfalls and how we address them

- **Lookahead bias:** decide at one close, trade at the next. The development code cannot load
  data after 2018.
- **Survivorship bias:** index membership as it was on each day, failed companies included.
- **Overfitting:** we measured that past winners do not repeat and chose a system with no tuned
  setting.
- **Data snooping:** candidates and selection rule fixed before results, test run once. We did
  not switch to our initial top-3 idea, even though it earned more in the test.
- **Pretrained model leakage:** the final system uses no pretrained model. A sector-cap test was
  discarded because its labels leaked survival.

## Conclusion

Past performance does not identify the best version of the rule, and holding all of them beat
every way of choosing. The system lost less than half of what SPY lost in falling months and
returned 26.7% a year against 17.2% out of sample, but we did not prove an edge per unit of
risk. Three trade-offs were deliberate: the portfolio is concentrated (up to 22.5% in one
stock, volatility 1.5 times SPY's), trading only in January keeps costs low, and monthly checks
avoid whipsaws at the price that the stop does not protect gains. A next step would be to split
the capital into twelve monthly tranches, so the result no longer depends on a single trading
date.

## Repository

| Folder | Contents |
|---|---|
| [`submission/`](submission/) | What we hand in: the project in `submission/project/` (code, data, results, report) and `submission/presentation.pptx` |
| [`develop/`](develop/) | Working copy from development, with the technical report, specs and other material that is not part of the submission |

To reproduce the results (Python 3.13, all data included, nothing is downloaded):

```bash
cd submission/project
python3.13 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python 01_validate_data.py   # data checks
python 02_develop.py         # data up to 2018: backtests, walk-forward, selection
python 03_final_test.py      # out-of-sample test, 2019 to Oct 2026
```

Details on each step, the optional experiments and the code layout are in
[submission/project/README.md](submission/project/README.md).
