"""Prepare and score independent review packets for investor and statement data.

Snapshots are exported separately from the service and contain both reviewer-safe
source context and hidden system predictions. Reviewer packets never include the
prediction file. Two reviewers label independently; a third supplies final labels.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from evaluation.review.score import wilson


_REVIEW_FIELDS = {
    "investors": ("parties",),
    "financials": ("period", "currency", "multiplier", "items"),
}
_CONTEXT_FIELDS = {
    "investors": ("title", "publisher", "date", "source_urls"),
    "financials": ("company", "exchange", "symbol", "source_url", "source", "filed"),
}
_INVESTOR_ROLES = {"investor", "lender", "acquirer", "seller", "lp", "gp"}
_FINANCIAL_STATUSES = {"reported", "not_reported", "unreadable"}


def _read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows),
                    encoding="utf-8")


def prepare(kind: str, snapshot: Path, out: Path, sample_size: int = 200, seed: int = 20261219) -> dict:
    """Write immutable reviewer inputs/templates and a separate system-prediction file."""
    if kind not in _REVIEW_FIELDS:
        raise ValueError(f"Unsupported review kind: {kind}")
    if sample_size < 1:
        raise ValueError("sample_size must be positive")
    if out.exists() and any(out.iterdir()):
        raise FileExistsError(f"Refusing to overwrite an existing review packet: {out}")

    source_bytes = snapshot.read_bytes()
    rows = [json.loads(line) for line in source_bytes.decode("utf-8").splitlines() if line.strip()]
    if not rows:
        raise ValueError("Snapshot contains no records")
    required = "parties" if kind == "investors" else "items"
    ids = set()
    for row in rows:
        item_id = str(row.get("item_id") or "")
        if not item_id or item_id in ids:
            raise ValueError("Every snapshot row needs a unique item_id")
        ids.add(item_id)
        if not isinstance(row.get("context"), dict) or not isinstance(row.get("system"), dict):
            raise ValueError(f"{item_id}: context and system objects are required")
        expected_type = list if kind == "investors" else dict
        if not isinstance(row["system"].get(required), expected_type):
            raise ValueError(f"{item_id}: system.{required} is required")
        if kind == "financials" and any(
            not isinstance(value, dict) for value in row["system"]["items"].values()
        ):
            raise ValueError(f"{item_id}: each system financial item must be an object")
        if kind == "investors" and not row["context"].get("title"):
            raise ValueError(f"{item_id}: investor context needs a source headline")
        if kind == "financials" and not row["context"].get("source_url"):
            raise ValueError(f"{item_id}: financial statement context needs its source URL")

    rng = random.Random(seed)
    strata: dict[str, list[dict]] = {}
    for row in rows:
        stratum = str(row.get("stratum") or row["system"].get("stratum") or "all")
        strata.setdefault(stratum, []).append(row)
    for group in strata.values():
        rng.shuffle(group)
    chosen = []
    while len(chosen) < min(sample_size, len(rows)):
        progressed = False
        for key in sorted(strata):
            if strata[key] and len(chosen) < sample_size:
                chosen.append(strata[key].pop())
                progressed = True
        if not progressed:
            break
    chosen.sort(key=lambda row: row["item_id"])
    out.mkdir(parents=True, exist_ok=True)
    blind_items = [{
        "item_id": row["item_id"],
        **{key: row["context"][key] for key in _CONTEXT_FIELDS[kind] if key in row["context"]},
    } for row in chosen]
    predictions = [{"item_id": row["item_id"], **row["system"]} for row in chosen]

    def template(item: dict) -> dict:
        if kind == "investors":
            label = {"parties": [], "confidence": None, "reviewer": None, "note": ""}
        else:
            label = {
                "period": None,
                "currency": None,
                "multiplier": None,
                "items": {
                    key: {"status": None, "current": None, "prior": None}
                    for key in predictions_by_id[item["item_id"]].get("items", {})
                },
                "confidence": None,
                "reviewer": None,
                "note": "",
            }
        return {"item_id": item["item_id"], **label}

    predictions_by_id = {row["item_id"]: row for row in predictions}
    for name in ("items.jsonl", "labels_a.jsonl", "labels_b.jsonl", "adjudicated_labels.jsonl"):
        if (out / name).exists():
            raise FileExistsError(f"Refusing to overwrite existing review work: {out / name}")
    _write_jsonl(out / "items.jsonl", blind_items)
    _write_jsonl(out / "labels_a.jsonl", [template(item) for item in blind_items])
    _write_jsonl(out / "labels_b.jsonl", [template(item) for item in blind_items])
    _write_jsonl(out / "_system.jsonl", predictions)
    manifest = {
        "kind": kind,
        "status": "awaiting_independent_review",
        "seed": seed,
        "drawn_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "snapshot_sha256": hashlib.sha256(source_bytes).hexdigest(),
        "snapshot_records": len(rows),
        "sample_items": len(chosen),
        "sample_strata": {
            key: sum(1 for row in chosen if str(row.get("stratum") or row["system"].get("stratum") or "all") == key)
            for key in sorted({str(row.get("stratum") or row["system"].get("stratum") or "all") for row in chosen})
        },
        "reviewers_required": 2,
        "adjudicators_required": 1,
        "note": "The _system.jsonl file contains predictions. Do not share it with reviewers.",
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def _unique_rows(path: Path, ids: set[str]) -> dict[str, dict]:
    rows = _read_jsonl(path)
    by_id = {}
    for row in rows:
        item_id = row.get("item_id")
        if item_id not in ids or item_id in by_id:
            raise ValueError(f"{path.name}: unknown or duplicate item_id {item_id!r}")
        by_id[item_id] = row
    if set(by_id) != ids:
        raise ValueError(f"{path.name}: incomplete labels; {len(ids - set(by_id))} items remain")
    return by_id


def _identity(value: Any) -> str:
    return " ".join(str(value or "").casefold().split())


def _validate_reviewer(kind: str, row: dict, item_id: str) -> None:
    if not isinstance(row.get("reviewer"), str) or not row["reviewer"].strip():
        raise ValueError(f"{item_id}: reviewer identity is required")
    if row.get("confidence") not in {"high", "medium", "low"}:
        raise ValueError(f"{item_id}: confidence must be high, medium or low")
    if kind == "investors":
        parties = row.get("parties")
        if not isinstance(parties, list):
            raise ValueError(f"{item_id}: parties must be a list")
        for party in parties:
            if not isinstance(party, dict):
                raise ValueError(f"{item_id}: every party label must be an object")
            if not isinstance(party.get("name"), str) or not party["name"].strip():
                raise ValueError(f"{item_id}: every party needs a name")
            if party.get("role") not in _INVESTOR_ROLES:
                raise ValueError(f"{item_id}: invalid investor role {party.get('role')!r}")
    else:
        if not isinstance(row.get("period"), (str, dict)) or row["period"] is None:
            raise ValueError(f"{item_id}: period must be supplied, including an explicit unknown value")
        if not isinstance(row.get("currency"), str) or not row["currency"].strip():
            raise ValueError(f"{item_id}: currency must be supplied, including an explicit unknown value")
        if not isinstance(row.get("multiplier"), (int, float)) or row["multiplier"] <= 0:
            raise ValueError(f"{item_id}: multiplier must be a positive number")
        items = row.get("items")
        if not isinstance(items, dict) or not items:
            raise ValueError(f"{item_id}: item-level labels are required")
        for field, label in items.items():
            if not isinstance(label, dict):
                raise ValueError(f"{item_id}/{field}: item label must be an object")
            if label.get("status") not in _FINANCIAL_STATUSES:
                raise ValueError(f"{item_id}/{field}: invalid status")
            for value_key in ("current", "prior"):
                value = label.get(value_key)
                if label["status"] == "reported":
                    if value is not None and (not isinstance(value, (int, float)) or isinstance(value, bool)):
                        raise ValueError(f"{item_id}/{field}: {value_key} must be numeric or null")
                elif value is not None:
                    raise ValueError(f"{item_id}/{field}: values are only valid for a reported item")
            if label["status"] == "reported" and label.get("current") is None and label.get("prior") is None:
                raise ValueError(f"{item_id}/{field}: a reported item needs a current or prior value")


def _same_number(expected: Any, actual: Any) -> bool:
    if expected is None or actual is None:
        return expected is None and actual is None
    if not isinstance(actual, (int, float)) or isinstance(actual, bool):
        return False
    return abs(float(expected) - float(actual)) <= max(abs(float(expected)) * 0.005, 0.01)


def _has_value(item: Any) -> bool:
    return isinstance(item, dict) and any(item.get(key) is not None for key in ("current", "prior"))


def score(kind: str, folder: Path) -> dict:
    """Score only complete, separately reviewed labels with third-person adjudication."""
    if kind not in _REVIEW_FIELDS:
        raise ValueError(f"Unsupported review kind: {kind}")
    items = _read_jsonl(folder / "items.jsonl")
    ids = {row["item_id"] for row in items}
    if not ids or len(ids) != len(items):
        raise ValueError("Review packet has no items or duplicate item IDs")
    system = _unique_rows(folder / "_system.jsonl", ids)
    reviewer_a = _unique_rows(folder / "labels_a.jsonl", ids)
    reviewer_b = _unique_rows(folder / "labels_b.jsonl", ids)
    adjudicated = _unique_rows(folder / "adjudicated_labels.jsonl", ids)
    reviewer_a_ids, reviewer_b_ids, adjudicator_ids = set(), set(), set()
    for item_id in sorted(ids):
        _validate_reviewer(kind, reviewer_a[item_id], item_id)
        _validate_reviewer(kind, reviewer_b[item_id], item_id)
        _validate_reviewer(kind, adjudicated[item_id], item_id)
        if kind == "financials":
            predicted_fields = set(system[item_id].get("items", {}))
            if any(set(labels[item_id]["items"]) != predicted_fields
                   for labels in (reviewer_a, reviewer_b, adjudicated)):
                raise ValueError(f"{item_id}: each review must cover every system field exactly once")
        a = reviewer_a[item_id]["reviewer"].strip()
        b = reviewer_b[item_id]["reviewer"].strip()
        final = adjudicated[item_id]
        if _identity(a) == _identity(b):
            raise ValueError(f"{item_id}: independent reviewers must be different people")
        if final.get("reviewer_a") != a or final.get("reviewer_b") != b:
            raise ValueError(f"{item_id}: adjudication must name both reviewers")
        if final["reviewer"].strip() in {a, b}:
            raise ValueError(f"{item_id}: adjudicator must differ from both reviewers")
        reviewer_a_ids.add(_identity(a))
        reviewer_b_ids.add(_identity(b))
        adjudicator_ids.add(_identity(final["reviewer"]))
    if any(len(group) != 1 for group in (reviewer_a_ids, reviewer_b_ids, adjudicator_ids)):
        raise ValueError("Each reviewer role and the adjudicator must be consistent across the sample")
    if len(reviewer_a_ids | reviewer_b_ids | adjudicator_ids) != 3:
        raise ValueError("The packet requires two reviewers and a separate adjudicator")

    if kind == "investors":
        from src.engines import deals as deals_mod, investors as investors_mod

        def party_key(value: str) -> str:
            return deals_mod.normalise_name(investors_mod.canonical(value) or value)

        entity_hit = entity_expected = entity_predicted = role_hit = role_expected = 0
        per_item = []
        for item_id in sorted(ids):
            gold = adjudicated[item_id]["parties"]
            pred = system[item_id]["parties"]
            gold_entities = Counter(party_key(row["name"]) for row in gold)
            pred_entities = Counter(party_key(row["name"]) for row in pred)
            gold_pairs = Counter((party_key(row["name"]), row["role"]) for row in gold)
            pred_pairs = Counter((party_key(row["name"]), row["role"]) for row in pred)
            hit_entities = sum((gold_entities & pred_entities).values())
            hit_pairs = sum((gold_pairs & pred_pairs).values())
            entity_hit += hit_entities
            expected_count = sum(gold_entities.values())
            predicted_count = sum(pred_entities.values())
            role_count = sum(gold_pairs.values())
            entity_expected += expected_count
            entity_predicted += predicted_count
            role_hit += hit_pairs
            role_expected += role_count
            per_item.append({
                "item_id": item_id,
                "party_precision": hit_entities / predicted_count if predicted_count else (0 if expected_count else None),
                "party_recall": hit_entities / expected_count if expected_count else None,
                "role_accuracy": hit_pairs / role_count if role_count else None,
            })
        result = {
            "entity_precision": wilson(entity_hit, entity_predicted),
            "entity_recall": wilson(entity_hit, entity_expected),
            "party_role_accuracy": wilson(role_hit, role_expected),
            "per_item": per_item,
            "note": "Names use the product's investor canonicalizer followed by normalized-name matching; review alias policy before comparing scores across versions.",
        }
    else:
        period_ok = currency_ok = 0
        period_n = currency_n = 0
        value_ok = value_n = unknown_ok = unknown_n = 0
        item_rows = []
        for item_id in sorted(ids):
            gold, pred = adjudicated[item_id], system[item_id]
            period_n += 1
            period_ok += gold["period"] == pred.get("period")
            currency_n += 1
            currency_ok += _identity(gold["currency"]) == _identity(pred.get("currency"))
            fields = []
            for field, label in gold["items"].items():
                system_item = pred.get("items", {}).get(field)
                if label["status"] == "unreadable":
                    unknown_n += 1
                    unknown_ok += not _has_value(system_item)
                    continue
                if label["status"] == "not_reported":
                    ok = not _has_value(system_item)
                    value_n += 1
                    value_ok += ok
                else:
                    system_item = system_item or {}
                    for key in ("current", "prior"):
                        expected = label.get(key)
                        actual = system_item.get(key)
                        value_n += 1
                        matched = _same_number(expected * gold["multiplier"] if expected is not None else None, actual)
                        value_ok += matched
                        fields.append({"field": field, "period": key, "correct": matched})
            item_rows.append({"item_id": item_id, "values": fields})
        result = {
            "period_accuracy": wilson(period_ok, period_n),
            "currency_accuracy": wilson(currency_ok, currency_n),
            "statement_value_accuracy": wilson(value_ok, value_n),
            "unreadable_field_handling": wilson(unknown_ok, unknown_n),
            "per_item": item_rows,
            "note": "Reviewer values are multiplied into base units before comparison; values use 0.5% relative or 0.01 absolute tolerance. Unreadable-field handling measures whether a value was withheld.",
        }
    return {
        "kind": kind,
        "status": "independently_reviewed",
        "items": len(ids),
        "independent_reviewers": 2,
        "adjudicators": 1,
        "distinct_people": len(reviewer_a_ids | reviewer_b_ids | adjudicator_ids),
        "results": result,
        "limitations": "A single held-out sample is not a permanent guarantee; report snapshot, sample design, and confidence intervals with every score.",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    prepare_parser = sub.add_parser("prepare")
    prepare_parser.add_argument("kind", choices=tuple(_REVIEW_FIELDS))
    prepare_parser.add_argument("snapshot", type=Path)
    prepare_parser.add_argument("--out", type=Path, required=True)
    prepare_parser.add_argument("--sample-size", type=int, default=200)
    prepare_parser.add_argument("--seed", type=int, default=20261219)
    score_parser = sub.add_parser("score")
    score_parser.add_argument("kind", choices=tuple(_REVIEW_FIELDS))
    score_parser.add_argument("folder", type=Path)
    score_parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if args.command == "prepare":
        result = prepare(args.kind, args.snapshot, args.out, args.sample_size, args.seed)
    else:
        result = score(args.kind, args.folder)
        if args.out:
            args.out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
