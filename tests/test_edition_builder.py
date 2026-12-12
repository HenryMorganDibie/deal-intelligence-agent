from datetime import date, datetime, timezone

from src.engines import edition_builder as eb
from src.engines import monitor_editions as me

TODAY = date(2026, 12, 22)


def deal(i, **kw):
    base = {"id": f"d{i}", "announced": "2026-12-15", "country": ["NG", "KE", "ZA", "EG", "GH", "MA"][i % 6],
            "sector": ["fintech", "energy", "mining", "agriculture", "logistics", "banking"][i % 6],
            "deal_type": "equity_funding", "target": f"Company{i} Holdings{i}", "amount_usd": 1e6 * (i + 1), "round": "Series A",
            "investors": ["Partech", "TLcom"], "stage": "announced", "headline": f"Company{i} raises funding",
            "sources": [{"url": f"https://news.example/{i}", "publisher": f"Outlet{i}", "date": "2026-12-15"},
                        {"url": f"https://other.example/{i}", "publisher": "TechCabal", "date": "2026-12-16"}]}
    return {**base, **kw}


def many(n=8, **kw):
    return [deal(i, **kw) for i in range(n)]


def test_builds_a_parseable_draft_edition_with_matching_citations():
    r = eb.build("deal_flow", many(), TODAY, 2, now=datetime(2026, 12, 22, tzinfo=timezone.utc))
    assert r["publication_status"] == "draft" and r["mode"] == "deterministic" and r["question"] == "African Deal Flow Monitor"
    assert eb.check(r) == []
    parsed = me.parse(r["answer"])                      # the daily post drafts read it the same way as the manual editions
    assert parsed["title"] == "African Deal Flow Monitor" and parsed["edition"] == "Second edition"
    assert parsed["period"] == "9–22 December 2026" and parsed["count"] == 8 and len(parsed["bullets"]) == 5
    assert "—" not in r["answer"] and "headline level" in r["answer"]
    assert me.draft({"id": r["result_id"], "question": r["question"], "answer": r["answer"]})["x"]


def test_period_across_months_and_edition_labels():
    assert eb._period(date(2026, 12, 28), date(2027, 1, 10)) == "28 December 2026–10 January 2027"
    assert eb._edition_label(1) == "First edition" and eb._edition_label(11) == "Edition 11"


def test_rumours_undisclosed_parties_and_unsourced_records_are_held_out_and_counted():
    deals = many(6) + [deal(20, stage="rumoured"), deal(21, target="Undisclosed fintech"), deal(22, sources=[])]
    pool, skipped = eb.eligible(deals, date(2026, 12, 9), TODAY, "deal_flow")
    assert len(pool) == 6 and skipped == {"rumoured, not announced": 1, "undisclosed party": 1, "no source link": 1}
    assert "3 records" in " ".join(eb.build("deal_flow", deals, TODAY, 2)["limitations"])


def test_too_few_qualifying_deals_builds_nothing():
    assert eb.build("deal_flow", many(3), TODAY, 2) is None


def test_selection_caps_countries_and_one_entry_per_company():
    deals = [deal(i, country="NG", sector=f"s{i}") for i in range(8)] + [deal(30, country="KE", target="Company1 Holdings1")]
    picked = eb.select(deals)
    assert sum(d["country"] == "NG" for d in picked) == 3
    assert [d["target"] for d in picked].count("Company1 Holdings1") <= 1


def test_climate_edition_keeps_only_climate_deals():
    deals = many(5, sector="energy", headline="Solar developer raises funding") + [deal(40, sector="mining", headline="Gold miner raises")]
    r = eb.build("climate", deals, TODAY, 2)
    assert r["question"] == "African Climate & Green Finance Monitor" and "d40" not in r["deal_ids"]
    assert not eb.climate_related({"sector": "energy", "headline": "Oil refinery stake sold"})
    assert eb.climate_related({"headline": "Green hydrogen plant in Namibia"})


def test_check_flags_a_missing_record_and_an_uncited_one():
    r = eb.build("deal_flow", many(), TODAY, 2)
    r["answer"] += " [99]"
    assert any("[99]" in p for p in eb.check(r))
    r["evidence"].append({"n": len(r["evidence"]) + 1})
    assert any("never cited" in p for p in eb.check(r))


def test_cadence_waits_thirteen_days_after_the_last_build():
    assert eb.due(None, TODAY) and eb.due({"last_built": "2026-12-08T11:00:00+00:00"}, date(2026, 12, 21))
    assert not eb.due({"last_built": "2026-12-08T11:00:00+00:00"}, date(2026, 12, 20))


def test_approval_link_needs_a_valid_signature_and_the_page_never_publishes(monkeypatch):
    import uuid
    from fastapi.testclient import TestClient
    from src import hosted_market as hm
    from api.index import app
    monkeypatch.setattr(hm, "API_SECRET", "test-secret")
    rid = str(uuid.uuid4())
    calls = []

    def rpc(fn, args, timeout=30):
        calls.append(fn)

        class R:
            is_success = True
            status_code = 200
            text = ""
            def json(self):
                return {"question": "African Deal Flow Monitor", "publication_version": "dfm-x", "evidence": [1, 2],
                        "draft_state": "draft"} if fn == "get_monitor_draft" else {"id": rid}
        return R()
    monkeypatch.setattr(hm, "_rpc_sync", rpc)
    c = TestClient(app)
    path = f"/api/monitor-editions/{rid}/approve"
    assert c.get(path + "?sig=wrong").status_code == 404 and c.post(path + "?sig=wrong").status_code == 404
    ok = c.get(path + f"?sig={hm._approval_sig(rid)}")
    assert ok.status_code == 200 and "Publish this edition?" in ok.text and calls == ["get_monitor_draft"]   # GET changes nothing
    done = c.post(path + f"?sig={hm._approval_sig(rid)}")
    assert "Published" in done.text and calls[-1] == "approve_monitor_draft"


def test_cron_stores_drafts_then_emails_a_preview_with_one_link_each(monkeypatch):
    from fastapi.testclient import TestClient
    from src import hosted_market as hm
    from src.engines import email_alerts
    from api.index import app
    monkeypatch.setattr(hm, "API_SECRET", "test-secret")
    monkeypatch.setenv("DEAL_INTEL_OWNER_USER_ID", "owner-1")
    monkeypatch.setattr(hm, "deals", lambda: many(8, announced="2026-12-20", sector="energy", headline="Solar developer raises funding"))
    monkeypatch.setattr(hm, "_authorized_cron", lambda request: True)
    calls, mails = [], []

    class R:
        is_success, status_code, text = True, 200, ""
        def __init__(self, body): self.body = body
        def json(self): return self.body

    def rpc(fn, args, timeout=30):
        calls.append(fn)
        return R({"African Deal Flow Monitor": {"editions": 1, "last_built": "2026-12-08T11:00:00+00:00"}} if fn == "monitor_edition_state"
                 else "owner@example.com" if fn == "election_alert_recipient" else args.get("p_id"))

    async def send(client, to, subject, html, text, unsub, key, **kw):
        mails.append((to, subject, html, key))
        return {"sent": True, "status": 200, "error": None}
    monkeypatch.setattr(hm, "_rpc_sync", rpc)
    monkeypatch.setattr(email_alerts, "send", send)
    monkeypatch.setattr(hm, "datetime", type("D", (), {"now": staticmethod(lambda tz=None: datetime(2026, 12, 22, 18, tzinfo=timezone.utc))}))
    out = TestClient(app).get("/api/cron/monitor-editions").json()
    assert calls.count("save_monitor_draft") == 2 and len(out["built"]) == 2 and out["sent"] is True
    html = mails[0][2]
    assert html.count("Review and publish") == 2 and "/approve?sig=" in html and mails[0][0] == "owner@example.com"
    assert "news.google.com" not in html and "news.example" not in html      # the sources live on the preview page, not the email
    assert html.count("Preview on Deal Intelligence") == 2 and "https://deal-intelligence.app/shared/research/" in html \
        and "?preview=" in html                                                              # the edition itself, on our own page
    dry = TestClient(app).get("/api/cron/monitor-editions?dry_run=true").json()
    assert dry["dry_run"] is True and calls.count("save_monitor_draft") == 2        # a dry run stores nothing


def test_preview_serves_the_draft_only_with_its_own_signature(monkeypatch):
    import uuid
    from fastapi.testclient import TestClient
    from src import hosted_market as hm
    from api.index import app
    monkeypatch.setattr(hm, "API_SECRET", "test-secret")
    rid = str(uuid.uuid4())
    draft = {"question": "African Deal Flow Monitor", "answer": "Deal Intelligence | African Deal Flow Monitor", "draft_state": "draft",
             "evidence": [{"n": 1, "url": "https://news.example/1", "source": "Outlet", "title": "T", "text": "t"}],
             "internal": "x", "limitations": []}

    class R:
        is_success, status_code, text = True, 200, ""
        def json(self): return draft
    monkeypatch.setattr(hm, "_rpc_sync", lambda fn, args, timeout=30: R())
    c = TestClient(app)
    path = f"/api/monitor-editions/{rid}/preview"
    assert c.get(path + "?sig=nope").status_code == 404
    assert c.get(path + f"?sig={hm._approval_sig(rid)}").status_code == 404      # the publish signature is not a preview signature
    ok = c.get(path + f"?sig={hm._monitor_sig('preview', rid)}")
    assert ok.status_code == 200 and ok.json()["evidence"][0]["url"] == "https://news.example/1"


def test_announce_emails_stored_drafts_without_building_new_ones(monkeypatch):
    import uuid
    from fastapi.testclient import TestClient
    from src import hosted_market as hm
    from src.engines import email_alerts
    from api.index import app
    monkeypatch.setattr(hm, "API_SECRET", "test-secret")
    monkeypatch.setenv("DEAL_INTEL_OWNER_USER_ID", "owner-1")
    monkeypatch.setattr(hm, "_authorized_cron", lambda request: True)
    rid, calls, mails = str(uuid.uuid4()), [], []

    class R:
        is_success, status_code, text = True, 200, ""
        def __init__(self, body): self.body = body
        def json(self): return self.body

    def rpc(fn, args, timeout=30):
        calls.append(fn)
        if fn == "get_monitor_draft":
            return R({"result_id": rid, "question": "African Deal Flow Monitor", "answer": "Deal Intelligence | x", "draft_state": "draft"})
        return R("owner@example.com")

    async def send(client, to, subject, html, text, unsub, key, **kw):
        mails.append(html)
        return {"sent": True, "status": 200, "error": None}
    monkeypatch.setattr(hm, "_rpc_sync", rpc)
    monkeypatch.setattr(email_alerts, "send", send)
    out = TestClient(app).get(f"/api/cron/monitor-editions?announce={rid}").json()
    assert out["announced"] == [rid] and out["sent"] is True and "save_monitor_draft" not in calls
    assert f"/shared/research/{rid}?preview=" in mails[0]


def test_a_country_the_reports_contradict_is_held_out():
    titles = ["Renewvia Raises USD 3M to Power 32,000+ in Niger Delta"] + ["Renewvia raises $3M to power rural Nigeria"] * 3
    bad = deal(50, country="NE", target="Renewvia", sources=[{"url": f"https://n.example/{i}", "publisher": f"P{i}", "title": t} for i, t in enumerate(titles)])
    ok = deal(51, country="NG", target="Okra", sources=bad["sources"])
    pool, skipped = eb.eligible(many(6) + [bad, ok], date(2026, 12, 9), TODAY, "deal_flow")
    assert skipped == {"country disagrees with the reports": 1}
    assert "d51" in [d["id"] for d in pool] and "d50" not in [d["id"] for d in pool]
    assert not eb.country_mismatch(deal(52, country="KE", sources=[{"url": "u", "title": "Funding round announced"}]))   # no country named: no verdict


def test_one_transaction_under_several_names_is_kept_once_with_every_source():
    mk = lambda i, name, n: deal(i, target=name, country="NA", amount_usd=None, investors=["Toyota Tsusho"], sector="energy",
                                 headline="Hydrogen iron producer raises funding",
                                 sources=[{"url": f"https://x.example/{i}-{k}", "publisher": f"Pub{i}{k}"} for k in range(n)])
    pool, skipped = eb.eligible(many(6) + [mk(60, "HyIron", 3), mk(61, "Namibia Green Iron Producer", 1), mk(62, "Green Hydrogen DRI Push with HyIron Investment", 2)],
                                date(2026, 12, 9), TODAY, "deal_flow")
    twins = [d for d in pool if d["country"] == "NA"]
    assert len(twins) == 1 and twins[0]["target"] == "HyIron" and len(twins[0]["sources"]) == 6
    assert skipped == {"duplicate of another record": 2}


def test_an_ipo_sentence_matches_its_stage_and_keeps_the_billions_digits():
    from src.engines import content_drafts as cd
    done = deal(70, deal_type="ipo", target="Dangote Petroleum", amount_usd=2.04e9, stage="completed")
    plan = deal(71, deal_type="ipo", target="Acme", amount_usd=1.4e9, stage="announced")
    assert cd.summary(done) == "Dangote Petroleum completed its IPO, raising $2.04B"
    assert cd.summary(plan) == "Acme is going public, seeking $1.4B"
    assert cd.money(2e9) == "$2B" and cd.money(470.7e6) == "$470.7M"


def test_an_oil_interest_and_a_tiny_unlabelled_round_are_not_climate_finance():
    oil = deal(80, sector="energy", target="KON-16", buyer="Sintana Energy", deal_type="acquisition",
               headline="Sintana Energy Completes Acquisition of Angola KON-16 Interest")
    grid = deal(81, sector="energy", headline="Solar developer secures grid connection financing")
    power = deal(82, sector="energy", headline="Utility signs power purchase agreement")
    assert not eb.climate_related(oil) and eb.climate_related(grid) and eb.climate_related(power)
    donation = deal(83, amount_usd=55_901, round="undisclosed", headline="Puma Energy invests R1m in FoodForward SA")
    pool, skipped = eb.eligible(many(6) + [donation], date(2026, 12, 9), TODAY, "deal_flow")
    assert "d83" not in [d["id"] for d in pool] and skipped == {"too small and unlabelled to read as a funding round": 1}
    seed = deal(84, amount_usd=80_000, round="Pre-seed")
    assert "d84" in [d["id"] for d in eb.eligible(many(6) + [seed], date(2026, 12, 9), TODAY, "deal_flow")[0]]


def test_an_edition_carries_a_chart_and_a_post_that_match_its_records():
    deals = many(6, stage="completed", amount_usd=2e6) + [deal(7, stage="pending", amount_usd=3e8, deal_type="acquisition", buyer="Asahi Group", round=None, sector="brewing", country="TZ"),
                                                          deal(8, amount_usd=None, amount=None, sector="telecom", country="UG")]
    r = eb.build("deal_flow", deals, TODAY, 2, now=datetime(2026, 12, 22, tzinfo=timezone.utc))
    v, post = r["visual"], r["post_text"]
    assert eb.check(r) == []
    assert v["total"] == len(r["deal_ids"]) == sum(c["n"] for c in v["counts"])
    assert all(x["usd"] > 0 for x in v["values"]) and len(v["values"]) + len(v["undisclosed"]) == v["total"]
    assert any(x["hollow"] for x in v["values"] if x["status"] == "Pending")
    assert [x["usd"] for x in v["values"]] == sorted((x["usd"] for x in v["values"]), reverse=True)
    assert post.startswith(("Only", str(v["completed"]))) and "Full report in the first comment" in post
    assert "—" not in post and "–" not in post and f"/shared/research/{r['result_id']}" in post
    assert "not added up" in post and v["note"]


def test_check_stops_an_edition_whose_post_has_a_dash_or_chart_does_not_add_up():
    r = eb.build("deal_flow", many(), TODAY, 2)
    assert eb.check({**r, "post_text": "a — b"}) and eb.check({**r, "visual": {**r["visual"], "total": 99}})


def test_the_public_view_keeps_the_chart_and_post():
    from src.engines import shared_research as sr
    r = eb.build("deal_flow", many(), TODAY, 2)
    out = sr.public_view(r)
    assert out["visual"] == r["visual"] and out["post_text"] == r["post_text"]


def test_a_hand_written_edition_converts_at_a_stated_rate_and_keeps_its_own_statuses():
    from src.engines import edition_visual as ev
    items = [
        {"name": "Alpha Bank", "place": "Kenya", "status": "Completed", "what": "Alpha Bank closed its KES 13bn rights issue", "amount": 13e9, "currency": "KES"},
        {"name": "Beta Air", "place": "Kenya", "status": "Conditional", "what": "Beta Air has a conditional recapitalisation", "usd": 1.5e9, "hollow": True},
        {"name": "Gamma", "place": "Nigeria", "status": "Prospective", "what": "Gamma is exploring a sale"},
    ]
    v, post = ev.from_items(items, fx={"KES": 130.0}, fx_date="12 Dec 2026", window="December 2026", published="2026-12-12",
                            evidence=9, publishers=5, report_url="https://x.test/r")
    assert [c["status"] for c in v["counts"]] == ["Completed", "Conditional", "Prospective"] and v["total"] == 3
    assert v["values"][0]["name"] == "Beta Air" and v["values"][0]["hollow"] and v["undisclosed"] == ["Gamma"]
    assert abs(v["values"][1]["usd"] - 1e8) < 1 and v["values"][1]["local"] == "KES13bn"
    assert "KES 130.00 per US$" in v["note"] and post.startswith("Only 1 of the 3")
    assert "—" not in post and "–" not in post
    import pytest
    with pytest.raises(ValueError):
        ev.from_items([{"name": "X", "place": "Y", "status": "Completed", "what": "w", "amount": 1e9, "currency": "ZAR"}],
                      fx={}, fx_date="d", window="w", published="p", evidence=1, publishers=1, report_url="u")
