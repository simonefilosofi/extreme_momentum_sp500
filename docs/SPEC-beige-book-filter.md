# Spec: Beige Book regime filter read by a decision model (Jev)

Status: implemented on 2026-11-11 on branch `develop`. Outcome: "Full grid + Beige Book"
lost the contest (Sharpe 0.633 against 0.652 over 1985-2018), so the final system is
unchanged. See section 6 of `STRATEGY_REPORT.md`.

Extension, same day: a second question about the change in tone against the previous report
(`beige_book.change` in `config.yaml`, filter value `beige_change`, candidate "Full grid +
Beige Book change") was fixed, labelled and judged the same way after the first one lost. It
also lost (Sharpe 0.604). The rest of this document describes the first variant.

## Objective

Add one piece of unstructured data and one "System One" decision model to the strategy, in a
way that is cheap, small, and judged by the same rules as everything else.

- **What.** The Fed's Beige Book national summary is read by Jev, which returns a typed
  economic regime. That regime becomes a second market filter, next to the 200-day average.
- **Why.** The brief encourages alternative data and AI-based ensembles. The report's own
  finding is that the trend filter is the least stable parameter, so a second, independent
  view of the regime is the natural place to add information.
- **How it is judged.** It enters as one more candidate method in the existing walk-forward
  contest (highest Sharpe over 1985-2018). If it wins, the final system changes and the test
  is rerun and disclosed as a second look. If it loses, it is reported as tested and not
  selected, and the current results stay the headline.
- **Who.** The project group, for the submission due 2026-11-16.

## Assumptions (correct these before approval)

1. Jev (`jev-1.14.0`, pinned) is the model; the key is read from the `TYPESAFE_API_KEY`
   environment variable (kept in a git-ignored `.env`) and never committed.
2. Only the national summary is used (measured: median 1,355 words, range 480 to 3,700),
   not the twelve district sections.
3. Only reports from the first public edition (mid-1983) onward are used. Before the first
   usable report the Beige filter is inactive (always risk-on), so those configurations
   behave like filter-off.
4. Summaries come only from the Hugging Face dataset
   `incrediblecrab/us-federal-reserve-beige-book`, pinned to revision
   `72d93e5da0f06c87e8a1f2189ebb5228b2ce64e1` (rows with `section == "summary"`,
   `1983-07-01 <= edition <= 2026-10-14`). It was audited on 2026-11-11: 348 editions, all
   28 dates in four sample years match the Fed's lists, 347 summaries populated. Nothing is
   scraped from the Fed's site.
5. The question, the labels and the risk-off rule are written in `config.yaml` before any
   label is generated, and are not changed after backtest results are seen.
6. The existing 392 configurations and six candidate methods are left exactly as they are.

## Design

### Data (new, under `data/beige_book/`)

| File | Content | Size |
|---|---|---|
| `summaries.parquet` | `report_date`, `text`; one row per edition, 1983-07 to 2026-10 (348 rows) | about 1 MB |
| `labels_jev.csv` | `report_date`, `label`, `p_expanding`, `p_flat`, `p_contracting`, `model_version` | under 50 KB |

`report_date` is the dataset's `edition`, the Fed's listed edition date. It is not the FOMC
meeting date. For recent decades it is the public release date; for the 1980s that could
not be confirmed, which is what the publication lag is for.

Known defects and how they are handled, all without external text:

- **One missing summary (1997-01-22).** It gets no label, so the regime keeps the previous
  report's reading until the next edition. This is disclosed in the report.
- **Eight summaries with 32 replacement characters**, all in punctuation positions. Each is
  replaced by a hyphen before the text is sent (so `90�95 percent` reads `90-95 percent`).
- **Minor OCR and typo noise** in a few 1980s reports is left as it is.
- **Licence.** 240 summaries are Fed Board text (free to copy with attribution) and 107 are
  Minneapolis Fed transcriptions ("research and informational purposes only"). The README
  credits both and states the research use.

### Labelling (one call per report)

- Request: `POST /v1/systemone` with `state` = the summary text only and one `choice`
  question. Nothing is added to the text (no date, no context), but the text is not
  date-free: 240 summaries carry their own "prepared from information collected before
  <date>" note, and it is left in rather than stripped with fragile rules.
- Question, fixed in `config.yaml`: "According to this report, is overall economic activity
  expanding, flat, or contracting?" Jev takes the options as `criteria`, a mapping from each
  option to a description, also fixed in `config.yaml`:
  `expanding`: "Overall economic activity is expanding."; `flat`: "Overall economic activity
  is flat."; `contracting`: "Overall economic activity is contracting."
- Endpoint and auth, verified on 2026-11-11 with one test call (HTTP 200, model reported
  `jev-1.14.0`): `https://api.typesafe.ai/v1/systemone`, header `Authorization: Bearer <key>`.
- Jev is not deterministic between identical calls, so each report is labelled once and the
  saved CSV is the source of truth. The script skips dates already in the CSV.
- Budget: 347 calls, about 0.9M input tokens (540,000 words plus roughly 340 tokens of
  overhead per call), under $0.10. The longest summary is far below Jev's 32k-token limit
  per question.

### Signal

- A report is usable from `report_date + publication_lag_days` (default 7 calendar days,
  because exact public release dates before 1996 could not be confirmed).
- `risk_on_beige[t]` = the latest usable report at the close of day t is not labelled
  `contracting`. True when no report is usable yet.
- It reuses the existing filter machinery unchanged: read at month-end closes and at the
  December decision close, traded at the next close (`year_paths(..., regime=(risk_on_beige, month_end))`).

### Grid and contest

- `market_filter` gains a third value, `beige`, giving 196 extra configurations (588 total).
- The six existing methods keep selecting among the original 392 only, so their numbers do
  not move.
- One new candidate method: **"Full grid + Beige Book"**, equal capital in all 588.
- The selection rule is unchanged. The Deflated Sharpe trial count becomes 7.

### Leakage and baseline

- Jev has no stated training cutoff, so it has seen the whole backtest period, and most
  summaries reveal their own date. The design limits leakage by asking Jev to read what the
  text says, not to forecast. It does not eliminate it, and the report says so.
- A leak-free baseline with no model is computed from the same summaries: counts of
  expansion words against contraction words. The report shows a confusion table of Jev
  labels against this baseline. High agreement means Jev adds little over word counting,
  and that is reported as such.

## Tech Stack

Python 3.13 and the existing `requirements.txt`. No new dependency: HTTP calls use `urllib`
from the standard library, Parquet uses the installed `pyarrow`.

## Commands

```bash
python3.13 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt

# One-off, needs network and TYPESAFE_API_KEY; not part of the reproducible run
python experiment_build_beige_book.py

# Reproducible run, in order, no network
python 01_validate_data.py
python 02_develop.py
python 03_final_test.py

# Self-check of the new module
python -m src.beige
```

## Project Structure

```
experiment_build_beige_book.py        new: fetch summaries, label with Jev, write data/beige_book/
src/beige.py                  new: load labels, build risk_on_beige, keyword baseline, self-check
src/optimize.py               changed: third filter value; methods restricted to the original grid
src/pipeline.py               changed: pass the Beige regime to build_grid
02_develop.py                 changed: heatmap/diagnostic code that assumes a boolean filter
config.yaml                   changed: beige_book section (question, choices, lag, model id, paths)
data/beige_book/              new data (two files)
STRATEGY_REPORT.md, README.md updated last
```

`src/backtest.py` is not changed.

## Code Style

Match the existing modules: module docstring stating timing, plain functions, numpy arrays
aligned to `md.dates`, settings read from `config.yaml`, comments only for the why.

```python
def beige_regime(md: MarketData, labels: pd.DataFrame, lag_days: int) -> np.ndarray:
    """risk_on[t]: the latest report usable at the close of t is not 'contracting'
    (True while no report is usable). A report is usable from report_date + lag_days."""
    usable = labels.assign(date=labels.report_date + pd.Timedelta(days=lag_days)).set_index("date")
    lab = usable.label.reindex(md.dates, method="ffill")
    return (lab != "contracting").to_numpy()
```

## Testing Strategy

No test framework is added. Three checks:

1. **Baseline first.** Before any change, rerun steps 1 to 3 and confirm the committed
   results reproduce. This has not been done yet.
2. **No regression.** After the change, the Sharpe of the six existing methods in
   `selected_method.json` matches the committed values to 1e-9.
3. **Self-check in `src/beige.py`** (`python -m src.beige`): no report is used before
   `report_date + lag`; the regime is risk-on before the first report; every label is one of
   the three choices; there are 348 editions and exactly one without a label (1997-01-22).

## Boundaries

- **Always:** keep the 2018-12-31 cutoff in `02_develop.py` (labels are filtered by date on
  load); pin the model version; record the version returned with each label; report the
  result whether it helps or not.
- **Ask first:** changing the question, the choices, the lag or the risk-off rule after
  labels exist; adding a dependency; committing or pushing; running `03_final_test.py`
  after the change (it is the second look at the test period).
- **Never:** put the API key in the repo; relabel reports to get a better backtest; use
  reports dated before public release; touch the existing 392 configurations or six methods;
  change the walk-forward or judging period after results with the new filter have been seen;
  store district sections or PDFs in the repo.

## Success Criteria

- [ ] Committed results reproduce before any change.
- [ ] `data/beige_book/` holds two files, under 2 MB together, covering 348 editions from 1983-07 to 2026-10, with 347 labels.
- [ ] `python 02_develop.py` runs offline in under 60 seconds and lists seven candidate methods.
- [ ] The six existing methods' Sharpe values are unchanged to 1e-9.
- [ ] `selected_method.json` names the winner by the unchanged rule.
- [ ] If "Full grid + Beige Book" wins: `03_final_test.py` is rerun once, and the report shows the old and new test results side by side, stating that the test period was seen before.
- [ ] If it loses: the report gains a short section with its development numbers, and the test results are untouched.
- [ ] The report includes the Jev-against-keyword confusion table and an updated pretrained-leakage row.
- [ ] `python -m src.beige` passes.

## Out of Scope

- District sections, pre-1983 Red Books, news headlines, SEC filings.
- A backtest of the keyword baseline as its own filter.
- Using Jev for stock selection or for the exposure overlay discussed earlier.
- Tuning the question, the lag or the rule on development data.
- The presentation slides.

## Open Questions

None. The dataset question was closed by the audit (see Data).

## Decisions (2026-11-10)

| Question | Decision | Reason |
|---|---|---|
| Publication lag | 7 calendar days, fixed | Delegated to the author of this spec. The cover date and the public release can differ (the first 1983 edition is dated June on its cover and July 1 elsewhere). Since the filter is read only at month-ends, a week costs little and removes the risk of using a report before it was public. |
| `flat` label | Counts as risk-on | Delegated. It mirrors the existing filter, which leaves the market only on a clear negative reading, and avoids sitting in cash at 0% through every ambiguous report. |
| Data source | Hugging Face dataset only, no scraping | User decision, confirmed by the audit. |
| Missing 1997-01-22 summary | No label; previous reading carries forward | Delegated. One edition in 348; filling it would need text from outside the dataset. |
| Dated notes inside summaries | Left in | Delegated. Stripping them cleanly needs fragile rules, and the question asks Jev to read, not to forecast. |
| Branch | `develop`, created from `matteo` | User decision. |
| Walk-forward period | Unchanged: scores from 1972, judged on 1985-2018 | User decision. |

Both delegated rules are fixed now, before any label or backtest exists, and are not to be
revisited after results are seen.
