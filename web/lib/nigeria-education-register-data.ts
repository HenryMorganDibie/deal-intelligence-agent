/**
 * Nigeria education evidence register, read 21 December 2026.
 * Three separate registers (companies, financing transactions, expansion signals). A company profile, a financing
 * and an expansion signal are different data points and are never summed together. Every row links to a page that
 * was read in full on the read date. Nothing here was created to reach a target count.
 */
export const EDU_READ_DATE = "21 December 2026";

export type Grade = "Direct" | "Listed";
export type SourceKind = "Press" | "Roundup" | "Company or organiser" | "Reference" | "Sponsored";

export type EduCompany = {
  name: string;
  segment: string;
  base: string;
  evidence: string;
  what: string;
  source: string;
  publisher: string;
  kind: SourceKind;
  grade: Grade;
  operator?: string;
};

const nm = "https://nairametrics.com/2025/05/29/meet-owners-and-promoters-of-the-most-expensive-private-secondary-schools-in-lagos/";
const tx = "https://technext24.com/2025/07/17/top-10-edtech-startups-nigerian-diaspora/";
const tx2 = "https://technext24.com/2025/11/06/top-5-nigerian-edtech-platforms-2025/";
const tp = "https://techpoint.africa/insight/edtech-startups-childrens-day/";

export const EDU_COMPANIES: EduCompany[] = [
  { name: "Afrilearn", segment: "Edtech, consumer learning", base: "Delaware, USA (per source)", evidence: "Works with Nigerian state governments to align lessons with school curricula.", what: "Offline-capable animated lessons and gamified quizzes.", source: tx, publisher: "Technext24", kind: "Roundup", grade: "Direct" },
  { name: "AltSchool Africa", segment: "Edtech, skills and bootcamps", base: "Not stated (described as Nigerian)", evidence: "Described as a Nigerian company; base not stated. N10,000 application fee (about $20); most entries came from Nigeria, Ghana, Uganda, Kenya and Botswana, in that order (2022 article).", what: "Online school for software engineering, data and business skills.", source: "https://techcrunch.com/2022/02/01/nigerias-altschool-raises-1m-pre-seed-to-build-an-alternative-school-for-africans", publisher: "TechCrunch", kind: "Press", grade: "Direct" },
  { name: "Atlantic Hall", segment: "Private school operator", base: "Ikeja, Lagos", evidence: "Lagos private secondary school run by a non-profit educational trust council.", what: "Private secondary school.", source: nm, publisher: "Nairametrics", kind: "Press", grade: "Direct" },
  { name: "Babcock University", segment: "Tertiary provider", base: "Ilishan-Remo, Ogun State", evidence: "Located in Ogun State, owned by the Seventh-day Adventist Church.", what: "Private university.", source: "https://en.wikipedia.org/wiki/Babcock_University", publisher: "Wikipedia", kind: "Reference", grade: "Direct" },
  { name: "BlueBic", segment: "Edtech, school management", base: "Nigeria", evidence: "Reports 190 plus partner schools across Lagos, Abuja, Delta, Edo, Ogun and Rivers.", what: "School management platform.", source: "https://techparley.com/how-nigerian-edtech-startup-bluebic-scales-to-190-schools-without-venture-capital/", publisher: "Techparley Africa", kind: "Press", grade: "Direct" },
  { name: "Bridge International Academies", segment: "Private school operator", base: "Nairobi, Kenya", evidence: "Opened its first Nigerian schools in 2015; worked in Lagos, Osun, Borno and Edo (2019 interview).", what: "Low-cost primary schools and public school support.", source: "https://www.educationnext.org/?p=49710161", publisher: "Education Next", kind: "Press", grade: "Direct" },
  { name: "Charterhouse Lagos (Huntington Education Group)", segment: "Private school operator", base: "Lagos", evidence: "Listed as launched in 2023 and owned by Huntington Education Group.", what: "British curriculum private school.", source: nm, publisher: "Nairametrics", kind: "Press", grade: "Direct" },
  { name: "Codar", segment: "Training provider, AI and digital skills", base: "Nigeria", evidence: "Lagos-based per the funding article (see financing register).", what: "AI and digital skills courses.", source: "https://nook.africa/article/nigerias-codar-raises-15m-to-scale-ai-and-digital-skills-training-351", publisher: "nook", kind: "Roundup", grade: "Direct" },
  { name: "Corona Schools", segment: "Private school operator", base: "Lagos", evidence: "Corona Day Secondary School, Lekki, under a non-profit trust council.", what: "Established Lagos school group.", source: nm, publisher: "Nairametrics", kind: "Press", grade: "Direct" },
  { name: "Covenant University", segment: "Tertiary provider", base: "Ota, Ogun State", evidence: "Opened 2002 in Canaanland, Ota, established by Living Faith Church Worldwide.", what: "Private university.", source: "https://en.wikipedia.org/wiki/Covenant_University", publisher: "Wikipedia", kind: "Reference", grade: "Direct" },
  { name: "Decagon", segment: "Edtech, skills and bootcamps with student finance", base: "Nigeria (per headline)", evidence: "Headlined as Nigeria's Decagon; $25M student-loan facility with Sterling Bank and the CBN (2021 article).", what: "Six-month software engineering programme with income share and loan financing.", source: "https://techcrunch.com/?p=2186516", publisher: "TechCrunch", kind: "Press", grade: "Direct" },
  { name: "Dexude", segment: "Training provider", base: "London, UK", evidence: "Partners with NGOs and tech hubs across Nigeria and Ghana; over 8,000 learners trained.", what: "STEM and digital skills training.", source: tx, publisher: "Technext24", kind: "Roundup", grade: "Direct" },
  { name: "Edubanc", segment: "Education finance, student finance", base: "Not stated", evidence: "A manager quoted as funding students from across Nigeria and beyond, through a Pay4Me partnership.", what: "Student financing for study abroad costs.", source: "https://www.thisdaylive.com/2025/07/03/pay4me-edubanc-partner-to-expand-education-financing-student-loans-for-international-students", publisher: "ThisDay", kind: "Press", grade: "Direct" },
  { name: "Educare", segment: "Edtech, school management", base: "Atlanta, USA (per source)", evidence: "Operates in over 100 Nigerian schools.", what: "School performance and administration tools.", source: tx, publisher: "Technext24", kind: "Roundup", grade: "Direct" },
  { name: "EduPali (FastaMoni)", segment: "Education finance, school fees", base: "Nigeria", evidence: "FastaMoni is a CBN-regulated Nigerian fintech; EduPali had onboarded over 100 schools by mid-2023.", what: "School fee instalment plans.", source: "https://techloy.com/edupali-lets-you-make-school-fee-payments-with-ease", publisher: "Techloy", kind: "Press", grade: "Direct" },
  { name: "Edves", segment: "Edtech, school management", base: "Nigeria", evidence: "Described as a Nigerian edtech. The 2021 article says almost 800 schools across Nigeria, Ghana and Zimbabwe; an investor quote says nearly 800 in Nigeria alone.", what: "School portal for administration, attendance and fees.", source: "https://nairametrics.com/2021/09/30/deal-nigerian-edtech-startup-edves-raises-575000-seed-funding/", publisher: "Nairametrics", kind: "Press", grade: "Direct" },
  { name: "Evans Brothers (Nigeria Publishers)", segment: "Publisher and content", base: "Ibadan (inferred)", evidence: "Set up as a Nigerian firm in December 1966. Ibadan comes from the page category and a photo caption, not from a stated place of incorporation.", what: "Educational textbooks.", source: "https://en.wikipedia.org/wiki/Evans_Brothers_(Nigeria_Publishers)_Limited", publisher: "Wikipedia", kind: "Reference", grade: "Direct" },
  { name: "Grange School", segment: "Private school operator", base: "Ikeja, Lagos", evidence: "Governed by a members association through Grange Education Limited, not for profit.", what: "Private school.", source: nm, publisher: "Nairametrics", kind: "Press", grade: "Direct" },
  { name: "Greensprings School", segment: "Private school operator", base: "Lagos", evidence: "Anthony, Lekki and Ikoyi campuses in Lagos.", what: "British international school with IB sixth form.", source: "https://en.wikipedia.org/wiki/Greensprings_School", publisher: "Wikipedia", kind: "Reference", grade: "Direct" },
  { name: "Lagos Business School (Pan-Atlantic University)", segment: "Tertiary provider", base: "Lagos", evidence: "Own site lists the campus on the Lekki-Epe Expressway.", what: "Graduate business school.", source: "https://www.lbs.edu.ng/about-lbs/", publisher: "Lagos Business School", kind: "Company or organiser", grade: "Direct" },
  { name: "Learn Africa Plc", segment: "Publisher and content", base: "Nigeria", evidence: "Established in 1961 as Longman Nigeria, listed on the Nigerian Stock Exchange in 1996 (2018 article).", what: "Educational publishing and teacher training.", source: "https://nairametrics.com/2018/07/09/corporation-information-about-learn-africa-plc", publisher: "Nairametrics", kind: "Press", grade: "Direct" },
  { name: "Lycee Francais Louis Pasteur de Lagos", segment: "Private school operator", base: "Lagos", evidence: "Listed as owned by the non-profit Association Francaise du Nigeria.", what: "French curriculum international school.", source: nm, publisher: "Nairametrics", kind: "Press", grade: "Direct" },
  { name: "Meadow Hall School", segment: "Private school operator", base: "Lagos", evidence: "Owned by Dr. Kehinde Nwani.", what: "Private school.", source: nm, publisher: "Nairametrics", kind: "Press", grade: "Direct" },
  { name: "Miva Open University (uLesson Group)", segment: "Tertiary provider, online", base: "Lagos", evidence: "NUC accreditation reported for 12 programmes (see expansion register).", what: "Online university.", source: "https://businessday.ng/life/article/miva-open-university-gains-nuc-accreditation-for-12-degree-programmes/", publisher: "BusinessDay", kind: "Press", grade: "Direct" },
  { name: "Pass.ng", segment: "Edtech, exam prep", base: "Not stated", evidence: "Began with WAEC and JAMB candidates; later added the N-Power programme and a UNILAG diploma programme (2021 article).", what: "Mock tests for Nigerian exams.", source: tp, publisher: "Techpoint Africa", kind: "Roundup", grade: "Direct" },
  { name: "PrepClass", segment: "Edtech, tutoring marketplace", base: "Not stated", evidence: "Founded to address a teacher shortage in Nigeria.", what: "Connects learners and tutors.", source: tp, publisher: "Techpoint Africa", kind: "Roundup", grade: "Direct" },
  { name: "Schoola", segment: "Edtech, K12", base: "Not stated", evidence: "Operates in over 300 schools in Nigeria, including Lagos and Abuja.", what: "Gamified learning and AI lesson-plan tools.", source: tx2, publisher: "Technext24", kind: "Roundup", grade: "Direct" },
  { name: "SchoolTry", segment: "Edtech, school and university management", base: "Sweden per Dealroom; operates in Nigeria", evidence: "Signed an MoU with Fountain University, Osogbo. The company blog does not describe the company as Nigerian; Dealroom (July 2026) says it is headquartered in Sweden with operations in Nigeria and Kenya.", what: "School and university management software.", source: "https://blog.schooltry.com/2026/02/24/2025-at-schooltry-impact-milestones-and-partnerships/", publisher: "SchoolTry blog", kind: "Company or organiser", grade: "Listed" },
  { name: "Semicolon Africa", segment: "Edtech, skills and bootcamps", base: "Nigeria", evidence: "Described as Nigeria-based; a $1.2M seed round is reported in an October 2022 article that cites a November 2021 report, so the round was probably in 2021.", what: "Software engineer training.", source: "https://techcrunch.com/2022/10/23/africas-tech-talent-accelerators-attract-students-vc-funding-as-big-tech-comes-calling/", publisher: "TechCrunch", kind: "Press", grade: "Direct" },
  { name: "TecTerminal", segment: "Edtech, ICT training and hardware", base: "Nigeria", evidence: "Launched an ICT upgrade programme starting with Gordon's School.", what: "School ICT labs, laptops and teacher training.", source: "https://boldscholarnews.com/edtech-firm-launches-ict-upgrade-initiative", publisher: "Boldscholar News", kind: "Press", grade: "Direct" },
  { name: "Teesas", segment: "Edtech, exam prep", base: "Not stated", evidence: "Offers SSCE and UTME preparation; operating location not explicit.", what: "Online and physical learning.", source: tx2, publisher: "Technext24", kind: "Roundup", grade: "Listed" },
  { name: "Tespire", segment: "Edtech, school management", base: "Abuja", evidence: "Abuja-based, planning expansion across northern Nigeria.", what: "Tablet systems for underserved schools.", source: "https://www.thisdaylive.com/2026/01/21/tespire-begins-seed-round-after-securing-mastercard-foundation-edtech-fellowship-support", publisher: "ThisDay", kind: "Press", grade: "Direct" },
  { name: "TermFund", segment: "Education finance, school fees", base: "Abuja", evidence: "Abuja-based, pays Nigerian schools directly (sponsored article).", what: "School fee financing repaid monthly.", source: "https://techpoint.africa/?p=350210", publisher: "Techpoint Africa", kind: "Sponsored", grade: "Direct" },
  { name: "Tuteria", segment: "Edtech, tutoring marketplace", base: "London (founding, per source)", evidence: "Appears under a Nigeria headline and in a list of Nigerian startups; the text says it was founded in London and names no Nigerian location.", what: "Marketplace for vetted tutors.", source: tx, publisher: "Technext24", kind: "Roundup", grade: "Listed" },
  { name: "uLesson", segment: "Edtech, consumer learning", base: "Abuja (per TechCrunch, Dec 2021)", evidence: "Serves African secondary students with a Nigerian founder. The roundup states no base; TechCrunch (December 2021) calls it Abuja-based.", what: "Video lessons and quizzes.", source: tp, publisher: "Techpoint Africa", kind: "Roundup", grade: "Direct" },
  { name: "University Press plc", segment: "Publisher and content", base: "Ibadan", evidence: "Head office in Ibadan, four Lagos depots; books aimed at final-exam preparation (WAEC, NECO, JAMB).", what: "Textbooks and exam prep books.", source: "https://en.wikipedia.org/wiki/University_Press_plc", publisher: "Wikipedia", kind: "Reference", grade: "Direct" },
];

/** Candidates the research found but this register does not list as companies, and why. */
export const EDU_COMPANIES_SET_ASIDE: string[] = [
  "Edukoya: a search result reports it shut down in February 2025; not read in full, so status is unverified.",
  "Gradely, Klas, Utiva: the sources read name no Nigerian operations.",
  "SchoolTry's reported angel round and Talent Nation's pre-seed: the funding pages refused automated access, so they are leads for a manual check, not records.",
];

export type EduFinancing = {
  company: string;
  date: string;
  type: "Equity (seed, per outlet)" | "Equity (angel round)" | "Raise, type not stated" | "Grant" | "PPP housing finance";
  reported: string;
  countedM: number;
  investors: string;
  status: string;
  funds: string;
  source: string;
  publisher: string;
  second: string | null;
  grade: "Two sources" | "One source" | "Weak";
  note: string;
};

export const EDU_FINANCINGS: EduFinancing[] = [
  { company: "Tuteria", date: "30 Jan 2026", type: "Raise, type not stated", reported: "$2.6M venture round", countedM: 0, investors: "Enza Capital, Chui Ventures", status: "Announced", funds: "Marketplace scale, tutor verification, lesson bookings.", source: "https://www.startuplist.africa/funding/tuteria-venture-2-6m-usd-872801b", publisher: "StartupList Africa", second: "https://nairametrics.com/2026/05/25/top-10-best-funded-nigerian-startups-in-2026-so-far/", grade: "Two sources", note: "Amount and investors match across two sources, but neither states a Nigerian location and the company was founded in London, so it is not counted. No primary release found." },
  { company: "Codar", date: "30 Jul 2026", type: "Equity (seed, per outlet)", reported: "$1.5M; the stage is not formally disclosed", countedM: 1.5, investors: "Not named", status: "Closed", funds: "New AI courses, more African markets, employer links.", source: "https://nook.africa/article/nigerias-codar-raises-15m-to-scale-ai-and-digital-skills-training-351", publisher: "nook", second: "https://african-startups.com/news/funding/meet-the-african-startups-that-raised-funding-in-july-2026/", grade: "Two sources", note: "Lagos-based. Investors undisclosed, and the seed label is an outlet's inference, not a disclosed fact." },
  { company: "Bildup AI", date: "17 Dec 2025", type: "Equity (angel round)", reported: "$400,000, oversubscribed", countedM: 0.4, investors: "Undisclosed angel investors", status: "Announced as closed", funds: "Operations, team growth and in-person AI learning centres in Abuja and Lagos.", source: "https://techpoint.africa/?p=346834", publisher: "Techpoint Africa (brand press)", second: null, grade: "One source", note: "Described as a Nigerian AI learning platform. The only page read is company-supplied brand press; a TechCabal article dated 6 January 2026 refused access and was not read. No investor is named." },
  { company: "National Student Housing Programme (Student Housing Company Limited and Africa Plus Partners Nigeria Limited)", date: "3 Dec 2026 (commissioned)", type: "PPP housing finance", reported: "No amount given; one source says private developers fund 75% and TETFund 25%", countedM: 0, investors: "Family Homes Funds Limited (long-term financing), TETFund, private capital raised by Africa Plus Partners Nigeria", status: "Completed: 3,200 beds commissioned at two campuses in Akwa Ibom and Delta States", funds: "Student hostels on public campuses under a 38,400-bed national programme.", source: "https://nairametrics.com/2026/12/04/fg-africa-plus-partners-and-fhfl-commission-3200-bed-student-hostels-in-akwa-ibom-delta/", publisher: "Nairametrics", second: "https://authorityngr.com/2026/12/03/tetfund-backed-1600-bed-hostel-targets-nigerias-over-1m-student-accommodation-deficit/", grade: "Two sources", note: "Not counted: neither source gives a loan amount, lender split or tenor, and the 75 and 25 percent split comes from one article. Family Homes Funds is government-linked, so this is public-private, not purely private." },
  { company: "Mastercard Foundation EdTech Fellowship, cohort 4 (12 Nigerian startups)", date: "4 Aug 2026", type: "Grant", reported: "Up to $100,000 per startup, equity-free", countedM: 0, investors: "Mastercard Foundation, CcHUB", status: "Announced", funds: "Startups serving learners with disabilities, rural, displaced, girls and young women.", source: "https://businessday.ng/bd-weekender/article/mastercard-foundation-edtech-fellowship-backs-12-early-stage-nigerian-startups-advancing-inclusive-education-through-innovation-evidence/", publisher: "BusinessDay", second: null, grade: "One source", note: "A ceiling per startup, not an amount received; not counted." },
  { company: "VARLC Project, Ntapi Inc., Neuronest (Women and Career EdTech Fellowship 2025)", date: "14 Nov 2025", type: "Grant", reported: "N7 million stated in total; itemised as N4.5M (VARLC Project), N2.25M (Ntapi Inc.) and N750,000 (Neuronest), which sum to N7.5M", countedM: 0, investors: "Women and Career EdTech Fellowship", status: "Closed", funds: "Seed funding for winning startups.", source: "https://womenncareer.com/uncategorized/startups-shine-edtech-fellowship-2025/", publisher: "Women and Career (organiser)", second: null, grade: "Weak", note: "Organiser is the only source read. The page contradicts itself: the stated total is N7M but its own itemised amounts sum to N7.5M. Not converted or counted." },
];

export const EDU_FINANCINGS_SET_ASIDE: string[] = [
  "ChipMango ($1.9M, led by Atlantica Ventures, 1 to 3 September 2026): amount, lead and date confirmed by three pages, but the company is a semiconductor and chip-design business with a training arm, and its press release says it is based in Delaware. Not an education company and not Nigerian-based.",
  "JADA ($1M): the raise was reported by Daba Finance on 20 November 2024, before the window opens. A December 2025 BusinessDay roundup repeated it. No round type or investors in any page read.",
  "SchoolTry (more than $1M in angel funding, Dealroom, 16 July 2026): cumulative angel money over about three years, not a new round, and Dealroom says it is headquartered in Sweden with operations in Nigeria and Kenya.",
  "Payskul (school-fee finance): only two data aggregators list a 2025 round, and they conflict on type (seed or pre-seed) and amount (undisclosed or $1.0M). No original announcement was found.",
  "uLesson ($15M Series B, 9 December 2021): predates the window.",
  "Old Mutual Private Equity's majority purchase of Honoris United Universities from Actis (4 September 2025): terms undisclosed, the target is a multi-country group, and its Nigerian link is only the Nile University of Nigeria listing. The company release says subject to approvals and a trade page says completed, so the sources conflict.",
  "10Alytics Business's acquisition of Nebiant Analytics (BusinessDay, 28 October 2025): price undisclosed, and the one page read states neither company's base. The Guardian Nigeria report refused access.",
  "No qualifying DFI investment or debt facility to a named Nigerian education operator turned up in these searches; that is a search result, not proof that none exists.",
  "Government student loans (NELFUND), the $225M national EdTech strategy and bank education-loan products: not company financing.",
  "Guarantees and partnerships with no named company recipient (for example lender school-fee products).",
  "Funding pages that refused automated access: not read, so not used.",
];

export type EduSignal = {
  org: string;
  type: "Technology" | "Partnership" | "Geographic" | "Programme" | "Licence";
  date: string;
  what: string;
  counterparty: string;
  where: string;
  source: string;
  publisher: string;
  kind: SourceKind;
  note: string;
};

export const EDU_SIGNALS: EduSignal[] = [
  { org: "Astria Learning", type: "Technology", date: "14 May 2026", what: "Signed an MOU with the University of Ibadan for UI eCampus, an online platform for accredited postgraduate programmes.", counterparty: "University of Ibadan", where: "Ibadan, Oyo", source: "https://natlawreview.com/press-releases/astria-learning-and-university-ibadan-sign-mou-launch-ai-powered-ui-ecampus", publisher: "National Law Review (press release)", kind: "Company or organiser", note: "MOU only. Astria's own Nigerian operations are not shown." },
  { org: "Grooming Centre (with Opportunity International EduFinance)", type: "Partnership", date: "10 Jul 2026", what: "Started a partnership with a four-day training on school lending, covering cash-flow analysis and credit risk, to build education finance for affordable schools.", counterparty: "Opportunity International EduFinance", where: "Nigeria", source: "https://edufinance.org/latest/blog/2026/building-readiness-for-education-finance-in-nigeria", publisher: "Opportunity International EduFinance", kind: "Company or organiser", note: "Published by the partner, not by Grooming Centre. Capacity building only: no facility or lending amount is stated. A weak signal." },
  { org: "American University of Nigeria (Yola)", type: "Programme", date: "30 Jan 2026", what: "Reported new student hostels under construction and medical school plans at an advanced stage, at its 42nd matriculation, plus a TETFund partnership enrolling North-east graduate students.", counterparty: "TETFund", where: "Yola, Adamawa State", source: "https://allafrica.com/stories/202601300321.html", publisher: "allAfrica", kind: "Press", note: "Qualitative: no costs, dates or regulatory approval are given. A weak signal." },
  { org: "NAPPS Lagos", type: "Partnership", date: "13 Jan 2025", what: "Announced an agreement with US-based Digital Learning Network for a digital learning platform, laptops and internet access.", counterparty: "Digital Learning Network", where: "Lagos", source: "https://itweb.africa/content/6GxRKqYQ2dlqb3Wj", publisher: "ITWeb Africa", kind: "Press", note: "A $1 billion value is reported as a party statement and is not verified. NAPPS is an association, not an operator." },
  { org: "BlueBic", type: "Geographic", date: "6 Oct 2026", what: "Reports 190 plus partner schools across six Nigerian states and plans to expand to Ghana, Sierra Leone and The Gambia.", counterparty: "None named", where: "Lagos, Abuja, Delta, Edo, Ogun, Rivers", source: "https://techparley.com/how-nigerian-edtech-startup-bluebic-scales-to-190-schools-without-venture-capital/", publisher: "Techparley Africa", kind: "Press", note: "Company-sourced; foreign expansion is planned, not completed." },
  { org: "SchoolTry", type: "Geographic", date: "Apr 2025 (blog dated 24 Feb 2026)", what: "Entered Cameroon through a partnership with Stalwart University Institute, Douala.", counterparty: "Stalwart University Institute", where: "Douala, Cameroon", source: "https://blog.schooltry.com/2026/02/24/2025-at-schooltry-impact-milestones-and-partnerships/", publisher: "SchoolTry blog", kind: "Company or organiser", note: "Self-published; day not given." },
  { org: "SchoolTry", type: "Partnership", date: "Jan 2025 (blog dated 24 Feb 2026)", what: "Signed an MoU with Fountain University for digital transformation.", counterparty: "Fountain University", where: "Osogbo, Osun", source: "https://blog.schooltry.com/2026/02/24/2025-at-schooltry-impact-milestones-and-partnerships/", publisher: "SchoolTry blog", kind: "Company or organiser", note: "Self-published; day not given." },
  { org: "TecTerminal", type: "Programme", date: "9 Sep 2025", what: "Launched an ICT upgrade programme starting with Gordon's School: lab, laptops, software and teacher training.", counterparty: "Gordon's School", where: "Nigeria (school location not stated)", source: "https://boldscholarnews.com/edtech-firm-launches-ict-upgrade-initiative", publisher: "Boldscholar News", kind: "Press", note: "One school so far; 'nationwide' is the company's framing." },
  { org: "Miva Open University (uLesson Group)", type: "Licence", date: "10 May 2026", what: "NUC granted full accreditation for 12 academic programmes.", counterparty: "National Universities Commission", where: "Nigeria", source: "https://businessday.ng/life/article/miva-open-university-gains-nuc-accreditation-for-12-degree-programmes/", publisher: "BusinessDay", kind: "Press", note: "A second outlet was not readable, so this rests on one." },
  { org: "Miva Open University (uLesson Group)", type: "Programme", date: "26 Feb 2025", what: "NUC approval letter for new Master of Public Health and Master of Information Technology programmes.", counterparty: "National Universities Commission", where: "Nigeria", source: "https://www.thisdaylive.com/2025/03/04/miva-open-university-gets-nuc-approval-for-two-new-masters-programs", publisher: "ThisDay", kind: "Press", note: "Article date taken from the URL; letter date from the text." },
];

export const EDU_SIGNALS_SET_ASIDE: string[] = [
  "Foreign university campus announcements in Lagos and government-to-government agreements: not read in full or no operating company. This includes the Coventry University Lagos campus at Alaro City (partnership with the federal government, admissions pending approvals) and the University of Birmingham plan, whose signing was not confirmed by any page read.",
  "The Wellington College and Rendeavour school at Alaro City: pages refused automated access; a lead for a manual check.",
  "NUC licences for 42 private universities and five open universities (December 2026): the proprietors are not named, so there is no operator to attach the signal to.",
  "A state-government digital learning pilot with a German vendor: no publication date and no Nigerian operating entity shown.",
  "Honoris and Nile University (2020) and Verod and Greensprings (2017): outside the window.",
];

export const EDU_DATABASE_FINDINGS = {
  snapshot: "18 December 2026",
  text: "The Deal Intelligence database held one Nigerian education company financing in its frozen window (Codar). The other education-tagged records it returned were not company transactions: student-loan payouts, a lecture title, a sports recruitment and foreign publishing acquisitions stored with a Nigerian country code. Rules to exclude the first three now run at ingest; the foreign publishing acquisitions are still stored with country NG and are left out of this report by hand.",
};

export const EDU_COUNTED_RAISES = EDU_FINANCINGS.filter((f) => f.countedM > 0).length;
export const EDU_TOTAL_COUNTED_M = EDU_FINANCINGS.reduce((s, f) => s + f.countedM, 0);

const OPERATOR: Record<string, string> = {
  "Atlantic Hall": "Private school, non-profit trust", "Corona Schools": "Private school, non-profit trust",
  "Grange School": "Private school, members association", "Lycee Francais Louis Pasteur de Lagos": "Private school, non-profit association",
  "Charterhouse Lagos (Huntington Education Group)": "Private school, investor-owned", "Meadow Hall School": "Private school, owner-run",
  "Greensprings School": "Private school group", "Bridge International Academies": "Private school operator, investor-backed",
  "Babcock University": "University, church-owned", "Covenant University": "University, church-owned",
  "Lagos Business School (Pan-Atlantic University)": "Business school, university-owned", "Miva Open University (uLesson Group)": "Online university, venture-backed group",
  "Evans Brothers (Nigeria Publishers)": "Publisher", "University Press plc": "Publisher, listed", "Learn Africa Plc": "Publisher, listed",
  "Edubanc": "Education finance", "EduPali (FastaMoni)": "Education finance", "TermFund": "Education finance",
};
export const operatorOf = (c: EduCompany): string => c.operator ?? OPERATOR[c.name] ?? (c.segment.startsWith("Edtech") || c.segment.startsWith("Training") ? "Edtech or training company" : c.segment);
