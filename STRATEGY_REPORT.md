# Extreme Momentum in the S&P 500: Strategies and Results

Data-Driven Models for Investment, mid-term project. Status as of 2026-11-06.

## 1. Idea

Each January, buy the three S&P 500 stocks with the most extreme prior-year returns and hold them for one year. A portfolio stop limits the loss in bad years.

The edge is concentrated in the extreme tail of the cross-section, so the strategy holds only three stocks.

## 2. Data and setup

| Item | Choice |
|---|---|
| Prices | Adjusted daily closes from `Johnbrick123/sp500-data` (GitHub release). Pre-1996 history from CRSP according to the dataset README. |
| Universe | Point-in-time S&P 500 members from `membership_intervals.parquet`, which avoids survivorship bias. A stock must be tradeable and have at least 200 valid returns in the last 252 days. |
| Timing | Decide at the December close and trade at the next close, so there is no lookahead. |
| Costs | 10bp per trade. Cash earns 0% and there is no leverage. |
| Risk-free rate | 3-month T-bill (FRED TB3MS), used for all Sharpe ratios. |
| Benchmark | SPY total return. Before 1993 an equal-weight index of S&P 500 members stands in for it. |
| Split | Train 1972-2000, validation 2001-2015, test 2016-2025. 2026 year-to-date is reported separately. |

**Test-set disclosure:** the 2016-2025 test was used once, on 2026-11-02, for the original gradient boosting system. The Top 3 rule was adopted after those years had been seen, so every 2016-2025 figure below is labelled post-test, not out-of-sample.

## 3. Default strategy: Top 3 with a 35% portfolio stop

Config: `default_strategy.yaml`

1. **Signal.** Compute S<sub>i</sub> = (r<sub>i</sub> − median r) / MAD(r), where r<sub>i</sub> is stock *i*'s 12-month log excess return measured at the December close.
2. **Selection.** Take the three largest S<sub>i</sub>, the top three order statistics or about the top 0.6% of the index. This is a monotone transform, so the picks are the same as ranking by raw 12-month return.
3. **Portfolio.** Equal initial weights, with no rebalancing during the year.
4. **Stop.** If the portfolio closes 35% or more below its January entry value, sell at the next close and hold cash until January.
5. **Signal values.** +1 means hold and 0 means cash. There is no −1 (short) leg.

### Results

| Period | CAGR | Vol | Sharpe | Max DD | $10k becomes | SPY CAGR / Sharpe / Max DD |
|---|---:|---:|---:|---:|---:|---|
| Train 1972-2000 | 21.9% | 32.6% | 0.57 | −62.2% | $3.2M | 15.9% / 0.60 / −43.8% |
| Validation 2001-2015 | 7.2% | 27.9% | 0.34 | −65.3% | $28k | 5.0% / 0.27 / −55.2% |
| 2016-2025 (post-test) | 42.6% | 37.8% | 1.07 | −38.8% | $345k | 14.8% / 0.73 / −33.7% |
| 1997-2025 | 23.8% | 33.8% | 0.74 | −74.5% | $4.9M | 9.9% / 0.47 / −55.2% |
| 1972-2025 | 21.1% | 32.5% | 0.62 | −74.5% | $310M | 12.6% / 0.52 / −55.2% |
| 2026 YTD (Oct 29) | +229.5% | | | −46.9% | | +13.7% |

- It beat SPY in 32 of 54 years, including 8 of 10 in 2016-2025.
- The stop fired 7 times, most recently in 2011.

## 4. Statistical evidence

| Test | Result | Reading |
|---|---|---|
| Rank buckets, next-year excess return | Ranks 1-3: +13.4%/yr (t=2.84). Ranks 4-10: t=0.18. Linear slope: t=0.98 | The effect is in the extreme tail, which supports holding three stocks. |
| Placebo, 10,000 random 3-stock portfolios | p=0.001 (1972-2025), 0.043 (train), 0.37 (validation), 0.0005 (2016-25) | The selection beats chance except in 2001-2015. |
| Block bootstrap, Sharpe vs SPY | +0.22, p=0.11 (1997-2025). +0.04 (validation). +0.34, p=0.10 (2016-25) | Higher Sharpe, but not significant. |
| Deflated Sharpe, 44 variants | 0.84-1.00 | Robust to the number of variants tried. Tests against zero skill, not against SPY. |
| Tail significance of picks | Median robust z 3.74. Generalized Pareto tail p < 0.01 for 98% of picks | The picks are statistical outliers. |
| Independent checks | Picks median at the 98.8th percentile on drift t-stat and 98.6th on CAPM alpha t-stat. 95% are within 20% of their 52-week high | Other statistics confirm the selection. |
| Ranking by those checks instead | Next-year excess return: drift t +4.6%, alpha t +4.0%, 52-week high −1.5% (z rank: +13.4%) | The extremeness itself is the signal, so the checks are diagnostics only. |

## 5. Variants tested

All variants keep the default rule unless stated, and were compared on the same periods. Values are Sharpe unless marked otherwise.

| Variant | Train SR | Valid SR | 2016-25 SR | 1997-2025: CAGR / SR / Max DD | Verdict |
|---|---:|---:|---:|---|---|
| **Default Top 3, 35% portfolio stop** | 0.57 | 0.34 | 1.07 | 23.8% / 0.74 / −74.5% | Kept |
| Top 1 | | | | 30.4% / 0.77 / −71.5% | Too concentrated, fails the 2-asset rule |
| Top 2 | | | | 25.0% / 0.73 / −77.9% | No gain |
| Top 5 | | | | 17.5% / 0.61 / −80.5% | Weaker |
| No stop | 0.56 | 0.25 | 1.07 | 20.6% / 0.63 / −85.6% | Worse |
| Fixed 15% portfolio stop | 0.67 | 0.42 | 0.73 | 19.6% / 0.70 / −57.5% | Best train and validation score, but noisy across levels |
| Trailing 35% stop (from the year's peak) | 0.51 | 0.37 | 0.71 | 18.6% / 0.63 / −71.0% | Rejected: sells winners at temporary lows (2020, 2025). p=0.013 vs default |
| Per-stock fixed or trailing stops | ≤0.63 | ≤0.34 | ≤1.07 | ≤23.4% / ≤0.73 | Rejected |
| Per-stock SMA50, checked daily | 0.45 | 0.41 | 0.74 | 14.8% / 0.61 / −44.7% | Saved as the lower-drawdown preset |
| Per-stock SMA50, checked monthly | 0.66 | 0.33 | 0.85 | 16.5% / 0.65 / −48.9% | Alternative risk choice |
| Re-pick every 6 months (12-month rank) | 0.53 | 0.17 | 0.69 | 12.3% / 0.44 / −82.4% | Rejected. p=0.04 vs default over 1972-2025 |
| Re-pick every 6 months (6-month rank) | 0.32 | 0.22 | 0.43 | 13.4% / 0.47 / −83.6% | Rejected |
| Two 12-month portfolios (Jan + Jul) | 0.43 | 0.19 | 0.89 | 16.8% / 0.59 / −69.8% | Rejected. The edge is tied to the calendar year |
| Gradient boosting top 50, 15% vol target (one-shot test) | | 0.69 | 0.32 | Test: 6.2% / 0.32 / −38.2% | Dropped. IC 0.008 |
| Timestral-5M volatility sizing | 0.56 | 0.62 | 0.94 | 17.2% / 0.83 / −27.3% (bonus base) | Rejected. Worse forecasts than 63-day volatility (validation QLIKE 0.307 vs 0.244) |

## 6. Bonus candidate: beating SPY with lower risk

Selected on train and validation only from 252 overlay combinations. It uses a 15% portfolio stop, an SMA50/200 market filter on the equal-weight index, and a 25% allocation to SPY. Adding 63-day volatility sizing at a 25% target is the preferred version.

| Period | CAGR | Sharpe | Max DD | Sharpe gap vs SPY (p) |
|---|---:|---:|---:|---|
| Validation 2001-2015 | 10.9% | 0.59 | −28.5% | +0.36 (0.14) |
| 2016-2025 (post-test) | 21.1% | 0.87 | −29.2% | +0.14 (0.34) |
| 1997-2025 | 18.1% | 0.80 | −29.2% | +0.33 (0.045) |
| With 63-day vol sizing, 2016-25 / 1997-2025 | 19.2% / 16.1% | 0.94 / 0.82 | −24.8% / −25.6% | |

- Both bonus conditions (higher Sharpe and lower drawdown) are met descriptively.
- Statistical support is borderline: significant only over 1997-2025, which includes selection years, after a 252-config search.
- It gives up about half the 2016-2025 return.

## 7. Robustness: Nasdaq

**Top 3 applied to point-in-time Nasdaq-100 members, 2007-2025.** Membership comes from `unliftedq/index-constitution` (from 2006). Prices come from our dataset plus Yahoo Finance. Between 8 and 15 delisted members a year are unpriced in 2007-2012.

| 2007-2025 | CAGR | Sharpe | Max DD |
|---|---:|---:|---:|
| Nasdaq-100 Top 3 | 23.1% | 0.71 | −67.0% |
| S&P 500 Top 3 (default) | 22.5% | 0.72 | −65.3% |
| QQQ (total return) | 16.0% | 0.71 | −53.4% |

The rule transfers in terms of return, but not risk-adjusted return (Sharpe gap vs QQQ p=0.64).

**Default vs the Nasdaq Composite (price index), 1972-2025.**

- CAGR 21.1% vs 10.3%, Sharpe 0.62 vs 0.37 (p=0.011), max drawdown −74.5% vs −77.9%.
- SPY remains the primary benchmark. Switching benchmarks after seeing these results would be data snooping.

## 8. Pitfalls addressed

| Pitfall | Treatment |
|---|---|
| Lookahead | Decide at close t, trade at close t+1. History-dependent inputs use data up to t only. |
| Survivorship | Point-in-time membership, with delisted stocks held as cash after their last price. |
| Overfitting / snooping | Few parameters, selection on train and validation, Deflated Sharpe, placebo tests. 2016-2025 disclosed as post-test. |
| Pretrained leakage | Timestral's training data is undisclosed, so it was rejected in any case. |
| Costs | 10bp per trade. 20-50bp sensitivity was run for the gradient boosting system only. |

## 9. Open items

- **AI / optimization requirement.** A genetic algorithm or validated grid search over the strategy's settings, as in the course lecture.
- **Repo layout required by the brief.** `src/`, a single config, seeds, a locked environment, a README, and a frozen data snapshot.
- **Teaching-team questions.** Whether +1/0-only signals are acceptable, dataset licensing, and whether the bonus claim on post-test years is acceptable.
- **Presentation.** Include a contribution statement and the AI tools used.

## 10. Files

| Path | Contents |
|---|---|
| `strategies/default_strategy.yaml` | Default: Top 3 with a 35% portfolio stop |
| `strategies/preset_top3_sma50_daily.yaml` | Preset: Top 3 with a per-stock SMA50, checked daily |
| `data/prices/` | Daily prices from `Johnbrick123/sp500-data`, split by year range into five parquet files to stay under GitHub's 100 MB limit. `pd.read_parquet("data/prices")` loads them as one table identical to the original `prices.parquet`. |
| `data/membership_intervals.parquet` | Point-in-time S&P 500 membership |
| `data/no_trade_days.csv` | Days on which a stock could not be traded |
| `data/TB3MS.csv` | 3-month T-bill rate (FRED), used as the risk-free rate |
| `docs/Mid-Term Project Instructions.pdf` | Project guidelines |

The research code is not in the repository yet.
