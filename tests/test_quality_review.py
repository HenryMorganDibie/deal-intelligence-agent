import json

import pytest

from evaluation.quality_review import prepare, score


def _write_rows(path, rows):
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")


def _review(kind, reviewer, item_id, **values):
    base = {"item_id": item_id, "confidence": "high", "reviewer": reviewer, "note": ""}
    if kind == "investors":
        base["parties"] = [{"name": "Example Capital", "role": "investor"}]
    else:
        base.update({
            "period": {"end": "2025-12-31"},
            "currency": "USD",
            "multiplier": 1,
            "items": {"revenue": {"status": "reported", "current": 100, "prior": 80}},
        })
    base.update(values)
    return base


def test_investor_packet_hides_predictions_and_scores_only_third_person_adjudication(tmp_path):
    source = tmp_path / "investors.jsonl"
    out = tmp_path / "review"
    _write_rows(source, [{
        "item_id": "deal-1",
        "context": {"title": "Example raises funding", "publisher": "Publisher", "source_urls": ["https://example.com"]},
        "system": {"parties": [{"name": "Example Capital", "role": "investor"}]},
    }])

    manifest = prepare("investors", source, out, seed=7)
    blind_case = json.loads((out / "items.jsonl").read_text().splitlines()[0])
    assert manifest["sample_items"] == 1
    assert "system" not in blind_case and "parties" not in blind_case

    a = _review("investors", "A", "deal-1")
    b = _review("investors", "B", "deal-1")
    final = _review("investors", "C", "deal-1", reviewer_a="A", reviewer_b="B")
    _write_rows(out / "labels_a.jsonl", [a])
    _write_rows(out / "labels_b.jsonl", [b])
    _write_rows(out / "adjudicated_labels.jsonl", [final])

    result = score("investors", out)
    assert result["results"]["entity_precision"]["rate"] == 1
    assert result["results"]["entity_recall"]["rate"] == 1
    assert result["results"]["party_role_accuracy"]["rate"] == 1


def test_investor_aliases_resolve_and_duplicate_predictions_are_counted(tmp_path):
    from src.engines import investors

    canonical = investors.canonical("IFC")
    assert canonical
    source = tmp_path / "investors.jsonl"
    out = tmp_path / "review"
    _write_rows(source, [{
        "item_id": "deal-alias",
        "context": {"title": "IFC invests in Example"},
        "system": {"parties": [{"name": canonical, "role": "investor"}, {"name": canonical, "role": "investor"}]},
    }])
    prepare("investors", source, out)
    labels = [
        {"item_id": "deal-alias", "parties": [{"name": "IFC", "role": "investor"}],
         "confidence": "high", "reviewer": name, "note": ""}
        for name in ("A", "B", "C")
    ]
    labels[2].update({"reviewer_a": "A", "reviewer_b": "B"})
    for filename, row in zip(("labels_a.jsonl", "labels_b.jsonl", "adjudicated_labels.jsonl"), labels):
        _write_rows(out / filename, [row])

    result = score("investors", out)
    assert result["results"]["entity_precision"]["rate"] == 0.5
    assert result["results"]["entity_recall"]["rate"] == 1


def test_financial_statement_packet_scores_period_currency_and_normalized_values(tmp_path):
    source = tmp_path / "financials.jsonl"
    out = tmp_path / "review"
    _write_rows(source, [{
        "item_id": "ngx:EXAMPLE:2025",
        "context": {"company": "Example Plc", "source_url": "https://exchange.example/filing.pdf"},
        "system": {
            "period": {"end": "2025-12-31"},
            "currency": "USD",
            "items": {"revenue": {"current": 100, "prior": 80}},
        },
    }])
    prepare("financials", source, out)
    label_a = _review("financials", "A", "ngx:EXAMPLE:2025")
    label_b = _review("financials", "B", "ngx:EXAMPLE:2025")
    final = _review("financials", "C", "ngx:EXAMPLE:2025", reviewer_a="A", reviewer_b="B")
    _write_rows(out / "labels_a.jsonl", [label_a])
    _write_rows(out / "labels_b.jsonl", [label_b])
    _write_rows(out / "adjudicated_labels.jsonl", [final])

    result = score("financials", out)
    assert result["results"]["period_accuracy"]["rate"] == 1
    assert result["results"]["currency_accuracy"]["rate"] == 1
    assert result["results"]["statement_value_accuracy"]["rate"] == 1


def test_financial_unknown_handling_rewards_withholding_unreadable_values(tmp_path):
    source = tmp_path / "financials.jsonl"
    out = tmp_path / "review"
    _write_rows(source, [{
        "item_id": "listing:UNKNOWN:2025",
        "context": {"company": "Example Plc", "source_url": "https://exchange.example/annual-report.pdf"},
        "system": {
            "period": {"end": "2025-12-31"}, "currency": "USD",
            "items": {"revenue": {"current": None, "prior": None}},
        },
    }])
    prepare("financials", source, out)
    reviewer_rows = []
    for name in ("A", "B", "C"):
        reviewer_rows.append({
            "item_id": "listing:UNKNOWN:2025", "period": {"end": "2025-12-31"},
            "currency": "USD", "multiplier": 1,
            "items": {"revenue": {"status": "unreadable", "current": None, "prior": None}},
            "confidence": "low", "reviewer": name, "note": "",
        })
    reviewer_rows[2].update({"reviewer_a": "A", "reviewer_b": "B"})
    for filename, row in zip(("labels_a.jsonl", "labels_b.jsonl", "adjudicated_labels.jsonl"), reviewer_rows):
        _write_rows(out / filename, [row])

    result = score("financials", out)
    assert result["results"]["unreadable_field_handling"]["rate"] == 1


def test_score_refuses_same_reviewer_or_incomplete_adjudication(tmp_path):
    source = tmp_path / "investors.jsonl"
    out = tmp_path / "review"
    _write_rows(source, [{
        "item_id": "deal-1",
        "context": {"title": "Example raises funding"},
        "system": {"parties": []},
    }])
    prepare("investors", source, out)
    a = _review("investors", "Same person", "deal-1")
    b = _review("investors", "Same person", "deal-1")
    final = _review("investors", "Third person", "deal-1", reviewer_a="Same person", reviewer_b="Same person")
    for name, row in (("labels_a.jsonl", a), ("labels_b.jsonl", b), ("adjudicated_labels.jsonl", final)):
        _write_rows(out / name, [row])
    with pytest.raises(ValueError, match="different people"):
        score("investors", out)
