"""Company names reviewed against the whole private-company list on 31 December 2026."""
import json
import pathlib

import pytest

from src.engines import deals

REVIEW = json.loads((pathlib.Path(__file__).parents[1] / "src/data/company_name_review.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("name", [n for v in REVIEW["not_companies"].values() for n in v])
def test_every_reviewed_non_company_is_dropped(name):
    assert deals.resolve_company(name)[1] is not None


@pytest.mark.parametrize("raw,clean", sorted(REVIEW["rename"].items()))
def test_every_rename_resolves_to_the_company(raw, clean):
    assert deals.resolve_company(raw) == (clean, None)


@pytest.mark.parametrize("name", ["Wave", "Moment", "Yellow", "Zone", "Free Senegal", "Business Connections",
                                  "Capital Consulting", "Grey", "DONE", "Khaime", "Talk360", "Sparkle", "Zeno"])
def test_real_companies_with_plain_names_are_kept(name):
    assert deals.resolve_company(name) == (name, None)


@pytest.mark.parametrize("name", ["Economic Engine", "Ajman Bank and NBE", "Chirano Mine", "Aliko Dangote",
                                  "5G spectrum", "Agbami Field", "Kenyan Microfinance Bank"])
def test_headline_fragments_assets_and_people_are_not_shown(name):
    assert deals.resolve_company(name)[1] is not None


def test_prefixes_naming_an_investor_or_a_place_are_removed():
    assert deals.resolve_company("YC-backed Remedial Health")[0] == "Remedial Health"
    assert deals.resolve_company("Finnish-Kenyan Start-Up Fuzu")[0] == "Fuzu"
    assert deals.resolve_company("Anthropic Stock")[0] == "Anthropic"


def test_spelling_variants_of_one_company_share_one_name():
    for raw, clean in {"Tyme Bank": "TymeBank", "MKOPA": "M-Kopa", "Cogebank": "Cogebanque",
                       "Cocobod": "Ghana Cocoa Board", "Africa50 Group": "Africa50"}.items():
        assert deals.resolve_company(raw) == (clean, None)


def test_the_nile_startup_is_not_dropped_as_the_river():
    assert deals.resolve_company("Nile") == ("Nile", None)
