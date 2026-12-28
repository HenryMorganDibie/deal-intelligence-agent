"""Regressions from the audit of deals collected 20 November to 1 December 2026: real headlines, what was stored, and
what the rules now do. Each case is a record that was wrong in the data."""
import re

import pytest

from src.engines import deal_quality
from src.engines import deals as dl


def extract(headline: str):
    return dl.extract_deal(headline, published="2026-11-30", url="https://example.com/a", publisher="Test")


@pytest.mark.parametrize("headline", [
    "MTN Ghana invests GH₵23.6m in girls in ICT, supports 15,000 girls across 13 regions",            # CSR
    "LRB Invests KSh17.3 Million in Kenyan Volleyball, Boosting Women's Sport",                        # sponsorship
    "Côte d'Ivoire : Gagnoa, Amadou Koné investit El Hadj Ballo Adama chef central des Sénoufo du Gôh",  # enthronement
    "Share Purchase Agreement Namibia: A 2026 Guide to Risk, Price and Closing",                        # explainer
    "Business Rescue Asset Purchase South Africa Guide",
    "Gold Fields has injected more than $5bn into Tarkwa Mine over 30 years – MD",                     # cumulative
    "Nasarawa attracts $2.3bn investments in seven years — Abdullahi",
    "Ignite Energy Access Secures $30m Five-Currency Hedge in Landmark African Distributed Energy Financing",
    "Elon Musk Claims 'USAID Bought Thousands of Journalists' as NYT Reporter Revisits South Sudan Deal",
    "NGX Listing: Those Who Invested Just ₦5,250 Will Receive Same Protection As Those Who Invested Billions",
    "Tamara Lands $400M as Africa, Mideast Raise $552.6M",                                             # roundup
    "Tanzanian Billionaire Buys One of Nairobi's Biggest Malls for KSh 7.5 Billion",                   # no name
    "Cape Town International Airport gets R11.4 billion investment as a new competitor is built around it",
    "Verizon Reportedly in Talks to Buy Fidium in $6 Billion Fibre Deal",                              # not Africa
    "Gulftainer completes Suksawat Terminal acquisition in Bangkok",
    "Borrower-In-Chief Tinubu Commits Nigeria To Fresh $500m World Bank Loan Repayments Until 2050",
])
def test_not_a_transaction(headline):
    assert extract(headline) is None


@pytest.mark.parametrize("headline,expected", [
    ("Nyle, Epic Edges back Kenyan beverage maker African Originals with $423,000", {"target": "African Originals"}),
    ("Aeon doubles pre-seed funding to $2m as Launch Africa, Octerra back Nigerian cyber defence startup", {"target": "Aeon"}),
    ("VP Capital Invests In Nigeria-Based Biochar Carbon Removal By AirSmat", {"target": "AirSmat"}),
    ("Health Textiles Nigeria secures $13 million commitment for U.S. financing to scale mosquito net production",
     {"target": "Health Textiles Nigeria"}),
    ("EBRD invests up to US$ 75 million in African Development Partners IV", {"target": "African Development Partners IV"}),
    ("China–Africa Development Fund takes 15% stake in Sailun Egypt subsidiary", {"buyer": "China–Africa Development Fund"}),
    ("KBRA To Acquire Capital Intelligence Ratings And Expand Coverage Across The Middle East And North Africa",
     {"target": "Capital Intelligence Ratings"}),
    ("Kenyans secure Ksh8.44 billion stake in Dangote refinery", {"target": "Dangote refinery", "buyer": "Kenyan investors"}),
    ("Top Africa Fund Manager Buys Grit’s Embassy, Data-Center Assets", {"buyer": None, "buyer_description": "Top Africa Fund Manager"}),
    ("AfDB approves $13.6M credit line for Mauritanian SMEs via BCI", {"target": "BCI", "deal_type": "debt_financing"}),
    ("Horizon Egypt secures EGP 15.5bn financing from NBE, Ajman Bank for SA’ADA New Cairo",
     {"deal_type": "debt_financing"}),
    ("Maroc : Laprophan lève 220 millions $ en Bourse pour financer son expansion", {"deal_type": "ipo"}),
    ("Kenya Airways plans to raise $1.5 billion from investor in 2027", {"stage": "rumoured"}),
    ("Coca-Cola HBC completes Coca-Cola Beverages Africa acquisition", {"sector": "manufacturing"}),
])
def test_parties_types_and_stage_are_corrected(headline, expected):
    d = extract(headline)
    assert d, headline
    for k, v in expected.items():
        assert d.get(k) == v, (headline, k, d.get(k))


def test_sector_words_need_word_boundaries():
    assert dl.classify_sector("TrustBank Amanah secures funding to support businesses") != "logistics"   # "Support"
    assert dl.classify_sector("Renaissance Energy secures $4.3bn to empower contractors") == "energy"       # via "Energy"
    assert dl.classify_sector("Firm to empower women traders") is None                                     # not "power"


def test_a_reviewed_record_keeps_its_fields_when_a_new_report_arrives():
    reviewed = {"id": "x", "deal_type": "acquisition", "target": "Waterfront Karen Mall", "buyer": "Ally Awadh",
                "country": "KE", "sector": "real_estate", "reviewed_on": "2026-12-01",
                "sources": [{"url": "https://a"}], "investors": ["Ally Awadh"], "countries": ["KE"]}
    report = {"id": "x", "deal_type": "equity_funding", "target": "Waterfront Karen Mall", "buyer": None, "country": "TZ",
              "sector": None, "sources": [{"url": "https://b"}], "investors": [], "countries": ["TZ"]}
    out = dl.merge(reviewed, report)
    assert out["deal_type"] == "acquisition" and out["country"] == "KE" and out["buyer"] == "Ally Awadh"
    assert [s["url"] for s in out["sources"]] == ["https://a", "https://b"]          # the new source is still kept
    assert deal_quality.review({**reviewed, "headline": "LRB invests in Kenyan Volleyball"}) is None


def test_stored_records_are_cleaned_by_the_same_rules():
    stored = {"deal_type": "equity_funding", "target": "ICT", "buyer": "MTN Ghana", "sector": "telecom",
              "headline": "MTN Ghana invests GH₵23.6m in girls in ICT, supports 15,000 girls across 13 regions"}
    assert "excluded" in dl.reclassify(stored)
    real = {"deal_type": "equity_funding", "target": "Trella", "sector": "logistics", "stage": "completed",
            "headline": "Trella Raises $22M to Expand Regional Freight and Logistics Operations"}
    assert not (dl.reclassify(real) or {}).get("excluded")


def test_ipo_amounts_and_the_listing_market():
    a = extract("Burkinabe tycoon Idrissa Nassa's Coris launches $105 million Ivorian bank IPO")
    b = extract("Coris Bank Côte d'Ivoire Plans $105M IPO as Group Expands")
    assert (a["country"], a["amount_usd"]) == ("CI", 105e6)          # the bank's market, not its owner's
    assert dl.same_transaction(a, b)                                  # one IPO, reported twice
    assert extract("Ghana’s Fidelity Bank launches $135mn IPO ahead of December listing")["amount_usd"] == 135e6


def test_a_national_company_name_is_a_company():
    from src.engines.deals import resolve_company
    assert resolve_company("Kenya Pipeline Company")[1] is None



@pytest.mark.parametrize("headline", [
    "Platinum Credit raises $7.48M in Uganda's first corporate bond since 2013",
    "Airtel Money Gets $200m Investment, To List In 4 Years",
    "Africa Go Green Fund provides $18m debt facility for Rwanda cold storage",
    "Citibank grants N500 million loan to Nigerian microfinance bank",
    "Afreximbank Extends US$ 36.4mn Loan for Uganda's AFCON Stadium",
    "Logistique : Bénin Terminal lève 75 millions d’euros auprès d’un pool bancaire",
    "Ethiopia’s Tulu Kapi Gold Mine Gets $135mln Finance",
])
def test_real_deals_are_not_caught_by_the_new_rules(headline):
    d = extract(headline)
    assert d is None or not (deal_quality.review(d) or {}).get("excluded"), headline
    stored = {"deal_type": "debt_financing" if re.search(r"(?i)loan|facility|lève|finance", headline) else "equity_funding",
              "target": None, "headline": headline, "buyer": None}
    assert not (deal_quality.review(stored) or {}).get("excluded", "").startswith("reviewed: a cumulative"), headline


def test_a_description_before_the_name_keeps_the_name():
    d = {"deal_type": "acquisition", "target": "Africa’s Largest Coffee Chain", "buyer": "Abraaj",
         "headline": "Africa’s Largest Coffee Chain Java House Acquired by Dubai Firm Abraaj"}
    assert deal_quality.review(d)["target"] == "Java House"


@pytest.mark.parametrize("headline,target,kind", [
    ("QatarEnergy to acquire 25% stake in Namibia’s PEL82 licence", "PEL82", "licence"),
    ("Equinor acquires 17.4% interest in Namibia’s PEL 90", "PEL 90", "licence"),
    ("Eni Acquires Offshore Block A1 Near The Gambia Coast", "Offshore Block A1", "licence"),
    ("Etu Energias Acquires Block 14/14K Stakes in Chariot-Backed Angola Venture", "Block 14/14K", "licence"),
    ("AuKing to Acquire High-Grade Tundulu Rare Earths Project in Malawi", "Tundulu Rare Earths Project", "project"),
    ("Lithium Africa to acquire stake in DRC's Manono West project", "Manono West Project", "project"),
    ("Airtel Kenya Acquires 100MHz of 5G Spectrum for $65 Million", "100MHz of 5G Spectrum", "spectrum"),
])
def test_asset_deals_are_kept_and_named_by_the_asset(headline, target, kind):
    d = extract(headline)
    assert d and d["target"] == target and d["asset_type"] == kind, (headline, d and d.get("target"))
    assert not (dl.reclassify(d) or {}).get("excluded")


def test_an_asset_sale_names_the_seller():
    d = extract("TotalEnergies sells 40% stake in Nigeria’s OPL257")
    assert (d["target"], d["seller"], d["asset_type"]) == ("OPL257", "TotalEnergies", "licence")


def test_an_asset_with_nobody_named_is_not_kept_as_an_asset_deal():
    assert deal_quality.asset_fix({"deal_type": "acquisition", "headline": "Stake in PEL 90 changes hands"}) is None


def test_a_payment_received_under_a_contract_is_not_funding():
    h = "Globeleq Receives CFA28 Billion in Payments From Socadel but Unpaid Bills Disrupt Power Supply in Cameroon"
    stored = {"headline": h, "deal_type": "equity_funding", "target": "Globeleq", "buyer": "Socadel", "stage": "completed"}
    assert deal_quality.review(stored)["excluded"].startswith("reviewed: payment under a commercial contract")


@pytest.mark.parametrize("headline", [
    "Saviu Secures $43.6 Million Fund to Expand Startup Investments Across Francophone Africa",
    "First Circle Capital closes $26 million fund to back early-stage African fintechs",
    "Saviu raises €40 million second fund to back 20 African startups",
])
def test_a_fund_close_is_a_fund_raise_not_an_equity_round(headline):
    stored = {"headline": headline, "deal_type": "equity_funding", "target": "Saviu", "stage": "completed"}
    assert deal_quality.review(stored)["deal_type"] == "fund_raise", headline


@pytest.mark.parametrize("headline", [
    "Lumepay raises $6m pre-seed to build Africa's payments rails",
    "Startup X raises $5 million from Acme Fund",
    "Enza Raises $6mn as Investors Bet on Africa's Payments Plumbing",
])
def test_a_company_round_is_not_turned_into_a_fund_raise(headline):
    stored = {"headline": headline, "deal_type": "equity_funding", "target": "Lumepay", "stage": "completed"}
    assert (deal_quality.review(stored) or {}).get("deal_type", "equity_funding") == "equity_funding", headline


def test_a_name_before_a_colon_is_the_company_not_its_description():
    h = "First Circle Capital: Austrian Investor Raises $26 Million for African Fintechs"
    d = extract(h)      # extraction applies the review, so the stored record carries the corrected fields
    assert d["target"] == "First Circle Capital" and d["deal_type"] == "fund_raise"
    stored = {"headline": h, "deal_type": "equity_funding", "target": "Austrian Investor", "stage": "completed"}
    fix = deal_quality.review(stored)
    assert fix["target"] == "First Circle Capital" and fix["deal_type"] == "fund_raise"


def test_a_company_round_with_a_colon_headline_is_left_alone():
    d = {"headline": "Acme: Lagos Startup Raises $2 Million", "deal_type": "equity_funding", "target": "Lagos Startup"}
    assert (deal_quality.review(d) or {}).get("deal_type", "equity_funding") == "equity_funding"


HONOUR_HEADLINE = "CIS invests Sanwo-Olu as Fellow, governor pledges support for capital market growth"
HONOUR_SNIPPET = ("The Chartered Institute of Stockbrokers (CIS) has invested Lagos State Governor, Babajide Sanwo-Olu, "
                  "as a Fellow of the Institute, with the governor pledging stronger collaboration to deepen Nigeria's "
                  "capital market.")


def test_an_honour_conferred_on_a_person_is_not_funding():
    """Nairametrics, 22 December 2026: the Chartered Institute of Stockbrokers invested the Lagos governor as a Fellow.
    It was stored as an equity round into a company called "Sanwo-Olu"."""
    assert dl.extract_deal(HONOUR_HEADLINE, HONOUR_SNIPPET, published="2026-12-22", publisher="Nairametrics",
                           url="https://example.com/a") is None
    assert deal_quality.review({"headline": HONOUR_HEADLINE, "deal_type": "equity_funding", "target": "Sanwo-Olu",
                                "investors": ["CIS"]}) == {
        "excluded": "reviewed: an honour conferred on a person (investiture), not an investment"}


@pytest.mark.parametrize("headline", [
    "Goldman invests $5m in Paystack as lead investor",
    "Norfund invests in Kenyan solar firm as chief backer",
    "Helios invests in Flutterwave as the largest shareholder",
    "British International Investment invests US$20m in Acme as a member of the club deal",
])
def test_funding_headlines_are_not_mistaken_for_an_honour(headline):
    assert not deal_quality.HONOUR_INVESTITURE.search(headline)


def test_an_investor_name_run_into_the_next_clause_is_cut_at_the_dash():
    from src.engines.deal_quality import review
    deal = {"deal_type": "equity_funding", "headline": "PaidHR raises $1.8M seed round", "target": "PaidHR",
            "investors": ["Accion Venture Lab", "Zedcrest Capital\u2014also", "Zedcrest Capital", "China\u2013Africa Development Fund"]}
    assert review(deal)["investors"] == ["Accion Venture Lab", "Zedcrest Capital", "China\u2013Africa Development Fund"]
    clean = {**deal, "investors": ["Accion Venture Lab", "Zedcrest Capital"]}
    assert review(clean) is None


def test_unclean_investor_names_are_dropped_by_the_quality_review():
    from src.engines.deal_quality import review
    deal = {"deal_type": "equity_funding", "headline": "Acme raises $3M seed round", "target": "Acme",
            "investors": ["European Bank for Reconstruction", "Development", "QED", "QED Investors", "Octerra Capital", "EIB"],
            "lead_investors": ["QED"],
            "investor_evidence": [{"name": "EIB", "role": "participant", "method": "model",
                                   "sentence": "The package comprises a $380m loan from the EIB."},
                                  {"name": "Octerra Capital", "role": "participant", "method": "model",
                                   "sentence": "Acme added $1 million in new money from Octerra Capital in its round."}]}
    fixed = review(deal)
    assert fixed["investors"] == ["European Bank for Reconstruction", "QED Investors", "Octerra Capital"]
    assert fixed["lead_investors"] == []


def test_an_officials_interest_in_a_company_is_not_a_deal():
    from src.engines.deal_quality import review
    deal = {"deal_type": "acquisition", "target": "Ajaokuta Steel", "buyer": "Tinubu", "stage": "announced",
            "headline": "Tinubu takes personal interest in Ajaokuta Steel revival \u2014 Gov Ododo"}
    assert review(deal) == {"excluded": "reviewed: an official's interest in a company, not a transaction"}
    real = {**deal, "headline": "Dangote takes personal interest in Ajaokuta Steel, buys 51% stake for $200m", "amount_usd": 200e6}
    assert review(real) is None or "excluded" not in review(real)


def test_investor_cleanup_drops_self_stray_words_and_variant_spellings():
    from src.engines.deal_quality import review
    trella = {"deal_type": "equity_funding", "target": "Trella", "country": "EG", "sector": "logistics", "amount_usd": 8e6,
              "announced": "2026-11-29", "headline": "Trella raises $8 million",
              "investors": ["Beltone Venture Capital and Verod-Kepple Africa The", "Beltone VC & Verod-Kepple", "Trella",
                            "Beltone and Verod-Kepple", "Beltone Venture Capital and Verod-Kepple Africa Ventures"]}
    assert review(trella)["investors"] == ["Beltone Venture Capital and Verod-Kepple Africa Ventures"]
    ports = {"deal_type": "equity_funding", "target": "Red Sea Ports", "country": "EG", "sector": "logistics", "amount_usd": 5e6,
             "announced": "2018-06-18", "headline": "Red Sea Ports raises $5 million", "investors": ["Jointly", "Small Share of Global"]}
    assert not (review(ports) or {}).get("investors")
    spleet = {"deal_type": "equity_funding", "target": "Spleet", "country": "NG", "sector": "real estate", "amount_usd": 2.6e6,
              "announced": "2022-10-04", "headline": "Spleet raises $2.6 million seed", "investors": ["MaC VC", "MaC Venture Capital", "MetaProp VC"]}
    assert review(spleet)["investors"] == ["MaC Venture Capital", "MetaProp VC"]


def test_deal_parties_carry_their_source_sentence_and_article():
    from src import hosted_market
    d = {"deal_type": "equity_funding", "target": "Spleet", "investors": ["MaC Venture Capital", "HoaQ"],
         "investor_evidence": [{"name": "MaC VC", "sentence": "Spleet raised a seed round led by MaC Venture Capital.", "url": "https://techcabal.com/a"},
                               {"name": "HoaQ", "sentence": "HoaQ also participated.", "url": "javascript:alert(1)"}]}
    rows = {r["name"]: r for r in hosted_market._party_payload(d)}
    assert rows["MaC Venture Capital"]["evidence"]["url"] == "https://techcabal.com/a"
    assert rows["HoaQ"]["evidence"]["url"] is None


def test_investor_cleanup_keeps_a_lender_target_and_a_sole_name_and_cuts_a_trailing_connective():
    from src.engines.deal_quality import review
    kudi = {"deal_type": "equity_funding", "target": "Kudi", "country": "NG", "sector": "fintech", "amount_usd": 2e6,
            "announced": "2019-01-01", "headline": "Kudi raises $2 million", "investors": ["Partech and", "Michael Seibel"]}
    assert review(kudi)["investors"] == ["Partech", "Michael Seibel"]
    loan = {"deal_type": "debt_financing", "target": "Afreximbank", "country": "NG", "sector": "banking", "amount_usd": 5e7,
            "announced": "2024-01-01", "headline": "Afreximbank signs $50 million facility", "investors": ["Afreximbank", "DBSA"]}
    assert "Afreximbank" in ((review(loan) or {}).get("investors") or ["Afreximbank", "DBSA"])
    gokada = {"deal_type": "equity_funding", "target": "Gokada", "country": "NG", "sector": "mobility", "amount_usd": 5e6,
              "announced": "2020-01-01", "headline": "Gokada raises $5 million",
              "investors": ["Gokada", "Rise Capital", "Series A"]}
    assert review(gokada)["investors"] == ["Rise Capital"]


def test_a_government_handover_of_a_hospital_to_a_university_is_not_a_deal():
    from src.engines.deal_quality import review
    d = {"deal_type": "acquisition", "target": "Yariman Bakura Hospital", "country": "NG", "sector": "healthcare",
         "announced": "2026-12-23", "headline": "FG takes over Yariman Bakura Hospital for federal varsity"}
    assert "excluded" in review(d)
    ok = {**d, "target": "Acme Hospitals", "headline": "Acme Group acquires Acme Hospitals for $20 million", "amount_usd": 2e7}
    assert "excluded" not in (review(ok) or {})


def test_a_nationality_or_amount_word_is_not_a_buyer():
    from src.engines.deal_quality import review
    d = {"deal_type": "debt_financing", "target": "Sidian Bank", "buyer": "Dutch", "investors": ["Dutch"], "country": "KE",
         "sector": "banking", "amount_usd": 2e7, "announced": "2024-01-01", "headline": "Kenya's Sidian Bank receives $20m loan from Dutch lender"}
    fixed = review(d)
    assert fixed["buyer"] is None and fixed["investors"] == []
    m = {"deal_type": "acquisition", "target": "Habari", "buyer": "Million", "country": "TZ", "sector": "telecom",
         "announced": "2024-01-01", "headline": "Mawingu Secures $15 Million to Acquire Tanzanian ISP Habari"}
    assert review(m)["buyer"] is None




def test_a_company_that_invests_shows_its_head_office_and_is_not_marked_inferred():
    from src.engines import investors
    deals = [{"id": "a", "deal_type": "acquisition", "buyer": "MTN", "target": "Ayoba", "announced": "2024-01-01",
              "country": "ZA", "sector": "tech", "headline": "MTN buys Ayoba"}]
    p = investors.profile(deals, "MTN")
    assert p["hq"] == "Johannesburg, South Africa" and p["type"] == "corporate" and p["type_inferred"] is False
    assert investors.company_home("Hyperion Orange") is None


def test_executive_pay_is_not_a_deal():
    from src.engines.deal_quality import review
    d = {"deal_type": "equity_funding", "target": "MTN South Africa", "country": "ZA", "sector": "telecom",
         "announced": "2026-04-29", "headline": "MTN South Africa CEO receives R18 million pay package"}
    assert "excluded" in review(d)


def test_a_deal_with_no_country_takes_its_target_companys_home():
    from src.engines.deal_quality import review
    d = {"deal_type": "acquisition", "target": "MTN", "buyer": "Mastercard", "country": None, "sector": "fintech",
         "announced": "2023-08-14", "headline": "Mastercard to buy stake in MTN's $5.2B fintech business"}
    assert review(d)["country"] == "ZA"


def test_one_article_stored_under_two_dates_is_folded_into_the_earliest():
    from src import hosted_market
    a = {"id": "old", "announced": "2020-12-25", "deal_type": "acquisition", "target": "MTN", "buyer": "Ascent Capital",
         "headline": "Ascent Capital buys stake in Ugandan-based MTN agency"}
    b = {**a, "id": "new", "announced": "2026-06-04", "deal_type": "equity_funding"}
    c = {**a, "id": "new2", "announced": "2026-06-04"}
    out: dict = {}
    hosted_market._fold_republished([a, b, c], out)
    assert out == {"new": {**b, "merged_into": "old"}, "new2": {**c, "merged_into": "old"}}


def test_a_received_loan_stored_as_a_purchase_is_retyped_and_a_real_purchase_is_not():
    from src.engines import deals
    loan = {"id": "x", "deal_type": "acquisition", "target": "Sidian Bank", "buyer": None, "country": "KE", "amount_usd": 2e7,
            "headline": "Kenya's Sidian Bank receives $20m loan from Dutch lender", "announced": "2026-06-04"}
    assert deals.reclassify(loan)["deal_type"] == "debt_financing"
    buy = {**loan, "target": "Acme", "headline": "Acme Group acquires stake in Acme after $20m loan secured", "buyer": "Acme Group"}
    assert not deals.reclassify(buy) or deals.reclassify(buy).get("deal_type") != "debt_financing"


def test_one_purchase_reported_with_two_figures_and_a_seller_side_report_are_folded():
    from src import hosted_market
    big = {"id": "a", "announced": "2026-02-17", "deal_type": "acquisition", "target": "IHS Towers", "buyer": "MTN", "amount_usd": 6.2e9,
           "headline": "MTN Moves Closer to $6.2 Billion IHS Acquisition",
           "sources": [{"url": "u1", "title": "MTN Group to acquire IHS Towers in $2.2 billion deal"}, {"url": "u2", "title": "MTN buys IHS at $6.2bn"}]}
    small = {"id": "b", "announced": "2026-05-19", "deal_type": "acquisition", "target": "IHS", "buyer": "MTN", "amount_usd": 2.2e9,
             "headline": "MTN's IHS acquisition could change who controls connectivity", "sources": [{"url": "u3", "title": "x"}]}
    other = {"id": "c", "announced": "2026-05-19", "deal_type": "acquisition", "target": "IHS", "buyer": "Airtel", "amount_usd": 2.2e9,
             "headline": "Airtel eyes IHS", "sources": [{"url": "u4", "title": "x"}]}
    out: dict = {}
    hosted_market._fold_restated([big, small, other], out)
    assert out["b"]["merged_into"] == "a" and "c" not in out
    buy = {"id": "d", "announced": "2011-10-06", "deal_type": "acquisition", "target": "MTN Rwanda", "buyer": "MTN",
           "headline": "MTN acquires additional 25% stake in MTN Rwanda from the Government of Rwanda", "sources": [{"url": "u5", "title": "x"}]}
    sale = {"id": "e", "announced": "2011-10-07", "deal_type": "exit", "target": "MTN", "seller": "Gov\u2019t", "country": "ZA",
            "headline": "Gov\u2019t sells its stake in MTN | The New Times", "sources": [{"url": "u6", "title": "y"}]}
    out = {}
    hosted_market._fold_restated([buy, sale], out)
    assert out["e"]["merged_into"] == "d"


def test_one_price_converted_on_two_days_is_one_deal():
    from src import hosted_market
    a = {"id": "a", "announced": "2026-04-28", "deal_type": "acquisition", "target": "MoMo", "buyer": "MTN Group", "amount_usd": 62566644,
         "headline": "MTN Group to acquire 60% stake in MTN Nigeria's MoMo", "sources": [{"url": "1", "title": "x"}]}
    b = {"id": "b", "announced": "2026-04-30", "deal_type": "acquisition", "target": "MoMo and Y\u2019ello Digital", "buyer": "MTN Group",
         "amount_usd": 62895942, "headline": "MTN Group to acquire 60% stake in MoMo and Y\u2019ello Digital", "sources": [{"url": "2", "title": "y"}]}
    out: dict = {}
    hosted_market._fold_restated([a, b], out)
    assert out["b"]["merged_into"] == "a" and "merged_into" not in out.get("a", {})
    c = {**b, "id": "c", "amount_usd": 9e7}
    out = {}
    hosted_market._fold_restated([a, c], out)
    assert out == {}


def test_an_unreviewed_restatement_folds_into_a_reviewed_record_but_never_the_reverse():
    from src import hosted_market
    big = {"id": "a", "announced": "2026-02-17", "deal_type": "acquisition", "target": "IHS Towers", "buyer": "MTN", "amount_usd": 6.2e9,
           "reviewed_on": "2026-10-27", "headline": "MTN buys IHS",
           "sources": [{"url": "u1", "title": "MTN Group to acquire IHS Towers in $2.2 billion deal"}, {"url": "u2", "title": "MTN buys IHS at $6.2bn"}]}
    small = {"id": "b", "announced": "2026-05-19", "deal_type": "acquisition", "target": "IHS", "buyer": "MTN", "amount_usd": 2.2e9,
             "headline": "MTN's IHS acquisition", "sources": [{"url": "u3", "title": "x"}]}
    out: dict = {}
    hosted_market._fold_restated([big, small], out)
    assert out == {"b": {**small, "merged_into": "a"}}
    reviewed_small = {**small, "reviewed_on": "2026-10-01"}
    out = {}
    hosted_market._fold_restated([big, reviewed_small], out)
    assert out == {}


def test_a_us_wealth_manager_named_united_capital_is_not_the_nigerian_group():
    from src.engines import deal_quality
    for h in ("United Capital Acquires Virginia Advisory Firm", "United Capital acquires Ocean Place Resort in NJ",
              "United Capital Buys Texas RIA Managing $4 Billion", "United Capital Acquires Claris Advisors, a New Jersey Wealth Practice"):
        out = deal_quality.review({"id": "x", "deal_type": "acquisition", "headline": h, "buyer": "United Capital", "target": "T", "country": "NG"})
        assert out and out.get("excluded"), h
    ok = deal_quality.review({"id": "y", "deal_type": "acquisition", "headline": "Elumelu's United Capital buys 5% of Nigerian Exchange",
                              "buyer": "United Capital", "target": "Nigerian Exchange", "country": "NG"})
    assert "excluded" not in (ok or {})


def test_a_payout_to_many_member_associations_is_a_grant_programme_not_a_deal():
    h = "FIFA Funding Bonanza: SAFA Among 211 Associations Set to Receive Over R450 Million"
    assert dl.not_a_deal(h, "Associations", "equity_funding")
    # The stored record is reviewed by reclassification, which now excludes it.
    out = dl._reclassify_type({"id": "z", "deal_type": "equity_funding", "target": "Associations", "country": "ZA"}, h)
    assert out and "grant programme" in out["excluded"]
    # A funding round, or an acquisition in a dozen markets, is left to the deal patterns.
    assert not dl.not_a_deal("Startup raises $5m seed round led by Partech", "Startup", "equity_funding")
    assert not dl.not_a_deal("Sanlam acquires stake in Allianz units across 12 associations markets", "Allianz", "acquisition")


def test_a_welfare_payment_to_individuals_is_not_a_deal():
    from src.engines import deals
    welfare = ("250 elderly persons in Kano North receive N150m Renewed Hope support",
               "1,000 households in Kano receive cash transfers from the state",
               "FG pays N75,000 conditional cash transfers to 20,000 beneficiaries in Borno",
               "Palliatives worth N2bn distributed to residents in Lagos")
    for title in welfare:
        assert deals.not_a_deal(title, "Kano North") == "a welfare or social support payment to individuals, not a company transaction", title
    assert deals.extract_deal(welfare[0], publisher="The Guardian Nigeria News", africa_source=True, country_hint="NG") is None
    for title in ("Women-led startup Zuri receives $2m grant", "Lagos fintech gets N150m support from BOI",
                  "250 startups receive $5m in funding from the programme"):
        assert deals.not_a_deal(title, "Zuri") != "a welfare or social support payment to individuals, not a company transaction", title
