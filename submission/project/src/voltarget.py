"""Volatility targeting of a daily return series, decided at month-end closes (config vol_target)."""
from __future__ import annotations

import numpy as np
import pandas as pd


def vol_target(r: pd.Series, month_end: np.ndarray, window_days: int, cost: float):
    """At each month-end close m: realised = sqrt(252) x sample std of the last window_days
    returns up to m, target = mean of realised over the month-ends up to m, exposure =
    min(1, target / realised), traded at the close of m+1 (the rest in cash at 0%), paying
    cost x |change| on that day. Returns (scaled returns, exposure held at each close)."""
    realised = r.rolling(window_days).std(ddof=1) * np.sqrt(252)
    me = realised[month_end].dropna()                     # exposure stays 1 until defined
    decided = np.minimum(1.0, me.expanding().mean() / me)
    held = decided.reindex(r.index).shift(1).ffill().fillna(1.0)
    prev = held.shift(1, fill_value=1.0)
    return (1 + prev * r) * (1 - cost * (held - prev).abs()) - 1, held


def _self_check():
    r = pd.Series([0.01, -0.01, 0.0, 0.0, 0.03, -0.03, 0.01, 0.02])
    month_end = np.array([1, 1, 0, 0, 0, 1, 0, 0], dtype=bool)
    c = 0.001
    out, held = vol_target(r, month_end, 2, c)
    # day 0: one return only, exposure stays 1. day 1: realised = sqrt(252) * 0.02/sqrt(2) = target -> 1.
    # day 5: realised three times day 1's, target = mean = twice day 1's -> 2/3, held from day 6.
    assert np.allclose(held, [1, 1, 1, 1, 1, 1, 2 / 3, 2 / 3], rtol=0, atol=1e-15)
    expected = r.copy()
    expected[6] = 1.01 * (1 - c / 3) - 1                  # old exposure on day 6, pays c x 1/3
    expected[7] = 2 / 3 * 0.02
    assert np.allclose(out, expected, rtol=0, atol=1e-15)
    print("PASS: exposure 1 until window returns exist, 2/3 after the day-5 month-end, "
          "held from day 6 (day 6 return 1.01 x (1 - 0.001/3) - 1, day 7 = 2/3 x 0.02).")


if __name__ == "__main__":
    _self_check()
