import importlib.util
import pathlib

spec = importlib.util.spec_from_file_location("replay_deal_rules", pathlib.Path(__file__).parent.parent / "scripts" / "replay_deal_rules.py")
replay_mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(replay_mod)


def _rec(**kw):
    base = {"id": "x1", "country": "NG", "headline": "Paystack raises $20m from investors", "deal_type": "equity_funding",
            "target": "Paystack", "investors": ["Acme Capital"], "sources": [{"title": "Paystack raises $20m from investors", "publisher": "TechCabal"}]}
    return {**base, **kw}


def test_skips_excluded_merged_and_reviewed():
    out = replay_mod.replay([_rec(excluded="x"), _rec(id="x2", merged_into="x1"), _rec(id="x3", reviewed_on="2026-01-01")])
    assert out["checked"] == 0


def test_flags_project_spending_record_as_pending_rule_change():
    r = _rec(id="x4", headline="Lagos Airport Gets N740bn Upgrade as FG Targets Better Passenger Experience",
             target="Lagos Airport", investors=[], buyer=None, amount=740e9,
             sources=[{"title": "Lagos Airport Gets N740bn Upgrade as FG Targets Better Passenger Experience", "publisher": "Nairametrics"}])
    out = replay_mod.replay([r])
    assert [p["id"] for p in out["pending_rules"]] == ["x4"]
    assert [p["id"] for p in out["extractor_rejects"]] == ["x4"]


def test_render_lists_counts():
    text = replay_mod.render({"checked": 3, "pending_rules": [], "extractor_rejects": []})
    assert "3 stored deals checked" in text and "pending rule changes: 0" in text


def test_a_correction_already_stored_is_not_pending(monkeypatch):
    r = _rec(id="x5")
    monkeypatch.setattr(replay_mod.deal_quality, "review", lambda d: {"sector": "banking", "target": "Paystack"})
    r["sector"], r["target"] = "banking", "Paystack"
    assert replay_mod.replay([r])["pending_rules"] == []
    r["sector"] = "other"
    assert [p["change"] for p in replay_mod.replay([r])["pending_rules"]] == [["sector"]]


def test_investment_opportunities_are_not_extractor_rejects():
    opp = _rec(id="o1", record_type="investment_opportunity", deal_type="investment_opportunity",
               headline="Nigeria seeks partners for $1.6bn fibre-network expansion", target="Nigeria",
               sources=[{"title": "Nigeria seeks partners for $1.6bn fibre-network expansion", "publisher": "X"}])
    out = replay_mod.replay([opp])
    assert out["checked"] == 1 and out["extractor_rejects"] == []
