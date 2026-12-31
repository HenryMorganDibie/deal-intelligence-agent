#!/usr/bin/env python3
"""Build the Nigeria 2027 promises register: TypeScript data module and CSV.

Every row records what a named source says, in the same fields for every ticket.
No scores, rankings or forecasts. Run from the repository root.
"""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TS_OUT = ROOT / "web" / "lib" / "nigeria-2027-promises-data.ts"
CSV_OUT = ROOT / "web" / "public" / "reports" / "nigeria-2027-economic-promises-v1.csv"

NS_ARTICLE = "Not stated in the article reviewed"

TICKETS = [
    dict(id="APC", party="APC", names="Bola Tinubu and Kashim Shettima", grade="Official document",
         sourceIds=["apc"],
         note="The party's 109 page manifesto PDF was read for its economic, fiscal and delivery sections. Page numbers are the printed ones. Pages 56 to 71 report record claims and were read for figures; they are not scored."),
    dict(id="APM", party="APM", names="Seyi Makinde and Musa Lawal Daura", grade="Official document",
         sourceIds=["apm"],
         note="The campaign's 74 page PDF is a scanned image with no text layer. Text was produced by OCR and every figure used here was checked against the page image. Page numbers are the printed ones (PDF page minus one)."),
    dict(id="ADC", party="ADC", names="Atiku Abubakar and Rotimi Amaechi", grade="Press account only",
         sourceIds=["adc-wn", "adc-td"],
         note="The party's Green Book PDF could not be retrieved during this review (its host returned a server error), so these rows describe what two articles report. They are not the manifesto's own wording."),
    dict(id="NDC", party="NDC", names="Peter Obi and Rabiu Kwankwaso", grade="Press account only",
         sourceIds=["ndc-td"],
         note="The 80 page plan was not obtained. One article was read in full; a second article could not be read in full in this review. Further coverage exists and was not read for this version."),
    dict(id="AAC", party="AAC", names="Omoyele Sowore and Haruna Garba Magashi", grade="Press account only",
         sourceIds=["tvc"],
         note="Based on one TVC News review of the manifesto, not the manifesto itself."),
    dict(id="PDP", party="PDP", names="Sandy Onor and Umaru Babangida", grade="No document found",
         sourceIds=[],
         note="No manifesto or policy document for this ticket was located. This does not mean none exists."),
]

SOURCES = [
    dict(id="inec", publisher="Independent National Electoral Commission",
         title="Updated list of candidates for 2027 presidential election", date="31 October 2026",
         url="https://www.inecnigeria.org/press/updated-list-of-candidates-for-2027-presidential-election",
         note="Official list. It names 18 tickets and one further row marked Court Order without a named ticket."),
    dict(id="apc", publisher="All Progressives Congress",
         title="APC Manifesto for the 2027 Presidential Election: From Reforms to Prosperity (Agenda 2027 to 2031)",
         date="Downloaded 30 December 2026", url="https://apc.com.ng/apc-2027-manifesto.pdf",
         note="Official party PDF, 109 pages."),
    dict(id="apm", publisher="Seyi Makinde campaign",
         title="The Reset Agenda: A governing programme for a productive, secure, capable and accountable federation",
         date="Downloaded 30 December 2026", url="https://www.seyimakinde.org/downloads/reset-nigeria-manifesto-2027.pdf",
         note="Campaign PDF, 74 scanned pages. Text read by OCR and checked against page images."),
    dict(id="adc-wn", publisher="Within Nigeria", title="Inside ADC's 2027 game plan: the promises, the reforms and the unanswered questions",
         date="12 December 2026", url="https://www.withinnigeria.com/2026/12/12/inside-adcs-2027-game-plan-the-promises-the-reforms-and-the-unanswered-questions/",
         note="Article summarising the ADC Green Book. Wording is the article's paraphrase."),
    dict(id="adc-td", publisher="ThisDay", title="ADC Unveils Manifesto, Code of Conduct", date="9 December 2026",
         url="https://www.thisdaylive.com/2026/12/09/adc-unveils-manifesto-code-of-conduct/",
         note="Launch report. Its subheadline and body differ on the oil subsidy (see ADC-08)."),
    dict(id="ndc-td", publisher="ThisDay", title="Obi, Kwankwaso Unveil 2027 Manifesto, Target 10% GDP Growth, Millions of Jobs",
         date="9 December 2026", url="https://www.thisdaylive.com/2026/12/09/obi-kwankwaso-unveil-2027-manifesto-target-10-gdp-growth-millions-of-jobs/",
         note="Launch report on the NDC plan. Wording is the article's."),
    dict(id="tvc", publisher="TVC News", title="FULL LIST: 10 Key Promises Sowore Makes to Nigerians Ahead of 2027 Elections",
         date="19 December 2026", url="https://www.tvcnews.tv/full-list-10-key-promises-sowore-makes-to-nigerians-ahead-of-2027-elections/",
         note="A secondary review of the AAC manifesto, not the original document."),
]


def r(id_, area, commitment, page, baseline, cost, funding, unknown, cost_stated=False):
    return dict(id=id_, area=area, commitment=commitment, page=page, baseline=baseline,
                cost=cost, funding=funding, unknown=unknown, costStated=cost_stated)


NA = "Not applicable"
APM = [
    r("APM-01", "Fiscal position", "Bring the federal deficit within the 3 per cent of GDP statutory ceiling by the end of year three; end Ways and Means financing outside legal limits; cut debt service to revenue from 67.22 per cent to no more than 50 per cent.",
      "21 to 22", "Debt service to revenue 67.22 per cent for January to September 2025, citing the Q3 2025 Budget Implementation Report", NA, NA,
      "No revenue, spending or borrowing path is given. The opening position and quarterly path are promised within 100 days."),
    r("APM-02", "Borrowing rules", "Borrow principally in naira; make every major borrowing proposal state what it finances, its repayment source, foreign exchange exposure and expected return; treat foreign currency borrowing as exceptional.",
      "21", "Not stated", NA, "Rules on borrowing, no amounts", "No borrowing ceiling, volume or share is stated."),
    r("APM-03", "Fuel and energy prices", "Create a Domestic Energy Value Credit: a defined percentage of the budget benchmark crude price as a credit on qualifying fuel, with a larger share of upside when crude exceeds the benchmark.",
      "16 to 17, 24", "Not stated", "Percentage, credit rate and fiscal cost are not stated; the text says they will be publicly reported",
      "Capped through the annual budget and funded only from petroleum revenue above the budget reference price; not through Ways and Means, additional borrowing or an open ended subsidy",
      "The percentage, the qualifying volumes and the annual ceiling are not given."),
    r("APM-04", "Public refineries", "Publish an independent assessment of every government owned refinery within six months; assign each to a private operator, a commercially funded conversion or decommissioning within 12 months; conclude viable transactions within 18 months.",
      "14", "Expenditure to date to be published in the assessment", "Not stated", "Commercially funded conversion or private operator named; no amounts", "The cost to government of exit or decommissioning is not stated."),
    r("APM-05", "Electricity support", "Give verified low income metered households their first 50 kWh each month at a protected rate, reimbursing suppliers only for verified delivery; federal funding in the federal market, state equivalents with time bound federal matching.",
      "18", "Existing lifeline tariff for customers up to 50 kWh a month", "Annual fiscal cost to be approved only after meter, account and social register records are matched and audited",
      "Federal Government funds it in the federally regulated market; it replaces part of the existing broad tariff subsidy", "Protected rate, beneficiary ceiling and cost are not stated."),
    r("APM-06", "Basic education", "Raise Primary 3 learners meeting the national minimum standard to at least 50 per cent in literacy and 65 per cent in numeracy within three years, and cut the gap between the five highest and five lowest performing states by at least 25 per cent.",
      "45", "To be set by an independently administered baseline in the first year", "Not stated", "Federal funding tied to evidence that resources reached classrooms; no amounts", "The starting proficiency rates are not stated, so the size of the target is unknown."),
    r("APM-07", "Health", "Agree a published essential primary care guarantee with states within the first year; publish the precise essential service guarantee and verified baseline within 100 days; federal health funding to follow verified service delivery.",
      "57", "To be published within 100 days", "Not stated", "Existing Basic Health Care Provision Fund and health insurance arrangements named; no amounts", "Service list, targets and cost are not stated."),
    r("APM-08", "Industry", "Select priority national value chains with a Federal State Private Sector Compact for each; consolidate overlapping federal enterprise funds into fewer financing windows.",
      "19, 20, 25", "Not stated", "Not stated", "Guarantees, patient capital or co-investment where a market failure exists; no amounts",
      "The text caps the initial value chain groups at five (page 19); the year one delivery table says no more than four (page 25)."),
    r("APM-09", "Business regulation", "Apply a Tell Government Once standard to 20 high volume federal business processes across at least 10 institutions within the first year.",
      "23", "Not stated", "Not stated", "Not stated", "Which processes and what savings are expected are not stated."),
    r("APM-10", "Roads and logistics", "Agree a Federal State Road Compact before work begins, stating whether a project is federally, jointly or state funded and whether reimbursement applies; name priority corridors after an assessment in the first six months.",
      "11", "To be set by corridor cost and condition baselines in year one", "Not stated", "Allocation of cost between governments to be stated per project; no amounts", "No road programme size or budget is stated."),
    r("APM-11", "Funding principle", "Fund the economic pillar first by redirecting existing expenditure; state for every major commitment whether it is funded by reprioritised expenditure, ordinary revenue, borrowing, a time bound fiscal credit or private investment.",
      "24", NA, "No total or per commitment cost", "Principle only", "No estimate of how much expenditure can be redirected."),
    r("APM-12", "Security", "Direct security funding at verified gaps in personnel, communications, mobility, protective equipment, accommodation, medical support, forensics and evidence management.",
      "36", "Not stated", "Not stated", "Not stated", "No personnel numbers, equipment lists or amounts are stated."),
    r("APM-13", "Accountability", "Publish a consolidated Reset Delivery Plan within the first 100 days and a quarterly public scorecard reporting each commitment as completed, on track, delayed, revised or not achieved.",
      "69", NA, NA, NA, "The plan itself is the later document that would carry costs."),
]

AAC = [
    r("AAC-01", "Wages", "Set a national minimum wage of 500,000 naira per month.", "Not applicable (article)", NS_ARTICLE, "No aggregate cost stated in the article",
      "Broad revenue measures described separately; none tied to this commitment", "Coverage, timetable and affordability cannot be assessed from the article."),
    r("AAC-02", "Fuel subsidy", "Restore the petrol subsidy under a programme subject to public audits.", "Not applicable (article)", NS_ARTICLE, "No subsidy envelope or price benchmark stated",
      "Broad revenue and spending measures listed; none allocated to this proposal", "Fiscal exposure and the effect on pump prices cannot be assessed."),
    r("AAC-03", "Electricity", "Provide dependable, affordable electricity around the clock.", "Not applicable (article)", NS_ARTICLE, "No cost, capacity target or date stated",
      "No amount or financing instrument stated", "The 24 hour commitment cannot be tested without a coverage measure and sequence."),
    r("AAC-04", "Housing", "Construct one million homes through public and cooperative arrangements, launching in 2027.", "Not applicable (article)", NS_ARTICLE, "No unit or total cost stated",
      "No amount or financing structure stated", "No completion deadline, annual build schedule or definition of a completed home."),
    r("AAC-05", "Jobs and farming", "Introduce a nationwide employment programme and support farmers with infrastructure, irrigation, storage and market access.", "Not applicable (article)", NS_ARTICLE,
      "No job target, programme size or unit cost stated", "No programme allocation stated", "No baseline or measure of jobs created."),
]

NDC = [
    r("NDC-01", "Growth", "Annual GDP growth exceeding 10 per cent.", "Not applicable (article)", NS_ARTICLE, "Not stated in the article", "Not stated in the article", "No baseline, path or financing is reported."),
    r("NDC-02", "Currency and trade", "Strengthen the naira sustainably by raising domestic production and exports and reducing import dependence.", "Not applicable (article)", NS_ARTICLE, "Not stated in the article", "Not stated in the article", "No exchange rate or export target is reported."),
    r("NDC-03", "Jobs and industry", "Create massive employment and shift from consumption to production: domestic manufacturing, agricultural processing, industrialisation and export production.", "Not applicable (article)", NS_ARTICLE, "Not stated in the article", "Not stated in the article", "The headline says millions of jobs; the body gives no number."),
    r("NDC-04", "Infrastructure and digital", "State provides essential infrastructure and intervenes where markets fail; expand broadband, digital skills and electricity supply.", "Not applicable (article)", NS_ARTICLE, "Not stated in the article", "Not stated in the article", "No capacity, coverage or investment figures are reported."),
    r("NDC-05", "Transparency", "Publish government expenditure; each commitment is said to set out what will be done, how it will be funded and how performance can be assessed.", "Not applicable (article)", NS_ARTICLE, "Not stated in the article",
      "The article reports the claim that funding is set out per commitment but reports no funding for any commitment", "The plan itself would show whether each commitment carries a funding statement."),
]

ADC = [
    r("ADC-01", "Inflation and food", "Address inflation by tackling food shortages, transport costs, energy constraints and currency pressure rather than relying only on restrictive monetary measures; protected farming zones, farm inputs, a strategic grain reserve.", "Not applicable (article)", NS_ARTICLE, "Not stated in the article", "Not stated in the article", "The article says the document sets no specific inflation target."),
    r("ADC-02", "Social protection", "A Social Protection Act making support for vulnerable citizens a statutory duty, with social insurance, pensions and a minimum pension guarantee.", "Not applicable (article)", NS_ARTICLE, "No estimated cost reported", "Not stated in the article", "The article says it does not indicate how many people would be reached."),
    r("ADC-03", "Employment taxes", "Tax reductions and credits for small firms based on workers employed and retained, and temporary relief for start ups.", "Not applicable (article)", NS_ARTICLE, "Not stated in the article", "Not stated in the article", "No employment target or revenue cost is reported."),
    r("ADC-04", "Exports", "Subsidies, credit facilities and incentives for exporters, favouring finished goods over raw exports.", "Not applicable (article)", NS_ARTICLE, "Not stated in the article", "Not stated in the article", "The article says no non-oil export earnings target is provided."),
    r("ADC-05", "Borrowing and government cost", "Restrict borrowing to projects with economic returns; implement the Oronsaye report within 100 days; zero based budgeting; quarterly public revenue and expenditure reports.", "Not applicable (article)", NS_ARTICLE, "Not stated in the article", "Not stated in the article", "No debt target is reported."),
    r("ADC-06", "Personal income tax", "Reduce personal income tax and raise the threshold at which it applies.", "Not applicable (article)", NS_ARTICLE, "Not stated in the article", "Not stated in the article", "The article says rates and the new threshold are not specified."),
    r("ADC-07", "Electricity", "End estimated billing through prepaid meters; direct electricity subsidies to low income households; give states more authority over the electricity chain.", "Not applicable (article)", NS_ARTICLE, "Not stated in the article", "Not stated in the article", "No timeline for universal metering is reported."),
    r("ADC-08", "Fuel subsidy", "One article reports the candidate saying he would remove the oil subsidy. The same article's subheadline says reintroduce. The second article says it is unclear whether the existing policy will be reviewed.", "Not applicable (article)", NS_ARTICLE, "Not stated in the article", "Not stated in the article", "The reports conflict. The party document is needed to settle it."),
    r("ADC-09", "Resource control", "Give states greater authority over oil, gas, solid minerals and other resources, remitting agreed taxes or royalties to the Federal Government.", "Not applicable (article)", NS_ARTICLE, "Not stated in the article", "Not stated in the article", "No royalty rates or revenue split are reported."),
]

# Financings named in the APC document as part of its record. They are party claims,
# not verified transactions. They are listed so that each can be checked against a
# primary source before any deal record is created.
FINANCINGS = [
    dict(item="Ports financing package", amount="GBP 746 million", detail="UK Export Finance and Citibank, signed March 2026, for Apapa and Tin Can Island ports", page="56 to 57"),
    dict(item="Power sector bond programme", amount="NGN 4 trillion", detail="Clearing legacy debts to 21 generation companies; NGN 501 billion Series 1 reported fully subscribed; about NGN 730 billion Series 2 planned for the second and third quarters of 2026", page="58 to 59"),
    dict(item="Smart meter financing", amount="USD 700 million", detail="Secured financing to deploy five million smart meters", page="59"),
    dict(item="Highway concessions", amount="Not stated", detail="Four further corridors reported at commercial close under the Highway Development and Management Initiative", page="56"),
    dict(item="National Affordable CNG Transit Programme", amount="NGN 900 billion", detail="Ring fenced pool owned by the Nigeria Governors Forum for buses, tricycles, conversion kits and centres", page="61"),
    dict(item="Social protection programme (HOPE-SP)", amount="USD 1 billion", detail="Unveiled August 2026, starting with emergency cash transfers", page="46"),
]

APC = [
 {
  "id": "APC-01",
  "area": "Housing",
  "commitment": "Build 200 units in each of 774 local government areas (154,800 units) under the Tinubu Mass Social Housing Scheme, working towards 200,000 homes in the next term",
  "page": "49",
  "baseline": "15,000+ units under construction on 14 sites",
  "cost": "Not stated. The text mentions a 'costed pilot of 11,421 units' but gives no amount",
  "funding": "MREIF capitalised toward N1 trillion with pension fund participation; FMBN recapitalisation; licensed private developers",
  "unknown": "Programme cost and public share not stated",
  "costStated": False
 },
 {
  "id": "APC-02",
  "area": "Housing finance",
  "commitment": "Capitalise MREIF toward N1 trillion; raise FMBN loan ceiling from N50 million to N85 million; grow NHF contributors from 6 million to 10 million by 2028",
  "page": "49",
  "baseline": "N50 million ceiling; 6 million contributors",
  "cost": "N1 trillion is a capitalisation target, not a cost of the programme",
  "funding": "Pension fund participation named",
  "unknown": "Who provides the N1 trillion and when not stated",
  "costStated": False
 },
 {
  "id": "APC-03",
  "area": "Social protection",
  "commitment": "Implement the US$1 billion HOPE-SP programme, starting with emergency cash transfers to 7.6 million households; verify 20 million on the National Social Register by 2030",
  "page": "46",
  "baseline": "13,456,371 on the register; more than 10 million reached by transfers",
  "cost": "US$1 billion stated for HOPE-SP",
  "funding": "Funding source for HOPE-SP not stated on that page",
  "unknown": "Annual fiscal cost and funding split not stated",
  "costStated": True
 },
 {
  "id": "APC-04",
  "area": "Wages",
  "commitment": "Enforce the N70,000 minimum wage nationwide; train 100,000 unemployed citizens a year by 2030",
  "page": "46",
  "baseline": "N70,000 in law",
  "cost": "Not stated",
  "funding": "Not stated",
  "unknown": "Cost to states and private employers not stated",
  "costStated": False
 },
 {
  "id": "APC-05",
  "area": "Health",
  "commitment": "Raise health insurance from more than 23 million enrollees to 40 per cent of Nigerians by 2031; cut out-of-pocket spending from 71 per cent to below 50 per cent; functional primary health centres from 53 per cent towards 90 per cent",
  "page": "43, 50",
  "baseline": "23 million enrollees; 71 per cent; 53 per cent",
  "cost": "Not stated",
  "funding": "Vulnerable Group Fund and Basic Health Care Provision Fund named, no amounts",
  "unknown": "Amounts and fiscal cost not stated",
  "costStated": False
 },
 {
  "id": "APC-06",
  "area": "Education",
  "commitment": "Halve out-of-school children by 2031; recruit and train 20,000 additional teachers",
  "page": "41",
  "baseline": "Out-of-school baseline not stated on that page",
  "cost": "Not stated",
  "funding": "Not stated",
  "unknown": "Cost not stated",
  "costStated": False
 },
 {
  "id": "APC-07",
  "area": "Jobs and credit",
  "commitment": "Halve youth unemployment by 2031; credit reaching 50 per cent of economically active Nigerians by 2030",
  "page": "44, 50, 79",
  "baseline": "Youth baseline 'to be published'; 350,000+ reached through CrediCorp",
  "cost": "Not stated",
  "funding": "Not stated",
  "unknown": "Baseline not yet published, so the target cannot be tested",
  "costStated": False
 },
 {
  "id": "APC-08",
  "area": "Power",
  "commitment": "At least 7,500 MW sustained average and 10,000 MW peak by 2031; losses from 36.23 per cent to at most 16 per cent; seven million more meters",
  "page": "79, 73",
  "baseline": "4,022 MW average, 5,800 MW peak (Q2 2026); 36.23 per cent losses; 2,009,904 meters installed since 2024",
  "cost": "Not stated",
  "funding": "Says vulnerable consumers will be protected by 'explicitly, fiscally funded support'; amount not stated",
  "unknown": "Investment needed and who pays not stated",
  "costStated": False
 },
 {
  "id": "APC-09",
  "area": "Non-oil exports",
  "commitment": "At least US$15 billion a year, from US$6.1 billion in 2025",
  "page": "79, 75",
  "baseline": "US$6.1 billion in 2025",
  "cost": "Not stated",
  "funding": "Development finance institutions, banks and investors to be worked with; no amounts",
  "unknown": "Not stated",
  "costStated": False
 },
 {
  "id": "APC-10",
  "area": "Manufacturing",
  "commitment": "Manufacturing at least 12 per cent of GDP; a flagship industrial hub in each geopolitical zone",
  "page": "79, 18",
  "baseline": "7.72 per cent (Q2 2026)",
  "cost": "Not stated",
  "funding": "Anchor investors and private investment named, no amounts",
  "unknown": "Not stated",
  "costStated": False
 },
 {
  "id": "APC-11",
  "area": "Growth and prices",
  "commitment": "Annual growth of 6 per cent; consumer inflation at most 8 per cent year on year by end 2031, subject to independent monetary policy",
  "page": "18, 79",
  "baseline": "Inflation 14.63 per cent (September 2026); policy rate 23 per cent",
  "cost": "Not applicable",
  "funding": "Not applicable",
  "unknown": "Inflation target is conditional on central bank independence",
  "costStated": False
 },
 {
  "id": "APC-12",
  "area": "Investment",
  "commitment": "At least US$5 billion a year of recorded FDI, with an audited register of productive deployment",
  "page": "79, 74",
  "baseline": "US$923 million classified as FDI of US$23.22 billion capital importation (2025)",
  "cost": "Not applicable",
  "funding": "Not applicable",
  "unknown": "Not stated",
  "costStated": False
 },
 {
  "id": "APC-13",
  "area": "Digital infrastructure",
  "commitment": "At least 125,000 km of independently certified backbone fibre (Project BRIDGE)",
  "page": "79, 76",
  "baseline": "About 35,000 km (World Bank 2025)",
  "cost": "Financing commitments referred to, amount not stated",
  "funding": "World Bank programme named",
  "unknown": "Amount not stated in the manifesto",
  "costStated": False
 },
 {
  "id": "APC-14",
  "area": "Ports and freight",
  "commitment": "Port cargo of at least 180 million tonnes a year",
  "page": "79",
  "baseline": "129.3 million tonnes in 2025",
  "cost": "Not stated",
  "funding": "Not stated",
  "unknown": "Not stated",
  "costStated": False
 },
 {
  "id": "APC-15",
  "area": "Security",
  "commitment": "Train and deploy 50,000 police; recruit 28,000 army personnel; 30,150 Civil Defence personnel; four new Army divisions",
  "page": "26, 27, 31",
  "baseline": "As stated in the document",
  "cost": "Not stated",
  "funding": "Not stated",
  "unknown": "Not stated",
  "costStated": False
 },
 {
  "id": "APC-16",
  "area": "Funding principle",
  "commitment": "Fund commitments first from what is already lost (oil revenue, electricity billing, project completion), so progress rests less on new taxes and new borrowing; each commitment to carry a cost in a public delivery tracker",
  "page": "93",
  "baseline": "Not applicable",
  "cost": "Costs promised later, in a tracker",
  "funding": "Recovery of leakage; no figure",
  "unknown": "No estimate of the amount recoverable",
  "costStated": False
 },
 {
  "id": "APC-17",
  "area": "Taxation",
  "commitment": "Review the burden of multiple taxation on small businesses and households within 100 days",
  "page": "94",
  "baseline": "Not applicable",
  "cost": "Not applicable",
  "funding": "Not applicable",
  "unknown": "Outcome and revenue effect not stated",
  "costStated": False
 }
]

ROWS = [dict(ticketId=t, **row) for t, group in (("APC", APC), ("APM", APM), ("ADC", ADC), ("NDC", NDC), ("AAC", AAC)) for row in group]


def check_text(value):
    for ch in json.dumps(value, ensure_ascii=False):
        if ch in "\u2014\u2013":
            raise SystemExit("dash found in data")


check_text([TICKETS, SOURCES, ROWS, FINANCINGS])

TYPES = """export type Ticket = {
  id: string;
  party: string;
  names: string;
  grade: "Official document" | "Press account only" | "No document found";
  sourceIds: string[];
  note: string;
};

export type PromiseSource = {
  id: string;
  publisher: string;
  title: string;
  date: string;
  url: string;
  note: string;
};

export type PromiseRow = {
  id: string;
  ticketId: string;
  area: string;
  commitment: string;
  page: string;
  baseline: string;
  cost: string;
  funding: string;
  unknown: string;
  costStated: boolean;
};

export type NamedFinancing = {
  item: string;
  amount: string;
  detail: string;
  page: string;
};
"""

body = "// Generated by scripts/build_nigeria_2027_promises_data.py. Do not edit by hand.\n" + TYPES
body += "\nexport const TICKETS: Ticket[] = " + json.dumps(TICKETS, ensure_ascii=False, indent=2) + ";\n"
body += "\nexport const PROMISE_SOURCES: PromiseSource[] = " + json.dumps(SOURCES, ensure_ascii=False, indent=2) + ";\n"
body += "\nexport const PROMISE_ROWS: PromiseRow[] = " + json.dumps(ROWS, ensure_ascii=False, indent=2) + ";\n"
body += "\nexport const NAMED_FINANCINGS: NamedFinancing[] = " + json.dumps(FINANCINGS, ensure_ascii=False, indent=2) + ";\n"
TS_OUT.write_text(body, encoding="utf-8")

with CSV_OUT.open("w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh)
    w.writerow(["ID", "Ticket", "Source grade", "Area", "Commitment as reported", "Page", "Baseline stated", "Cost stated", "Funding stated", "What remains unknown"])
    grade = {t["id"]: t["grade"] for t in TICKETS}
    for row in ROWS:
        w.writerow([row["id"], row["ticketId"], grade[row["ticketId"]], row["area"], row["commitment"], row["page"], row["baseline"], row["cost"], row["funding"], row["unknown"]])

print(len(ROWS), "rows;", sum(1 for x in ROWS if x["costStated"]), "with a cost stated")
