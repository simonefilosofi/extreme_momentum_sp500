"""Performance metrics and the block-bootstrap Sharpe-difference test."""
from __future__ import annotations

import numpy as np
import pandas as pd

ANN = 252


def _excess(r: pd.Series, rf: pd.Series) -> np.ndarray:
    return (r - rf.reindex(r.index).fillna(0.0)).to_numpy()


def sharpe(r: pd.Series, rf: pd.Series) -> float:
    x = _excess(r, rf)
    if len(x) < 2 or x.std(ddof=1) == 0:
        return np.nan
    return float(x.mean() / x.std(ddof=1) * np.sqrt(ANN))


def max_drawdown(r: pd.Series) -> float:
    if len(r) == 0:
        return np.nan
    eq = np.cumprod(1 + r.to_numpy())
    peak = np.maximum.accumulate(np.concatenate([[1.0], eq]))[1:]
    return float((eq / peak - 1).min())


def perf(r: pd.Series, rf: pd.Series) -> dict:
    r = r.dropna()
    n = len(r)
    if n == 0:
        return dict(total_return=np.nan, cagr=np.nan, vol=np.nan, sharpe=np.nan,
                    max_dd=np.nan, calmar=np.nan, profit_factor=np.nan)
    total = float(np.prod(1 + r.to_numpy()) - 1)
    cagr = (1 + total) ** (ANN / n) - 1 if total > -1 else -1.0
    mdd = max_drawdown(r)
    gains, losses = r[r > 0].sum(), -r[r < 0].sum()
    return dict(total_return=total, cagr=cagr, vol=float(r.std(ddof=1) * np.sqrt(ANN)),
                sharpe=sharpe(r, rf), max_dd=mdd,
                calmar=cagr / abs(mdd) if mdd < 0 else np.nan,
                profit_factor=float(gains / losses) if losses > 0 else np.nan)


def score(r: pd.Series, rf: pd.Series, objective: str) -> float:
    if objective == "sharpe":
        return sharpe(r, rf)
    p = perf(r, rf)
    return p["cagr"] if objective == "cagr" else p["calmar"]


def block_bootstrap_sharpe_diff(a: pd.Series, b: pd.Series, rf: pd.Series, seed: int = 42,
                                n_boot: int = 2000, block: int = 63) -> tuple[float, float]:
    """Sharpe(a) - Sharpe(b) and one-sided p-value for H0: diff <= 0.
    Paired circular block bootstrap of daily excess returns, distribution centred on the
    observed difference."""
    idx = a.index.intersection(b.index)
    if len(idx) < 2 * block:
        return np.nan, np.nan
    xa, xb = _excess(a.loc[idx], rf), _excess(b.loc[idx], rf)

    def sr(x):
        s = x.std(ddof=1, axis=-1)
        return x.mean(-1) / s * np.sqrt(ANN)

    obs = float(sr(xa) - sr(xb))
    n = len(xa)
    rng = np.random.default_rng(seed)
    nb = int(np.ceil(n / block))
    starts = rng.integers(0, n, size=(n_boot, nb))
    ii = ((starts[:, :, None] + np.arange(block)) % n).reshape(n_boot, -1)[:, :n]
    boot = sr(xa[ii]) - sr(xb[ii])
    p = float(np.mean(boot - obs >= obs))
    return obs, p


def deflated_sharpe(r: pd.Series, rf: pd.Series, n_trials: int, var_trials_annual: float) -> dict:
    """Deflated Sharpe Ratio (Bailey and Lopez de Prado, 2014).
    Probability that the true Sharpe exceeds the maximum expected from n_trials unskilled
    strategies whose annualised Sharpe ratios have variance var_trials_annual."""
    from scipy.stats import kurtosis, norm, skew
    x = _excess(r, rf)
    T = len(x)
    sr = x.mean() / x.std(ddof=1)                       # per-day Sharpe
    v = var_trials_annual / ANN                         # per-day variance of trial Sharpes
    g = 0.5772156649
    sr0 = np.sqrt(v) * ((1 - g) * norm.ppf(1 - 1 / n_trials) + g * norm.ppf(1 - 1 / (n_trials * np.e))) \
        if n_trials > 1 else 0.0
    sk, ku = skew(x), kurtosis(x, fisher=False)
    z = (sr - sr0) * np.sqrt(T - 1) / np.sqrt(1 - sk * sr + (ku - 1) / 4 * sr ** 2)
    return {"sharpe_annual": float(sr * np.sqrt(ANN)), "sr0_annual": float(sr0 * np.sqrt(ANN)),
            "dsr": float(norm.cdf(z)), "n_trials": n_trials, "days": T}


def beta_corr(r: pd.Series, b: pd.Series) -> tuple[float, float]:
    idx = r.index.intersection(b.index)
    x, y = r.loc[idx].to_numpy(), b.loc[idx].to_numpy()
    c = np.cov(x, y)
    return float(c[0, 1] / c[1, 1]), float(np.corrcoef(x, y)[0, 1])
