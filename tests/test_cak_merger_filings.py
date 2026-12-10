"""Competition Authority of Kenya decisions: parties, stake and outcome read from the decision's first page."""
import httpx

from src.engines import merger_filings as mf

EAC = ("CAK DECISION ON THE PROPOSED ACQUISITION OF CONTROL OF EAST AFRICAN CABLES PLC (UNDER ADMINISTRATION) "
       "BY CABLE EXPERTS LIMITED 1. The Competition Authority of Kenya has approved the proposed acquisition of "
       "control of East African Cables PLC (Under Administration) by Cable Experts Limited unconditionally. "
       "4. The proposed transaction involves the acquisition of shares. Post-merger, the acquirer will hold 68.37% "
       "of the target's shareholding, thereby acquiring control.")
SIGNATURE = ("CAK DECISION ON THE PROPOSED ACQUISITION OF CERTAIN ASSETS OF MASTERMIND TOBACCO (K) LIMITED "
             "(UNDER ADMINISTRATION) BY SIGNATURE LEAF LIMITED 1. The Competition Authority of Kenya has approved "
             "the proposed acquisition of certain assets of Mastermind Tobacco (K) Limited (Under Administration) "
             "by Signature Leaf Limited unconditionally. 2. The approval has been granted.")


def test_control_acquisition_of_a_company_under_administration():
    got = mf.parse_cak_decision(EAC, "CAK DECISION ON EAST AFRICAN CABLES PLC v CABLE EX.pdf")
    assert got["target"] == "EAST AFRICAN CABLES PLC" and got["acquirer"] == "CABLE EXPERTS LIMITED"
    assert got["outcome"] == "approved_unconditionally" and got["stake_pct"] == 68.37 and got["kind"] == "acquisition"


def test_asset_purchase_has_the_target_without_the_asset_wording():
    got = mf.parse_cak_decision(SIGNATURE)
    assert got["target"] == "MASTERMIND TOBACCO (K) LIMITED" and got["acquirer"] == "SIGNATURE LEAF LIMITED"
    assert got["outcome"] == "approved_unconditionally" and got["stake_pct"] is None


def test_outcome_is_read_from_the_decision_paragraph_even_when_a_name_has_full_stops():
    text = ("CAK DECISION ON THE PROPOSED ACQUISITION OF SOLE CONTROL OF B.F S.P.A BY ARUM S.P.A 1. The Competition "
            "Authority of Kenya has approved the proposed acquisition of sole control of B.F S.p.A by Arum S.p.A "
            "unconditionally. The approval has been granted. 2. Arum is an Italian company.")
    got = mf.parse_cak_decision(text)
    assert (got["target"], got["acquirer"], got["outcome"]) == ("B.F S.P.A", "ARUM S.P.A", "approved_unconditionally")


def test_stake_and_conditions():
    text = ("CAK DECISION ON THE PROPOSED ACQUISITION OF OUTSTANDING FIFTY PERCENT (50%) SHAREHOLDING IN BUFFALO MALL "
            "NAIVASHA LIMITED BY ABLAND DIVERSIFIED HOLDINGS LIMITED 1. The Competition Authority of Kenya has "
            "approved the acquisition subject to conditions. 2. The conditions are")
    got = mf.parse_cak_decision(text)
    assert got["target"] == "BUFFALO MALL NAIVASHA LIMITED" and got["stake_pct"] == 50.0
    assert got["outcome"] == "approved_with_conditions"


def test_a_decision_known_only_by_its_file_name_still_gives_the_parties():
    got = mf.parse_cak_decision("", "CAK_Decision_on_Proposed_Acquisition_of_22.32_of_the_Issued_Share_Capital_of_the_"
                                    "Riara_Group_of_Schools_Limited_by_Actus_Education_Holdings_AB.pdf")
    assert got["target"] == "Riara Group of Schools Limited" and got["acquirer"] == "Actus Education Holdings AB"
    got = mf.parse_cak_decision("", "CAK Decision on the Proposed Acquisition of Sole Control of Coast Cables Limited by "
                                    "Atul Premchand Shah %281%29.pdf")
    assert (got["target"], got["acquirer"]) == ("Coast Cables Limited", "Atul Premchand Shah")


def test_non_merger_papers_are_not_read_as_transactions():
    assert mf.parse_cak_decision("CAK Penalizes GT Bank for Consumer Welfare Violations",
                                 "CAK Penalizes GT Bank for Consumer Welfare Violations.pdf") is None
    assert mf.parse_cak_decision("CAK DECISION ON COMPLAINTS AGAINST MOGO AUTO LIMITED BY X 1. foo",
                                 "CAK DECISION ON COMPLAINTS AGAINST MOGO AUTO LIMITED_0.pdf") is None


def test_fetch_reads_new_decisions_and_skips_held_ones(monkeypatch):
    page = ('<a href="/sites/default/files/determinations/2026-12/CAK%20DECISION%20ON%20EAST%20AFRICAN%20CABLES%20PLC%20v'
            '%20CABLE%20EX.pdf">x</a><a href="/sites/default/files/determinations/2026-02/CAK%20Penalizes%20GT%20Bank.pdf">y</a>')

    def handler(request):
        return httpx.Response(200, text=page if request.url.params.get("page") == "0" else "")
    client = httpx.Client(transport=httpx.MockTransport(handler))
    texts = {"CAK%20DECISION%20ON%20EAST": EAC, "GT%20Bank": "CAK Penalizes GT Bank for Consumer Welfare Violations"}
    monkeypatch.setattr(mf, "_pdf_text", lambda c, url, pages=1: next(v for k, v in texts.items() if k in url))
    rows = mf.fetch_cak(client, set())
    merger = [r for r in rows if not r.get("list")]
    assert len(rows) == 2 and len(merger) == 1
    row = merger[0]
    assert row["authority"] == mf.KENYA and row["markets"] == ["KE"] and row["date"] == "2026-12-15"
    assert row["parties"] == ["CABLE EXPERTS LIMITED", "EAST AFRICAN CABLES PLC"] and row["stake_pct"] == 68.37
    assert row["url"].startswith("https://www.cak.go.ke/sites/default/files/determinations/2026-12/")
    assert mf.fetch_cak(client, {r["id"] for r in rows}) == []


def test_a_cak_decision_confirms_an_ma_signal_for_the_target():
    filings = [{"id": "cak:x", "authority": mf.KENYA, "title": "CABLE EXPERTS LIMITED / EAST AFRICAN CABLES PLC",
                "parties": ["CABLE EXPERTS LIMITED", "EAST AFRICAN CABLES PLC"], "date": "2026-12-15",
                "url": "https://www.cak.go.ke/x.pdf", "excerpt": EAC[:400], "markets": ["KE"]}]
    events = mf.events_for("East African Cables", filings=filings)
    assert events and events[0]["official"] and "Competition Authority of Kenya" in events[0]["source"]
