from src.engines import deals


def D(**k):
    return {"deal_type": "equity_funding", "investors": [], "sector": "energy", "target": "AXIAN", **k}


def test_project_country_replaces_the_owners_home_country():
    d = D(country="MG", headline="Madagascar billionaire Hassanein Hiridjee's AXIAN secures $34 million for four Benin solar plants")
    assert deals.project_country_fix(d) == {"country": "BJ"}


def test_owner_country_stays_when_the_project_is_there_too():
    d = D(country="NG", headline="Nigerian billionaire Dangote invests $2bn in Nigeria refinery expansion")
    assert deals.project_country_fix(d) is None


def test_no_owner_descriptor_leaves_the_country_alone():
    d = D(country="MG", headline="AXIAN secures $34 million for four solar plants in Benin")
    assert deals.project_country_fix(d) is None


def test_reclassify_carries_the_corrected_country():
    d = D(country="MG", amount_usd=34e6, announced="2026-10-30", target="AXIAN",
          headline="Madagascar billionaire Hassanein Hiridjee's AXIAN secures $34 million for four Benin solar plants")
    out = deals.reclassify(d) or {}
    assert out.get("country") == "BJ"
