"""Beige Book regime at the close: reports become usable after a fixed calendar-day lag."""
from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pandas as pd

from .data import ROOT, MarketData, load_config


def load_labels(b: dict) -> pd.DataFrame:
    """Load saved Jev labels."""
    return pd.read_csv(ROOT / b["labels"], parse_dates=["report_date"])


def beige_regime(md: MarketData, labels: pd.DataFrame, lag_days: int,
                 risk_off_label: str) -> np.ndarray:
    """risk_on[t]: latest report usable at close t is not risk_off_label; True before any
    report is usable. Usability begins at report_date + lag_days (calendar days), so a
    report dated after the last loaded close can never reach any day of md.dates."""
    usable = labels.assign(date=labels.report_date + pd.Timedelta(days=lag_days))
    latest = usable.set_index("date").label.sort_index().reindex(md.dates, method="ffill")
    return (latest != risk_off_label).to_numpy(dtype=bool)


def label_agreement(cfg: dict, end: pd.Timestamp) -> pd.DataFrame:
    """Jev versus untuned word counts on editions up to `end`: more expansion words ->
    expanding, more contraction words -> contracting, equal -> flat. The two lists are
    mirrored stems, so every word form counts. Missing summaries are excluded."""
    expansion = r"\b(?:increas|expan|grow|rose|strong)"
    contraction = r"\b(?:decreas|contract|declin|fell|weak)"
    summaries = pd.read_parquet(ROOT / cfg["beige_book"]["summaries"]).dropna(subset=["text"])
    summaries["report_date"] = pd.to_datetime(summaries.report_date)
    summaries = summaries[summaries.report_date <= end]
    text = summaries.text.str.lower()
    score = text.str.count(expansion) - text.str.count(contraction)
    summaries["keyword"] = np.select([score > 0, score < 0], ["expanding", "contracting"], "flat")
    paired = load_labels(cfg["beige_book"]).merge(summaries[["report_date", "keyword"]], on="report_date")
    choices = list(cfg["beige_book"]["criteria"])
    return pd.crosstab(paired.label.rename("jev"), paired.keyword).reindex(
        index=choices, columns=choices, fill_value=0)


def _self_check() -> None:
    cfg = load_config()
    b = cfg["beige_book"]
    summaries = pd.read_parquet(ROOT / b["summaries"])
    labels = load_labels(b)
    assert len(summaries) == 348 and len(labels) == 347
    assert labels.label.isin(b["criteria"]).all() and (labels.model_version == b["model"]).all()
    unlabelled = pd.to_datetime(summaries.report_date[summaries.text.isna()]).tolist()
    assert unlabelled == [pd.Timestamp("1997-01-22")]
    assert set(labels.report_date) == set(pd.to_datetime(summaries.report_date)) - set(unlabelled)
    change = load_labels(b["change"])
    assert len(change) == 346
    assert change.label.isin(b["change"]["criteria"]).all() and (change.model_version == b["model"]).all()
    assert set(change.report_date) == set(pd.to_datetime(summaries.report_date)) - {
        pd.Timestamp("1983-07-01"), pd.Timestamp("1997-01-22")}

    # one risk-off report then one risk-on report, 7-day lag: off from 01-12 until 02-09
    dates = pd.date_range("2000-01-01", "2000-02-15")
    expected = (dates < "2000-01-12") | (dates >= "2000-02-09")
    for settings, on in [(b, "expanding"), (b["change"], "stronger")]:
        off = settings["risk_off_label"]
        toy = pd.DataFrame({"report_date": pd.to_datetime(["2000-01-05", "2000-02-02"]),
                            "label": [off, on]})
        assert (beige_regime(SimpleNamespace(dates=dates), toy, 7, off) == expected).all()
    print("PASS: 348 editions, 347 labels, only 1997-01-22 unlabelled; regime respects the lag.")
    print("PASS: 346 change labels, only 1983-07-01 and 1997-01-22 unlabelled; "
          "criteria and model pinned; change regime respects the lag.")


if __name__ == "__main__":
    _self_check()
