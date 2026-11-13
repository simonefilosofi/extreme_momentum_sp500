"""Data loading: prices, point-in-time membership, no-trade days, risk-free rate, benchmark."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]


def load_config(path: str | Path = "config.yaml") -> dict:
    with open(ROOT / path) as f:
        return yaml.safe_load(f)


@dataclass
class MarketData:
    dates: pd.DatetimeIndex     # trading days
    tickers: np.ndarray         # column labels of the matrices below
    px_raw: np.ndarray          # adjusted close, NaN where there is no price (dates x tickers)
    px: np.ndarray              # adjusted close, forward-filled (a delisted stock is frozen = cash)
    member: np.ndarray          # bool, point-in-time S&P 500 membership
    tradeable: np.ndarray       # bool, real price on that day and not a no-trade day
    rf_daily: np.ndarray        # daily risk-free return (3-month T-bill)
    bench_ret: np.ndarray       # daily benchmark return (SPY total return, EW members before)


def load_market_data(cfg: dict, end: str | None = None) -> MarketData:
    """Load everything into aligned matrices. With `end`, rows after that date are dropped
    before anything is computed, so later data cannot influence the result."""
    d = cfg["data"]
    prices = pd.read_parquet(ROOT / d["prices"], columns=["date", "ticker", "adj_close"])
    if end is not None:
        prices = prices[prices["date"] <= pd.Timestamp(end)]
    wide = prices.pivot(index="date", columns="ticker", values="adj_close").sort_index()
    wide = wide.loc[:, wide.notna().any()]
    wide.index = pd.DatetimeIndex(wide.index)
    dates, tickers = wide.index, wide.columns.to_numpy()
    col = {t: j for j, t in enumerate(tickers)}
    px_raw = wide.to_numpy(dtype=float)
    px = wide.ffill().to_numpy(dtype=float)

    # point-in-time membership
    mem = pd.read_parquet(ROOT / d["membership"])
    member = np.zeros(px.shape, dtype=bool)
    for t, s, e in mem.itertuples(index=False):
        if t not in col:
            continue
        i0 = dates.searchsorted(s)
        i1 = len(dates) if pd.isna(e) else dates.searchsorted(e, side="right")
        member[i0:i1, col[t]] = True

    # tradeability
    tradeable = ~np.isnan(px_raw)
    ntd = pd.read_csv(ROOT / d["no_trade_days"], parse_dates=["date"])
    for t, dt in zip(ntd.ticker, ntd.date):
        if t in col:
            i = dates.searchsorted(dt)
            if i < len(dates) and dates[i] == dt:
                tradeable[i, col[t]] = False

    # risk-free: monthly TB3MS (annualised %) -> daily compounding over 252 days
    tb = pd.read_csv(ROOT / d["risk_free"], parse_dates=["observation_date"]).set_index("observation_date")["TB3MS"]
    tb_m = tb.reindex(dates.to_period("M").to_timestamp(), method="ffill").to_numpy()
    rf_daily = (1 + tb_m / 100) ** (1 / 252) - 1

    # benchmark: SPY total return where available, equal-weight members before
    with np.errstate(invalid="ignore", divide="ignore"):
        rets = px_raw[1:] / px_raw[:-1] - 1
    ew_mask = member[1:] & np.isfinite(rets)
    ew = np.zeros(len(dates))
    ew[1:] = np.where(ew_mask.sum(1) > 0, np.where(ew_mask, rets, 0).sum(1) / np.maximum(ew_mask.sum(1), 1), 0)
    bench = ew.copy()
    bt = d.get("benchmark_ticker", "SPY")
    if bt in col:
        spy = rets[:, col[bt]]
        ok = np.isfinite(spy)
        first = np.argmax(ok)                      # first SPY return
        bench[1 + first:] = np.where(ok[first:], spy[first:], 0.0)

    return MarketData(dates, tickers, px_raw, px, member, tradeable, rf_daily, bench)
