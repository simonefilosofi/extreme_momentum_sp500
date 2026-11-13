"""Step 1: data validation.

Checks that the prices are adjusted for splits and dividends, that there are no duplicates or
invalid values, that point-in-time members have prices, and that the risk-free rate and the
benchmark cover the sample. Outputs in data/results/01_data_validation/.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from src.data import ROOT, load_config, load_market_data

cfg = load_config()
d, v = cfg["data"], cfg["validation"]
OUT = ROOT / d["results_dir"] / "01_data_validation"
OUT.mkdir(parents=True, exist_ok=True)

p = pd.read_parquet(ROOT / d["prices"],
                    columns=["date", "ticker", "close", "adj_close", "stock_splits", "source"])
p = p.sort_values(["ticker", "date"]).reset_index(drop=True)
g = p.groupby("ticker")
r_adj = g["adj_close"].pct_change()
r_raw = g["close"].pct_change()

# split check: a large move in the raw close that disappears in the adjusted close is a
# split (or similar) correctly removed by the adjustment
split_like = (r_raw.abs() > v["split_raw_move"]) & (r_adj.abs() < v["split_adj_move"])
big_adj = r_adj.abs() > v["large_adj_move"]
big_name = f"above_{v['large_adj_move']:.0%}".replace("%", "pct")
# dividends: adjusted total return should exceed the price return over long horizons
tr = g["adj_close"].last() / g["adj_close"].first()
pr = g["close"].last() / g["close"].first()
long_hist = g.size() > v["long_history_days"]

mem = pd.read_parquet(ROOT / d["membership"])
tickers = set(p["ticker"].unique())
tb = pd.read_csv(ROOT / d["risk_free"], parse_dates=["observation_date"])
spy = p[p["ticker"] == d["benchmark_ticker"]]

summary = {
    "rows": int(len(p)),
    "tickers": int(p["ticker"].nunique()),
    "first_date": str(p["date"].min().date()),
    "last_date": str(p["date"].max().date()),
    "duplicate_date_ticker": int(p.duplicated(["date", "ticker"]).sum()),
    "missing_adj_close": int(p["adj_close"].isna().sum()),
    "non_positive_adj_close": int((p["adj_close"] <= 0).sum()),
    f"raw_moves_removed_by_adjustment (|raw|>{v['split_raw_move']:.0%}, |adj|<{v['split_adj_move']:.0%})":
        int(split_like.sum()),
    f"adjusted_daily_moves_{big_name}": int(big_adj.sum()),
    "share_of_long_histories_where_total_return_exceeds_price_return":
        float((tr[long_hist] >= pr[long_hist] * v["dividend_tolerance"]).mean()),
    "membership_intervals": int(len(mem)),
    "members_without_prices": int(len(set(mem["ticker"]) - tickers)),
    "risk_free_first_month": str(tb["observation_date"].min().date()),
    "risk_free_last_month": str(tb["observation_date"].max().date()),
    "spy_first_date": str(spy["date"].min().date()) if len(spy) else None,
    "price_sources": p["source"].value_counts().to_dict(),
}
(OUT / "summary.json").write_text(json.dumps(summary, indent=2))

moves = p.loc[big_adj, ["date", "ticker", "adj_close", "source"]].assign(adj_return=r_adj[big_adj])
moves.sort_values("adj_return").to_csv(OUT / f"adjusted_moves_{big_name}.csv", index=False)
p.loc[split_like, ["date", "ticker", "close", "adj_close", "stock_splits"]].assign(
    raw_return=r_raw[split_like], adj_return=r_adj[split_like]).to_csv(OUT / "splits_removed_by_adjustment.csv",
                                                                       index=False)

# membership coverage: share of point-in-time member-days with a real price
md = load_market_data(cfg)
summary["member_days_with_price"] = float((md.member & np.isfinite(md.px_raw)).sum() / md.member.sum())
summary["avg_members_per_day"] = float(md.member.sum(1)[md.member.sum(1) > 0].mean())
(OUT / "summary.json").write_text(json.dumps(summary, indent=2))

for k, v in summary.items():
    if k != "price_sources":
        print(f"{k:75s} {v}")
