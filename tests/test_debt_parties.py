"""Lenders read from loan articles."""
from src import hosted_market as hm
from src.engines import debt_parties as dp

VIRTUS = ("US-based mining company Virtus Minerals has agreed to a $475 million credit facility from British investment "
          "firm Gemcorp Capital to complete the development of two copper and cobalt mining projects in Congo.")


def test_a_facility_from_a_named_firm_is_read():
    got = dp.extract(VIRTUS, "Virtus Minerals")
    assert got["lenders"] == ["Gemcorp Capital"]
    assert got["evidence"][0]["sentence"].startswith("US-based mining company")


def test_a_lender_that_provided_the_loan_is_read():
    assert dp.extract("Proparco extended a $5 million loan to the company.", "Acme")["lenders"] == ["Proparco"]


def test_the_borrower_is_never_its_own_lender():
    assert dp.extract("Acme secured a $5 million loan from Acme.", "Acme")["lenders"] == []


def test_earlier_debt_and_creditors_are_not_this_loans_lender():
    text = "Its outstanding debt of $804 million was owed to creditors such as Glencore. The previous loan from Orion failed."
    assert dp.extract(text, "Acme")["lenders"] == []


def test_a_sentence_without_a_loan_names_no_lender():
    assert dp.extract("Acme raised money from Gemcorp Capital in a round.", "Acme")["lenders"] == []


def deal(**kw):
    return {"deal_type": "debt_financing", "headline": "Acme secures $40M to expand", "stage": "completed", "target": "Acme",
            "country": "NG", "sources": [{"url": "u"}], "announced": "2026-12-01", **kw}


def test_only_loans_without_a_lender_are_read():
    assert hm._needs_lenders(deal())
    assert not hm._needs_lenders(deal(buyer="IFC"))
    assert not hm._needs_lenders(deal(headline="Acme raises N5bn bond"))
    assert not hm._needs_lenders(deal(headline="Acme gets $40M IFC loan"))
    assert not hm._needs_lenders(deal(lenders_checked={"v": dp.LENDER_VERSION, "status": "no_lenders_named", "on": "2026-12-30"}))
    assert not hm._needs_lenders(deal(deal_type="equity_funding"))


def test_enrich_records_the_lender_with_its_sentence():
    page = {"content_status": "article_text_retrieved", "content_text": VIRTUS, "content_url": "https://x/a"}
    out, status = dp.enrich(deal(target="Virtus Minerals", sources=[{"url": "https://x/a"}]), None, fetch=lambda item: page)
    assert status == "lenders_found" and out["buyer"] == "Gemcorp Capital" and out["investors"] == ["Gemcorp Capital"]
    assert out["investor_evidence"][0]["url"] == "https://x/a"
    assert out["lenders_checked"]["v"] == dp.LENDER_VERSION


def test_an_unreadable_report_is_marked_and_changes_nothing_else():
    out, status = dp.enrich(deal(), None, fetch=lambda item: {"content_status": "blocked"})
    assert status == "article_unreadable" and "buyer" not in out


def test_a_lender_is_not_a_party_to_an_earlier_acquisition():
    text = ("Mauritius Commercial Bank has extended a $51 million medium-term loan to Singapore-based Tolaram, "
            "refinancing debt from its acquisition of Guinness Nigeria.")
    assert dp.extract(text, "Tolaram")["lenders"] == ["Mauritius Commercial Bank"]


def test_a_seller_of_assets_is_not_the_lender():
    text = ("Chappal said most of the proceeds will refinance bridge financing linked to its recent acquisition of "
            "Nigerian oil and gas assets from Norway's Equinor ASA.")
    assert dp.extract(text, "Chappal Energies")["lenders"] == []


def test_a_general_statement_about_a_lender_is_not_this_loan():
    text = "Over the past ten years, the IFC has provided over $4 billion in financing to Ghanaian companies."
    assert dp.extract(text, "LMI Holdings")["lenders"] == []


def test_long_and_ampersand_names_are_kept_whole():
    assert dp.extract("Mogo has raised KES 800 M in debt from a bank syndicate led by I&M Bank and Ecobank.", "Mogo")["lenders"] \
        == ["I&M Bank", "Ecobank"]
    assert "European Bank for Reconstruction and Development" in dp.extract(
        "Orange has secured a syndicated loan of US$85 million from the European Bank for Reconstruction and Development (EBRD) and Banque Misr.",
        "Orange Egypt")["lenders"]


def test_a_newer_reading_replaces_the_lenders_an_older_one_recorded():
    old = deal(buyer="Guinness Nigeria", investors=["Guinness Nigeria"],
               investor_evidence=[{"name": "Guinness Nigeria", "role": "lender", "method": "pattern", "sentence": "x"}],
               lenders_checked={"v": 1, "status": "lenders_found", "on": "2026-12-31"})
    assert hm._needs_lenders(old)
    out, status = dp.enrich(old, None, fetch=lambda item: {"content_status": "article_text_retrieved", "content_text": "Nothing here."})
    assert status == "no_lenders_named" and out["buyer"] is None and out["investors"] == [] and out["investor_evidence"] == []
