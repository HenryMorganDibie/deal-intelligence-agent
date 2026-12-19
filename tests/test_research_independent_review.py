import json

import pytest

from evaluation.research.independent_review import prepare, score


def _write_rows(path, rows):
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")


def _label(case_id, reviewer):
    return {
        "case_id": case_id,
        "relevant_source_ids": ["https://publisher.example/source"],
        "material_claims": [{
            "claim": "The company raised a round.",
            "verdict": "supported",
            "evidence_ids": ["https://publisher.example/source"],
            "note": "",
        }],
        "field_accuracy_labels": [True],
        "unknown_handling_labels": [True],
        "expected_conflict_ids": [],
        "reviewer": reviewer,
        "note": "",
    }


def test_research_review_requires_two_reviewers_and_adjudication(tmp_path):
    run_path = tmp_path / "run.jsonl"
    out = tmp_path / "packet"
    _write_rows(run_path, [{
        "case_id": "case-1",
        "question": "Did Example raise funding?",
        "run_status": "completed",
        "retrieved_ids": ["https://publisher.example/source"],
        "detected_conflict_ids": [],
        "answer": "Example raised a round [1].",
        "evidence": [{
            "id": "https://publisher.example/source",
            "title": "Example round",
            "url": "https://publisher.example/source",
            "publisher": "Publisher",
            "text": "Example raised a round.",
        }],
    }])

    manifest = prepare(run_path, out)
    blind_case = json.loads((out / "cases.jsonl").read_text().splitlines()[0])
    assert manifest["completed_cases"] == 1
    assert "retrieved_ids" not in blind_case
    assert "retrieved_ids" in json.loads((out / "_system.jsonl").read_text().splitlines()[0])

    a = _label("case-1", "Reviewer A")
    b = _label("case-1", "Reviewer B")
    final = {**_label("case-1", "Adjudicator"), "reviewer_a": "Reviewer A", "reviewer_b": "Reviewer B",
             "adjudicated_by": "Adjudicator"}
    for name, row in (("labels_a.jsonl", a), ("labels_b.jsonl", b), ("adjudicated.jsonl", final)):
        _write_rows(out / name, [row])

    result = score(out)
    assert result["status"] == "independently_reviewed"
    assert result["cases"] == 1
    assert result["claim_support_rate_macro"] == 1
    reviewed = json.loads((out / "reviewed.jsonl").read_text().splitlines()[0])
    assert reviewed["review_protocol"] == "independent_two_reviewers_adjudicated"
    assert reviewed["reviewer_a"] == "Reviewer A"


def test_research_score_rejects_same_reviewer_for_both_roles(tmp_path):
    run_path = tmp_path / "run.jsonl"
    out = tmp_path / "packet"
    _write_rows(run_path, [{
        "case_id": "case-1", "run_status": "completed", "retrieved_ids": [],
        "answer": "No evidence.", "evidence": [],
    }])
    prepare(run_path, out)
    reviewer = _label("case-1", "Reviewer A")
    adjudicator = {**_label("case-1", "Adjudicator"), "reviewer_a": "Reviewer A",
                   "reviewer_b": "Reviewer A", "adjudicated_by": "Adjudicator"}
    _write_rows(out / "labels_a.jsonl", [reviewer])
    _write_rows(out / "labels_b.jsonl", [reviewer])
    _write_rows(out / "adjudicated.jsonl", [adjudicator])
    with pytest.raises(ValueError, match="distinct"):
        score(out)
