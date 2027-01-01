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
CSV_BUDGET = ROOT / "web" / "public" / "reports" / "nigeria-child-nutrition-fund-budget-lines-v1.csv"

REPORT_DATE = "1 January 2027"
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
    dict(id="cs-arch", kind="CS-SUNN archive", publisher="CS-SUNN", title="CS-SUNN 2025 archive, all five pages",
         date="Read 31 December 2026", url="https://cs-sunn.org/2025/",
         note="Headlines for the Kaduna and Nasarawa items. The Nasarawa post text read is a placeholder. Pages 2 to 5 hold the Kano and Zamfara posts and general commentary, and no further state amounts."),
    dict(id="nhw", kind="Press report", publisher="Nigeria Health Watch, via allAfrica", title="Nigeria Must Not Let Child Nutrition Become a Budget Casualty in 2026",
         date="1 April 2026", url="https://allafrica.com/stories/202604020064.html",
         note="Commentary. Gives N2.48 trillion for health in the 2026 budget speech and says nutrition is not clearly prioritised within it."),
    dict(id="kb-24", kind="Government budget", publisher="Kebbi State Government", title="Kebbi State 2024 Approved Budget",
         date="January 2024", url="https://www.kebbistate.gov.ng/sites/default/files/KEBBI%20STATE%202024%20APPROVED%20BUDGET.pdf",
         note="483 pages. Text layer searched for the fund's name, UNICEF and nutrition. No line carries the fund's name."),
    dict(id="kb-q3", kind="Government budget report", publisher="Kebbi State Government", title="Budget Implementation Report, Quarter 3 2025",
         date="October 2025", url="https://kebbistate.gov.ng/sites/default/files/Kebbi%20BPR%20Publication%20October%2028%202025%20NDK%20UO%20CR.pdf",
         note="111 pages. Text layer searched the same way. Reports actual spending against the revised 2025 budget. No line carries the fund's name."),
    dict(id="gov-kt-apr", kind="Government release", publisher="Katsina State Government", title="Malnutrition: Governor Radda Opens 2 Stabilization Centres, 60 OTP Sites",
         date="12 April 2026", url="https://katsinastate.gov.ng/2026/04/12/malnutrition-governor-radda-opens-2-stabilization-centres-60-otp-sites/",
         note="State press release. The permanent secretary says the governor approved a N700 million counterpart fund for a World Bank nutrition project. Does not name the Child Nutrition Fund."),
    dict(id="gov-kt-bud", kind="Government release", publisher="Katsina State Government", title="Katsina Executive Council Approves N828.6bn 2027 Budget Proposal",
         date="28 August 2026", url="https://katsinastate.gov.ng/?p=22250",
         note="A proposal sent to the House of Assembly. It gives sector shares and no nutrition line."),
    dict(id="td-kt-aug", kind="Press report", publisher="ThisDay", title="UNICEF Seeks N1.2bn Nutrition Funding for Katsina",
         date="12 August 2026 (from the web address; the page shows no dateline)", url="https://thisdaylive.com/2026/08/12/unicef-seeks-n1-2bn-nutrition-funding-for-katsina",
         note="The request and the match are attributed to a UNICEF field office chief. The governor's statements are reported, with no document cited."),
    dict(id="td-kt-jun", kind="Press report", publisher="ThisDay", title="Katsina Invests N1.7bn to Tackle Malnutrition Amongst Children",
         date="27 June 2026 (from the web address; the page shows no dateline)", url="https://www.thisdaylive.com/2026/06/27/katsina-invests-n1-7bn-to-tackle-malnutrition-amongst-children/",
         note="The governor's statements as reported. The page writes the World Bank project as ARIN Project 2.0. Does not name the Child Nutrition Fund."),
    dict(id="nan-kt", kind="Press report", publisher="News Agency of Nigeria", title="Katsina earns commendation for child survival funding",
         date="10 September 2026", url="https://nannews.ng/katsina-earns-commendation-for-child-survival-funding/",
         note="Budget figures are attributed to a technical lead of the Immunisation and Child Survival Advocacy group, and describe the 2027 proposal."),
    dict(id="gov-sh", kind="Government release", publisher="State House, Abuja", title="Nutrition 774 Initiative Strategy Board adopts domestic financing model",
         date="17 June 2026", url="https://statehouse.gov.ng/nutrition-774-initiative-strategy-board-adopts-domestic-financing-model-for-nigeria-as-vp-shettima-asks-26-states-to-inaugurate-their-state-nutrition-councils/",
         note="Office of the Vice President. Gives a N500 billion financing gap and names two federal instruments to activate. Does not name the Child Nutrition Fund."),
    dict(id="ea", kind="Partner report", publisher="Evidence Action", title="Making a Good Intervention Great: How Smart Targeting Is Transforming Nigeria's Fight Against Child Malnutrition",
         date="21 April 2026", url="https://www.evidenceaction.org/making-a-good-intervention-great-how-smart-targeting-is-transforming-nigerias-fight-against-child-malnutrition",
         note="The organisation's own narrative. Cites no document for the financing statements."),
    dict(id="fmino", kind="Government site", publisher="Federal Ministry of Information and National Orientation", title="Nasarawa State Government approves N500 million counterpart fund to combat child malnutrition in the state",
         date="29 June 2026", url="https://fmino.gov.ng/nasarawa-state-government-approves-n500-million-counterpart-fund-to-combat-child-malnutrition-in-the-state/",
         note="Read in full. Reports the governor receiving a UNICEF delegation. It does not name the Child Nutrition Fund."),
    dict(id="von-nas", kind="Government news agency", publisher="Voice of Nigeria", title="Nasarawa commits N500m to fight child malnutrition",
         date="29 June 2026", url="https://von.gov.ng/nasarawa-commits-%e2%82%a6500m-to-fight-child-malnutrition/",
         note="Same visit as the federal ministry item. Does not name the Child Nutrition Fund. Gives the governor's release timing and UNICEF's cost and need figures."),
    dict(id="ar-nas", kind="Press report", publisher="Arise News", title="35% of Nasarawa children stunted, 9.6% affected by severe wasting as nutrition supplies remain trapped in warehouses",
         date="12 November 2026", url="https://www.arise.tv/35-of-nasarawa-children-stunted-9-6-affected-by-severe-wasting-as-nutrition-supplies-remain-trapped-in-warehouses/",
         note="Figures are attributed to two CS-SUNN officials. Names the fund. The date of the N125 million release is not given."),
    dict(id="td-nas25", kind="Press report", publisher="ThisDay", title="CS-SUNN lauds Nasarawa governor for improving child, maternal nutrition",
         date="11 September 2025 (from the web address; the page shows only a relative date)", url="https://www.thisdaylive.com/2025/09/11/cs-sunn-lauds-nasarawa-governor-for-improving-child-maternal-nutrition",
         note="Attributed to a CS-SUNN officer on an advocacy visit. Names the fund."),
    dict(id="sun-kb", kind="Press report", publisher="The Sun", title="UNICEF lauds Kebbi on release of over N700m for malnutrition",
         date="23 September 2025", url="https://thesun.ng/unicef-lauds-kebbi-on-release-of-over-n700m-for-malnutrition-want-nigerias-to-be-global-example/",
         note="Attributed to UNICEF's country representative at a courtesy visit. Names the fund as the meeting's focus. Gives no exact amount beyond 'over N700 million' and no matching ratio."),
    dict(id="ne-kb", kind="Press report", publisher="News Express, from the News Agency of Nigeria", title="Kebbi, UNICEF launch emergency nutrition drive to save 130,000 malnourished children",
         date="7 June 2026", url="https://newsexpressngr.com/news/310454/kebbi-unicef-launch-emergency-nutrition-drive-to-save-130000-malnourished-children",
         note="Names the fund and its matching rule. Gives no naira amount."),
    dict(id="kt-aud", kind="Government audit report", publisher="Auditor General of Katsina State", title="Report on the Accounts of the Government of Katsina State for the year ended 31 December 2025",
         date="2026", url="https://katsinastate.gov.ng/wp-content/uploads/2026/06/REPORT-OF-THE-AUDITOR-GENERAL-ON-THE-ACCOUNTS-OF-THE-GOVERNMENT-OF-KATSINA-STATE-OF-NIGERIA-FOR-THE-YEAR-ENDED-31ST-DEC-2025.pdf",
         note="384 pages, read in text after download. Its primary health care table gives the 2025 approved and revised budgets, performance from January to October 2025 and the 2026 approved budget. No line carries the fund's name."),
    dict(id="kb-25", kind="Government budget", publisher="Kebbi State Government", title="Kebbi State 2025 Approved Budget",
         date="2025", url="https://kebbistate.gov.ng/sites/default/files/2025%20APPROVED%20BUDGET.pdf",
         note="536 pages, read in full text after download. Four amount columns; the last is the 2025 approved figure, which matches the Quarter 3 report. No line carries the fund's name."),
    dict(id="kb-q2", kind="Government budget report", publisher="Kebbi State Government", title="Budget Performance Report, Quarter 2 2025",
         date="2025", url="https://kebbistate.gov.ng/sites/default/files/2025%20Budget%20Performance%20Report%20Quarter%202.pdf",
         note="108 pages. The nutrition lines are the same as in the Quarter 3 report, with no spending recorded on them."),
    dict(id="kb-q1-26", kind="Government budget report", publisher="Kebbi State Government", title="Budget Implementation Report, Quarter 1 2026",
         date="28 April 2026", url="https://kebbistate.gov.ng/sites/default/files/Kebbi%20BPR%20Publication%20Q1%202026%2028%2004%202026.pdf",
         note="68 pages. A text search finds no nutrition line in its project tables."),
    dict(id="kt-25", kind="Government budget", publisher="Katsina State Government", title="Katsina State Government 2025 Approved Budget",
         date="January 2025", url="https://katsinastate.gov.ng/wp-content/uploads/2025/01/Katsina-State-Government-2025-Approved-Budget-BUDGET-OF-BUILDING-YOUR-FUTURE-II.pdf",
         note="226 pages. Capital tables show the 2024 revised budget, 2024 performance from January to October, and the 2025 approved budget."),
    dict(id="kt-q1-26", kind="Government budget report", publisher="Katsina State Government", title="Budget Implementation Report, Quarter 1 2026",
         date="April 2026", url="https://katsinastate.gov.ng/wp-content/uploads/2026/04/BUDGET-IMPLEMENTATION-REPORT-QUARTER-Q1-2026.pdf",
         note="63 pages. No spending recorded on the RUTF line in the first quarter."),
    dict(id="kt-q2-26", kind="Government budget report", publisher="Katsina State Government", title="Second Quarter 2026 Budget Implementation Report",
         date="July 2026", url="https://katsinastate.gov.ng/wp-content/uploads/2026/07/KATSINA-STATE-SECOND-QUARTER-Q2-BUDGET-IMPLENETATION-REPORT-1.pdf",
         note="61 pages. Reports actual spending against the 2026 budget for each project."),
    dict(id="dt-yobe", kind="Press report", publisher="Daily Trust", title="UNICEF Commits N1bn to fight child malnutrition in Yobe",
         date="22 June 2026", url="https://dailytrust.com/unicef-commits-n1bn-to-fight-child-malnutrition-in-yobe",
         note="Amounts and quantities are attributed to the state health commissioner and the state primary health care board. No document is cited."),
    dict(id="vg-sokoto", kind="Press report", publisher="Vanguard, via allAfrica", title="Sokoto, Unicef Forge Strategic Front Against Child Malnutrition",
         date="19 April 2026", url="https://allafrica.com/stories/202604200221.html",
         note="The N100 million is attributed to the head of UNICEF's Sokoto field office. No amount or quantity is given for the handover."),
    dict(id="td-kt-sep", kind="Press report", publisher="ThisDay", title="Katsina Approves N500m to Tackle Acute Malnutrition",
         date="10 September 2026 (from the web address; the page shows no dateline)", url="https://www.thisdaylive.com/2026/09/10/katsina-approves-n500m-to-tackle-acute-malnutrition/",
         note="Reports a State Executive Council decision. Does not name the Child Nutrition Fund or UNICEF."),
    dict(id="nm-kt23", kind="Press report", publisher="Nairametrics", title="Katsina State Governor approves N200m to combat malnutrition in the state",
         date="6 December 2023", url="https://nairametrics.com/2023/12/06/katsina-state-governor-approves-n200m-to-combat-malnutrition-in-the-state",
         note="Based on a statement from the governor's press office. The procurement purpose is attributed to the health commissioner. Names UNICEF and does not name the Child Nutrition Fund."),
    dict(id="un-ar25", kind="UNICEF report", publisher="Federal Government of Nigeria and UNICEF Nigeria", title="Annual Report 2025",
         date="April 2026", url="https://www.unicef.org/nigeria/reports/annual-report-2025",
         note="44 pages, read in full text after download. Page 18 gives the one figure on the fund: US$2.9 million mobilised across 14 states in 2025. No state list and no naira amounts."),
    dict(id="km-kt", kind="Press report", publisher="Katsina Mirror", title="Governor Radda approves N500m nutrition fund, deepens UNICEF partnership",
         date="3 August 2026", url="https://www.katsinamirror.ng/2026/08/03/governor-radda-approves-n500m-nutrition-fund-deepens-unicef-partnership/",
         note="From the governor's press secretary. Names the fund. Says the approval was announced during a UNICEF courtesy visit and does not say the money was transferred or spent."),
    dict(id="cm-kt", kind="Press report", publisher="Camaa Media", title="UNICEF seeks N1.2bn as Katsina commits N500m to nutrition",
         date="13 August 2026", url="https://camaamedia.com.ng/unicef-seeks-n1-2bn-as-katsina-commits-n500m-to/",
         note="Same event as the Katsina Mirror report, so one source. The page also shows a stale relative date."),
    dict(id="budgit", kind="Budget analysis", publisher="BudgIT", title="2026 Federal Government Approved Budget Analysis",
         date="June 2026", url="https://budgit.org/wp-content/uploads/2026/06/2026FGApprovedBudgetAnalysisNF_-1.pdf",
         note="Full analysis, read in text. A search for nutrition, malnutrition, RUTF and therapeutic food finds only the School Nutrition Feeding programme (N42 billion), a different programme. It is an analysis of the approved budget, not the appropriation schedule itself."),
    dict(id="kb-26", kind="Government budget", publisher="Kebbi State Government", title="Kebbi State 2026 Draft Budget",
         date="Late 2025", url="https://kebbistate.gov.ng/sites/default/files/2026%20DRAFT%20BUDGET%20V3.pdf",
         note="261 pages, read in text after download. It is a draft, not the enacted budget. Column headings did not survive text extraction; the last column is read as the 2026 figure because its partner line (N350 million) matches the first quarter 2026 implementation report. The Citizens' Budget (22 pages) has a heading for nutrition tagged projects with no amounts."),
    dict(id="td-kt-oct", kind="Press report", publisher="ThisDay", title="Radda Tasks Katsina MDAs on Timely Execution of 2027 Budget",
         date="1 October 2026 (from the web address; the page gives conflicting signing dates)", url="https://www.thisdaylive.com/2026/10/01/radda-tasks-katsina-mdas-on-timely-execution-of-2027-budget/",
         note="Gives the Assembly's approved 2027 total of N828,578,844,091.48, recurrent N190.7 billion and capital N637.9 billion, from the Speaker. It mentions no health, nutrition, UNICEF or fund line."),
    dict(id="nt-kano", kind="Press report", publisher="New Telegraph", title="Kano approves N637m, releases N500m Child Nutrition Fund",
         date="18 January 2025", url="https://newtelegraphng.com/kano-approves-n637m-releases-n500m-child-nutrition-fund/",
         note="Repeats the CS-SUNN statement of 16 January 2025. It is a second outlet, not a second source."),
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
    dict(id="n5", sourceId="ea", date="21 April 2026", speaker="Evidence Action, its own narrative",
         figure="The Nigerian government, in partnership with the World Bank and UNICEF's Child Nutrition Fund, committed $30 million to procure SQ-LNS supplements.",
         asWorded="committed", states="Not stated", note="A dollar figure with no year, no quantity and no document cited, so it cannot be joined to any naira total here."),
    dict(id="n6", sourceId="un-ar25", date="April 2026 (report year 2025)", speaker="Federal Government and UNICEF Nigeria, joint annual report",
         figure="Through the Child Nutrition Fund, the Government mobilised US$2.9 million across 14 states in 2025, above the US$2.5 million target and a rise of more than 65 percent on the year before. All 36 states and the FCT included multiple micronutrient supplements and other nutrition commodities in their 2026 annual operating plans.",
         asWorded="mobilised", states="14 (not named)", note="A dollar figure for one year with no state list, so it cannot be joined to the naira totals. The operating plans are plans sent for legislative approval, not releases."),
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
        ["approved", "released"], NS, NS, "The post does not say whether the N500 million is part of the N637 million. New Telegraph repeated it two days later from the same CS-SUNN statement, so it is one source."),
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
    row("Katsina", "td-kt-aug", "2026 (year not stated)", "The governor's administration approved the release of N500 million as counterpart funding for the fund.", "approved the release",
        ["approved"], "Not stated here; a UNICEF officer says UNICEF would match a proposed 2027 amount", NS,
        "Reported statement by the governor with no document cited. Approval of a release is not a release."),
    row("Katsina", "td-kt-aug", "2027 budget (proposed)", "UNICEF asked the state to allocate N1.2 billion to the fund in 2027; the governor pledged to include it.", "pledged to include",
        [], "UNICEF says it would match the state's contribution", "Multiple micronutrient supplements for pregnant women, therapeutic food and other commodities; no quantities",
        "A request and a pledge, not an enacted line. The NAN report attributes to an advocacy group a proposed rise in the nutrition line from N500 million to N1.2 billion."),
    row("Katsina", "nm-kt23", "December 2023", "The governor approved the release of a N200 million counterpart fund.", "approved the release",
        ["approved"], "UNICEF is named in the report; a match is not stated", "Procurement of nutrition commodities for children and pregnant women; no quantities",
        "Does not name the Child Nutrition Fund. The amount equals the state's 2024 share in the handover report."),
    row("Katsina", "km-kt", "3 August 2026", "The governor approved the release of N500 million counterpart funding for the fund; UNICEF's Kano field office chief said Katsina remained one of the few states that had sustained its contribution.", "approved the release",
        ["approved"], "UNICEF to match the additional N1.2 billion it requested, not the N500 million", "UNICEF official says the fund has supported procurement of ready-to-use therapeutic food; no quantities",
        "The report does not say the N500 million was transferred or spent. Camaa Media reports the same event as approved counterpart funding."),
    row("Katsina", "td-kt-sep", "Reported September 2026 (from the web address)", "The State Executive Council approved N500 million as counterpart funding for the procurement of nutrition commodities.", "approved",
        ["approved"], "Not named; neither UNICEF nor the fund appears in the report", "Essential nutrition commodities; no quantities",
        "The amount equals the RUTF line in the state's 2026 budget, which shows no spending by the end of June 2026. The documents do not link the two."),
    row("Kebbi", "sun-kb", "Reported September 2025", "UNICEF's country representative commended the state for mobilising and releasing over N700 million for food for malnourished children.", "mobilised; released",
        ["released"], "No matching ratio stated", NS,
        "The meeting focused on the fund. The page gives no exact figure beyond over N700 million, and it is not the N761 million that another outlet's headline is reported to give, which we could not read."),
    row("Kebbi", "ne-kb", "7 June 2026", "UNICEF urged timely release of counterpart funding under the fund; the governor said the state was prepared to provide it. No amount given.", "urged; prepared to provide",
        [], "For every dollar invested by the state, UNICEF will provide a matching contribution", "10,500 cartons of therapeutic food supplied across 11 local government areas, stated as UNICEF's supply",
        "The page does not say the cartons were bought through the fund, so no delivery step is marked."),
    row("Kwara", "un-kwara", "2025", "US$100,000 contributed.", "contributed",
        ["released", "matched", "procured", "delivered"], "Matched by UNICEF", "3,964 cartons RUTF in total: a first batch of 1,982 supplied, a second batch of 1,982 stated as to follow",
        "Delivery is marked for the first batch only. The page puts the second batch in the future tense."),
    row("Lagos", "cs-lagos", "August 2025", "N100 million approved.", "approved",
        ["approved"], NS, NS, "The page also calls it a re-approval. UNICEF is named as support for the advocacy, not as a match."),
    row("Nasarawa", "cs-arch", "25 August 2025", "N250 million approval (headline).", "approval",
        ["approved"], NS, NS, "Headline only. The post text read is a placeholder, so no detail is available."),
    row("Nasarawa", "td-nas25", "Reported September 2025", "N250 million approved as counterpart funding to UNICEF, which unlocked the state's participation in the fund.", "already approved",
        ["approved"], "Unlocks UNICEF's match, as worded by CS-SUNN", "RUTF named as the intended purchase; no quantities",
        "Attributed to a CS-SUNN officer, not to the state."),
    row("Nasarawa", "fmino", "29 June 2026", "The governor approved a counterpart matching fund of N500 million during a UNICEF visit.", "approved",
        ["approved"], "Described as a counterpart matching fund; UNICEF's match is not quantified", NS,
        "The page does not name the Child Nutrition Fund. Voice of Nigeria reports the same visit and says the governor approved the release of N500 million as an intervention fund, with half before the end of July."),
    row("Nasarawa", "ar-nas", "Reported November 2026", "N125 million released as a matching grant (CS-SUNN state coordinator); a pledge of N500 million for the fund in 2026 (CS-SUNN steering committee).", "released; pledge",
        ["released", "matched"], "Described as a matching grant", "Nutrition commodities received more than a month earlier; distribution not yet begun, per the same CS-SUNN official",
        "Release date not given. It is not stated whether the N125 million is part of the N500 million or of the earlier N250 million approval."),
    row("Niger", "cs-home", "Undated", "N100 million pledge.", "pledge",
        ["approved"], NS, NS, "Homepage only. A N250 million figure in a 2022 CS-SUNN interview with a Niger officer is for a different programme."),
    row("Plateau", "un-plateau", "2025", "N300 million invested in 2025.", "invested",
        ["released", "matched", "procured", "delivered"], "Matched equally", "Nearly 6,000 cartons SQ-LNS",
        "UNICEF's own story. The cartons are a different product from Gombe's."),
    row("Plateau", "nan-dec", "2023 to 2026", "N1.30 billion, the second largest cumulative release named.", "released (cumulative)",
        ["released"], NS, NS, "A different period from the 2025 figure, so the two are not in conflict."),
    row("Sokoto", "vg-sokoto", "Reported April 2026", "The governor approved the release of N100 million as the state's contribution to the fund (UNICEF field office head).", "approving the release",
        ["approved", "delivered"], NS, "Nutrition commodities officially handed over, funded through the fund; no quantities",
        "The health commissioner says the state remains fully committed to contributing and gives no further amount. Year of the approval is not stated."),
    row("Yobe", "dt-yobe", "2026", "The governor approved N500 million as the state's 2026 counterpart contribution to the fund.", "approved",
        ["approved"], "Expected to be matched by UNICEF under a 50:50 arrangement (state health commissioner)", NS,
        "A reported statement by the health commissioner. The outlet adds that UNICEF has committed a similar amount, about N1 billion in all."),
    row("Yobe", "dt-yobe", "Earlier, year not stated", "The state and UNICEF each contributed $100,000 under the fund's matching grant.", "contributed",
        ["released", "matched", "procured", "delivered"], "Matched by UNICEF, $100,000 each", "3,256 cartons of nutrition commodities procured through the fund and handed over (state primary health care board)",
        "The same article cites UNICEF data on more than 40,000 children treated but does not tie that count to the fund's commodities, so the reached step is not marked."),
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
    dict(id="c3", title="Katsina: six figures that measure different things",
         items=["N400 million procured in 2024 (N200 million each).", "N504 million fully cash-backed, 2023 to 2024.",
                "N1.45 billion cumulative release, 2023 to 2026.", "N1 billion committed in a December 2026 report (N500 million each).",
                "N500 million counterpart approved for release, reported August 2026.", "N1.2 billion pledged for the 2027 budget with a UNICEF match."],
         reading="They cover different periods and different steps. None states how it relates to the others."),
    dict(id="c7", title="Katsina ANRiN counterpart: N700 million released, or N3 million spent?",
         items=["June 2026, the governor as reported: N700 million released as counterpart for the World Bank nutrition project.",
                "2025 approved budget: N700 million for the project.",
                "Second quarter 2026 implementation report: N750 million budgeted, N3 million spent to the end of June."],
         reading="The release may belong to 2025, which the documents do not show. It is a different fund from the Child Nutrition Fund, and it shows how easily counterpart figures can be mixed."),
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

def line(state, sid, document, name, amount, asWorded, note):
    return dict(state=state, sourceId=sid, document=document, line=name, amount=amount, asWorded=asWorded, note=note)

# Lines from government documents. None of them carries the fund's name unless the line says so.
BUDGET_LINES = [
    line("Kebbi", "kb-q3", "Quarter 3 2025 implementation report, capital by project",
         "Provision to improve health activities with Partners (UNICEF, WHO Etc.), Primary Health Care Development Agency",
         "Budget N700,000,000; actual year to date N100,000,000 (14.3 percent of the line)", "budget and actual",
         "The nearest line to UNICEF cooperation. It does not name the fund or say what the N100 million paid for."),
    line("Kebbi", "kb-q3", "Quarter 3 2025 implementation report, capital by project",
         "Provision for nutrition intervention programme, Primary Health Care Development Agency",
         "Budget N250,000,000; actual year to date nil (0.0 percent)", "budget and actual",
         "Nothing was recorded as spent by the end of the third quarter. The line does not name the fund."),
    line("Kebbi", "kb-q3", "Quarter 3 2025 implementation report, capital by project",
         "Provision for training on Nutrition Intervention Programme and Health Promotion, Ministry of Health",
         "Budget N400,000,000; actual year to date nil (0.0 percent)", "budget and actual",
         "Training, not commodities. Included because it carries the word nutrition."),
    line("Kebbi", "kb-q3", "Quarter 3 2025 implementation report, capital by project",
         "Provision for the implementation of Nutrition Programmes by the State Committee on Foods and Nutrition, Ministry of Budget and Economic Planning",
         "Budget N50,000,000; actual year to date nil (0.0 percent)", "budget and actual",
         "A state committee line for infant feeding, gardening and monitoring. Not the fund."),
    line("Kebbi", "kb-24", "2024 approved budget, health programme 040306",
         "Nutrition, with project line Provision for Nutrition Intervention Programme and Health Promotion",
         "Approved N64,420,000", "approved",
         "The only nutrition line in the 2024 health programme. It does not name the fund."),
    line("Kebbi", "kb-24", "2024 approved budget, revenue estimates, aids and grants",
         "United Nations Children's Fund (UNICEF)",
         "Estimate N681,884,593", "estimate",
         "A revenue estimate from UNICEF to the state, shown as a multilateral grant. It is not a state payment into the fund."),
    line("Katsina", "gov-kt-apr", "State government press release",
         "Counterpart fund for the World Bank nutrition project ANRiN 2.0",
         "N700 million", "approved",
         "A different counterpart fund from the Child Nutrition Fund. The release does not name the fund or give a year. The ThisDay report of 27 June 2026 quotes the governor saying N700 million was released for this project, and writes its name as ARIN Project 2.0."),
    line("Katsina", "td-kt-jun", "Press report of the governor's statements",
         "State Nutrition Programme and State Committee on Nutrition",
         "N1.7 billion", "committed",
         "A broader figure than the fund. The report does not say how much of it, if any, is the fund's counterpart."),
    line("Katsina", "nan-kt", "Press report of an advocacy group's reading of the 2027 proposal",
         "Nutrition funding in the proposed 2027 budget",
         "N500 million to N1.2 billion (proposed)", "proposed",
         "The statement is attributed to the advocacy group, not to a budget document. The state's own release on the 2027 proposal (N828.6 billion) gives sector shares and no nutrition line, and says details go to the House of Assembly. The Assembly later approved a 2027 total of N828.58 billion (ThisDay, 1 October 2026), and the one report we could read on it gives no nutrition line, so the pledge is unconfirmed."),
    line("Katsina", "kt-25", "2025 approved budget, capital, State Primary Health Care Agency",
         "NUT.IMAM.5.2: Procurement of RUTF",
         "2024 revised N300,000,000; 2024 performance January to October N300,000,000; 2025 approved N500,000,000", "budget and performance",
         "The state budgets a RUTF procurement line every year. The line does not name the fund or UNICEF."),
    line("Katsina", "kt-aud", "Auditor General's report, primary health care projects",
         "NUT.IMAM.5.2: Procurement of Ready-to-Use Therapeutic Food (RUTF)",
         "2025 approved N500,000,000; revised N500,000,000; performance January to October N500,000,000; 2026 approved N500,000,000", "budget and performance",
         "The audited table shows the 2025 line fully performed by October. It does not say who was paid or whether the money went to UNICEF, so it is not shown as a release to the fund."),
    line("Katsina", "kt-q2-26", "Second quarter 2026 implementation report, capital by project, State Primary Health Care Agency",
         "NUT.IMAM.5.2: Procurement of Ready-to-Use Therapeutic Food (RUTF)",
         "Budget N500,000,000; actual year to date nil (0.0 percent); the first quarter report also shows nil", "budget and actual",
         "The amount equals the N500 million counterpart that the Executive Council approved, reported in September 2026. The documents do not link the two, and no spending is recorded on the line to the end of June 2026."),
    line("Katsina", "kt-q2-26", "Second quarter 2026 implementation report, capital by project, Ministry of Health",
         "Accelerating Nutrition Results in Nigeria (ANRiN), state counterpart",
         "Budget N750,000,000; actual year to date N3,000,000 (0.4 percent)", "budget and actual",
         "The 2025 approved budget shows N700,000,000 for the same project. The governor was reported in June 2026 as saying N700 million had been released for it. The documents do not say which year that release belongs to."),
    line("Katsina", "kt-25", "2025 approved budget, capital receipts, foreign aid",
         "UNICEF Nutrition Intervention Program (Policy Coordination)",
         "2025 approved N50,000,000", "approved",
         "A UNICEF-funded nutrition programme line in the state's own estimates. It is not a state payment into the fund."),
    line("Kebbi", "kb-25", "2025 approved budget, health programme 040306",
         "Nutrition",
         "2025 approved N650,000,000", "approved",
         "Up from N100 million in the prior-year column. It does not name the fund. The Quarter 2, Quarter 3 and 2026 Quarter 1 reports show no spending on the named nutrition project lines, and the Quarter 1 2026 project tables hold no nutrition line."),
    line("Kebbi", "kb-26", "2026 draft budget, capital, health",
         "Provision for Nutrition Intervention Programme/Health Promotion and Social Determinants",
         "2026 draft N500,000,000, against N400,000,000 in 2025", "proposed",
         "A draft line, not the enacted budget. It does not name the fund."),
    line("Kebbi", "kb-26", "2026 draft budget, capital, Primary Health Care Development Agency",
         "Provision for nutrition intervention programme",
         "2026 draft N300,000,000, against N250,000,000 in 2025", "proposed",
         "A draft line, not the enacted budget. The 2025 amount is the line the third quarter report shows unspent."),
    line("Kebbi", "kb-26", "2026 draft budget, capital, Primary Health Care Development Agency",
         "Provision to improve health activities with Partners (UNICEF, WHO Etc.)",
         "2026 draft N350,000,000, against N700,000,000 in 2025 with N100,000,000 spent", "proposed",
         "The 2026 amount matches the first quarter 2026 implementation report. It names UNICEF as one partner among others and does not name the fund."),
    line("Kebbi", "kb-25", "2025 approved budget, revenue, capital foreign aid",
         "UNICEF Aid for General Support to the State",
         "2025 approved N5,806,579,183; prior-year columns N2,800,000,000", "estimate",
         "A revenue estimate for UNICEF aid to the state as a whole. Nothing ties it to the fund."),
]

# What the government documents add to the public statements by CS-SUNN and UNICEF.
INSIGHTS = [
    dict(title="Counterpart funds are not one thing",
         body="Katsina's own government names a N700 million counterpart fund for a World Bank nutrition project, and separately a N500 million counterpart for the Child Nutrition Fund. A national total of counterpart funds could include or exclude either. No source says which."),
    dict(title="The fund is not visible by name in any budget document we read",
         body="None of the Kebbi documents (2024 and 2025 approved budgets, and the 2025 second and third quarter and 2026 first quarter reports) or the Katsina documents (2025 approved budget and the 2026 first and second quarter reports) has a line called the Child Nutrition Fund. Nutrition lines exist under other names. In Kebbi, three named 2025 nutrition lines show no spending by the end of the third quarter. This does not show that either state failed to pay the fund. It shows that an appropriation cannot be traced to a release or a match from the budget documents alone. Press items mention Kebbi amounts that we could not read, and they are not used."),
    dict(title="Katsina budgets a RUTF line every year, and the 2026 line was unspent at mid-year",
         body="The state's capital tables show a RUTF procurement line of N300 million in 2024 (fully performed from January to October), and N500 million in 2025, which the Auditor General's report shows fully performed by October 2025. The 2026 line is again N500 million and shows no spending in the first two quarters. In September 2026 the press reported the Executive Council approving N500 million as counterpart funding for nutrition commodities. The amounts match. The documents do not say that the line and the counterpart are the same money, and the approval after mid-year is consistent with a release still to come."),
    dict(title="Katsina can be followed from 2023 to 2027, and the steps still do not join",
         body="The pages give a N200 million release approved in December 2023, N200 million from the state and N200 million from UNICEF in 2024, N504 million described as cash-backed for 2023 to 2024, N1.45 billion cumulative for 2023 to 2026, an approved release of N500 million in 2026 (reported twice, in August and September), and a pledge to include N1.2 billion in the 2027 budget with a UNICEF match. Nothing states how these relate, and the 2027 line was not seen in an enacted budget."),
    dict(title="The federal budget analysis shows no line for the fund either",
         body="BudgIT's analysis of the 2026 approved federal budget, searched for nutrition, malnutrition, RUTF and therapeutic food, names only the School Nutrition Feeding programme at N42 billion. That is a different programme. The analysis is not the appropriation schedule, so this does not show that no federal line exists."),
    dict(title="The federal statement names instruments and a gap, not a line for the fund",
         body="The Nutrition 774 board of 17 June 2026 asked the Federal Ministry of Finance to activate the Presidential Nutrition Intervention Fund and a ring-fenced sugar-sweetened beverage levy, and put the financing gap at N500 billion. The Vice President said that funds appropriated for nutrition and never released do not feed children. The statement does not name the Child Nutrition Fund or the federal N1.2 billion."),
    dict(title="Dollar figures cannot be joined to the naira totals",
         body="Evidence Action says the Nigerian government, with the World Bank and the fund, committed $30 million to procure supplements, with no year, quantity or document. The UNICEF 2025 annual report says US$2.9 million was mobilised across 14 states in 2025, above a US$2.5 million target. That is a single-year figure with no state list, while the CS-SUNN naira totals run across 2023 to 2026. The two cannot be reconciled from the pages, and the report does not convert between them."),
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
    "The budget code or line under which each state books its counterpart, so that appropriation, release and UNICEF match can be traced in the state's own budget reports.",
    "Whether the national totals include counterpart funds for other programmes, such as the World Bank ANRiN project, and whether the federal N1.2 billion sits in a 2026 or 2027 federal appropriation.",
]

NOT_READ = [
    "Kano: several press pages (three in an earlier round, and Tribune and The Guardian in a later one) could not be read in full in this review. The Kano figures rest on one CS-SUNN statement, repeated by one outlet.",
    "The Gazette headline on a Kebbi N761 million approval (a cookie wall stopped the page). Its amount is not used; The Sun's report of the same visit gives only 'over N700 million'.",
    "A BusinessDay report on Yobe (June 2026) was readable only as a short description, so its figures are not used.",
    "The open.unicef.org copy of the UNICEF 2025 annual report (HTTP 403). The copy on unicef.org was read instead.",
    "Eight press pages on allAfrica, Leadership, Vanguard and The Guardian could not be read in full in this review. Their figures are not used.",
    "Two pages on the Katsina 2027 budget signing (Premium Times and the state government site) could not be read in full in this review, so the signing date and any nutrition line in the enacted 2027 budget are unconfirmed.",
    "The Kebbi fourth quarter 2025 report (the published address returns not found).",
    "Budget documents for every state other than Kebbi and Katsina (no Kano 2026 budget document turned up, and a Jigawa budget file on a non-standard port could not be reached from here), the text of the enacted Katsina 2027 budget (the state's documents page is a browser check and could not be read in full in this review), and the federal 2026 appropriation schedule itself, which is not published on a page we could reach. BudgIT's analysis of the approved budget was read and shows no line for the fund or for therapeutic food.",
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
    blob = json.dumps([LADDER, SOURCES, NATIONAL, STATE_ROWS, CONFLICTS, REQUESTS, NOT_READ, BUDGET_LINES, INSIGHTS], ensure_ascii=False)
    assert not any(b in blob for b in banned), "dash found in data"
    for b in BUDGET_LINES:
        assert b["sourceId"] in {s["id"] for s in SOURCES}, b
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
    out += "export type Conflict = { id: string; title: string; items: string[]; reading: string };\n"
    out += "export type BudgetLine = { state: string; sourceId: string; document: string; line: string; amount: string; asWorded: string; note: string };\n"
    out += "export type Insight = { title: string; body: string };\n\n"
    out += f'export const REPORT_DATE = {json.dumps(REPORT_DATE)};\n\n'
    out += ts("LADDER", "LadderStep[]", LADDER)
    out += ts("SOURCES", "CnfSource[]", SOURCES)
    out += ts("NATIONAL", "NationalStatement[]", NATIONAL)
    out += ts("STATE_ROWS", "StateRow[]", STATE_ROWS)
    out += ts("CONFLICTS", "Conflict[]", CONFLICTS)
    out += ts("BUDGET_LINES", "BudgetLine[]", BUDGET_LINES)
    out += ts("INSIGHTS", "Insight[]", INSIGHTS)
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
    with CSV_BUDGET.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["state", "document", "line_as_named", "amount_as_stated", "status_as_worded", "note", "source_title", "source_publisher", "source_date", "source_url"])
        for b in BUDGET_LINES:
            s = src[b["sourceId"]]
            w.writerow([b["state"], b["document"], b["line"], b["amount"], b["asWorded"], b["note"], s["title"], s["publisher"], s["date"], s["url"]])
    print(json.dumps({k: v for k, v in d.items() if k != "topStep"}, indent=1))
    print(d["topStep"])


if __name__ == "__main__":
    main()
