from src.engines import deals


def D(**k):
    return {"deal_type": "equity_funding", "investors": [], "sector": "energy", "target": "X Ltd", **k}


def test_a_services_contract_is_not_a_financing():
    for h in ("ADES Lands $48M Nigeria Contract for Main Pass IV Rig",
              "Perenti bags $1b gold mining contract at AngloGold Ashanti's Geita project in Tanzania"):
        assert "contract award" in deals.contract_award(D(headline=h))


def test_a_contract_headline_that_names_financing_stays():
    for h in ("Firm secures $50M loan under a contract with the ministry",
              "Developer wins contract and raises $20M equity to build the plant",
              "Company signs $30M facility"):
        assert deals.contract_award(D(headline=h)) is None


def test_lobito_corridor_misfiled_country_is_moved_to_angola():
    d = D(country="NG", headline="US-backed Lobito Corridor project set for construction as AFC secures $753m")
    assert deals.project_country_fix(d) == {"country": "AO"}


def test_lobito_corridor_in_its_own_countries_is_untouched():
    for c in ("AO", "ZM", "CD"):
        assert deals.project_country_fix(D(country=c, headline="U.S. backs Lobito Corridor with a loan")) is None
