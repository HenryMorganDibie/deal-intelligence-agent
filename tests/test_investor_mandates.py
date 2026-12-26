import asyncio

from src.engines import investor_mandates


def test_firm_mandates_are_source_linked_and_aliases_resolve():
    mandate = investor_mandates.get("TLcom")
    assert mandate is not None
    assert mandate["name"] == "TLcom Capital"
    assert mandate["stages"] == ["Pre-seed", "Seed", "Series A", "Series B"]
    assert mandate["sources"][0]["url"].startswith("https://")
    assert mandate["ticket_size"] is None


def test_unknown_mandates_are_not_inferred_from_deal_history():
    assert investor_mandates.get("An investor with deal history") is None


def test_investor_fit_endpoint_attaches_only_curated_mandates(monkeypatch):
    from src import hosted_market as hm

    deal = {
        "id": "test-deal",
        "deal_type": "equity_funding",
        "buyer": "TLcom Capital",
        "target": "Example Company",
        "sector": "technology",
        "countries": ["KE"],
        "round": "Seed",
        "announced": "2026-10-01",
        "amount_usd": 5_000_000,
        "headline": "Example Company raises a seed round",
    }
    monkeypatch.setattr(hm, "deals", lambda: [deal])

    response = asyncio.run(hm.investor_fit(sector="technology", target_round_usd=None, limit=25))

    assert response["results"][0]["name"] == "TLcom Capital"
    assert response["results"][0]["mandate"]["name"] == "TLcom Capital"
    approach = response["results"][0]["mandate"]["approach"]
    assert approach["route"] == "pitch_form" and approach["url"].startswith("https://")


def test_every_curated_entry_is_complete_and_source_linked():
    import re

    entries = investor_mandates.all_mandates()
    assert len(entries) >= 20
    names = set()
    for m in entries:
        assert m["name"] not in names, m["name"]
        names.add(m["name"])
        assert m["focus"].strip()
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", m["checked_on"]), m["name"]
        assert m["sources"], m["name"]
        assert all(s["url"].startswith("https://") and s["label"].strip() for s in m["sources"]), m["name"]
        assert m["evidence_note"].strip()
        # The cheque size is only ever the firm's own words, never a number we derived.
        assert m["ticket_size"] is None


def test_approach_routes_are_firm_published_and_carry_no_personal_contacts():
    import re

    for m in investor_mandates.all_mandates():
        approach = m["approach"]
        assert approach is not None, m["name"]
        assert approach["route"] in investor_mandates.ROUTES, m["name"]
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", approach["checked_on"]), m["name"]
        if approach["route"] == "not_stated":
            assert approach["url"] is None, m["name"]
        else:
            assert approach["url"].startswith("https://"), m["name"]
        text = " ".join([approach["note"], m["focus"], m["evidence_note"], m.get("ticket_text") or ""])
        assert "@" not in text, m["name"]
        assert not re.search(r"\+?\d[\d\s().-]{8,}\d", approach["note"]), m["name"]


def test_curated_text_has_no_em_or_en_dashes():
    import json

    raw = json.dumps(investor_mandates.all_mandates(), ensure_ascii=False)
    assert "\u2014" not in raw and "\u2013" not in raw


def test_aliases_resolve_to_the_curated_entry():
    assert investor_mandates.get("Catalyst Fund (by BFA Global)")["name"] == "Catalyst Fund"
    assert investor_mandates.get("YC")["name"] == "Y Combinator"
    assert investor_mandates.get("Launch Africa")["name"] == "Launch Africa Ventures"
    assert investor_mandates.get("tlcom")["approach"]["route"] == "pitch_form"
    # Returned entries are copies, so callers cannot change the curated data.
    copy = investor_mandates.get("Madica")
    copy["sources"].clear()
    assert investor_mandates.get("Madica")["sources"]


def test_founder_programmes_are_source_linked_and_free_of_personal_contacts():
    import json
    import re

    from src.engines import founder_programmes as fp

    programmes = fp.all_programmes()
    assert len(programmes) >= 5
    assert len({p["name"] for p in programmes}) == len(programmes)
    for p in programmes:
        assert p["kind"] in fp.KINDS and p["route"] in fp.ROUTES and p["equity_taken"] in fp.EQUITY, p["name"]
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", p["checked_on"]), p["name"]
        assert p["url"].startswith("https://") and p["sources"], p["name"]
        assert all(s["url"].startswith("https://") and s["label"].strip() for s in p["sources"]), p["name"]
        assert p["offer_text"].strip() and p["who_can_apply"].strip() and p["evidence_note"].strip(), p["name"]
    raw = json.dumps(programmes, ensure_ascii=False)
    assert "@" not in raw and "\u2014" not in raw and "\u2013" not in raw
    # Deadlines and open or closed status change, so they are never stored.
    assert not re.search(r"(?i)\b(deadline|closes on|applications close|now open)\b", raw)


def test_new_mandate_batch_resolves_by_name_and_alias():
    assert investor_mandates.get("Beco Capital")["name"] == "BECO Capital"
    assert investor_mandates.get("Acumen Fund")["name"] == "Acumen"
    assert investor_mandates.get("Ingressive Capital")["approach"]["route"] == "pitch_form"
    assert investor_mandates.get("Endeavor Catalyst")["approach"]["route"] == "not_stated"


def test_founder_programme_checks_classify_pages_and_flag_reviews():
    from src.engines import founder_programme_checks as c

    body = "<html><head><title>x</title><script>var a=1</script></head><body>" + ("Apply for the programme today. " * 30) + "</body></html>"
    ok = c.classify("https://www.example.org/a", 200, "https://example.org/a", body)
    assert ok["status"] == "ok" and ok["chars"] > 400
    assert "var a" not in c.visible_text(body)
    assert c.classify("https://example.org/a", 403, None, "")["status"] == "blocked"
    assert c.classify("https://example.org/a", 200, None, "<html>Just a moment</html>")["status"] == "blocked"
    assert c.classify("https://example.org/a", 404, None, "")["status"] == "gone"
    assert c.classify("https://example.org/a", None, None, "")["status"] == "unreachable"
    assert c.classify("https://example.org/a", 200, "https://other.com/a", body)["status"] == "moved"

    first = c.record(None, ok, "2026-12-01")
    assert first["baseline"] == first["fingerprint"] and "changed_on" not in first
    altered = {**ok, "fingerprint": "different"}
    second = c.record(first, altered, "2026-12-08")
    assert second["changed_on"] == "2026-12-08"
    assert c.record(second, altered, "2026-12-15")["changed_on"] == "2026-12-08"      # kept until accepted
    assert c.record(second, ok, "2026-12-15").get("changed_on") is None
    checks = {"https://u.org/p": dict(second)}
    assert c.accept(checks, "https://u.org/p", "2026-12-16") and "changed_on" not in checks["https://u.org/p"]

    programme = {"checked_on": "2026-12-01", "url": "https://u.org/p", "sources": [{"url": "https://u.org/p"}]}
    assert c.review_state(programme, {}, "2026-12-20")["state"] == "current"
    old = c.review_state(programme, {}, "2027-03-01")
    assert old["state"] == "reverify" and "days ago" in old["reasons"][0]
    changed = c.review_state(programme, {"https://u.org/p": second}, "2026-12-20")
    assert changed["state"] == "reverify" and "changed" in changed["reasons"][0]
    gone = c.review_state(programme, {"https://u.org/p": {"status": "gone", "last_read": "2026-12-20"}}, "2026-12-20")
    assert gone["state"] == "reverify"


def test_founder_programmes_endpoint_orders_entries_due_a_recheck_last(tmp_path, monkeypatch):
    from src.engines import founder_programme_checks as checks
    from src.engines import founder_programmes as fp

    # Freshness here is by age alone: the live page-check file records real page changes and must not leak into the test.
    monkeypatch.setattr(checks, "_PATH", tmp_path / "checks.json")
    rows = fp.all_with_review("2027-06-01")                 # every entry is more than 60 days old
    assert rows and all(r["review"]["state"] == "reverify" for r in rows)
    assert all(r["review"]["state"] == "current" for r in fp.all_with_review("2026-12-23"))


def test_founder_programme_watchlist_retries_only_temporary_failures():
    import json
    import re

    from src.engines import founder_programme_checks as c
    from src.engines import founder_programmes as fp

    entries = c.watchlist()
    assert entries and len({e["name"] for e in entries}) == len(entries)
    listed = {p["name"].casefold() for p in fp.all_programmes()}
    for e in entries:
        assert e["mode"] in c.WATCH_MODES and e["reason"].strip() and re.fullmatch(r"\d{4}-\d{2}-\d{2}", e["added_on"]), e["name"]
        assert e["name"].casefold() not in listed, e["name"]                # listed entries are checked as entries
        if e["mode"] == "retry":
            assert e["url"].startswith("https://"), e["name"]
        else:
            assert e["url"] is None, e["name"]                              # refused pages are never fetched
    raw = json.dumps(entries, ensure_ascii=False)
    assert "\u2014" not in raw and "\u2013" not in raw and "@" not in raw
    targets = c.retry_targets(entries)
    assert targets and all(t["mode"] == "retry" for t in targets)
    stored = {targets[0]["url"]: {"status": "ok"}, targets[1]["url"]: {"status": "unreachable"}}
    assert [e["name"] for e in c.now_readable(entries, stored)] == [targets[0]["name"]]
