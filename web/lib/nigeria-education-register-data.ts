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
  { name: "AltSchool Africa", segment: "Edtech, skills and bootcamps", base: "Nigeria", evidence: "Naira application fees, most applicants from Nigeria.", what: "Online school for software engineering, data and business skills.", source: "https://techcrunch.com/2022/02/01/nigerias-altschool-raises-1m-pre-seed-to-build-an-alternative-school-for-africans", publisher: "TechCrunch", kind: "Press", grade: "Direct" },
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
  { name: "EduPali (FastaMoni)", segment: "Education finance, school fees", base: "Nigeria", evidence: "FastaMoni is a CBN-regulated Nigerian fintech; EduPali onboarded over 100 schools.", what: "School fee instalment plans.", source: "https://techloy.com/edupali-lets-you-make-school-fee-payments-with-ease", publisher: "Techloy", kind: "Press", grade: "Direct" },
  { name: "Edves", segment: "Edtech, school management", base: "Nigeria", evidence: "Nigerian edtech with nearly 800 institutions onboard per an investor quote (2021 article).", what: "School portal for administration, attendance and fees.", source: "https://nairametrics.com/2021/09/30/deal-nigerian-edtech-startup-edves-raises-575000-seed-funding/", publisher: "Nairametrics", kind: "Press", grade: "Direct" },
  { name: "Evans Brothers (Nigeria Publishers)", segment: "Publisher and content", base: "Ibadan", evidence: "Set up as a Nigerian firm in December 1966, building in Ibadan.", what: "Educational textbooks.", source: "https://en.wikipedia.org/wiki/Evans_Brothers_(Nigeria_Publishers)_Limited", publisher: "Wikipedia", kind: "Reference", grade: "Direct" },
  { name: "Grange School", segment: "Private school operator", base: "Ikeja, Lagos", evidence: "Governed by a members association through Grange Education Limited, not for profit.", what: "Private school.", source: nm, publisher: "Nairametrics", kind: "Press", grade: "Direct" },
  { name: "Greensprings School", segment: "Private school operator", base: "Lagos", evidence: "Anthony, Lekki and Ikoyi campuses in Lagos.", what: "British international school with IB sixth form.", source: "https://en.wikipedia.org/wiki/Greensprings_School", publisher: "Wikipedia", kind: "Reference", grade: "Direct" },
  { name: "Lagos Business School (Pan-Atlantic University)", segment: "Tertiary provider", base: "Lagos", evidence: "Own site lists the campus on the Lekki-Epe Expressway.", what: "Graduate business school.", source: "https://www.lbs.edu.ng/about-lbs/", publisher: "Lagos Business School", kind: "Company or organiser", grade: "Direct" },
  { name: "Learn Africa Plc", segment: "Publisher and content", base: "Nigeria", evidence: "Operated in Nigeria since 1961 as Longman Nigeria, listed in 1996 (2018 article).", what: "Educational publishing and teacher training.", source: "https://nairametrics.com/2018/07/09/corporation-information-about-learn-africa-plc", publisher: "Nairametrics", kind: "Press", grade: "Direct" },
  { name: "Lycee Francais Louis Pasteur de Lagos", segment: "Private school operator", base: "Lagos", evidence: "Listed as owned by the non-profit Association Francaise du Nigeria.", what: "French curriculum international school.", source: nm, publisher: "Nairametrics", kind: "Press", grade: "Direct" },
  { name: "Meadow Hall School", segment: "Private school operator", base: "Lagos", evidence: "Owned by Dr. Kehinde Nwani.", what: "Private school.", source: nm, publisher: "Nairametrics", kind: "Press", grade: "Direct" },
  { name: "Miva Open University (uLesson Group)", segment: "Tertiary provider, online", base: "Lagos", evidence: "NUC accreditation reported for 12 programmes (see expansion register).", what: "Online university.", source: "https://businessday.ng/life/article/miva-open-university-gains-nuc-accreditation-for-12-degree-programmes/", publisher: "BusinessDay", kind: "Press", grade: "Direct" },
  { name: "Pass.ng", segment: "Edtech, exam prep", base: "Not stated", evidence: "Supports WAEC, JAMB and the N-Power programme.", what: "Mock tests for Nigerian exams.", source: tp, publisher: "Techpoint Africa", kind: "Roundup", grade: "Direct" },
  { name: "PrepClass", segment: "Edtech, tutoring marketplace", base: "Not stated", evidence: "Founded to address a teacher shortage in Nigeria.", what: "Connects learners and tutors.", source: tp, publisher: "Techpoint Africa", kind: "Roundup", grade: "Direct" },
  { name: "Schoola", segment: "Edtech, K12", base: "Not stated", evidence: "Operates in over 300 schools in Nigeria, including Lagos and Abuja.", what: "Gamified learning and AI lesson-plan tools.", source: tx2, publisher: "Technext24", kind: "Roundup", grade: "Direct" },
  { name: "SchoolTry", segment: "Edtech, school and university management", base: "Not stated", evidence: "Signed an MoU with Fountain University, Osogbo. The company blog does not describe the company as Nigerian.", what: "School and university management software.", source: "https://blog.schooltry.com/2026/02/24/2025-at-schooltry-impact-milestones-and-partnerships/", publisher: "SchoolTry blog", kind: "Company or organiser", grade: "Listed" },
  { name: "Semicolon Africa", segment: "Edtech, skills and bootcamps", base: "Nigeria", evidence: "Described as Nigeria-based; $1.2M seed round reported (2022).", what: "Software engineer training.", source: "https://techcrunch.com/2022/10/23/africas-tech-talent-accelerators-attract-students-vc-funding-as-big-tech-comes-calling/", publisher: "TechCrunch", kind: "Press", grade: "Direct" },
  { name: "TecTerminal", segment: "Edtech, ICT training and hardware", base: "Nigeria", evidence: "Launched an ICT upgrade programme starting with Gordon's School.", what: "School ICT labs, laptops and teacher training.", source: "https://boldscholarnews.com/edtech-firm-launches-ict-upgrade-initiative", publisher: "Boldscholar News", kind: "Press", grade: "Direct" },
  { name: "Teesas", segment: "Edtech, exam prep", base: "Not stated", evidence: "Offers SSCE and UTME preparation; operating location not explicit.", what: "Online and physical learning.", source: tx2, publisher: "Technext24", kind: "Roundup", grade: "Listed" },
  { name: "Tespire", segment: "Edtech, school management", base: "Abuja", evidence: "Abuja-based, planning expansion across northern Nigeria.", what: "Tablet systems for underserved schools.", source: "https://www.thisdaylive.com/2026/01/21/tespire-begins-seed-round-after-securing-mastercard-foundation-edtech-fellowship-support", publisher: "ThisDay", kind: "Press", grade: "Direct" },
  { name: "TermFund", segment: "Education finance, school fees", base: "Abuja", evidence: "Abuja-based, pays Nigerian schools directly (sponsored article).", what: "School fee financing repaid monthly.", source: "https://techpoint.africa/?p=350210", publisher: "Techpoint Africa", kind: "Sponsored", grade: "Direct" },
  { name: "Tuteria", segment: "Edtech, tutoring marketplace", base: "London (founding, per source)", evidence: "Appears under a Nigeria headline and in a list of Nigerian startups; the text says it was founded in London and names no Nigerian location.", what: "Marketplace for vetted tutors.", source: tx, publisher: "Technext24", kind: "Roundup", grade: "Listed" },
  { name: "uLesson", segment: "Edtech, consumer learning", base: "Not stated", evidence: "Serves Nigerian students, Nigerian founder.", what: "Video lessons and quizzes.", source: tp, publisher: "Techpoint Africa", kind: "Roundup", grade: "Direct" },
  { name: "University Press plc", segment: "Publisher and content", base: "Ibadan", evidence: "Head office in Ibadan, Lagos depots, WAEC, NECO and JAMB titles.", what: "Textbooks and exam prep books.", source: "https://en.wikipedia.org/wiki/University_Press_plc", publisher: "Wikipedia", kind: "Reference", grade: "Direct" },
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
  type: "Equity (seed, per outlet)" | "Raise, type not stated" | "Grant";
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
  { company: "JADA", date: "2 Dec 2025 (roundup date)", type: "Raise, type not stated", reported: "$1 million", countedM: 1, investors: "Not named", status: "Announced", funds: "Train African data and AI talent for employers in Europe and the Middle East.", source: "https://businessday.ng/technology/article/nigerian-tech-firms-multi-million-dollar-haul-in-2025-fuels-innovation-across-sectors/", publisher: "BusinessDay", second: null, grade: "Weak", note: "Lagos-based per the article. Year-end roundup; round type, raise date and investors not stated." },
  { company: "Mastercard Foundation EdTech Fellowship, cohort 4 (12 Nigerian startups)", date: "4 Aug 2026", type: "Grant", reported: "Up to $100,000 per startup, equity-free", countedM: 0, investors: "Mastercard Foundation, CcHUB", status: "Announced", funds: "Startups serving learners with disabilities, rural, displaced, girls and young women.", source: "https://businessday.ng/bd-weekender/article/mastercard-foundation-edtech-fellowship-backs-12-early-stage-nigerian-startups-advancing-inclusive-education-through-innovation-evidence/", publisher: "BusinessDay", second: null, grade: "One source", note: "A ceiling per startup, not an amount received; not counted." },
  { company: "VARLC Project, Ntapi Inc., Neuronest (Women and Career EdTech Fellowship 2025)", date: "14 Nov 2025", type: "Grant", reported: "N7 million in total", countedM: 0, investors: "Women and Career EdTech Fellowship", status: "Closed", funds: "Seed funding for winning startups.", source: "https://womenncareer.com/uncategorized/startups-shine-edtech-fellowship-2025/", publisher: "Women and Career (organiser)", second: null, grade: "Weak", note: "Organiser is the only source read. Per-startup amounts sum to N7.5M against N7M reported, so no split is shown; not converted or counted." },
];

export const EDU_FINANCINGS_SET_ASIDE: string[] = [
  "ChipMango ($1.9M, Atlantica Ventures, September 2026): single roundup source and a doubtful education classification.",
  "uLesson ($15M): the article read gives no date or investors and the round predates 2025.",
  "No qualifying DFI investment, debt facility or acquisition of a Nigerian education company turned up in these searches; that is a search result, not proof that none exists.",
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
  { org: "NAPPS Lagos", type: "Partnership", date: "13 Jan 2025", what: "Announced an agreement with US-based Digital Learning Network for a digital learning platform, laptops and internet access.", counterparty: "Digital Learning Network", where: "Lagos", source: "https://itweb.africa/content/6GxRKqYQ2dlqb3Wj", publisher: "ITWeb Africa", kind: "Press", note: "A $1 billion value is reported as a party statement and is not verified. NAPPS is an association, not an operator." },
  { org: "BlueBic", type: "Geographic", date: "6 Oct 2026", what: "Reports 190 plus partner schools across six Nigerian states and plans to expand to Ghana, Sierra Leone and The Gambia.", counterparty: "None named", where: "Lagos, Abuja, Delta, Edo, Ogun, Rivers", source: "https://techparley.com/how-nigerian-edtech-startup-bluebic-scales-to-190-schools-without-venture-capital/", publisher: "Techparley Africa", kind: "Press", note: "Company-sourced; foreign expansion is planned, not completed." },
  { org: "SchoolTry", type: "Geographic", date: "Apr 2025 (blog dated 24 Feb 2026)", what: "Entered Cameroon through a partnership with Stalwart University Institute, Douala.", counterparty: "Stalwart University Institute", where: "Douala, Cameroon", source: "https://blog.schooltry.com/2026/02/24/2025-at-schooltry-impact-milestones-and-partnerships/", publisher: "SchoolTry blog", kind: "Company or organiser", note: "Self-published; day not given." },
  { org: "SchoolTry", type: "Partnership", date: "Jan 2025 (blog dated 24 Feb 2026)", what: "Signed an MoU with Fountain University for digital transformation.", counterparty: "Fountain University", where: "Osogbo, Osun", source: "https://blog.schooltry.com/2026/02/24/2025-at-schooltry-impact-milestones-and-partnerships/", publisher: "SchoolTry blog", kind: "Company or organiser", note: "Self-published; day not given." },
  { org: "TecTerminal", type: "Programme", date: "9 Sep 2025", what: "Launched an ICT upgrade programme starting with Gordon's School: lab, laptops, software and teacher training.", counterparty: "Gordon's School", where: "Nigeria (school location not stated)", source: "https://boldscholarnews.com/edtech-firm-launches-ict-upgrade-initiative", publisher: "Boldscholar News", kind: "Press", note: "One school so far; 'nationwide' is the company's framing." },
  { org: "Miva Open University (uLesson Group)", type: "Licence", date: "10 May 2026", what: "NUC granted full accreditation for 12 academic programmes.", counterparty: "National Universities Commission", where: "Nigeria", source: "https://businessday.ng/life/article/miva-open-university-gains-nuc-accreditation-for-12-degree-programmes/", publisher: "BusinessDay", kind: "Press", note: "A second outlet was not readable, so this rests on one." },
  { org: "Miva Open University (uLesson Group)", type: "Programme", date: "26 Feb 2025", what: "NUC approval letter for new Master of Public Health and Master of Information Technology programmes.", counterparty: "National Universities Commission", where: "Nigeria", source: "https://www.thisdaylive.com/2025/03/04/miva-open-university-gets-nuc-approval-for-two-new-masters-programs", publisher: "ThisDay", kind: "Press", note: "Article date taken from the URL; letter date from the text." },
];

export const EDU_SIGNALS_SET_ASIDE: string[] = [
  "Foreign university campus announcements in Lagos and government-to-government agreements: not read in full or no operating company.",
  "10Alytics' acquisition of Nebiant Analytics and the Wellington College and Rendeavour school at Alaro City: pages refused automated access; leads for a manual check.",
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
