"""Nigeria (FCCPC), Namibia (NaCC) and Botswana (CCA) merger-control readers, on the portals' real markup."""
import httpx

from src.engines import merger_filings as mf

FCCPC = '''<div class="pub-card"><div class="pub-card-header"><h4 class="pub-card-title" style="flex:1">
 Iwosan Healthcare Systems Limited (Acquirer) / FCC Healthcare Limited (Target)</h4>
 <span class="pub-type-badge form1a">
  Notification
 </span><span class="pub-ref">FCCPC|M&amp;A|1202|8B605D</span><span>Published: 4 Dec. 2026</span></div>
 <div class="pub-card-detail"><div class="pub-card-detail-label">Subject:</div><div class="pub-card-detail-value">
 <a href="https://mergers.fccpc.gov.ng/publications/197-proposed-acquisition-of-fcc-healthcare-limited-3836415">
 Proposed Acquisition of One Hundred Per Cent (100%) Equity in FCC Healthcare Limited</a></div>
 <div class="pub-card-detail-label">Parties:</div>
 <div class="pub-card-detail-value pub-parties-display">Iwosan Healthcare Systems Limited (Acquirer)
 <span class="pub-party-sep">|</span> FCC Healthcare Limited (Target)</div></div></div>
 <div class="pub-card"><h4 class="pub-card-title">HEA ENERGY TOPCO LIMITED / SEAWAY 7 HEAVY TRANSPORT AS</h4>
 <span class="pub-type-badge">Decision</span><span>Published: 2 Dec. 2026</span>
 <a href="https://mergers.fccpc.gov.ng/publications/196-heavy-transport">Acquisition of Seaway 7</a></div>'''

NACC = '''<table><tbody><tr><td><a href="/mergers-and-acquisitions/determined/2024aug0049mer">2024AUG0049MER</a></td>
 <td data-sort="2024-08-28 15:15:53">Wednesday, 28 Aug 2024</td><td class="determined"> Thursday, 07 Nov 2024 <span class="badge"></span></td>
 <td>ANR Solar (UK) Limited</td><td>The Noerap Trust and Rosh Pinah Solar Park (Pty) Ltd</td><td>Vertical</td><td> - </td><td></td></tr>
 <tr><td><a href="/x">2026NOV0080MER</a></td><td data-sort="2026-12-18 10:00:00">Friday, 18 Dec 2026</td><td></td>
 <td>Derick Bronkhorst</td><td>Xco Sport CC</td><td>Horizontal</td><td>Analyst</td><td></td></tr></tbody></table>'''

CCA = '''<tr><td><a href="/merger-decision-no-41-2026-ager-holdings-and-mashatu-nature-reserve" hreflang="en">Merger Decision No 41 2026 - Ager Holdings and Mashatu Nature Reserve</a></td>
 <td><time datetime="2026-11-30T20:49:26+02:00">30 - Nov - 2026</time></td></tr>
 <tr><td><a href="/merger-notice-no-12-2026-a-and-b-and-c">Merger Notice No 12 2026 - Alpha and Beta and Gamma</a></td>
 <td><time datetime="2026-11-20T10:00:00+02:00">20 - Nov - 2026</time></td></tr>'''


def test_fccpc_cards_give_parties_stage_and_publication_date():
    a, b = mf.parse_fccpc_cards(FCCPC)
    assert (a["id"], a["date"], a["stage"], a["markets"]) == ("fccpc:197", "2026-12-04", "notified", ["NG"])
    assert (a["acquirer"], a["target"]) == ("Iwosan Healthcare Systems Limited", "FCC Healthcare Limited")
    assert a["case_ref"] == "FCCPC|M&A|1202|8B605D" and "FCC Healthcare" in a["excerpt"]
    assert b["stage"] == "decision" and b["parties"] == ["HEA ENERGY TOPCO LIMITED", "SEAWAY 7 HEAVY TRANSPORT AS"]


def test_nacc_rows_use_determination_date_and_guard_future_dates():
    det = mf.parse_nacc_table(NACC, "determined")
    assert det[0]["date"] == "2024-11-07" and det[0]["acquirer"] == "ANR Solar (UK) Limited"
    assert det[0]["id"] == "nacc:2024aug0049mer:determined" and det[0]["markets"] == ["NA"]
    pend = mf.parse_nacc_table(NACC, "under_review")
    assert pend[0]["date"] == "2024-08-28" and pend[0]["stage"] == "under_review"
    assert pend[1]["date"] <= mf.date.today().isoformat()          # a mistyped future date never lands in the snapshot


def test_cca_rows_split_two_parties_only_when_unambiguous():
    a, b = mf.parse_cca_rows(CCA)
    assert (a["acquirer"], a["target"], a["date"], a["stage"]) == ("Ager Holdings", "Mashatu Nature Reserve", "2026-11-30", "decision")
    assert b["stage"] == "notified" and b["acquirer"] is None and b["parties"] == ["Alpha and Beta and Gamma"]


def test_fetchers_read_new_items_once_and_stop_at_held_pages():
    def handler(req: httpx.Request) -> httpx.Response:
        host, page = req.url.host, req.url.params.get("page")
        if host == "mergers.fccpc.gov.ng":
            return httpx.Response(200, text=FCCPC if page == "1" else "")
        if host == "www.nacc.com.na":
            return httpx.Response(200, text=NACC)
        return httpx.Response(200, text=CCA if page in (None, "0") else "")
    c = httpx.Client(transport=httpx.MockTransport(handler))
    seen: set[str] = set()
    got = mf.fetch_fccpc(c, seen) + mf.fetch_namibia(c, seen) + mf.fetch_botswana(c, seen)
    assert len({r["id"] for r in got}) == len(got) and {"fccpc:197", "fccpc:196"} <= {r["id"] for r in got}
    assert mf.fetch_fccpc(c, seen) == [] and mf.fetch_namibia(c, seen) == [] and mf.fetch_botswana(c, seen) == []


def test_new_filings_confirm_a_named_company():
    rows = mf.parse_fccpc_cards(FCCPC)
    ev = mf.events_for("FCC Healthcare", None, filings=rows)
    assert ev and ev[0]["date"] == "2026-12-04"
