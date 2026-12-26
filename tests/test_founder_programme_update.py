import json

import pytest

from src.engines import founder_programme_checks as checks
from src.engines import founder_programme_reader as reader
from src.engines import founder_programme_update as update
from src.engines import founder_programmes as fp

GOOD = """<html><head><title>Sahel Growth Accelerator | Sahel Labs</title>
<meta property="og:site_name" content="Sahel Labs"></head><body><nav>Menu Home About</nav>
<h1>Sahel Growth Accelerator</h1>
<p>The Sahel Growth Accelerator is a six month programme for early stage startups founded in Africa.</p>
<p>Selected startups receive a grant of $25,000 \u2013 $50,000, weekly mentoring and cloud credits worth $10,000.</p>
<p>The programme is equity-free and does not take any shares in your company.</p>
<p>Eligible founders must be based in Nigeria, Ghana, Kenya or another African country and run a registered business.</p>
<p>Applicants must have a working product and at least one paying customer in Africa.</p>
<p>Apply through the online form on this page. Applications are reviewed by a panel of African investors and operators.</p>
<p>Past cohorts included startups from Lagos, Nairobi, Accra and Cairo working in fintech, health and climate.</p>
</body></html>"""


def page(**swap):
    html = GOOD
    for old, new in swap.items():
        html = html.replace(old.replace("__", " "), new)
    return html


def test_a_qualifying_page_becomes_an_entry_quoted_from_the_page():
    read = reader.read_programme(GOOD, "https://sahel-labs.org/accelerator", "2026-12-26")
    assert read["ok"]
    e = read["entry"]
    assert e["name"] == "Sahel Growth Accelerator" and e["kind"] == "accelerator" and e["origin"] == "auto"
    assert e["run_by"] == "Sahel Labs" and e["equity_taken"] == "no" and e["route"] == "programme_application"
    assert "grant of $25,000 to $50,000" in e["offer_text"]                    # a dash range is written out, no dash stored
    assert "Eligible founders must be based in Nigeria" in e["who_can_apply"]
    assert not any(ch in json.dumps(e, ensure_ascii=False) for ch in ("\u2013", "\u2014"))
    assert "not reviewed by a person" in e["evidence_note"]


@pytest.mark.parametrize("swap,reason", [
    ({"Africa": "Europe", "African": "European", "Nigeria, Ghana, Kenya": "France, Spain, Italy",
      "Lagos, Nairobi, Accra and Cairo": "Paris and Rome"}, "does not name Africa"),
    ({"Apply__through__the__online__form__on__this__page.": "Read more below.", "Applications are reviewed": "Entries are reviewed",
      "Applicants must have": "Teams with"}, "no way to apply"),
    ({"Applications are reviewed": "Applications are now closed and were reviewed"}, "closed"),
    ({"Eligible founders must be based in": "Our teams span", "Applicants must have": "Teams with", "startups from": "teams of",
      "early stage startups": "early stage teams"}, "no eligibility"),
])
def test_a_page_that_misses_a_gate_makes_no_entry(swap, reason):
    read = reader.read_programme(page(**swap), "https://sahel-labs.org/accelerator", "2026-12-26")
    assert not read["ok"] and any(reason in r for r in read["reasons"]), read


def test_equity_is_only_stated_when_the_page_says_so():
    taken = page(**{"The programme is equity-free and does not take any shares in your company.": "The programme takes 6% equity in each startup."})
    assert reader.read_programme(taken, "https://sahel-labs.org/a", "2026-12-26")["entry"]["equity_taken"] == "yes"
    silent = page(**{"The programme is equity-free and does not take any shares in your company.": "Teams grow quickly here."})
    assert reader.read_programme(silent, "https://sahel-labs.org/a", "2026-12-26")["entry"]["equity_taken"] == "not_stated"


def test_candidates_skip_news_social_dated_articles_known_hosts_and_duplicates():
    results = [{"url": "https://www.linkedin.com/posts/x"}, {"url": "https://techcabal.com/2026/12/01/grant"},
               {"url": "https://sahel-labs.org/accelerator"}, {"url": "https://sahel-labs.org/other"},
               {"url": "https://example.org/blog/post-1"}, {"url": "http://insecure.org/a"}, {"url": "https://known.org/apply"},
               {"url": "https://fundsforngos.org/grants"}, {"url": "https://real-fund.africa/apply#top"}]
    assert update.candidate_urls(results, {"known.org"}) == ["https://sahel-labs.org/accelerator", "https://real-fund.africa/apply"]


@pytest.fixture
def stores(tmp_path, monkeypatch):
    monkeypatch.setattr(fp, "_AUTO_PATH", tmp_path / "auto.json")
    monkeypatch.setattr(checks, "_PATH", tmp_path / "checks.json")
    monkeypatch.setattr(checks, "_WATCHLIST", tmp_path / "watch.json")
    (tmp_path / "watch.json").write_text("[]")
    return tmp_path


def fetcher(pages):
    def fetch(url):
        got = pages.get(url)
        if got is None:
            return {"status": 404, "final_url": url, "text": ""}
        return {"status": got[0], "final_url": got[2] if len(got) > 2 else url, "text": got[1]}
    return fetch


def test_discovery_adds_a_qualifying_programme_and_respects_the_weekly_cap(stores):
    pages = {f"https://baobab{i}.org/apply": (200, GOOD.replace("Sahel Growth Accelerator", f"Baobab{i} Accelerator")) for i in range(5)}
    search = lambda q: [{"url": u} for u in pages]            # noqa: E731
    summary = update.run(fetcher(pages), search, "2026-12-26", max_new=3)
    assert len(summary["added"]) == 3
    saved = fp.load_auto()
    assert len(saved["added"]) == 3 and all(e["origin"] == "auto" and e["added_on"] == "2026-12-26" for e in saved["added"])
    assert all(checks.load().get(e["url"], {}).get("baseline") for e in saved["added"])     # no false "changed" next week


def test_discovery_adds_nothing_from_a_page_that_fails_a_gate_or_is_already_listed(stores):
    bad = page(**{"Africa": "Europe", "African": "European", "Nigeria, Ghana, Kenya": "France, Spain, Italy",
                  "Lagos, Nairobi, Accra and Cairo": "Paris and Rome"})
    pages = {"https://europe-only.org/apply": (200, bad), "https://sahel-labs.org/apply": (200, GOOD)}
    first = update.run(fetcher(pages), lambda q: [{"url": u} for u in pages], "2026-12-26")
    assert first["added"] == ["Sahel Growth Accelerator"]
    second = update.run(fetcher(pages), lambda q: [{"url": u} for u in pages], "2027-01-02")
    assert second["added"] == []                                # its host is listed now, so it is not added twice


def test_an_added_programme_is_updated_kept_or_removed_by_what_its_page_does(stores):
    url = "https://sahel-labs.org/apply"
    update.run(fetcher({url: (200, GOOD)}), lambda q: [{"url": url}], "2026-12-26")
    # the page changes its offer: the entry is updated
    changed = GOOD.replace("$25,000 \u2013 $50,000", "$40,000")
    s = update.run(fetcher({url: (200, changed)}), None, "2027-01-02")
    assert s["updated"] == ["Sahel Growth Accelerator"] and "$40,000" in fp.load_auto()["added"][0]["offer_text"]
    # blocked for a week: kept, counted
    update.run(fetcher({url: (403, "")}), None, "2027-01-09")
    assert fp.load_auto()["added"] and fp.load_auto()["misses"]["Sahel Growth Accelerator"]["unreadable"] == 1
    # the page stops qualifying twice running: removed with the reason
    closed = GOOD.replace("Applications are reviewed", "Applications are now closed and were reviewed")
    update.run(fetcher({url: (200, closed)}), None, "2027-01-16")
    assert fp.load_auto()["added"]
    s = update.run(fetcher({url: (200, closed)}), None, "2027-01-23")
    assert s["dropped"] == ["Sahel Growth Accelerator"] and not fp.load_auto()["added"]
    assert "closed" in fp.load_auto()["dropped"][0]["reason"]


def test_a_page_that_disappears_removes_the_entry_at_once(stores):
    url = "https://sahel-labs.org/apply"
    update.run(fetcher({url: (200, GOOD)}), lambda q: [{"url": url}], "2026-12-26")
    s = update.run(fetcher({}), None, "2027-01-02")
    assert s["dropped"] == ["Sahel Growth Accelerator"] and fp.load_auto()["added"] == []


def test_a_curated_entry_that_is_due_is_refreshed_from_its_page_and_keeps_its_earlier_wording(stores, monkeypatch):
    real = fp._load()
    short = {**real[0], "offer_text": "Selected startups receive a grant of $25,000 to $50,000 and mentoring."}
    monkeypatch.setattr(fp, "_load", lambda: (short, *real[1:]))
    monkeypatch.setattr(fp, "_PROGRAMMES", fp._merge())
    curated = fp.curated_programmes()[0]
    state = {curated["url"]: {"status": "ok", "baseline": "x", "fingerprint": "y", "changed_on": "2027-01-01", "last_ok": "2027-01-01"}}
    checks.save(state)
    html = GOOD.replace("Sahel Growth Accelerator", curated["name"] + " Accelerator")
    s = update.run(fetcher({curated["url"]: (200, html)}), None, "2027-03-01")
    assert s["refreshed"][0] == curated["name"]
    over = fp.load_auto()["refreshed"][curated["name"]]
    assert over["previous"]["offer_text"] == curated["offer_text"]                  # the reviewed wording is kept
    assert "grant of $25,000 to $50,000" in over["offer_text"] and "not reviewed by a person" in over["evidence_note"]
    assert "changed_on" not in checks.load()[curated["url"]]                       # the new text is the baseline now
    merged = {p["name"]: p for p in fp._merge()}[curated["name"]]
    assert merged["origin"] == "auto_refreshed" and merged["refreshed_on"] == "2027-03-01" and merged["url"] == curated["url"]


def test_a_curated_entry_whose_page_cannot_be_read_is_left_as_reviewed(stores):
    curated = fp.curated_programmes()[0]
    checks.save({curated["url"]: {"status": "blocked", "baseline": "x"}})
    s = update.run(fetcher({curated["url"]: (403, "")}), None, "2027-03-01")
    assert s["refreshed"] == [] and curated["name"] not in fp.load_auto()["refreshed"]


def test_the_directory_merges_valid_automatic_entries_and_ignores_broken_or_duplicate_ones(stores):
    good = reader.read_programme(GOOD, "https://sahel-labs.org/apply", "2026-12-26")["entry"]
    broken = {**good, "name": "Broken", "kind": "nonsense"}
    dup = {**good, "name": fp.curated_programmes()[0]["name"], "url": "https://dup.example.org/x"}
    fp.save_auto({"added": [good, broken, dup], "dropped": [], "misses": {}, "refreshed": {}})
    names = [p["name"] for p in fp._merge()]
    assert "Sahel Growth Accelerator" in names and "Broken" not in names and names.count(dup["name"]) == 1


def test_a_programme_whose_title_runs_the_word_together_is_still_an_accelerator():
    html = GOOD.replace("Sahel Growth Accelerator", "GETAccelerated Cohort 5: DeepTech for Impact")
    read = reader.read_programme(html, "https://getaccelerated.org/cohort-5", "2026-12-26")
    assert read["ok"] and read["entry"]["kind"] == "accelerator"


@pytest.mark.parametrize("name,listing", [
    ("8 Grants Open for African Entrepreneurs and Small Businesses in 2026", True),
    ("Top Funding Opportunities for African Founders", True),
    ("Startup grants in Africa (pan-African) (2026)", True),
    ("How to apply for the Tony Elumelu grant", True),
    ("Tony Elumelu Foundation Entrepreneurship Programme", False),
    ("Anzisha Prize", False), ("GETAccelerated Cohort 5: DeepTech for Impact", False),
    ("Google for Startups Accelerator: Africa", False), ("Orange Corners Innovation Fund (OCIF)", False),
])
def test_roundup_titles_are_not_programmes(name, listing):
    assert reader.looks_like_listing(name) is listing


def test_a_roundup_page_makes_no_entry_and_an_existing_one_is_removed_without_a_fetch(stores):
    html = GOOD.replace("Sahel Growth Accelerator", "Top Funding Opportunities for African Founders")
    read = reader.read_programme(html, "https://blog-site.org/top", "2026-12-26")
    assert not read["ok"] and reader.LISTING_REASON in read["reasons"]
    entry = reader.read_programme(GOOD, "https://sahel-labs.org/a", "2026-12-26")["entry"]
    fp.save_auto({"added": [{**entry, "name": "8 Grants Open for African Entrepreneurs in 2026"}, entry],
                  "dropped": [], "misses": {}, "refreshed": {}})
    auto = fp.load_auto()
    out = update.prune(auto, "2027-01-02")
    assert out["dropped"] == ["8 Grants Open for African Entrepreneurs in 2026"]
    assert [e["name"] for e in auto["added"]] == ["Sahel Growth Accelerator"] and "list or an article" in auto["dropped"][0]["reason"]


def test_a_thinner_machine_read_never_replaces_reviewed_wording(stores):
    reviewed = "A multi-year fellowship with milestone-based funding, coaching and a peer network, plus $40 000 USD worth of prizes."
    assert update.refresh_is_safe(reviewed, reviewed + " Applications open yearly.")
    assert not update.refresh_is_safe(reviewed, "$40 000 USD worth of prizes.")                  # too thin
    assert not update.refresh_is_safe(reviewed, "A multi-year fellowship with milestone-based funding, coaching and a peer network.")  # a figure lost
    auto = {"added": [], "dropped": [], "misses": {},
            "refreshed": {"X": {"previous": {"offer_text": reviewed}, "offer_text": "$40 000 USD worth of prizes."}}}
    assert update.prune(auto, "2027-01-02")["reverted"] == ["X"] and auto["refreshed"] == {}


def test_a_due_entry_whose_page_gives_a_thinner_read_stays_flagged_with_its_reviewed_wording(stores):
    curated = fp.curated_programmes()[0]
    checks.save({curated["url"]: {"status": "ok", "baseline": "x", "fingerprint": "y", "changed_on": "2027-01-01", "last_ok": "2027-01-01"}})
    html = GOOD.replace("Sahel Growth Accelerator", curated["name"] + " Accelerator")
    s = update.run(fetcher({curated["url"]: (200, html)}), None, "2027-03-01")
    assert s["refreshed"] == [] and curated["name"] not in fp.load_auto()["refreshed"]
    assert checks.load()[curated["url"]].get("changed_on") == "2027-01-01"                 # still flagged for re-verification


@pytest.mark.parametrize("name,url,official", [
    ("Tony Elumelu Foundation Entrepreneurship Programme", "https://www.tonyelumelufoundation.org/tef-entrepreneurship-programme", True),
    ("Tony Elumelu Foundation Entrepreneurship Programme", "https://startups.ws/accelerators/tef-entrepreneurship-programme", False),
    ("Germany Opens 2026 develoPPP Ventures Grant for African Startups", "https://techcartel.net/developpp-ventures-cycle-2026", False),
    ("develoPPP Ventures", "https://www.developpp.de/en/ventures", True),
    ("Google for Startups Accelerator: Africa", "https://startup.google.com/accelerator/africa/", True),
    ("Anzisha Prize", "https://anzishaprize.org/fellowship", True),
    ("Funding Programme", "https://example.org/apply", False),                     # no distinctive word: cannot be shown to be official
])
def test_a_programme_page_must_sit_on_the_programmes_own_site(name, url, official):
    assert reader.on_own_site(name, url) is official


def test_stored_entries_on_third_party_sites_are_removed_without_a_fetch(stores):
    entry = reader.read_programme(GOOD, "https://sahel-labs.org/a", "2026-12-26")["entry"]
    fp.save_auto({"added": [{**entry, "url": "https://some-directory.net/sahel"}, entry], "dropped": [], "misses": {}, "refreshed": {}})
    auto = fp.load_auto()
    assert update.prune(auto, "2027-01-02")["dropped"] == ["Sahel Growth Accelerator"] and len(auto["added"]) == 1
    assert "own site" in auto["dropped"][0]["reason"] and auto["added"][0]["url"] == "https://sahel-labs.org/a"
