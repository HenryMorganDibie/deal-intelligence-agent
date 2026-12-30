"""The seed rows: sourced actions, each carrying the exchange's own prices beside the source's terms."""
import json
from pathlib import Path

import pytest

from src.engines import corporate_actions as ca

SEED = Path(__file__).resolve().parents[1] / "seed" / "ngx_corporate_actions_seed.json"
ROWS = [ca.from_row(r) for r in json.loads(SEED.read_text())]


def test_every_seed_row_passes_the_rules_the_table_enforces():
    assert ROWS and all(ca.problems(r) == [] for r in ROWS)


def test_one_row_per_share_and_day():
    keys = [(r.exchange, r.symbol, r.effective_date) for r in ROWS]
    assert len(keys) == len(set(keys))


def test_every_seed_row_is_named_by_a_source_and_none_is_marked_confirmed():
    assert all(r.evidence in ("press_report", "notice") and r.sources for r in ROWS)
    assert all(s.get("url", "").startswith("https://") for r in ROWS for s in r.sources)


def test_a_qualification_date_is_the_last_list_before_the_ex_day_where_given():
    for r in ROWS:
        if r.qualification_date:
            assert r.qualification_date == r.previous_day, r.symbol


def test_no_seed_text_carries_a_dash():
    assert "\u2014" not in SEED.read_text() and "\u2013" not in SEED.read_text()


@pytest.mark.parametrize("row", [r for r in ROWS if r.action_type in ("bonus", "multiple")], ids=lambda r: r.symbol)
def test_the_sources_terms_reproduce_the_exchanges_own_reference_price(row):
    """Two independent records agree: a press report or notice gives a bonus ratio and a dividend, and the exchange
    separately moved the reference to the price those terms imply. Within 1.5%, which covers the exchange's tick."""
    expected = (row.prev_close - (row.cash_per_share or 0.0)) / (1 + row.ratio_new / row.ratio_held)
    assert row.reference == pytest.approx(expected, rel=0.015)


def test_a_cash_dividend_reference_is_the_previous_close_less_the_dividend():
    uba = next(r for r in ROWS if r.symbol == "UBA")
    assert uba.reference == pytest.approx(uba.prev_close - uba.cash_per_share, abs=1e-9)


def test_the_mansard_reconstruction_lists_at_the_price_the_notice_states():
    mansard = next(r for r in ROWS if r.symbol == "MANSARD")
    assert mansard.reference == 3.32 and "N3.32" in mansard.terms
    assert mansard.adjustment == pytest.approx(mansard.ratio_held / mansard.ratio_new, rel=0.001)
