"""Annual Top-N momentum backtest with optional portfolio stop and market-trend filter.

Timing for calendar year Y:
  d0 = last trading day of Y-1   decision close (signals use prices up to d0 only)
  e  = d0 + 1                    entry at the close (first trading day of Y)
  the picks are held from the close of e to the close of e' (the entry day of Y+1),
  so the returns of year Y are those of days e+1 .. e'.

Signal per stock: +1 (long) while the stock is one of the year's picks and the portfolio is
invested, 0 (flat) otherwise. There is no short leg.

Portfolio stop: if the value closes at or below (1 - stop) x January entry value on day t,
sell at the close of t+1 and stay in cash (0%) until the next January.

Market filter: at each month-end close (and at d0) the benchmark total-return index is
compared with its SMA. Below -> sell the picks at the next close. Back above -> buy the
year's picks again, equal weight, at the next close. A stopped portfolio stays in cash.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .data import MarketData

TD_PER_MONTH = 21


@dataclass
class Schedule:
    years: list[int]
    d0: dict[int, int]          # decision index
    entry: dict[int, int]       # entry index
    end: dict[int, int]         # last index of the holding segment (inclusive)


def make_schedule(md: MarketData, first_year: int, last_year: int) -> Schedule:
    dates = md.dates
    years, d0, entry, end = [], {}, {}, {}
    for y in range(first_year, last_year + 1):
        prev = np.where(dates.year == y - 1)[0]
        if len(prev) == 0 or prev[-1] + 1 >= len(dates):
            continue
        years.append(y)
        d0[y] = int(prev[-1])
        entry[y] = int(prev[-1] + 1)
    for y in years:
        nxt = entry.get(y + 1)
        end[y] = nxt if nxt is not None else len(dates) - 1
    return Schedule(years, d0, entry, end)


def eligible(md: MarketData, d0: int, min_valid: int, window: int) -> np.ndarray:
    """Point-in-time members on d0, tradeable on d0, with enough valid returns."""
    lo = max(0, d0 - window)
    valid = np.isfinite(md.px_raw[lo:d0 + 1])
    n_ret = (valid[1:] & valid[:-1]).sum(0)
    return md.member[d0] & md.tradeable[d0] & (n_ret >= min_valid)


def rank_momentum(md: MarketData, d0: int, lookback_months: int, elig: np.ndarray) -> np.ndarray:
    """Column indices of eligible stocks sorted by lookback total return (best first).
    Ranking by raw return gives the same order as the robust z-score of log excess returns."""
    start = d0 - lookback_months * TD_PER_MONTH
    # base price: price at the window start, or the first price inside the window for stocks
    # listed later (e.g. spin-offs that pass the min-valid-returns rule)
    win = md.px_raw[start:d0 + 1]
    first = np.argmax(np.isfinite(win), axis=0)
    base = np.where(np.isfinite(md.px[start]), md.px[start], win[first, np.arange(win.shape[1])])
    with np.errstate(invalid="ignore", divide="ignore"):
        mom = md.px[d0] / base - 1
    ok = elig & np.isfinite(mom)
    idx = np.where(ok)[0]
    return idx[np.argsort(-mom[idx], kind="stable")]


def market_regime(md: MarketData, sma_days: int) -> tuple[np.ndarray, np.ndarray]:
    """risk_on[t]: benchmark total-return index at or above its SMA at the close of t
    (True while the SMA is undefined). month_end[t]: t is the last trading day of its month."""
    idx = np.cumprod(1 + md.bench_ret)
    sma = pd.Series(idx).rolling(sma_days).mean().to_numpy()
    risk_on = ~(idx < sma)
    m = md.dates.month
    month_end = np.r_[m[1:] != m[:-1], True]
    return risk_on, month_end


@dataclass
class YearPath:
    values: np.ndarray                          # value on days e+1..end, entry value = 1, before entry cost
    invested: np.ndarray                        # bool per day: holding the picks at that close
    w0: dict = field(default_factory=dict)      # target weights at entry (ticker col -> weight)
    wend: dict = field(default_factory=dict)    # weights at the end of the segment (fraction of end value)
    stopped: bool = False


def _simulate(P: np.ndarray, stop, cost: float, start_on: bool, checks: np.ndarray | None):
    """Day-by-day path. P: prices of the picks from the entry close (row 0) to the end.
    checks[j] = 1 / 0 risk-on / risk-off read at the close of day j, -1 = no check that day."""
    n = len(P) - 1
    V, inv = np.empty(n), np.zeros(n, dtype=bool)
    invested, base, bv, v, pending, stopped = start_on, P[0], 1.0, 1.0, 0, False
    for j in range(1, n + 1):
        if invested:
            v = bv * float(np.mean(P[j] / base))
        if pending == -1:
            v *= 1 - cost
            invested = False
        elif pending == 1:
            v *= 1 - cost
            invested, base, bv = True, P[j], v
        pending = 0
        V[j - 1], inv[j - 1] = v, invested
        if j < n and not stopped:
            if invested and stop is not None and v <= 1 - stop:
                pending, stopped = -1, True
            elif checks is not None and checks[j] >= 0:
                if invested and checks[j] == 0:
                    pending = -1
                elif not invested and checks[j] == 1:
                    pending = 1
    wend = {}
    if invested and n > 0:
        g = P[n] / base
        wend = g / g.sum()
    return V, inv, stopped, wend


def year_paths(md: MarketData, sched: Schedule, y: int, picks: np.ndarray, stops: list,
               cost: float, regime: tuple[np.ndarray, np.ndarray] | None = None) -> dict:
    """Simulate one year for one set of picks and every stop level.
    regime=None: no market filter (vectorised); otherwise the (risk_on, month_end) arrays."""
    e, end = sched.entry[y], sched.end[y]
    n = len(picks)
    P = md.px[e:end + 1, picks]
    out = {}
    if regime is None:
        rel = P[1:] / P[0]
        gross = rel.mean(1)
        w0 = {int(c): 1.0 / n for c in picks}
        for s in stops:
            v = gross.copy()
            inv = np.ones(len(v), dtype=bool)
            stopped = False
            if s is not None and len(v) > 1:
                hit = np.where(v[:-1] <= 1 - s)[0]         # breach must leave a next close to sell
                if len(hit):
                    t = hit[0] + 1                         # sell at the next close
                    v[t:] = v[t] * (1 - cost)
                    inv[t:] = False
                    stopped = True
            wend = {} if stopped or len(v) == 0 else \
                {int(c): float(w) for c, w in zip(picks, rel[-1] / rel[-1].sum())}
            out[s] = YearPath(v, inv, w0, wend, stopped)
        return out

    risk_on, month_end = regime
    start_on = bool(risk_on[sched.d0[y]])
    seg = np.arange(e, end + 1)
    checks = np.where(month_end[seg], risk_on[seg].astype(int), -1)
    w0 = {int(c): 1.0 / n for c in picks} if start_on else {}
    for s in stops:
        V, inv, stopped, wend = _simulate(P, s, cost, start_on, checks)
        wend = {int(c): float(w) for c, w in zip(picks, wend)} if len(wend) else {}
        out[s] = YearPath(V, inv, w0, wend, stopped)
    return out


def stitch(md: MarketData, sched: Schedule, paths_per_year: dict, cost: float,
           y0: int, y1: int) -> pd.Series:
    """Daily returns of a strategy that, each January, splits capital equally across a list of
    YearPaths (one per configuration). Entry cost = cost x turnover between the drifted
    holdings of last year and the new target weights; in-year trading costs are in the paths."""
    rets, idx = [], []
    prev_w: dict = {}
    for y in sched.years:
        if y < y0 or y > y1:
            continue
        ps = paths_per_year[y]
        k = len(ps)
        target: dict = {}
        for p in ps:
            for c, w in p.w0.items():
                target[c] = target.get(c, 0.0) + w / k
        turnover = sum(abs(target.get(c, 0.0) - prev_w.get(c, 0.0)) for c in set(target) | set(prev_w))
        v = np.mean([p.values for p in ps], axis=0) * (1 - cost * turnover)
        if len(v) == 0:
            continue
        r = np.diff(np.concatenate([[1.0], v])) / np.concatenate([[1.0], v[:-1]])
        rets.append(r)
        idx.append(md.dates[sched.entry[y] + 1:sched.end[y] + 1])
        tot = sum(p.values[-1] for p in ps)
        prev_w = {}
        for p in ps:
            for c, w in p.wend.items():
                prev_w[c] = prev_w.get(c, 0.0) + w * p.values[-1] / tot
    if not rets:
        return pd.Series(dtype=float)
    return pd.Series(np.concatenate(rets), index=idx[0].append(idx[1:]) if len(idx) > 1 else idx[0])


def daily_signals(md: MarketData, sched: Schedule, results: dict, chosen: dict) -> pd.DataFrame:
    """Long table (date, ticker, signal, weight) for a selection {year: [configs]}.
    signal = +1 if at least one selected configuration earns the stock's return of that day
    (it held the stock at the previous close), else 0; stocks not listed are 0.
    weight = share of capital targeted to the stock (equal capital per configuration,
    equal weight inside a configuration, at the last (re)entry)."""
    rows = []
    for y, cs in chosen.items():
        ps = [results["paths"][y][c] for c in cs]
        picks = sorted({int(t) for c in cs for t in results["picks"][y][(c[0], c[1])]})
        dates = md.dates[sched.entry[y] + 1:sched.end[y] + 1]
        for t in picks:
            w = np.zeros(len(dates))
            for c, p in zip(cs, ps):
                if t in results["picks"][y][(c[0], c[1])]:
                    # p.invested is the state after each close: shift it one day (w0 is empty
                    # when the year starts in cash)
                    w += np.r_[bool(p.w0), p.invested[:-1]][:len(dates)] / (len(cs) * c[0])
            rows.append(pd.DataFrame({"date": dates, "ticker": md.tickers[t],
                                      "signal": (w > 0).astype(int), "weight": w}))
    return pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()
