# Research quality benchmark

This benchmark is intended to evaluate research quality rather than merely whether the API returns an answer.

## Protocol

1. Build a held-out set of real analyst questions across African and US companies, transaction verification, market mapping, sector research, investor activity, company financials, and country risk.
2. For every question, have a reviewer record the required facts, known relevant source URLs, acceptable alternative sources, expected uncertainty, and material claims that must not be guessed.
3. Keep benchmark answers and labels out of the retrieval prompt. Version the dataset and record the code commit, data snapshot, model/provider, and run timestamp.
4. Run every case with the same limits and settings. Store retrieved URLs and evidence IDs, answer text, claim-level citations, latency, token/cost estimates where available, and any fallback mode.
5. Have a second reviewer label material claims as supported, contradicted, unsupported, or not assessable. A valid citation number alone is not a support label.
6. Compare runs before and after a change; do not claim improvement unless the held-out metrics improve without unacceptable regressions.

## Cross-product benchmark status

The evaluation dashboard separates review readiness from measured accuracy:

- **Deals:** the annual blind review packet and two-reviewer/adjudication workflow are implemented in `evaluation/review/`. Scores remain pending until independent labels and adjudication are complete.
- **Investors:** reported deal history, firm-published portfolio pages and curated mandate statements are evidence, not an accuracy benchmark. `evaluation/quality_review.py` prepares and scores blind party/role review packets.
- **Financial statements:** accounting identities and links to filings are consistency checks, not proof that extracted values, periods, units or currencies match the source. `evaluation/quality_review.py` prepares blind field-level review packets and reports period, currency, value and unreadable-field handling separately.
- **Research:** `evaluation/research/independent_review.py` prepares separate reviewer files, requires third-person adjudication, then feeds only final labels to the research evaluator.

No cross-product accuracy score should be published from automated tests, arithmetic checks, or an AI annotator alone. Each benchmark needs a frozen sample, independent labels, adjudication, sample counts and uncertainty intervals. These additional workflows are ready for human review; no investor, financial-statement, or research accuracy score exists until those labels are completed.

## Required metrics

- **Retrieval precision:** relevant retrieved source IDs / all retrieved source IDs.
- **Retrieval recall:** relevant retrieved source IDs / expected relevant source IDs.
- **Claim support rate:** material claims supported by the cited passage / material claims reviewed.
- **Field accuracy:** correct values for target, parties, amount, currency, announcement date, stage and valuation.
- **Conflict recall:** known source disagreements detected / known disagreements in the set.
- **Unknown handling:** cases correctly marked insufficient evidence / cases intentionally lacking adequate evidence.
- **Source diversity:** independent publishers and primary sources represented, with syndication deduplicated.
- **Operational quality:** latency, failures, deterministic fallback rate, and estimated model/search cost.

## Candidate question set and review workflow

`benchmarks/research-questions.jsonl` is a candidate casebook spanning company due diligence, transaction verification, market mapping, investor activity, sector analysis, country risk, cross-border research, global scope, and insufficient-evidence handling. These are **not yet human-reviewed benchmark labels**.

Run `python -m scripts.run_research_benchmark benchmarks/research-questions.jsonl --output benchmark-review-run.jsonl` to capture the current evidence and answers for review. The runner records retrieved source IDs, links, publication dates, article-content status, query plans, fallback mode, and latency. It does not assign relevance labels or claim accuracy. Prepare separate reviewer files with `python -m evaluation.research.independent_review prepare benchmark-review-run.jsonl --out evaluation/research/review-<snapshot>`; score only after both reviewers and a third-person adjudicator complete the packet.

The evaluator ignores unreviewed cases and refuses to score a run with no human-reviewed cases, to avoid reporting misleading precision/recall from empty labels.

## Current deterministic test fixtures

The research engine also attempts multiple focused queries, exposes query execution counts, retrieves accessible publisher article text within a bounded time budget, falls back to RSS snippets when full text is unavailable, and marks repeated headlines as possible syndication without discarding source links. Retrieved text is not itself independent verification. The automated tests cover query planning, disagreement flags, missing-date limitations, article extraction and fallback, syndication markers, benchmark-label safeguards, and metric calculations. They are **unit tests, not a measured real-world accuracy benchmark**. Populate the reviewed held-out set before making numeric claims about research quality.

## Running saved benchmark results

The evaluator accepts only adjudicated records with reviewer and adjudicator identities and the protocol marker. A scored row has this shape:

```json
{"case_id":"case-001","label_status":"human_reviewed","review_protocol":"independent_two_reviewers_adjudicated","reviewer_a":"reviewer-1","reviewer_b":"reviewer-2","adjudicated_by":"reviewer-3","expected_relevant_ids":["source-a","source-b"],"retrieved_ids":["source-a","source-c"],"claim_support_labels":[true,false]}
```

Run `python -m scripts.evaluate_research_benchmark path/to/reviewed-results.jsonl --output benchmark-report.json`.

The evaluator intentionally does not scrape sources or label claims itself. Source relevance and claim support need independent review; otherwise the reported metrics would create false confidence. See `evaluation/INDEPENDENT_QUALITY.md` for review procedures across all data domains.
