# Independent quality review

The deal-review workflow in `evaluation/review/` already supports blind inputs, two reviewers and adjudication. This document adds equivalent explicit preparation and scoring procedures for investor records, financial statements and research answers. A benchmark is **not measured** until its human labels and adjudication are complete; running tests or generating a packet does not produce an accuracy result.

## Investor and financial-statement records

Export a frozen JSONL snapshot from the hosted service before drawing a sample. Each line contains a reviewer-safe `context` and the system's `system` predictions. The input snapshot is not the review packet. Example investor row:

```json
{"item_id":"deal-123","stratum":"equity_funding","context":{"title":"Company raises a round","publisher":"Publisher","date":"2026-10-01","source_urls":["https://publisher.example/story"]},"system":{"parties":[{"name":"Example Capital","role":"investor"}]}}
```

Example financial-statement row:

```json
{"item_id":"ngx:EXAMPLE:2025","stratum":"NGX","context":{"company":"Example Plc","source_url":"https://exchange.example/annual-report.pdf","source":"Exchange annual report"},"system":{"period":{"end":"2025-12-31"},"currency":"NGN","items":{"revenue":{"current":1000000000,"prior":800000000}}}}
```

Use the system's reported values in base currency units in the snapshot. Include source titles, dates, source links, and all extracted parties or statement fields. Keep that snapshot and the generated `_system.jsonl` private to the benchmark operator:

```bash
python -m evaluation.quality_review prepare investors investor-snapshot.jsonl --out evaluation/quality/investors-2026 --sample-size 200 --seed 20261219
python -m evaluation.quality_review prepare financials statement-snapshot.jsonl --out evaluation/quality/financials-2026 --sample-size 200 --seed 20261219
```

Send reviewers `items.jsonl` and only their own labels file. Do not send `_system.jsonl`, the source snapshot, or another reviewer's labels. Review the cited original source, not a company summary or database record. Investors are labelled as named entities plus their actual event roles (`investor`, `lender`, `acquirer`, `seller`, `lp`, `gp`). For statements, enter the period, currency, and source unit multiplier; enter current/prior amounts in the source's printed unit. Mark each sampled field `reported`, `not_reported`, or `unreadable`. The scorer normalizes values with the adjudicated multiplier and reports period, currency, value and unreadable-field handling separately.

After both independent files are complete, a third person writes `adjudicated_labels.jsonl`, one final row per item, with `reviewer_a`, `reviewer_b`, and `reviewer` (the adjudicator) identifying three different people. Record reasons for disagreements in `note`. Score:

```bash
python -m evaluation.quality_review score investors evaluation/quality/investors-2026 --out evaluation/quality/investors-2026/results.json
python -m evaluation.quality_review score financials evaluation/quality/financials-2026 --out evaluation/quality/financials-2026/results.json
```

The builder creates a deterministic, round-robin sample across snapshot `stratum` values, records the snapshot hash, and refuses to overwrite an existing packet. Use fresh records for each benchmark version. Once labels or errors are used to change the product, that sample is development data, not an untouched holdout.

## Research runs

Capture a candidate run with `scripts.run_research_benchmark`; preparation omits failed runs from answer scoring while recording them separately:

```bash
python -m scripts.run_research_benchmark benchmarks/research-questions.jsonl --output research-run.jsonl
python -m evaluation.research.independent_review prepare research-run.jsonl --out evaluation/research/review-2026
```

Reviewers independently identify relevant sources (including relevant sources the system did not retrieve), enumerate material answer claims, judge each as `supported`, `contradicted`, `unsupported`, or `not_assessable`, and record field-accuracy and insufficient-evidence handling labels. A third reviewer adjudicates in `adjudicated.jsonl`, retaining both reviewer identities. Then:

```bash
python -m evaluation.research.independent_review score evaluation/research/review-2026 --out evaluation/research/review-2026/results.json
```

The research evaluator rejects reviewed rows without two distinct reviewer identities, a different adjudicator, and the explicit independent-review protocol marker. Only adjudicated rows enter its metrics.

## Reporting

Publish sample dates, snapshot hash, sampling method, reviewer/adjudicator process, denominators, and confidence intervals alongside each result. Keep data domains separate: an arithmetic statement check is not extraction accuracy; a linked investor deal is not proof of the investor's role; a cited research claim is not necessarily supported. Never combine these into a single accuracy score.

At this change, the investor, financial and research packets are **review-ready, not human-reviewed**. No accuracy numbers for them are available until reviewers complete the work.
