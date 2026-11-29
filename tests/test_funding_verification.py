from src.engines.funding_verification import build_funding_audit, classify_funding_evidence


def _item(title, text, *, quality="Unrated publisher", status="snippet_only", n=1):
    return {
        "n": n,
        "kind": "news",
        "title": title,
        "text": text,
        "url": f"https://publisher{n}.example/story",
        "source": f"publisher{n}.example",
        "source_quality": quality,
        "content_status": status,
        "date": "2026-11-11",
    }


def test_shared_wema_grant_pool_is_not_attributed_to_niteon():
    item = _item(
        "Niteon, Acceede, MamaAlert and eight others secure N300 million grant",
        "Niteon, along with other entities, secured a N300 million grant from Wema Bank.",
    )
    result = classify_funding_evidence(item, "Niteon")
    assert result["event_type"] == "grant_or_award"
    assert result["attribution"] == "shared_programme_pool"
    assert result["amounts"][0]["currency"] == "NGN"
    assert result["amounts"][0]["meaning"] == "shared_pool_not_company_attributed"
    assert "do not attribute" in result["note"]


def test_un_fund_award_is_not_mislabelled_as_equity():
    item = _item(
        "Niteon wins UN Sustainable Enterprise Accelerator Fund",
        "Niteon won the UN Sustainable Enterprise Accelerator Fund.",
        quality="Established publisher",
        status="article_text_retrieved",
    )
    result = classify_funding_evidence(item, "Niteon")
    assert result["event_type"] == "grant_or_award"
    assert result["attribution"] == "company_specific_reported"
    assert result["verification"] == "secondary_reported"
    assert result["transaction_status"] == "reported_announcement"


def test_prize_debt_and_funding_target_are_separate_event_types():
    prize = classify_funding_evidence(
        _item("Founder wins N60 million Hackaholics prize", "Niteon founder won a N60 million prize."),
        "Niteon",
    )
    debt = classify_funding_evidence(
        _item("Niteon receives a $5 million credit facility", "Niteon received a $5 million debt facility."),
        "Niteon",
    )
    target = classify_funding_evidence(
        _item("Niteon announces $5 million fundraising target", "Niteon plans to raise $5 million."),
        "Niteon",
    )
    assert prize["event_type"] == "prize"
    assert prize["attribution"] == "company_mention_unverified"
    assert debt["event_type"] == "debt"
    assert debt["attribution"] == "company_specific_reported"
    assert target["event_type"] == "funding_target"
    assert target["amounts"][0]["meaning"] == "target_not_raised"


def test_equity_reports_are_compared_only_within_equity_category():
    items = [
        _item("Niteon raises $100,000 in seed round", "Niteon raised $100,000 in a seed round.", n=1),
        _item("Niteon closes $400,000 Series A", "Niteon closed a $400,000 Series A equity round.", n=2),
        _item("Niteon wins a $300,000 grant", "Niteon won a $300,000 grant.", n=3),
    ]
    audit = build_funding_audit("Niteon", items)
    assert [event["event_type"] for event in audit["events"]] == ["equity", "equity", "grant_or_award"]
    assert len(audit["conflicts"]) == 1
    assert audit["conflicts"][0]["event_type"] == "equity"
    assert audit["summary"]["cumulative_funding_total"] is None
    assert "not added together" in audit["methodology"]



def test_research_response_exposes_funding_audit_and_shared_pool_warning(monkeypatch):
    import src.engines.research as research_mod

    monkeypatch.setattr(research_mod, "web_search", lambda *args, **kwargs: [])
    source = {
        "title": "Niteon and other companies secure N300 million grant",
        "snippet": "Niteon, along with other entities, secured a N300 million grant from Wema Bank.",
        "url": "https://business.example/niteon-wema-grant",
        "date": "2026-11-11",
        "publisher": "Business Post Nigeria",
    }
    result = research_mod.research(
        "niteon",
        live_news=True,
        news=lambda query, country: [source],
    )
    assert result["funding_audit"]["summary"]["shared_pool_count"] == 1
    assert result["funding_audit"]["summary"]["cumulative_funding_total"] is None
    assert any("shared programme" in note.lower() for note in result["limitations"])
    audited = next(item for item in result["evidence"] if item.get("funding_event"))
    assert audited["funding_event"]["attribution"] == "shared_programme_pool"
