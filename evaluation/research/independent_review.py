"""Prepare and score two-reviewer, adjudicated research benchmark runs.

    python -m evaluation.research.independent_review prepare run.jsonl --out evaluation/research/run-2026-12
    python -m evaluation.research.independent_review score evaluation/research/run-2026-12

Reviewers work independently from cases.jsonl and their own labels file. Keep
_system.jsonl private; it contains the system's retrieved source IDs.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
_VERDICTS = {"supported", "contradicted", "unsupported", "not_assessable"}


def _read(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _write(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows),
                    encoding="utf-8")


def prepare(run_file: Path, out: Path) -> dict:
    """Strip scoring labels and produce separate, blank reviewer templates."""
    if out.exists() and any(out.iterdir()):
        raise FileExistsError(f"Refusing to overwrite an existing research review packet: {out}")
    rows = _read(run_file)
    if not rows:
        raise ValueError("Research run contains no cases")
    completed = [row for row in rows if row.get("run_status") == "completed"]
    failed = [row for row in rows if row.get("run_status") != "completed"]
    if not completed:
        raise ValueError("Research run contains no completed cases to review")
    ids = [str(row.get("case_id") or "") for row in completed]
    if any(not item_id for item_id in ids) or len(set(ids)) != len(ids):
        raise ValueError("Every completed case needs a unique case_id")

    cases = []
    system = []
    for row in completed:
        item_id = row["case_id"]
        cases.append({
            "case_id": item_id,
            "question": row.get("question"),
            "answer": row.get("answer"),
            "evidence": row.get("evidence") or [],
            "review_note": "Review every material claim against its cited passage. Independently search for relevant evidence not retrieved. Do not treat a citation number as proof.",
        })
        system.append({
            "case_id": item_id,
            "retrieved_ids": row.get("retrieved_ids") or [],
            "detected_conflict_ids": row.get("detected_conflict_ids") or [],
            "latency_seconds": row.get("latency_seconds"),
            "mode": row.get("mode"),
            "evidence": row.get("evidence") or [],
        })

    def template(case: dict) -> dict:
        return {
            "case_id": case["case_id"],
            "relevant_source_ids": [],
            "material_claims": [],
            "field_accuracy_labels": [],
            "unknown_handling_labels": [],
            "expected_conflict_ids": [],
            "reviewer": None,
            "note": "",
        }

    out.mkdir(parents=True, exist_ok=True)
    for name in ("cases.jsonl", "labels_a.jsonl", "labels_b.jsonl", "adjudicated.jsonl", "_system.jsonl"):
        if (out / name).exists():
            raise FileExistsError(f"Refusing to overwrite existing review work: {out / name}")
    _write(out / "cases.jsonl", cases)
    _write(out / "labels_a.jsonl", [template(row) for row in cases])
    _write(out / "labels_b.jsonl", [template(row) for row in cases])
    _write(out / "_system.jsonl", system)
    if failed:
        _write(out / "run_failures.jsonl", [{"case_id": r.get("case_id"), "run_error": r.get("run_error")} for r in failed])
    manifest = {
        "status": "awaiting_independent_review",
        "input_run": str(run_file),
        "completed_cases": len(cases),
        "failed_cases": len(failed),
        "reviewers_required": 2,
        "adjudicators_required": 1,
        "note": "The _system.jsonl file contains system results. Do not share it with reviewers.",
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def _labels(path: Path, expected_ids: set[str]) -> dict[str, dict]:
    rows = _read(path)
    labels = {}
    for row in rows:
        case_id = row.get("case_id")
        if case_id not in expected_ids or case_id in labels:
            raise ValueError(f"{path.name}: unknown or duplicate case_id {case_id!r}")
        labels[case_id] = row
    if set(labels) != expected_ids:
        raise ValueError(f"{path.name}: incomplete; {len(expected_ids - set(labels))} cases remain")
    return labels


def _validate_label(row: dict, case_id: str) -> None:
    if not isinstance(row.get("reviewer"), str) or not row["reviewer"].strip():
        raise ValueError(f"{case_id}: reviewer identity is required")
    sources = row.get("relevant_source_ids")
    if not isinstance(sources, list) or not all(isinstance(value, str) and value for value in sources):
        raise ValueError(f"{case_id}: relevant_source_ids must be a list of IDs")
    claims = row.get("material_claims")
    if not isinstance(claims, list):
        raise ValueError(f"{case_id}: material_claims must be a list")
    for claim in claims:
        if not isinstance(claim.get("claim"), str) or not claim["claim"].strip():
            raise ValueError(f"{case_id}: each material claim needs its text")
        if claim.get("verdict") not in _VERDICTS:
            raise ValueError(f"{case_id}: invalid claim verdict")
        if not isinstance(claim.get("evidence_ids"), list):
            raise ValueError(f"{case_id}: claim evidence_ids must be a list")
    for key in ("field_accuracy_labels", "unknown_handling_labels"):
        labels = row.get(key)
        if not isinstance(labels, list) or any(type(value) is not bool for value in labels):
            raise ValueError(f"{case_id}: {key} must contain boolean labels")
    conflicts = row.get("expected_conflict_ids")
    if not isinstance(conflicts, list) or not all(isinstance(value, str) for value in conflicts):
        raise ValueError(f"{case_id}: expected_conflict_ids must be a list of IDs")


def score(folder: Path, output: Path | None = None) -> dict:
    """Validate independent reviews, materialize adjudicated labels, then evaluate."""
    cases = _read(folder / "cases.jsonl")
    case_ids = {row["case_id"] for row in cases}
    if not case_ids or len(case_ids) != len(cases):
        raise ValueError("Research review packet has no cases or duplicate case IDs")
    a = _labels(folder / "labels_a.jsonl", case_ids)
    b = _labels(folder / "labels_b.jsonl", case_ids)
    final = _labels(folder / "adjudicated.jsonl", case_ids)
    system = _labels(folder / "_system.jsonl", case_ids)
    reviewer_a_ids, reviewer_b_ids, adjudicator_ids = set(), set(), set()
    for case_id in sorted(case_ids):
        _validate_label(a[case_id], case_id)
        _validate_label(b[case_id], case_id)
        _validate_label(final[case_id], case_id)
        reviewer_a, reviewer_b = a[case_id]["reviewer"].strip(), b[case_id]["reviewer"].strip()
        adjudicator = final[case_id].get("adjudicated_by")
        if not isinstance(adjudicator, str) or not adjudicator.strip():
            raise ValueError(f"{case_id}: adjudicator identity is required")
        names = {reviewer_a.casefold(), reviewer_b.casefold(), adjudicator.strip().casefold()}
        if len(names) != 3:
            raise ValueError(f"{case_id}: reviewers must be distinct and the adjudicator must be a third person")
        if final[case_id].get("reviewer_a") != reviewer_a or final[case_id].get("reviewer_b") != reviewer_b:
            raise ValueError(f"{case_id}: adjudication must name both reviewers")
        reviewer_a_ids.add(reviewer_a.casefold())
        reviewer_b_ids.add(reviewer_b.casefold())
        adjudicator_ids.add(adjudicator.strip().casefold())
    if any(len(group) != 1 for group in (reviewer_a_ids, reviewer_b_ids, adjudicator_ids)):
        raise ValueError("Each reviewer role and the adjudicator must be consistent across the sample")
    if len(reviewer_a_ids | reviewer_b_ids | adjudicator_ids) != 3:
        raise ValueError("The packet requires two reviewers and a separate adjudicator")

    reviewed = []
    for case_id in sorted(case_ids):
        labels = final[case_id]
        system_row = system[case_id]
        reviewed.append({
            "case_id": case_id,
            "label_status": "human_reviewed",
            "review_protocol": "independent_two_reviewers_adjudicated",
            "reviewer_a": labels["reviewer_a"],
            "reviewer_b": labels["reviewer_b"],
            "adjudicated_by": labels["adjudicated_by"],
            "expected_relevant_ids": labels["relevant_source_ids"],
            "retrieved_ids": system_row.get("retrieved_ids") or [],
            "claim_support_labels": [claim["verdict"] == "supported" for claim in labels["material_claims"]],
            "field_accuracy_labels": labels["field_accuracy_labels"],
            "unknown_handling_labels": labels["unknown_handling_labels"],
            "expected_conflict_ids": labels["expected_conflict_ids"],
            "detected_conflict_ids": system_row.get("detected_conflict_ids") or [],
            "latency_seconds": system_row.get("latency_seconds"),
            "mode": system_row.get("mode"),
            "evidence": system_row.get("evidence") or [],
        })
    reviewed_path = folder / "reviewed.jsonl"
    _write(reviewed_path, reviewed)
    from scripts.evaluate_research_benchmark import evaluate

    result = evaluate(reviewed_path)
    result["status"] = "independently_reviewed"
    result["reviewers"] = "Two independent reviewers with a separate adjudicator"
    if output:
        output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    prepare_parser = sub.add_parser("prepare")
    prepare_parser.add_argument("run", type=Path)
    prepare_parser.add_argument("--out", type=Path, required=True)
    score_parser = sub.add_parser("score")
    score_parser.add_argument("folder", type=Path)
    score_parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    result = prepare(args.run, args.out) if args.command == "prepare" else score(args.folder, args.out)
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
