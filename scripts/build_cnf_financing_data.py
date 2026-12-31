#!/usr/bin/env python3
"""Build the Child Nutrition Fund financing register: TypeScript data module and CSV files.

Every row records what a named source says, in the same fields for every state. A step on the
evidence ladder is marked only where the source itself states it. No scores, no rankings, no
estimates. Money and cartons are never converted into one another. Run from the repository root.
"""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TS_OUT = ROOT / "web" / "lib" / "cnf-financing-data.ts"
CSV_ROWS = ROOT / "web" / "public" / "reports" / "nigeria-child-nutrition-fund-v1.csv"
CSV_SOURCES = ROOT / "web" / "public" / "reports" / "nigeria-child-nutrition-fund-sources-v1.csv"

REPORT_DATE = "31 December 2026"
NS = "Not stated in the source reviewed"

LADDER = [
    dict(id="approved", label="Approved or committed", meaning="The source says money was approved, allocated, pledged or committed."),
    dict(id="released", label="Released or contributed", meaning="The source says money was released, paid in or contributed."),
    dict(id="matched", label="Matched", meaning="The source says UNICEF matched the amount."),
    dict(id="procured", label="Procured", meaning="The source says commodities were bought or secured."),
    dict(id="delivered", label="Delivered", meaning="The source says commodities were handed over or arrived."),
    dict(id="reached", label="Reached children", meaning="The source reports a count of children treated or supported with fund-financed commodities."),
]
STEP_IDS = [s["id"] for s in LADDER]

SOURCES = [
    dict(id="nm-fg", kind="Press report", publisher="Nairametrics", title="FG commits N1.2 billion to child nutrition fund, pushes for sustainable solutions",
         date="5 February 2025", url="https://nairametrics.com/2025/02/05/fg-commits-n1-2-billion-to-child-nutrition-fund-pushes-for-sustainable-solutions",
         note="Quotes the Coordinating Minister for Health and Social Welfare."),
    dict(id="td-jun", kind="Press report", publisher="ThisDay", title="FG, 20 States Pay N7.1bn as Counterpart Obligation to Child Nutrition Fund",
         date="2 June 2026", url="https://www.thisdaylive.com/2026/06/02/fg-20-states-pay-n7-1bn-as-counterpart-obligation-to-child-nutrition-fund/",
         note="Quotes the Executive Secretary of CS-SUNN at a media roundtable. Names no state and gives no state amount."),
    dict(id="nan-dec", kind="Press report", publisher="News Agency of Nigeria", title="21 states release N9.3bn for child nutrition, 15 lag behind, CS-SUNN",
         date="5 December 2026", url="https://nannews.ng/21-states-release-n9-3bn-for-child-nutrition-15-lag-behind-cs-sunn/",
         note="Figures attributed to CS-SUNN's Programme Manager at a national media conference. The page carries two bylines and does not say how the figures were compiled."),
    dict(id="un-jigawa", kind="UNICEF release", publisher="UNICEF Nigeria", title="UNICEF Hands Over Ready to Use Therapeutic Foods (RUTF) to Jigawa State Government to Combat Malnutrition among Children",
         date="9 July 2024", url="https://www.unicef.org/nigeria/press-releases/unicef-hands-over-ready-use-therapeutic-foods-rutf-jigawa-state-government-combat",
         note="Editor's note says five states had provided funds to the Child Nutrition Fund."),
    dict(id="un-kwara", kind="UNICEF release", publisher="UNICEF Nigeria", title="UNICEF, Kwara State Government, Supply Ready-to-Use Therapeutic Foods (RUTF) to Fight Child Malnutrition in Kwara State",
         date="20 May 2025", url="https://www.unicef.org/nigeria/press-releases/unicef-kwara-state-government-supply-ready-use-therapeutic-foods-rutf-fight-child",
         note="Editor's note lists 11 states that have provided funds: Jigawa, Katsina, Adamawa, Kano, Ebonyi, Borno, Gombe, Kaduna, Kwara, Niger, Plateau."),
    dict(id="un-gombe", kind="UNICEF story", publisher="UNICEF Nigeria", title="Turning Smart Investments into Brighter Futures",
         date="14 July 2025", url="https://www.unicef.org/nigeria/stories/turning-smart-investments-brighter-futures",
         note="Says the fund matches government investment dollar for dollar. Names the UK, the Children's Investment Fund Foundation and the Gates Foundation among its backers."),
    dict(id="un-plateau", kind="UNICEF story", publisher="UNICEF Nigeria", title="How the Child Nutrition Fund Is Transforming the First 1,000 Days for Children in Plateau State",
         date="16 September 2026", url="https://www.unicef.org/nigeria/stories/how-child-nutrition-fund-transforming-first-1000-days-children-plateau-state",
         note="Results are told through family stories. No monitoring data is given."),
    dict(id="un-hold", kind="UNICEF story", publisher="UNICEF Nigeria", title="Lives on hold",
         date="19 August 2025", url="https://www.unicef.org/nigeria/stories/lives-hold",
         note="The fund passage has no date of its own."),
    dict(id="un-kaduna", kind="UNICEF story", publisher="UNICEF Nigeria", title="Faisal's Story: Back from the brink",
         date="11 May 2026", url="https://www.unicef.org/nigeria/stories/faisals-story-back-brink",
         note="The national figures in it are the author's narrative and carry no named source."),
    dict(id="un-yobe", kind="UNICEF story", publisher="UNICEF Nigeria", title="The Woman Standing Between a Child and Hunger",
         date="1 July 2026", url="https://www.unicef.org/nigeria/stories/woman-standing-between-child-and-hunger",
         note="No amount is given."),
    dict(id="un-sitrep-24", kind="UNICEF report", publisher="UNICEF Nigeria", title="Humanitarian Situation Report, year to 31 December 2024",
         date="19 February 2025", url="https://www.unicef.org/media/167896/file/Nigeria-Humanitarian-SitRep-31-December-2024.pdf.pdf",
         note="Passage on page 4."),
    dict(id="un-sitrep-mid", kind="UNICEF report", publisher="UNICEF Nigeria", title="Humanitarian Situation Report, mid-year 2024",
         date="3 August 2024", url="https://www.unicef.org/media/159891/file/Nigeria-Humanitarian-SitRep-MYR-2024.pdf",
         note="Passage on page 3."),
    dict(id="nm-katsina", kind="Press report", publisher="Nairametrics", title="Katsina collaborates with UNICEF to provide N400m food aid for malnourished children in the state",
         date="5 September 2024", url="https://nairametrics.com/2024/09/05/katsina-collaborates-with-unicef-to-provide-n400m-food-aid-for-malnourished-children-in-the-state",
         note="Calls it the Child Nutrition Match Fund. Handover details are credited to NAN."),
    dict(id="td-katsina", kind="Press report", publisher="ThisDay", title="UNICEF, Katsina Commit N1bn To Fight Child Malnutrition",
         date="10 December 2026 (from the web address; the page shows no dateline)", url="https://www.thisdaylive.com/2026/12/10/unicef-katsina-commit-n1bn-to-fight-child-malnutrition/",
         note="Does not name the Child Nutrition Fund. The figure comes from a UNICEF officer during a media visit."),
    dict(id="nm-gombe", kind="Press report", publisher="Nairametrics", title="Gombe govt allocates N500 million to address child malnutrition crisis",
         date="26 November 2025", url="https://nairametrics.com/2025/11/26/gombe-govt-allocates-n500-million-to-address-child-malnutrition-crisis/",
         note="Based on a statement from the state government."),
    dict(id="td-bauchi", kind="Press report", publisher="ThisDay", title="Nutrition Intervention: UNICEF Presents Over 4,000 Cartons of RUTF, 15,419 Cartons of SQ-LNS to Bauchi Govt",
         date="16 March 2026 (from the web address; the page shows no dateline)", url="https://www.thisdaylive.com/2026/03/16/nutrition-intervention-unicef-presents-over-4000-cartons-of-rutf-15419-cartons-of-sq-lns-to-bauchi-govt",
         note="Gives different state and local government splits from two speakers."),
    dict(id="pt-enugu", kind="Press report", publisher="Premium Times, via allAfrica", title="Enugu Invested N439m in Child Nutrition, Health Interventions in 2025, Official",
         date="7 May 2026", url="https://allafrica.com/stories/202605070167.html",
         note="Only the N160 million line is the fund. The N439 million headline covers other items."),
    dict(id="cs-kano", kind="CS-SUNN post", publisher="CS-SUNN", title="Kano State Government approves over N637 million; releases N500 million Child Nutrition Fund",
         date="16 January 2025", url="https://cs-sunn.org/kano-state-government-approves-over-%E2%82%A6637-million-releases-%E2%82%A6500-million-child-nutrition-fund/",
         note="Names no document behind the figures."),
    dict(id="cs-lagos", kind="CS-SUNN post", publisher="CS-SUNN", title="Lagos State Approves N100 Million for Child Nutrition Fund",
         date="28 August 2025", url="https://cs-sunn.org/lagos-state-approves-%E2%82%A6100-million-for-child-nutrition-fund-a-major-win-for-child-survival-and-public-health/",
         note="Announced at a CS-SUNN advocacy meeting. The page also calls it a re-approval."),
    dict(id="cs-home", kind="CS-SUNN homepage", publisher="CS-SUNN", title="CS-SUNN homepage, fund items",
         date="Read 31 December 2026; items carry no dates", url="https://cs-sunn.org/",
         note="Lists approvals and pledges as wins. No state list or tracker."),
    dict(id="cs-arch", kind="CS-SUNN archive", publisher="CS-SUNN", title="CS-SUNN 2025 archive, first page of five",
         date="Read 31 December 2026", url="https://cs-sunn.org/2025/",
         note="Headlines only for the Nasarawa and Kaduna items. The Nasarawa post itself returned a server error."),
    dict(id="nhw", kind="Press report", publisher="Nigeria Health Watch, via allAfrica", title="Nigeria Must Not Let Child Nutrition Become a Budget Casualty in 2026",
         date="1 April 2026", url="https://allafrica.com/stories/202604020064.html",
         note="Commentary. Gives N2.48 trillion for health in the 2026 budget speech and says nutrition is not clearly prioritised within it."),
]

# National statements, in date order of the source.
NATIONAL = [
    dict(id="n1", sourceId="nm-fg", date="5 February 2025", speaker="Coordinating Minister for Health and Social Welfare",
         figure="Federal government committed N1.2 billion in domestic resources to the fund; 11 to 15 states stepping forward.",
         asWorded="committed", states="11 to 15", note="No release is stated. No state amounts."),
    dict(id="n2", sourceId="un-kaduna", date="11 May 2026", speaker="UNICEF story, author's narrative with no named speaker",
         figure="In 2023 the fund was in 3 states with about 600 million naira released; in 2026 it operates in 20 states with almost 8 billion released by the government.",
         asWorded="released", states="20", note="Approximate. The story attributes the money to the state and the government but names no source for the totals, and does not say whether they are cumulative or annual."),
    dict(id="n3", sourceId="td-jun", date="2 June 2026", speaker="Executive Secretary, CS-SUNN",
         figure="Between 2023 and 2026 the federal government and 20 states released N7.1 billion; the federal government committed N1.2 billion; 16 states failed to meet their obligation.",
         asWorded="released", states="20 plus federal; 16 not", note="The headline says 20 states. The body says federal government and 20 states. The lede says contributed and the body says released. No split between federal and state shares."),
    dict(id="n4", sourceId="nan-dec", date="5 December 2026", speaker="Programme Manager, CS-SUNN",
         figure="Twenty-one states released a combined N9.3 billion between 2023 and 2026; 15 states and the FCT were yet to release any counterpart funding; annual releases rose from N600 million in 2023 to N4.4 billion in 2025, with N2.2 billion in 2026 so far; the federal N1.2 billion commitment remained un-released.",
         asWorded="released", states="21; 15 plus FCT yet to release", note="Compilation method not stated. Katsina N1.45 billion and Plateau N1.30 billion are the only state totals named."),
]

def row(state, sid, period, figure, worded, steps, match, commodities, caveat):
    return dict(state=state, sourceId=sid, period=period, figure=figure, asWorded=worded,
                steps=steps, match=match, commodities=commodities, caveat=caveat)

STATE_ROWS = [
    row("Adamawa", "un-sitrep-24", "Late 2023", "Over US$100,000 disbursed to the fund.", "disbursed",
        ["released", "matched"], "UNICEF matches any budget release, as of US$100,000", "Supplement handover planned for early 2025",
        "The mid-year 2024 report gives the same disbursement."),
    row("Bauchi", "td-bauchi", "2025; plan for 2026", "State N300 million in 2025; N500 million planned for 2026.", "contributed (2025); planned (2026)",
        ["released", "matched", "procured", "delivered"], "UNICEF's field office chief says N300 million was matched",
        "4,562 cartons RUTF and 15,419 cartons SQ-LNS delivered",
        "The article's main text says the state paid N300 million and local governments N200 million; its local government chairman says local governments N100 million and the state N200 million, N300 million in all. The N300 million match is stated by UNICEF's field office chief. The N500 million for 2026 'could attract' a further match. N872 million to a primary health care basket fund is not part of the fund."),
    row("Bauchi", "nan-dec", "2025 to 2026", "Local governments N100 million and state N200 million; N300 million match; N600 million of commodities delivered in March.", "released",
        ["released", "matched", "delivered"], "Match of N300 million stated", "Delivered in March (year not stated)",
        "Does not agree with the ThisDay breakdown."),
    row("Borno", "un-sitrep-mid", "2024", "US$100,000.", "committed",
        ["approved"], NS, NS, "The year-end 2024 report says Borno has also contributed."),
    row("Borno", "un-sitrep-24", "2024", "US$100,000 (amount from the earlier report).", "contributed",
        ["released"], NS, NS, "The year-end report names no amount; the mid-year report gives US$100,000."),
    row("Enugu", "pt-enugu", "2025", "N160 million allocated to the fund.", "allocated",
        ["approved"], NS, "Types named (supplements, therapeutic food, micronutrients); no quantities",
        "The year comes from the article's framing, not the sentence on the fund. The N439 million headline is not all fund money (the fund line is about 36 percent), and its listed items sum to about N438 million."),
    row("Gombe", "un-gombe", "Delivery January 2025", "No amount stated.", "procured through the state's investment",
        ["procured", "delivered"], "Implied by the fund's design; no figure", "Nearly 6,000 cartons RUTF, close to a million doses",
        "UNICEF's own story."),
    row("Gombe", "nm-gombe", "2025", "N500 million approved as a matching contribution.", "approved",
        ["approved"], NS, NS, "Based on a state government statement. No release is shown."),
    row("Jigawa", "un-jigawa", "2023; handover July 2024", "N250 million released in 2023.", "released",
        ["released", "matched", "procured", "delivered"], "UNICEF matched the amount", "12,400 cartons RUTF handed over, expected to treat 14,000 children",
        "UNICEF's own statement. The treatment figure is an expectation, not a count. UNICEF calls it the largest state contribution to date."),
    row("Kaduna", "cs-arch", "July 2025", "N400 million pledge (headline).", "pledge",
        ["approved"], NS, NS, "Headline only. The homepage calls it a fresh N400 million, undated."),
    row("Kaduna", "un-kaduna", "Delivery before 11 May 2026", "No amount stated.", "procured through the fund",
        ["procured", "delivered"], "Described as a 1:1 pooled mechanism", "Over 8,000 cartons RUTF",
        "The pages do not link this delivery to the N400 million pledge."),
    row("Kano", "cs-kano", "Post of 16 January 2025", "Approved over N637 million; released N500 million.", "approved; released",
        ["approved", "released"], NS, NS, "The post does not say whether the N500 million is part of the N637 million."),
    row("Katsina", "nm-katsina", "2024", "N200 million from the state and N200 million from UNICEF, N400 million in all.", "procured",
        ["released", "matched", "procured", "delivered"], "UNICEF contributed N200 million", "7,000 cartons RUTF, support for nearly 8,000 children",
        "Page uses both 'procured' and 'secured' and says Child Nutrition Match Fund. The children figure is forward-looking."),
    row("Katsina", "cs-home", "2023 to 2024", "N504 million, described as fully cash-backed.", "fully cash-backed",
        [], NS, NS, "The page does not define 'cash-backed'. Undated on the homepage."),
    row("Katsina", "nan-dec", "2023 to 2026", "N1.45 billion, the largest cumulative release named.", "released (cumulative)",
        ["released"], NS, NS, "The basis differs from the 2024 handover figure and the homepage figure."),
    row("Katsina", "td-katsina", "2026 (from the web address)", "N500 million from the state and N500 million from UNICEF, N1 billion.", "committed",
        ["approved", "matched"], "UNICEF counterpart N500 million", "None stated",
        "Does not name the fund. Source is a UNICEF officer on a media visit."),
    row("Kwara", "un-kwara", "2025", "US$100,000 contributed.", "contributed",
        ["released", "matched", "procured", "delivered"], "Matched by UNICEF", "3,964 cartons RUTF in total: a first batch of 1,982 supplied, a second batch of 1,982 stated as to follow",
        "Delivery is marked for the first batch only. The page puts the second batch in the future tense."),
    row("Lagos", "cs-lagos", "August 2025", "N100 million approved.", "approved",
        ["approved"], NS, NS, "The page also calls it a re-approval. UNICEF is named as support for the advocacy, not as a match."),
    row("Nasarawa", "cs-arch", "25 August 2025", "N250 million approval (headline).", "approval",
        ["approved"], NS, NS, "Headline only. The post returned a server error and was not read."),
    row("Niger", "cs-home", "Undated", "N100 million pledge.", "pledge",
        ["approved"], NS, NS, "Homepage only. A N250 million figure in a 2022 CS-SUNN interview with a Niger officer is for a different programme."),
    row("Plateau", "un-plateau", "2025", "N300 million invested in 2025.", "invested",
        ["released", "matched", "procured", "delivered"], "Matched equally", "Nearly 6,000 cartons SQ-LNS",
        "UNICEF's own story. The cartons are a different product from Gombe's."),
    row("Plateau", "nan-dec", "2023 to 2026", "N1.30 billion, the second largest cumulative release named.", "released (cumulative)",
        ["released"], NS, NS, "A different period from the 2025 figure, so the two are not in conflict."),
    row("Yobe", "un-hold", "2025", "N165 million authorised for the purchase of therapeutic food through the fund agreement.", "authorised",
        ["approved"], NS, NS, "The same story says over 2,000 cartons were procured by an unnamed government through the fund."),
    row("Yobe", "un-yobe", "2026", "No amount stated.", "committed counterpart funding",
        ["approved"], NS, "Thousands of cartons, no number", "The story says the commitment helped secure the cartons."),
    row("Zamfara", "cs-home", "Undated", "Approved over N1.1 billion; N110 million released.", "approved; released",
        ["approved", "released"], NS, NS, "Homepage only. No post was read."),
]

CONFLICTS = [
    dict(id="c1", title="Three national release totals within seven months",
         items=["UNICEF story, 11 May 2026: almost 8 billion released, 20 states.",
                "CS-SUNN via ThisDay, 2 June 2026: N7.1 billion released by the federal government and 20 states.",
                "CS-SUNN via NAN, 5 December 2026: N9.3 billion released by 21 states."],
         reading="None says whether its total is cumulative, and none says how it was compiled. The N2.2 billion between the last two equals the 2026 year-to-date figure in the NAN article. That is an inference, not a published fact."),
    dict(id="c2", title="Bauchi: three splits of the same contribution",
         items=["ThisDay, state N300 million plus local governments N200 million.",
                "ThisDay, local government chairman: local governments N100 million plus state N200 million, N300 million in all.",
                "NAN: local governments N100 million plus state N200 million, matched by N300 million, N600 million of commodities."],
         reading="The totals N300 million, N500 million and N600 million all appear. The sources do not say which is the basis of the match."),
    dict(id="c3", title="Katsina: four figures that measure different things",
         items=["N400 million procured in 2024 (N200 million each).", "N504 million fully cash-backed, 2023 to 2024.",
                "N1.45 billion cumulative release, 2023 to 2026.", "N1 billion committed in a 2026 report."],
         reading="They cover different periods and different steps. None states how it relates to the others."),
    dict(id="c4", title="Kano: approved N637 million, released N500 million",
         items=["CS-SUNN post, 16 January 2025."],
         reading="The post does not say whether the released amount is part of the approved amount."),
    dict(id="c5", title="The federal N1.2 billion",
         items=["February 2025: committed.", "June 2026: described as committed alongside the N7.1 billion released.", "December 2026: remained un-released."],
         reading="Whether the three mentions are one figure, and whether any part was released, cannot be told from the pages."),
    dict(id="c6", title="How many states participate",
         items=["July 2024: five states had provided funds, five more had committed, and 26 states and the FCT had made no formal commitment (UNICEF).", "May 2025: 11 states, named.", "May 2026: 20 states (UNICEF).", "June 2026: 20 states plus the federal government (CS-SUNN).", "December 2026: 21 states (CS-SUNN), with 15 states and the FCT yet to release any counterpart funding."],
         reading="The counts differ by source and date. Only the 11 are named anywhere we found."),
]

REQUESTS = [
    "The list of the 21 states counted as having released, and the 15 states and the FCT that had not, with the date of the count.",
    "How the N7.1 billion and N9.3 billion were compiled: which documents, which dates, and whether the totals are cumulative.",
    "The split between the federal and state shares inside each national total.",
    "Whether the federal N1.2 billion was released, in whole or part, and when.",
    "For each state, the amount released by year and the UNICEF match, in one currency, with the date each was paid.",
    "For each state, the quantity of each commodity procured and delivered, and the delivery date.",
    "Any count of children treated with fund-financed commodities, with the source of the count.",
    "The basis of the Bauchi, Katsina and Kano figures noted above.",
]

NOT_READ = [
    "Kano: three further press pages (HTTP 403).",
    "Kebbi, Sokoto and Yobe 2026 press items (cookie wall or HTTP 403). Their amounts are not used.",
    "The Nasarawa post on CS-SUNN's site (server error).",
    "UNICEF Nigeria 2025 annual report on open.unicef.org (HTTP 403).",
    "CS-SUNN archive pages 2 to 5.",
    "State budget documents and the federal 2026 budget lines for nutrition.",
]


def derived():
    states = sorted({r["state"] for r in STATE_ROWS})
    top = {}
    for s in states:
        reached = -1
        for r in STATE_ROWS:
            if r["state"] == s:
                for st in r["steps"]:
                    reached = max(reached, STEP_IDS.index(st))
        top[s] = reached
    counts = {sid: sum(1 for v in top.values() if v == i) for i, sid in enumerate(STEP_IDS)}
    counts["none"] = sum(1 for v in top.values() if v == -1)
    reach_rows = [r for r in STATE_ROWS if "reached" in r["steps"]]
    return dict(states=states, topStep={s: (STEP_IDS[v] if v >= 0 else "none") for s, v in top.items()},
                topCounts=counts, stateCount=len(states), rowCount=len(STATE_ROWS), reachedRows=len(reach_rows),
                readSources=len(SOURCES))


def ts(name, typ, value):
    return f"export const {name}: {typ} = {json.dumps(value, indent=2, ensure_ascii=False)};\n\n"


def main():
    d = derived()
    banned = ("\u2013", "\u2014")
    blob = json.dumps([LADDER, SOURCES, NATIONAL, STATE_ROWS, CONFLICTS, REQUESTS, NOT_READ], ensure_ascii=False)
    assert not any(b in blob for b in banned), "dash found in data"
    for r in STATE_ROWS:
        assert r["sourceId"] in {s["id"] for s in SOURCES}, r
        assert all(x in STEP_IDS for x in r["steps"]), r
    for n in NATIONAL:
        assert n["sourceId"] in {s["id"] for s in SOURCES}, n

    out = "// Generated by scripts/build_cnf_financing_data.py. Do not edit by hand.\n"
    out += "export type LadderStep = { id: string; label: string; meaning: string };\n"
    out += "export type CnfSource = { id: string; kind: string; publisher: string; title: string; date: string; url: string; note: string };\n"
    out += "export type NationalStatement = { id: string; sourceId: string; date: string; speaker: string; figure: string; asWorded: string; states: string; note: string };\n"
    out += "export type StateRow = { state: string; sourceId: string; period: string; figure: string; asWorded: string; steps: string[]; match: string; commodities: string; caveat: string };\n"
    out += "export type Conflict = { id: string; title: string; items: string[]; reading: string };\n\n"
    out += f'export const REPORT_DATE = {json.dumps(REPORT_DATE)};\n\n'
    out += ts("LADDER", "LadderStep[]", LADDER)
    out += ts("SOURCES", "CnfSource[]", SOURCES)
    out += ts("NATIONAL", "NationalStatement[]", NATIONAL)
    out += ts("STATE_ROWS", "StateRow[]", STATE_ROWS)
    out += ts("CONFLICTS", "Conflict[]", CONFLICTS)
    out += ts("REQUESTS", "string[]", REQUESTS)
    out += ts("NOT_READ", "string[]", NOT_READ)
    out += ts("DERIVED", "{ states: string[]; topStep: Record<string, string>; topCounts: Record<string, number>; stateCount: number; rowCount: number; reachedRows: number; readSources: number }", d)
    TS_OUT.write_text(out, encoding="utf-8")

    src = {s["id"]: s for s in SOURCES}
    CSV_ROWS.parent.mkdir(parents=True, exist_ok=True)
    with CSV_ROWS.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["state", "period", "figure_as_stated", "status_as_worded", "steps_the_source_states", "match_by_unicef",
                    "commodities", "note", "source_title", "source_publisher", "source_kind", "source_date", "source_url"])
        for r in STATE_ROWS:
            s = src[r["sourceId"]]
            w.writerow([r["state"], r["period"], r["figure"], r["asWorded"], "; ".join(r["steps"]) or "none stated", r["match"],
                        r["commodities"], r["caveat"], s["title"], s["publisher"], s["kind"], s["date"], s["url"]])
    with CSV_SOURCES.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "kind", "publisher", "title", "date", "url", "note"])
        for s in SOURCES:
            w.writerow([s["id"], s["kind"], s["publisher"], s["title"], s["date"], s["url"], s["note"]])
    print(json.dumps({k: v for k, v in d.items() if k != "topStep"}, indent=1))
    print(d["topStep"])


if __name__ == "__main__":
    main()
