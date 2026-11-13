"""One-off pinned Beige Book download and resumable Jev labelling; no market data used."""
from __future__ import annotations

import csv
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from urllib.request import urlopen, urlretrieve

import pandas as pd

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # repository root, for src
from src.data import ROOT, load_config
from src.jev import ask_jev


def build_summaries(b: dict) -> pd.DataFrame:
    path = ROOT / b["summaries"]
    if path.exists():
        return pd.read_parquet(path)
    dataset, revision = b["hf_dataset"], b["hf_revision"]
    first = pd.Timestamp(b["first_edition"])
    tree = f"https://huggingface.co/api/datasets/{dataset}/tree/{revision}/data"
    with urlopen(tree, timeout=60) as response:
        files = json.load(response)
    rows = []
    with TemporaryDirectory(prefix="beige_book_") as tmp:
        for item in sorted(files, key=lambda x: x["path"]):
            name = Path(item["path"])
            if name.suffix != ".parquet" or int(name.stem) < first.year:
                continue
            url = f"https://huggingface.co/datasets/{dataset}/resolve/{revision}/{item['path']}"
            local = Path(tmp) / name.name
            urlretrieve(url, local)
            frame = pd.read_parquet(local, columns=["edition", "section", "text"])
            frame = frame.loc[frame.section == "summary", ["edition", "text"]]
            frame["edition"] = pd.to_datetime(frame.edition)
            rows.append(frame.loc[frame.edition >= first])
            print(f"Downloaded {name.name}", flush=True)
    summaries = pd.concat(rows, ignore_index=True).rename(columns={"edition": "report_date"})
    summaries = summaries.sort_values("report_date").reset_index(drop=True)
    summaries["report_date"] = summaries.report_date.dt.date
    if summaries.report_date.duplicated().any():
        raise ValueError("Duplicate Beige Book editions in the pinned dataset")
    path.parent.mkdir(parents=True, exist_ok=True)
    summaries.to_parquet(path, index=False)
    print(f"Saved {len(summaries)} summaries ({summaries.text.notna().sum()} non-null)", flush=True)
    return summaries


def build_labels(b: dict, summaries: pd.DataFrame, compare_previous: bool = False) -> None:
    key = os.environ.get(b["api_key_env"])
    if not key:
        print(f"{b['api_key_env']} is unset; summaries only, no Jev calls made.")
        return
    path = ROOT / b["labels"]
    columns = ["report_date", "label", *[f"p_{c}" for c in b["criteria"]], "model_version"]
    existing = pd.read_csv(path) if path.exists() and path.stat().st_size else pd.DataFrame(columns=columns)
    if list(existing.columns) != columns or existing.report_date.duplicated().any():
        raise ValueError("Existing labels CSV has invalid columns or duplicate dates")
    done = set(existing.report_date)
    pending = summaries.dropna(subset=["text"]).sort_values("report_date").copy()
    if compare_previous:
        pending["previous_text"] = pending.text.shift()
        pending = pending.iloc[1:]
    pending = pending.loc[~pending.report_date.astype(str).isin(done)]
    path.parent.mkdir(parents=True, exist_ok=True)
    input_tokens = 0
    with path.open("a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if f.tell() == 0:
            writer.writerow(columns)
            f.flush()
        for n, row in enumerate(pending.itertuples(index=False), 1):
            state = {"previous_report": row.previous_text, "current_report": row.text} if compare_previous else row.text
            response = ask_jev(b, state, b["question"], b["criteria"], key)
            answer = response["answers"]["regime"]
            label, probabilities = answer["choice"], answer["probabilities"]
            if label not in b["criteria"]:
                raise ValueError(f"Invalid Jev label for {row.report_date}")
            if response["model"] != b["model"]:
                raise ValueError(f"Unexpected Jev model for {row.report_date}")
            tokens = int(response["usage"]["input_tokens"])
            writer.writerow([row.report_date, label, *[probabilities[c] for c in b["criteria"]], response["model"]])
            f.flush()
            os.fsync(f.fileno())
            input_tokens += tokens
            print(f"{n}/{len(pending)} {row.report_date}: {label}; input_tokens={tokens}; "
                  f"run_input_tokens={input_tokens}", flush=True)
    print(f"Saved {len(existing) + len(pending)} labels; this run used {input_tokens} input tokens.", flush=True)


if __name__ == "__main__":
    beige = load_config()["beige_book"]
    summaries = build_summaries(beige)
    build_labels(beige, summaries)
    build_labels({**beige, **beige["change"]}, summaries, compare_previous=True)
