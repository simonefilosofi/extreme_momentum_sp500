# Extreme momentum in the S&P 500: a walk-forward ensemble

**Authors:** Edoardo Cocciò, Mattia Sebastiani, Simone Filosofi, Matteo Perrucci<br>
**Course:** Data-Driven Models for Investment, mid-term project

Every number in this report is produced by the scripts in this repository (see
[README.md](README.md)).

> **At a glance**
>
> - **What it is.** Once a year, buy the few S&P 500 stocks with the largest past returns, with
>   rules that cut the risk when the portfolio or the whole market falls.
> - **How it was chosen.** We tested 392 versions of the rule on data up to 2018 and let a rule
>   fixed in advance decide how to use them. The winner holds all 392 versions at once, each
>   with the same share of the capital.
> - **Out-of-sample result (2019 to 2026-10-29, run once).** $100 became $636, against $345
>   for SPY, the ETF that tracks the S&P 500. That is 26.7% a year against 17.2%, with a
>   largest fall of −40.8% against −33.7%.
> - **Caveat.** Per unit of risk the strategy is only slightly better than SPY, and the
>   difference is not statistically significant ([section 7](#7-results-against-spy)). Most of
>   the extra return comes from 2026.

## Contents

1. [The idea](#1-the-idea)
2. [Data](#2-data)
3. [How the sample is split](#3-how-the-sample-is-split)
4. [Why the sample starts in 1972](#4-why-the-sample-starts-in-1972)
5. [The trading system](#5-the-trading-system)
6. [Choosing the system with data up to 2018](#6-choosing-the-system-with-data-up-to-2018)
7. [Results against SPY](#7-results-against-spy)
8. [Pitfalls](#8-pitfalls)
9. [Weaknesses](#9-weaknesses)
10. [Compliance with the project brief](#10-compliance-with-the-project-brief)
11. [Files](#11-files)

## 1. The idea

Momentum is the tendency of stocks that went up a lot to keep going up for a while. Our
hypothesis is that, inside the S&P 500, this effect is strongest for the few stocks with the
most extreme past returns. A portfolio of a handful of top-ranked stocks should therefore beat
the index over the following year.

Such a portfolio is also risky: it swings a lot and can lose heavily in a falling market. So
it needs rules that cut the risk.

That leaves two questions:

1. Which version of the rule should we trade? We have to choose how many stocks to buy, how far
   back to measure past returns, when to cut losses, and whether to step aside when the whole
   market is falling.
2. Can we make that choice from past data alone, without fooling ourselves?

We answer both by testing 392 versions of the rule and letting the data up to 2018 decide how
to use them. The years from 2019 are kept aside and used only once, at the end.

## 2. Data

- **Prices.** Daily closing prices from 1968 to 2026-10-29 for 1,895 tickers, from
  `Johnbrick123/sp500-data`. The prices are *adjusted*: they are corrected for stock splits and
  include dividends, so a split does not look like a crash. History before 1996 comes from
  CRSP, the standard academic database.
- **Universe.** The stocks that were in the S&P 500 on each day
  (`membership_intervals.parquet`, about 500 per day). Companies that later failed or left the
  index are included in the years they were members. To be bought, a stock must:
  - be a member on the decision day;
  - be tradeable;
  - have at least 200 valid daily returns in the last 252 trading days (about one year).
- **Risk-free rate.** The 3-month US Treasury bill rate (FRED series TB3MS). It is the return
  of holding safe cash, and we use it whenever we measure return per unit of risk.
- **Benchmark.** SPY, the ETF that tracks the S&P 500, bought and held with dividends
  reinvested. It is the natural comparison because the strategy picks its stocks from the same
  index and SPY is what an investor could actually buy instead. SPY data start in 1995, so
  every comparison with SPY starts in 1995.
- **Costs.** Every trade pays 10 basis points of the amount traded. A basis point (bp) is
  0.01%, so 10 bp is 0.10%. Cash earns 0%. No borrowing (no leverage).

Before 1995 there is no SPY. For those years we build an *equal-weight member index*: the
average return of all S&P 500 members, each with the same weight. We use it only as a signal
of the market trend and, where it appears in a table, we label it.

### Checking the data

`01_validate_data.py` checks that the prices can be trusted:

- No duplicate or missing adjusted prices.
- 1,651 jumps of more than 40% in the raw prices become smaller than 10% in the adjusted
  prices. These are splits, and they are corrected.
- For 98% of the long histories the adjusted return is higher than the raw price return, so
  dividends are included.
- 99.99% of the days on which a stock was a member have a price.
- We inspected the 675 adjusted daily moves above 50%. They are real events such as Lehman,
  WorldCom, SVB and Signature Bank, so company failures are in the data.

## 3. How the sample is split

We call *in-sample* the data used to design the system and *out-of-sample* (OOS) the data
kept aside to test it.

| Period | Years | Use |
|---|---|---|
| Train (in-sample) | 1972-2000 | Study how the 392 versions behave |
| Validation (in-sample) | 2001-2018 | Check whether what worked in train still works later |
| Walk-forward evaluation | 1985-2018 | Compare the ways of choosing among the versions (section 6) |
| **Test (out-of-sample)** | **2019 to 2026-10-29** | Run once by `03_final_test.py`, after the system was fixed |

The test period is 7.8 years of daily data and contains very different markets: the 2020
crash and rebound, the 2022 bear market, the 2023-2025 rally and the 2026 rally and correction.

`02_develop.py` cannot read any data after 2018-12-31, so no design choice can depend on the
test period. It writes the chosen method to `selected_method.json`, following a rule fixed in
`config.yaml`. `03_final_test.py` only reads that file.

### When decisions are made and when trades happen

Using information before it was available is called *lookahead bias*. To avoid it, every
decision uses prices up to the close of one day, which we call day t, and the trade happens at
the close of the next trading day, t+1:

- The yearly ranking is computed at the last close of December and traded at the first close
  of January.
- A stop triggered at the close of day t is executed at the close of day t+1.
- The market filter is read at the last close of a month and traded at the next close.

## 4. Why the sample starts in 1972

### Why we use data from before 1995

1. **One decision per year.** The strategy changes its stocks once a year, so what counts is
   the number of years. From 1972 there are 47 yearly decisions before the test. From 1995
   there would be 24. With 392 versions to compare we need the longer history: from 1985 every
   choice rests on at least 13 years.
2. **Different markets.** The older data add the 1973-74 bear market, the high inflation of
   1979-82, the 1987 crash and the 1990 recession to the crashes of 2000-02 and 2008. A rule
   that only saw 1995-2018 would be shaped by two crashes.
3. **Precision.** The uncertainty of a yearly Sharpe ratio (defined in section 6) shrinks with
   the square root of the number of years: about 0.15 with 47 years against 0.20 with 24.

### Why the older data are safe to use

- **Data quality.** Prices before 1996 come from CRSP and pass the same checks as the rest
  (section 2).
- **Survivorship bias** (testing only on companies that survived). The membership file covers
  the whole sample, so stocks that later failed are in the universe in the years they were
  members.
- **No SPY before 1995.** Performance is compared with SPY only from 1995. Train 1972-2000 is
  also shown against the equal-weight member index, labelled as such. For the market filter,
  that index is only a trend signal computed each day from data available that day.
- **Trading was more expensive in the past.** All trades pay 10 bp, and real costs in the
  1970s were higher. This affects only the in-sample years, and the system trades about once a
  year per position. It is listed as a weakness.
- **Leaking into the test.** The older data are used only in-sample. `02_develop.py` cannot
  load data after 2018.

The final system (section 5) does not use past performance to choose its stocks. Its trades
are the same whether the history starts in 1972 or in 1995. The older data only serve to
choose it and to measure it.

## 5. The trading system

### The building block: one momentum rule

One rule is described by four settings. We call them N, L, s and the market filter.

1. **Rank.** At the last close of December, rank the eligible stocks by their total return
   over the last L months. L is the *lookback*. One month counts as 21 trading days.
2. **Pick.** Buy the top N stocks at the next close, the same amount of each, and hold them
   without rebalancing.
3. **Portfolio stop.** s is the loss at which we give up for the year. If the portfolio closes
   at or below (1 − s) times its value at the January entry, sell everything at the next close
   and stay in cash until the next January. With s = 20%, that is a portfolio worth 80 or less
   for every 100 invested in January.
4. **Market filter (optional).** At the last close of every month, compare the market index
   with its average over the last 200 trading days. If the index is below the average, the
   market is in a downtrend: sell the picks at the next close. When it is back above, buy the
   same picks again in equal amounts. A portfolio that was stopped stays in cash.

### The grid: 392 versions of the rule

A *configuration* is one choice of the four settings. All combinations of the values below
give 7 × 4 × 7 × 2 = 392 configurations. We call this set the *grid*.

| Setting | Values |
|---|---|
| N, number of stocks | 2, 3, 4, 5, 7, 10, 20 (always at least 2 assets) |
| L, lookback in months | 3, 6, 9, 12 |
| s, portfolio stop | none, 10%, 15%, 20%, 25%, 35%, 50% |
| Market filter | off, on |

### The final system: all 392 at once

The final system does not trade one configuration. It trades all 392 together, each with the
same share of the capital. Think of 392 small portfolios managed side by side. We call this
the *full-grid ensemble* (an ensemble is a combination of several strategies).

**Each January** (decision at the last December close, trades at the next close):

1. Rank the eligible stocks four times, once for each lookback (3, 6, 9 and 12 months).
2. Give each of the 392 small portfolios 1/392 of the capital. A small portfolio with lookback
   L and N stocks buys the top N of the L-month ranking in equal amounts, so each of its stocks
   gets 1/(392 × N) of the capital.
3. The weight of a stock in the whole system is the sum over the small portfolios that buy it.
   A stock near the top of several rankings is bought by many of them and gets a large weight.
   A stock ranked 15th on one lookback is only bought by the N = 20 portfolios and gets very
   little.
4. The small portfolios with the market filter on start the year in cash if the market index
   is below its 200-day average at the December close.

**During the year:**

- Each small portfolio applies its own stop. A 10% stop exits early after a bad start. A 50%
  stop, or no stop, almost never exits.
- Each small portfolio with the filter on checks the market at every month-end. Half of the
  capital follows the market trend and half ignores it.
- So the amount invested falls gradually when the portfolio loses value or the market turns
  down. There is no single all-or-nothing switch.

**The signal for each stock, each day:**

- **+1 (long)** if at least one small portfolio holds the stock;
- **0 (flat)** otherwise.

There is no −1 (short) signal: the system only buys. `03_final_test.py` writes the daily
signal and weight of every stock to `signals_test.csv.gz`. In that file a row dated t is the
position that earns the return of day t, held since the previous close. The file lists only
the stocks picked by at least one small portfolio that year. Every other stock is 0.

### Example: January 2026

SPY was above its 200-day average, so all the small portfolios invested. SanDisk ranked first
on all four lookbacks, so every one of them bought it, for a weight of 22.5%. Western Digital
(17.1%) and Micron (13.0%) were in the top five on at least three of the four lookbacks. Then
came Warner Bros. Discovery (8.6%), Albemarle (7.6%) and Seagate (7.0%). About 35 more stocks,
each under 3%, came from the portfolios with larger N.

Six stocks held about 76% of the capital. The portfolio stays concentrated in the most extreme
stocks, which is where we expect the edge, and the larger-N portfolios add some
diversification.

### Why all of them instead of the best one?

Section 6 shows that the configuration that did best in the past does not do best afterwards.
The ensemble does not need to know which one will work.

## 6. Choosing the system with data up to 2018

### How to read the performance tables

All the tables use the same measures:

| Measure | Meaning |
|---|---|
| CAGR | Compound annual growth rate: the constant yearly return that gives the same final value. |
| Vol | Volatility: how much daily returns swing, expressed per year. Higher means riskier. |
| Sharpe | Sharpe ratio: the average return above the risk-free rate, divided by the volatility. It is return per unit of risk. Higher is better. |
| Max DD | Maximum drawdown: the largest fall from a previous peak. −40% means that at the worst moment the portfolio was 40% below its earlier high. |
| Calmar | CAGR divided by the maximum drawdown (as a positive number). |
| Profit factor | The sum of the positive daily returns divided by the sum of the negative daily returns. Above 1 means gains outweigh losses. |
| Beta to SPY | How much the strategy moves when SPY moves by 1%. |

When we compare two Sharpe ratios we also report a **p-value**. It answers this question: if
the two strategies were in truth equally good, how often would luck alone produce a difference
at least this large? A small p-value (by convention below 0.05) means the difference is
unlikely to be luck. We compute it with a *block bootstrap*: we rebuild the history 5,000
times by drawing random blocks of 63 consecutive days from the real returns, and count how
often the difference appears by chance.

### The walk-forward method

A *walk-forward* test imitates real life. Every January from 1985 to 2018 we stand at that
date, look only at what had happened before, make a choice, and then see how it did during the
following year.

At each January, every configuration gets a score: its Sharpe ratio on all its returns from
1972 up to the decision close. We then compare six ways of using these scores. We call them
*selection methods*. All six were written in `config.yaml` before any result was seen:

- **Best-1:** trade the single configuration with the best score.
- **Ensemble top-5, top-10, top-20:** split the capital equally among the best 5, 10 or 20.
- **Neighbourhood best:** trade the configuration whose neighbours in the grid also score
  well on average.
- **Full-grid ensemble:** split the capital equally among all 392 and ignore the scores.

The rule, also fixed in advance, picks the method with the highest Sharpe over 1985-2018.

### First finding: the best settings do not stay the best

| What we measured (`static_configs.csv`) | Value |
|---|---|
| Correlation between a configuration's Sharpe in train and in validation | **−0.23** (rank correlation −0.24) |
| Market filter, average Sharpe in train / validation | off 0.50 / 0.27, on 0.38 / 0.55 |
| Market filter, average Max DD in validation | off −65%, on −36% |
| From N = 2 to N = 20, average Max DD in validation | −59% → −42% |

A correlation of +1 would mean that the configurations that were best in 1972-2000 were also
best in 2001-2018. We find −0.23: they did slightly *worse* than average. The differences
between configurations are mostly noise. Choosing the past winner is *overfitting*: fitting
the rule to the accidents of the past.

<img src="data/results/02_development/heatmap_train_N_x_stop_L12_filter0.png" width="49%"
alt="Sharpe by N and stop, 1972-2000, 12-month lookback, filter off">
<img src="data/results/02_development/heatmap_validation_N_x_stop_L12_filter0.png" width="49%"
alt="Sharpe by N and stop, 2001-2018, 12-month lookback, filter off">

*Sharpe of each configuration with a 12-month lookback and no market filter, by number of
stocks N (rows) and portfolio stop (columns). Left: train 1972-2000. Right: validation
2001-2018. The darkest cells move from one period to the other.*

The market filter is the clearest case. In the 1970s to 1990s it cost return, because market
falls were short. In 2001-2018 it halved the losses of 2000-2002 and 2008. A choice based only
on the past does not see this in time: before 2010 the ten best-scoring configurations contain
almost none with the filter (`walk_forward_choices.csv`).

<img src="data/results/02_development/heatmap_validation_N_x_stop_L12_filter1.png" width="49%"
alt="Sharpe by N and stop, 2001-2018, 12-month lookback, filter on">

*The same validation grid (2001-2018, 12-month lookback) with the market filter on. Compare
it with the filter-off grid above, and note the different colour scale.*

### Walk-forward results, 1985-2018

| Method | CAGR | Vol | Sharpe | Max DD |
|---|---:|---:|---:|---:|
| Best-1 | 11.3% | 20.9% | 0.46 | −64.9% |
| Ensemble top-5 | 13.8% | 22.2% | 0.55 | −62.3% |
| Ensemble top-10 | 13.7% | 22.8% | 0.54 | −65.0% |
| Ensemble top-20 | 14.7% | 23.4% | 0.56 | −65.2% |
| Neighbourhood best | 10.0% | 31.7% | 0.36 | −69.0% |
| **Full-grid ensemble (selected)** | **15.6%** | **20.4%** | **0.65** | **−46.6%** |
| *Reference: our initial idea (top 3, 12 months, 35% stop)* | 17.8% | 30.9% | 0.58 | −74.4% |
| Benchmark (equal-weight members to 1994, SPY after) | 11.3% | 17.9% | 0.50 | −55.2% |

The full-grid ensemble has the highest Sharpe, so the rule selects it. It beats picking the
single best configuration (Sharpe +0.19, p = 0.036) and the top-10 ensemble (+0.12,
p = 0.050). Compared with our initial top-3 idea it has a similar Sharpe and a maximum
drawdown 28 points smaller.

**What this means.** The search did not find a best set of settings. It found the best way of
choosing them. Because the best settings keep changing, the method that holds up is to spread
the capital over the whole grid.

We also checked other scoring windows and objectives on the development data (the last 10 or
15 years only, and Calmar in place of Sharpe). One of them (15-year window, top 10) reached a
slightly higher Sharpe (0.68) with a much deeper drawdown (−61%). We kept the setting fixed in
advance.

### Experiments tested and not selected

> **Side experiments, not part of the delivered system.** After the system was fixed and the
> test had been run, we tried three additions. Each was judged on the data up to 2018 only, by
> the same rule. All three lost, so the final system and its test results did not change. They
> are kept in the repository and can be run with
> `python 02_develop.py --experiments beige beige_change vol_target`.

| Experiment | Outcome |
|---|---|
| 1 and 2. Market filter that reads the Fed's Beige Book | Not selected: lower Sharpe than the full grid |
| 3. Volatility targeting | Not selected: lower Sharpe than the full grid |
| Sector cap | Discarded as invalid (lookahead) |

Under each heading, open "Show details" to read the full experiment.

#### Experiments 1 and 2: a market filter that reads the Fed's Beige Book

<details>
<summary>Show details</summary>

The Beige Book is a report in plain words on the state of the US economy, published by the
Federal Reserve eight times a year. We used the national summary of 348 editions, from the
first public one (July 1983) to October 2026 (`data/beige_book/summaries.parquet`).

A pretrained language model, Jev (TypeSafe AI, version `jev-1.14.0`), read each summary and
answered one question with one of three labels.

- *Level question:* is overall economic activity `expanding`, `flat` or `contracting`? There
  are 347 answers (290 expanding, 31 flat, 26 contracting; the January 1997 edition has no
  text). The filter leaves the market while the latest report is `contracting`.
- *Change question,* asked after the first one lost: compared with the previous report, is
  activity `stronger`, `unchanged` or `weaker`? There are 346 answers (109 stronger, 106
  unchanged, 131 weaker). The filter leaves the market while the latest answer is `weaker`.

A report can be used only 7 days after its date, and the filter is read at month-end and
traded at the next close, like the 200-day filter. Each question, its labels and its rule were
written in `config.yaml` before the labels were generated.

Each experiment adds 196 configurations that use the new filter to the 392 of the grid.

| Method, 1985-2018 | CAGR | Vol | Sharpe | Max DD |
|---|---:|---:|---:|---:|
| Full-grid ensemble (selected) | 15.6% | 20.4% | 0.65 | −46.6% |
| Full grid + Beige Book (level) | 15.2% | 20.6% | 0.63 | −52.7% |
| Full grid + Beige Book (change) | 13.8% | 19.2% | 0.60 | −45.5% |

The original grid has the higher Sharpe in both cases: by 0.02 against the level question
(p = 0.11) and by 0.05 against the change question (p = 0.07).

The average over the configurations that use each filter shows why (`dimension_effects.csv`
in `data/results/02_development_experiments/`):

| Filter | Train Sharpe | Validation Sharpe | Validation Max DD |
|---|---:|---:|---:|
| Off | 0.50 | 0.27 | −65% |
| 200-day average | 0.38 | 0.55 | −36% |
| Beige Book, level | 0.49 | 0.31 | −59% |
| Beige Book, change | 0.33 | 0.30 | −46% |

The level filter behaves almost like no filter. The change filter does reduce drawdowns, but
it gives up more return than it saves.

**Why it did not help.** Jev's `contracting` labels fall almost entirely in 1990-92, 2001-02,
2008-09 and 2020, so the model read the reports sensibly. The likely problem is timing. The
report describes the previous weeks, so it turns negative after prices have already fallen and
stays negative into the recovery. The change question was meant to react faster, but Jev
answered `weaker` for 38% of the reports, including in years without a bear market such as
1985 and 1989, so the filter sat in cash far too often.

**Does the model add anything over counting words?** We built a baseline with no model: count
the words about expansion and the words about contraction in each summary. On the 284
editions up to 2018 it agrees with Jev on 89% of them, and on 17 of Jev's 23 `contracting`
labels (`data/results/02_development_experiments/beige_labels_vs_keywords.csv`). For this
question the model adds little.

**Limits.**

- Both experiments were added after the test period had been seen, and the second after the
  first had lost. Neither was run on the test period.
- The word-count comparison was done for the level question only.
- Jev is a pretrained model with no stated training cutoff and most summaries state their
  date, so the model may know what happened after each report. We asked it to read the text
  and not to forecast, which limits the problem without removing it.
- Jev does not give identical answers on repeated calls, so the saved labels are the record.

</details>

#### Experiment 3: volatility targeting

<details>
<summary>Show details</summary>

This one uses no model and no new data. It invests less in the whole ensemble when the
ensemble's own recent swings are large (`src/voltarget.py`). At the last close of each month:

1. *Realised volatility* is the volatility of the ensemble's last 126 daily returns (about six
   months), expressed per year.
2. The *target* is the average of the realised volatility over all month-ends so far.
3. The *exposure*, the share of capital that stays invested, is the target divided by the
   realised volatility, and never more than 100%. The rest is in cash. The change is traded at
   the next close and pays 10 bp on the amount traded.

The only setting is the 126-day window, taken from Barroso and Santa-Clara (2015). The rule
was written in `config.yaml` before it was tested.

| 1985-2018 | CAGR | Vol | Sharpe | Max DD | Calmar |
|---|---:|---:|---:|---:|---:|
| Full-grid ensemble (selected) | 15.6% | 20.4% | 0.65 | −46.6% | 0.33 |
| Full-grid ensemble, vol-targeted | 13.2% | 16.6% | 0.63 | −35.2% | 0.37 |

It does what it is built for: volatility falls by a fifth and the maximum drawdown by 11
points. The average exposure is 87%, it is below 100% on 55% of the days, and its minimum is
36% in July 2000 (`data/results/02_development_experiments/vol_target_exposure.csv`).

![Share of capital invested by the vol-targeted ensemble, 1985-2018](docs/figures/vol_target_exposure.png)

*Exposure of the vol-targeted ensemble, 1985-2018: the share of capital that stays invested.
It drops when the ensemble's recent swings are large.*

But it gives up slightly more return than the risk it removes, so its Sharpe is 0.02 lower
(p = 0.35, not a meaningful difference). Our rule looks at Sharpe only, so it keeps the
original ensemble. In 2001-2018 alone the vol-targeted version has the higher Sharpe (0.55
against 0.52). It is the calmer portfolio, and a rule based on drawdown or Calmar would have
chosen it. We did not change the rule after seeing this.

One small detail favours the vol-targeted version: its series is built from the 1972 history,
so it does not pay the January 1985 entry cost of about 10 bp that the other candidates pay.

</details>

#### Discarded as invalid: a sector cap

<details>
<summary>Show details</summary>

We also asked Jev for the sector of every ticker and limited the number of picks per sector.
It beat the ensemble by 0.0005 of Sharpe (p = 0.49), but a code review found lookahead. The
model was told each ticker's last year in the index, and it labelled as unknown 43% of the
stocks that later left the index against 4% of those still in it. Unknown stocks were exempt
from the cap, so the picks depended on which companies survived later.

The repository has tickers but no company names or sectors as they were known at each date,
and a pretrained model cannot supply them without hindsight. We removed the experiment from
the pipeline.

</details>

## 7. Results against SPY

Final system (full-grid ensemble) against buying and holding SPY, costs included. Train and
validation are in-sample. The test was run once.

| Period | Series | $100 becomes | CAGR | Vol | Sharpe | Max DD | Profit factor | Sharpe difference (p) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| **Train** 1995-2000 | Strategy | 572 | 33.7% | 29.4% | **0.96** | −31.3% | 1.21 | +0.11 (0.34) |
| | SPY | 315 | 21.0% | 18.4% | 0.86 | **−19.0%** | 1.22 | |
| **Validation** 2001-2018 | Strategy | 495 | 9.3% | 17.7% | **0.52** | **−40.8%** | 1.11 | +0.20 (0.13) |
| | SPY | 269 | 5.7% | 19.0% | 0.31 | −55.2% | 1.08 | |
| **Test (out-of-sample)** 2019-2026* | Strategy | 636 | 26.7% | 30.4% | **0.84** | −40.8% | 1.20 | +0.06 (0.39) |
| | SPY | 345 | 17.2% | 19.2% | 0.78 | **−33.7%** | 1.19 | |

\* To 2026-10-29. The last column is the strategy's Sharpe minus SPY's, with its p-value in
brackets (section 6).

The full train period 1972-2000 can only be compared with the equal-weight member index
before 1995: the strategy has CAGR 16.7%, Sharpe 0.54 and Max DD −38.4%, against 15.9%, 0.62
and −43.8% (`in_sample_vs_benchmark.csv`). Over 1995-2018 as a whole the strategy has Sharpe
0.66 against 0.45 for SPY (p = 0.088), with Max DD −46.6% against −55.2%. The equity curves
are in `equity_train_validation.png` (1972-2018), `equity_development.png` (1995-2018) and
`equity_test.png` (test).

![Equity curves, train 1972-2000 and validation 2001-2018](data/results/02_development/equity_train_validation.png)

*`equity_train_validation.png`: the full-grid ensemble against the benchmark (equal-weight
members to 1994, SPY after), starting at 100, log scale. The shaded area is validation.*

![Equity curves, development 1995-2018](data/results/02_development/equity_development.png)

*`equity_development.png`: walk-forward methods against SPY over 1995-2018, starting at 100,
log scale. Shown: the full-grid ensemble, Best-1, the initial top-3 idea and SPY.*

In every period the strategy earns more than SPY and has a higher Sharpe, but none of the
differences is statistically significant on its own. Its drawdown is smaller than SPY's in
validation and larger in train and test.

### The test period in detail (2019 to 2026-10-29)

| Series | CAGR | Vol | Sharpe | Max DD | Calmar | Profit factor | Beta to SPY |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Full-grid ensemble** | **26.7%** | 30.4% | **0.84** | −40.8% | 0.66 | 1.20 | 0.81 |
| SPY | 17.2% | 19.2% | 0.78 | −33.7% | 0.51 | 1.19 | 1.00 |
| *Initial idea: top 3, 12 months, 35% stop (not selected)* | 71.3% | 49.1% | 1.29 | −46.9% | 1.52 | 1.28 | 1.53 |

$100 invested in January 2019 grows to $636, against $345 for SPY (`equity_test.png`).

![Equity curves, out-of-sample test](data/results/03_final_test/equity_test.png)

*`equity_test.png`: the final system against SPY in the out-of-sample test, starting at 100.*

![Drawdowns, out-of-sample test](data/results/03_final_test/drawdown_test.png)

*`drawdown_test.png`: how far each portfolio is below its earlier high during the test. The
deepest fall of the strategy comes in mid-2026.*

| Year | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 to Oct 29 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Ensemble | +17.9% | +24.9% | +54.3% | −13.1% | +6.9% | +34.4% | +12.2% | +99.6% |
| SPY | +31.2% | +18.4% | +28.7% | −18.2% | +26.2% | +24.9% | +17.7% | +13.7% |

### Statistical tests

Three tests, saved in `tests.json`:

| Test | Question it answers | Result |
|---|---|---|
| Sharpe difference against SPY on the test period (block bootstrap) | Is the strategy's Sharpe higher than SPY's by more than luck? | +0.06, p = 0.39: not significant |
| Probabilistic Sharpe ratio on the test period | How likely is it that the strategy's true Sharpe is above zero? | 0.99 |
| Deflated Sharpe ratio on the development period 1985-2018 | The method was the best of 9 that we tried. How likely is it that its Sharpe is real and not the luck of picking the best of 9? | above 0.99 |

The *deflated* Sharpe ratio is the probabilistic one with a correction for the number of
attempts. Trying many methods and keeping the best inflates the result, so the test raises
the bar that the Sharpe must clear: here from 0 to 0.15. We count all 9 methods judged on the
development data, the six candidates and the three experiments. We apply it to the
development period because that is where the choice among the 9 was made. On the test period
there was one run of one method, so no correction is needed there.

### Reading the results

- The strategy makes money beyond the risk-free rate with high confidence, and it earned more
  than SPY. Its advantage over SPY per unit of risk is small and not statistically significant.
- Most of the extra return comes from 2026. Over the full years 2019-2025 the ensemble has
  Sharpe 0.76 against 0.77 for SPY, with a smaller drawdown (−30.0% against −33.7%).
- The largest loss of the test (−40.8%, June-July 2026) came right after a +100% run in a few
  memory and storage stocks (SNDK, WDC, MU, STX). This is the typical risk of extreme
  momentum: a month-end filter and a portfolio stop cannot react to a sharp reversal inside a
  month.
- In 2022 it fell less than SPY (−13% against −18%) thanks to the market filter. It lagged in
  2019 and 2023, years in which the previous year's extreme stocks reversed.
- **Bonus (superior risk-adjusted performance): not achieved.** The Sharpe is higher but not
  significantly, and the maximum drawdown is deeper than SPY's.
- The selected system earned much less than our initial top-3 idea in the test. That is the
  price of choosing the sturdier method on past data over the most concentrated rule. The
  development data did not favour the top-3 rule (Sharpe 0.58 against 0.65, drawdown −74%),
  and we report this instead of switching after seeing the test.

## 8. Pitfalls

**Lookahead bias** (using information before it was available)

- Decide at the close of day t, trade at the close of t+1, for the yearly ranking, the stops
  and the filter.
- Walk-forward scores use only returns up to the decision close.
- `02_develop.py` cannot load data after 2018.

**Survivorship bias** (testing only on companies that survived)

- Index membership as it was on each day, including stocks that were later delisted.
- Failures (Lehman, WorldCom, SVB) are in the data, and a delisted stock is held as cash at
  its last price.

**Overfitting** (fitting the rule to past accidents)

- We measured that past winners do not repeat (correlation −0.23).
- We choose a method, not a set of settings, and judge it walk-forward. The selected method
  has no setting to tune.
- The deflated Sharpe ratio counts all 9 methods tried.

**Data snooping** (looking at results and then changing the rules)

- The grid, the six candidate methods and the selection rule were written in `config.yaml`
  before results, and the test was run once on the method they selected.
- Three more candidates (two Beige Book filters, volatility targeting) were added after the
  test had been seen. They were judged on data up to 2018 only, none was selected, and the
  final system and its test results did not change. They are kept as optional runs
  (`02_develop.py --experiments`).
- We report results whether favourable or not.

**Pretrained model leakage** (a model that already knows the future of the sample)

- The final system uses no pretrained model.
- The two Beige Book experiments used one, Jev, which may have seen the whole sample. It was
  asked to read each report and not to forecast, it was compared with a word count that cannot
  leak, and neither experiment was selected.
- A sector-cap experiment with the same model was discarded because its labels carried future
  information.

**Benchmark before 1995**

- SPY is used for all comparisons from 1995. The equal-weight member index before 1995 is
  labelled as such and is otherwise only a trend signal.

**Costs**

- 10 bp per trade, including stop exits and filter switches.

## 9. Weaknesses

- The advantage over SPY is not statistically significant out-of-sample, and the volatility
  is about 1.5 times SPY's.
- Returns are concentrated in a few years and a few stocks. One year (2026) drives most of the
  outperformance.
- The month-end filter is slow against sharp reversals, and the stop acts only on a whole
  small portfolio, not on single stocks.
- The system only buys. With no short side it is not market-neutral (beta 0.81).
- Equal capital across configurations ignores any information on which ones work. Weighting
  them could be explored, at the risk of bringing back the overfitting the ensemble avoids.
- Two share classes of the same company (for example GOOG and GOOGL) can both be picked.
- Costs are a flat 10 bp. Real costs before the 2000s were higher, so the in-sample returns
  of the early decades are somewhat overstated.
- The backtest makes four small simplifications, found in a code review and left unchanged so
  that the reported results stay as they were produced:
  - A stock is checked for tradeability on the decision day only. If it has no price on the
    entry day, it is bought at its last available price.
  - A small portfolio that is in cash because of the market filter, and already below its
    stop level, can re-enter for one day before the stop takes it out. On the data up to 2018
    this affects 4 of the 392 configurations and no method's Sharpe to four decimals.
  - When the market filter turns positive at the December close, the small portfolio buys back
    last year's picks on the first trading day and is then moved into the new picks at the
    same close, so that day's costs are overstated.
  - The cost of the January trades is recorded on the following day's return.

## 10. Compliance with the project brief

| Requirement | Where it is met |
|---|---|
| Full workflow: idea, data, validation, features, strategy, backtest, out-of-sample validation, evaluation | Sections 1-7; scripts `01` to `03` |
| Prices adjusted for splits and dividends, validated | Section 2, `01_validate_data.py` |
| Frequency at least weekly | Daily data |
| In-sample and out-of-sample with different regimes | Test with the 2020 crash, the 2022 bear market and the 2023-26 rallies; in-sample from 1972 (section 4) |
| At least 4 years for daily data | Test of 7.8 years |
| Discrete +1 / 0 / −1 signal, explicit logic and thresholds | Section 5. Long-only: +1 / 0, no −1. Thresholds: top N, lookback, stop levels, 200-day average at month-ends |
| At least 2 assets | N is at least 2 in every configuration; the ensemble buys about 40-50 stocks each January |
| At least one AI technique or optimisation method; ensembles encouraged | Walk-forward grid search over 392 configurations and six selection methods; the selected system is an ensemble (section 6) |
| Execution timing without lookahead | Section 3: decide at the close of day t, trade at the close of t+1 |
| Transaction costs and position sizing stated | 10 bp per trade; equal capital per configuration, equal amounts inside it; no leverage, cash at 0% |
| Tuning only in-sample or walk-forward; out-of-sample used once | `02_develop.py` with a hard cutoff at 2018; selection rule in `config.yaml`; `03_final_test.py` evaluates once |
| Metrics in-sample and out-of-sample against a justified benchmark | Section 7: CAGR, volatility, Sharpe (T-bill risk-free rate), maximum drawdown, profit factor, against SPY |
| Equity curve starting at 100 with the benchmark on the same chart | `equity_test.png`, `equity_development.png`, `equity_train_validation.png` (section 7) |
| Pitfalls: overfitting, lookahead, survivorship, data snooping, pretrained model leakage | Section 8 |
| Statistical test of the Sharpe difference (bonus) | Block bootstrap and deflated Sharpe ratio (section 7); bonus not claimed |
| Repository: scripts, shared code in `src/`, data and outputs included, single config, fixed seed, relative paths, environment, README | See [README.md](README.md), `config.yaml`, `requirements.txt` (Python 3.13) |
| Presentation: contribution statement and AI tools used | To be added to the slides |

## 11. Files

See [README.md](README.md) for setup, run order and layout. The plain-language specification
of the final system is in [strategies/default_strategy.yaml](strategies/default_strategy.yaml).
