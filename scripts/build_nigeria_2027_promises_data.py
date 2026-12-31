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
    dict(id="NDC", party="NDC", names="Peter Obi and Rabiu Kwankwaso", grade="Document read, copy unconfirmed",
         sourceIds=["ndc"],
         note="The 80 page plan was read from a public Google Drive copy that a search result attributes to the party's own X account. The file sits in an individual's Drive account, so it is not confirmed here as the party's official copy. Pillar 3 was read in full; pillars 2, 4 and 5 were read for baselines, targets and funding statements; the other pillars were not read line by line. Page numbers are the printed pillar pages."),
    dict(id="AAC", party="AAC", names="Omoyele Sowore and Haruna Garba Magashi", grade="Press account only",
         sourceIds=["tvc"],
         note="Based on one TVC News review of the manifesto, not the manifesto itself."),
    dict(id="PDP", party="PDP", names="Sandy Onor and Umaru Babangida", grade="No document found",
         sourceIds=[],
         note="No manifesto or policy document for this ticket was located. This does not mean none exists."),
]

NOT_FOUND = "No manifesto or policy document for this ticket was located in a web search on 31 December 2026. This does not mean none exists."

# Tickets on INEC's final list (31 October 2026) that were not reviewed. Names are as printed by INEC.
# "press" holds one source title and URL only where the page's own title matches the claim made here.
OTHER_TICKETS = [
    dict(party="AA", names="Rufai Adekunle Omo-Aje and Shehu Hussaini", status="No document found", note=NOT_FOUND, press=None),
    dict(party="ADP", names="Abbas-Bin Aliyu and Ike Chinazam", status="Press account only",
         note="Press reports say a manifesto titled the Aliyu-Ike New Nigeria Manifesto was unveiled in Kano. The document itself was not located.",
         press=dict(label="The Guardian Nigeria", url="https://guardian.ng/politics/2027-adp-presidential-candidate-unveils-new-nigeria-manifesto-in-kano/")),
    dict(party="APP", names="Yusuf Kabiru and Ofordile Peace Egobia", status="No document found", note=NOT_FOUND, press=None),
    dict(party="BP", names="Adenuga Sunday and Mustapha Usman Turaki", status="No document found", note=NOT_FOUND, press=None),
    dict(party="DLA", names="Adebisi Moses Olusoji and Abubakar Nafisat Usaku", status="No document found", note=NOT_FOUND, press=None),
    dict(party="LP", names="Okereke Sunday Chibuzo and Konto Hajja Bintu", status="Press account only",
         note="Press reports describe a campaign agenda and speeches. No manifesto document was located.",
         press=dict(label="Gazette Nigeria", url="https://gazettengr.com/lp-2027-presidential-candidate-okereke-unveils-nigerians-first-agenda/")),
    dict(party="NDP", names="Okwori Ada Elizabeth Fredrick and Chukwuemeka Uchenna Anthony", status="No document found", note=NOT_FOUND, press=None),
    dict(party="NRM", names="Okereke Nkem Esther and Sulaiman Nasir Muhammed", status="No document found", note=NOT_FOUND, press=None),
    dict(party="PRP", names="Duke Donald and Mohammed Sule", status="Press account only",
         note="Press reports say a manifesto titled A Compact for Nigeria's Renewal was unveiled in Abuja. The document itself was not located.",
         press=dict(label="News Agency of Nigeria", url="https://nannews.ng/2027-duke-seeks-opposition-unity-as-prp-unveils-manifesto/")),
    dict(party="SDP", names="Adebayo Adewole Ebenezer and Bugaje Usman Muhammed", status="Press account only",
         note="Press reports say a blueprint titled Farewell to Poverty and Insecurity, 2027 to 2031, was presented in Abuja. The document itself was not located.",
         press=dict(label="Sahara Reporters", url="https://saharareporters.com/2026/09/07/sdps-adewole-adebayo-unveils-farewell-poverty-insecurity-blueprint-promises-new")),
    dict(party="YPP", names="Agada Peter Ada and Key Patience Ndidi", status="No document found", note=NOT_FOUND, press=None),
    dict(party="ZLP", names="Nwanyanwu Daniel Daberechukwu and Hassan Khalid", status="No document found", note=NOT_FOUND, press=None),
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
    dict(id="ndc", publisher="Nigeria Democratic Congress (copy on Google Drive)",
         title="NDC Manifesto 2027 to 2031: The Obi-Kwankwaso plan for government",
         date="File created 8 December 2026", url="https://drive.google.com/file/d/12zOisdafrl36cpg2_5LMX-9f7Jmy-Tg6/view",
         note="80 page PDF in an individual's Drive account, linked from a search result attributed to the party's X account. Official status of this copy not confirmed."),
    dict(id="chk-citi", publisher="Citi", title="Nigeria marks groundbreaking of landmark modernisation of Apapa and Tin Can Island ports",
         date="25 November 2026", url="https://www.citigroup.com/global/news/press-release/2026/nigeria-marks-groundbreaking-landmark-modernisation-apapa-tin-can-island-ports",
         note="Used to check the ports package."),
    dict(id="chk-ukef", publisher="UK Export Finance", title="Category B project supported: Tin Can and Lagos ports, Lagos, Nigeria",
         date="23 June 2026", url="https://www.gov.uk/government/publications/category-b-project-supported-tin-can-and-lagos-ports-lagos-nigeria/category-b-project-supported-tin-can-and-lagos-ports-lagos-nigeria",
         note="Used to check the ports package."),
    dict(id="chk-sh", publisher="State House, Abuja", title="Federal Government's NGN 501 billion inaugural tranche under Power Sector Bond Programme records 100% subscription",
         date="27 January 2026", url="https://statehouse.gov.ng/?p=61890", note="Used to check the power bond."),
    dict(id="chk-hdmi", publisher="Highway Development and Management Initiative", title="About HDMI Phase II",
         date="Page viewed 31 December 2026", url="https://hdmi.fmw.gov.ng/about-us", note="Used to check the highway concessions."),
    dict(id="chk-pmi", publisher="Nairametrics, citing the News Agency of Nigeria", title="FG secures N700 billion to deploy 1.1 million meters by December 2025",
         date="29 October 2025", url="https://nairametrics.com/2025/10/29/fg-secures-n700-billion-to-deploy-1-1-million-meters-by-december-2025", note="Used to check the smart meter item."),
    dict(id="chk-hope", publisher="Early Warning System (aggregator of World Bank data)", title="Household Prosperity and Empowerment Social Protection Project (HOPE-SP), P519261",
         date="Updated 30 October 2026", url="https://ewsdata.rightsindevelopment.org/projects/p519261-household-prosperity-and-empowerment-social-prot/", note="Third party aggregator, not the World Bank's own page."),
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
    r("NDC-01", "Growth", "Target annual GDP growth above 10 per cent, with massive job creation and lower poverty and insecurity.", "10",
      "Not stated in that passage", NA, NA, "No path, sector breakdown or financing is stated for the 10 per cent target."),
    r("NDC-02", "Deficit", "Bring the federal deficit back within the Fiscal Responsibility Act limit of 3 per cent of GDP, with recurrent spending fully covered by revenue by 2029.", "Pillar 3, pages 21 to 25",
      "2026 Appropriation Act deficit of NGN 31.5 trillion, about 6.4 per cent of GDP, as stated in the document", NA, "Principles stated: spend on results, borrow only to build; zero based budgeting; waste review at inauguration",
      "No year by year deficit path or spending cuts are quantified."),
    r("NDC-03", "Debt interest", "Bring interest payments below 35 per cent of federal revenue by 2031.", "Pillar 3, pages 21 to 25",
      "About 54 per cent in 2026 (IMF, as cited). The document also cites a World Bank first half figure of NGN 7.7 trillion interest against NGN 6.2 trillion revenue, and notes the Finance Ministry disputes that ratio",
      NA, "Refinance high cost domestic debt as rates fall; every loan tied to a named revenue earning project and published", "The two baselines the document cites differ; the path from the baseline to 35 per cent is not stated."),
    r("NDC-04", "Tax revenue and thresholds", "Raise tax revenue from about 10 per cent of GDP to 15 per cent by 2031 through a wider base and better collection, not higher rates; raise the NGN 800,000 tax free threshold and index it to a minimum living standard.", "Pillar 3, pages 21 to 25",
      "About 10 per cent of GDP (PwC estimate, as cited; the document notes the government cites a higher figure)", "Revenue cost of the higher threshold is not stated", "Wider tax base, e invoicing, enforcement on large firms, a single revenue agency",
      "The extra revenue implied by 15 per cent of GDP is not converted to an amount, and the new threshold is not stated."),
    r("NDC-05", "Waivers and discretionary funds", "Cap tax waivers and other tax expenditures at a fixed share of revenue and publish every waiver and beneficiary; abolish the Service Wide Votes as a standing discretionary pool.", "Pillar 3, pages 21 to 25",
      "Import duty waivers approved in 2025 of about NGN 34 trillion (Customs, as cited); Service Wide Votes of about NGN 8.7 trillion in the 2026 proposal (BudgIT, as cited)", NA, NA, "The fixed share for the cap is not stated."),
    r("NDC-06", "Inflation", "Take headline inflation to single digits and sustain it; food inflation to single digits.", "Pillar 3, pages 21 to 25; Pillar 2",
      "Headline 15.39 per cent (August 2026); food 19.57 per cent (August 2026), as stated in the document", NA, NA, "No date is given for reaching single digits beyond the end of term goal."),
    r("NDC-07", "Food and irrigation", "Irrigate at least 1 million hectares for dry season farming by 2031 by completing abandoned schemes; fund the NGN 1.5 trillion Bank of Agriculture recapitalisation announced in 2025; end illegal roadside levies.", "Pillar 2, pages 16 to 20",
      "Irrigated farmland well under 10 per cent of irrigable land (as stated)", "Cost of the irrigation programme is not stated", "The document says it will fund the recapitalisation; no source or schedule is stated", "Which schemes are completed, and at what cost, is not stated."),
    r("NDC-08", "Industry and exports", "Raise manufacturing from 7.72 per cent of real GDP to at least 15 per cent by 2031; non oil exports from US$6.1 billion to at least US$12 billion a year; finance 1 million MSMEs through the credit guarantee facility.", "Pillar 4, pages 26 to 29",
      "7.72 per cent (Q2 2026); US$6.1 billion (2025); MSME guarantee loans not published", "Capitalisation of the guarantee facility is promised but no amount is stated", "Development finance institutions and a venture fund combining the Startup Act seed fund and iDICE; no amounts for the plan's own measures", "Amounts for capitalisation and for the venture fund are not stated."),
    r("NDC-09", "Electricity", "Deliver average grid power of over 10,000 MW reliably; halve the number of people without electricity; meter every customer.", "Pillar 5, pages 30 to 36",
      "4,102 MW average (August 2026); 87.2 million without electricity (2024); 4.7 million customers without meters (August 2026)", "Not stated", "Settle power sector debts on a published schedule; no amount stated", "Cost of the transmission upgrades the document calls the first condition is not stated."),
    r("NDC-10", "Fuel", "Restore the fuel subsidy by stopping corruption and leakages; review domestic product pricing on a domestic production cost basis; targeted, auditable support for transporters, farmers and poor households.", "Pillar 5, pages 30 to 36",
      "Not stated in that passage", "No subsidy envelope or price benchmark stated", "Stopping corruption and leakages is the stated route; no amount", "The document does not state what the subsidy would cost or how long it would run."),
    r("NDC-11", "Oil and gas output", "Raise sustainable production capacity to 3 million barrels a day; resume work on the Kolmani fields; partner with private investors on modular refineries; convert transport to CNG and LPG.", "Pillar 5, pages 30 to 36",
      "1.68 million barrels a day of oil and condensate, of which crude 1.5 million (August 2026); about 143,000 vehicles converted to CNG by the third quarter of 2026", "Not stated", "Private investors named for refineries; a one time recoverable fund for conversion kits, amount not stated", "No investment figure or date is stated."),
    r("NDC-12", "Wages", "Carry out the minimum wage review due in 2027 with labour and employers against the real cost of living and productivity; make non payment of salaries and pensions a criminal offence.", "Pillar 3, pages 21 to 25",
      "Not stated", "Not stated", "Not stated", "No wage level is stated."),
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

# Financings named in the APC document as part of its record. They are party claims.
# The "check" field records what other sources show, as of 31 December 2026.
FINANCINGS = [
    dict(item="Ports financing package", amount="GBP 746 million", detail="UK Export Finance and Citibank, signed March 2026, for Apapa and Tin Can Island ports", page="56 to 57", check="Confirmed by two primary pages (Citi release, UKEF notice). UKEF's published maximum liability is GBP 1,075,543,840.46, which is not reconciled here with GBP 746 million. The primary pages give no signing date; press reports 19 March 2026."),
    dict(item="Power sector bond programme", amount="NGN 4 trillion", detail="Clearing legacy debts to 21 generation companies; NGN 501 billion Series 1 reported fully subscribed; about NGN 730 billion Series 2 planned for the second and third quarters of 2026", page="58 to 59", check="Series 1 confirmed by the State House and the Information Ministry (27 January 2026): NGN 501 billion, of which NGN 300 billion from the market and NGN 201 billion allotted to generation companies. The NGN 4 trillion programme size and a Series 2 are not stated on those pages."),
    dict(item="Smart meter financing", amount="USD 700 million", detail="Secured financing to deploy five million smart meters", page="59", check="Not supported as stated. The minister's figure is about NGN 700 billion from the federal allocation committee (domestic funds) for 1.1 million meters, per an October 2025 report citing the News Agency of Nigeria. No US$700 million financing was found."),
    dict(item="Highway concessions", amount="Not stated", detail="Four further corridors reported at commercial close under the Highway Development and Management Initiative", page="56", check="Not confirmed. The programme site shows 9 of 12 Phase I corridors at commercial close and no Phase II close; its dates may be out of date."),
    dict(item="National Affordable CNG Transit Programme", amount="NGN 900 billion", detail="Ring fenced pool owned by the Nigeria Governors Forum for buses, tricycles, conversion kits and centres", page="61", check="Not confirmed. No primary source for NGN 900 billion was found; reports say the governors' forum asked for the financing framework to be considered further."),
    dict(item="Social protection programme (HOPE-SP)", amount="USD 1 billion", detail="Unveiled August 2026, starting with emergency cash transfers", page="46", check="Proposed, not approved. An aggregator page shows a proposed US$500 million World Bank loan with a board vote scheduled for 16 March 2027. The US$1 billion total was not confirmed from a primary source."),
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


check_text([TICKETS, OTHER_TICKETS, SOURCES, ROWS, FINANCINGS])

TYPES = """export type Ticket = {
  id: string;
  party: string;
  names: string;
  grade: "Official document" | "Document read, copy unconfirmed" | "Press account only" | "No document found";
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

export type OtherTicket = {
  party: string;
  names: string;
  status: "Press account only" | "No document found";
  note: string;
  press: { label: string; url: string } | null;
};

export type NamedFinancing = {
  item: string;
  amount: string;
  detail: string;
  page: string;
  check: string;
};
"""

body = "// Generated by scripts/build_nigeria_2027_promises_data.py. Do not edit by hand.\n" + TYPES
body += "\nexport const TICKETS: Ticket[] = " + json.dumps(TICKETS, ensure_ascii=False, indent=2) + ";\n"
body += "\nexport const OTHER_TICKETS: OtherTicket[] = " + json.dumps(OTHER_TICKETS, ensure_ascii=False, indent=2) + ";\n"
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
