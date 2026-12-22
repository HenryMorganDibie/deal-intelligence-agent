/**
 * African creative economy capital register, read 21 December 2026.
 * Two separate registers: financings (equity, fund and grant) and ownership changes (acquisitions). They are never
 * summed together. A raise is counted only when a source read states a USD figure and an African location.
 * Every row links to a page read in full on the read date; pages that could not be read in full were not used as evidence.
 * Nothing here was created to reach a target count.
 */
export const CE_READ_DATE = "21 December 2026";

export type CeGrade = "Two or more sources" | "One source" | "Sources conflict";

export type CeFinancing = {
  date: string;
  company: string;
  base: string;
  segment: string;
  type: string;
  reported: string;
  countedM: number;
  funders: string;
  funds: string;
  grade: CeGrade;
  note: string;
  source: string;
  publisher: string;
  second?: string;
};

export type CeOwnership = {
  date: string;
  target: string;
  base: string;
  segment: string;
  acquirer: string;
  reported: string;
  status: string;
  grade: CeGrade;
  note: string;
  source: string;
  publisher: string;
  second?: string;
};

export const CE_FINANCINGS: CeFinancing[] = [
  {
    date: "2026-12-07", company: "Eldera", base: "Egypt", segment: "Gaming", type: "Equity, pre-seed",
    reported: "Undisclosed", countedM: 0, funders: "KenKo Ventures (lead)",
    funds: "Publishing its debut game and entering Saudi Arabia.", grade: "One source",
    note: "No amount stated.",
    source: "https://www.wamda.com/2026/12/egyptian-gaming-studio-eldera-raises-funding-led-kenko-ventures", publisher: "Wamda",
  },
  {
    date: "2026-11-16", company: "Vibe Jungle", base: "Lagos (per the articles)", segment: "Creative technology", type: "Investment package, cash portion not disclosed",
    reported: "$400K package of financial backing, technology, creative assets and intellectual property", countedM: 0, funders: "None named",
    funds: "An AI studio for video, image, film and music.", grade: "One source",
    note: "Not counted: Business Tech Africa and Dealroom say the package includes non-cash elements, and no source states the cash amount or names a backer. Dealroom (16 November, the earliest page read; Communique's entry dates the announcement 30 October from an earlier report) and Tech in Africa (21 December) appear to rewrite an earlier Guardian Nigeria report, which could not be read in full in this review.",
    source: "https://www.businesstechafrica.co.za/article/vibe-jungle-secures-400-000-to-build-its-ai-powered-music-and-film-business", publisher: "Business Tech Africa",
    second: "https://dealroom.co/news/173233-vibe-jungle-raises-400k-to-cut-production-costs-for-african-creators/",
  },
  {
    date: "2026-11-06", company: "CREAM platform (D'Kings Men Media)", base: "Not stated on the pages read; signing held in Lagos", segment: "Music and creator platform", type: "Equity stake",
    reported: "Undisclosed", countedM: 0, funders: "CANEX Creations Inc (Afreximbank subsidiary)",
    funds: "Growth of the artist-to-fan platform; no use of funds given.", grade: "Two or more sources",
    note: "Signed 6 November 2026 per the reports (Nairametrics 11 November, Premium Times 13 November); stake size and price not disclosed. Neither page states the company's base; the signing took place at an event in Lagos.",
    source: "https://nairametrics.com/2026/11/11/afreximbanks-canex-takes-equity-stake-in-cream-dbanjs-ai-powered-direct-to-consumer-superfan-reward-platform/", publisher: "Nairametrics",
    second: "https://www.premiumtimesng.com/entertainment/naija-fashion/924992-afreximbank-acquires-stake-in-dbanjs-cream-platform.html",
  },
  {
    date: "2026-11-03", company: "Rise of Fearless", base: "Not established", segment: "Gaming", type: "SAFE",
    reported: "$1M", countedM: 0, funders: "Epic Edges Capital",
    funds: "Servers, talent, marketing and community for a mobile game.", grade: "Two or more sources",
    note: "Not counted: PocketGamer.biz says UAE-based and BusinessDay does not state a location, so no African location is established by the sources read. BusinessDay describes the investor, Epic Edges Capital, as Mauritius-based.",
    source: "https://businessday.ng/technology/article/african-owned-gaming-startup-raises-1m-to-challenge-global-video-game-giants/", publisher: "BusinessDay",
    second: "https://www.pocketgamer.biz/rise-of-fearless-raises-1m-to-expand-its-gaming-platform/",
  },
  {
    date: "2026-10-28", company: "Google Play Indie Games Fund Africa, 2026 cohort (10 studios)", base: "Sub-Saharan Africa", segment: "Gaming", type: "Grants, equity-free",
    reported: "$1M in total, $50K to $200K per studio", countedM: 0, funders: "Google Play; Unity (technical support)",
    funds: "Funding and mentorship for 10 indie studios.", grade: "Two or more sources",
    note: "Grants are shown but never added to raise totals. The per-studio range comes from the trade source, not Google's post.",
    source: "https://blog.google/products-and-platforms/platforms/google-pay/indie-games-fund-africa-selected-studios/", publisher: "Google (The Keyword)",
    second: "https://www.pocketgamer.biz/google-play-selects-10-african-studios-for-1m-indie-games-fund/",
  },
  {
    date: "2026-10-09", company: "Vatar (Lagos Life)", base: "Not established; described as Nigerian", segment: "Gaming", type: "Pre-seed per both pages read",
    reported: "$500K at a $10M valuation", countedM: 0, funders: "Individual investors, worded differently by the two pages read; they include the Flutterwave chief executive, Terra Industries' chief executive and a Mono co-founder",
    funds: "Product, marketing and team for a browser game.", grade: "Two or more sources",
    note: "Not counted: Techpoint Africa reports a Delaware-incorporated company with a UK-based Nigerian founder, and no source read states a Nigerian location. At least seven outlets agree on the amount, valuation and investors, all dated 9 October or a few days later. The two pages read both say pre-seed; an earlier pass found outlets that called it an angel round.",
    source: "https://businessday.ng/technology/article/flutterwave-ceo-tech-founders-bet-500000-on-lagos-life-maker-as-viral-game-drives-10m-valuation/", publisher: "BusinessDay",
    second: "https://techpoint.africa/news/lagos-life-10m-valuation/",
  },
  {
    date: "2026-09-10", company: "HustleSasa", base: "Kenya", segment: "Ticketing and creator commerce", type: "Equity",
    reported: "Undisclosed", countedM: 0, funders: "Impacc (lead); others not named",
    funds: "Expanding from ticketing into a creator and event fintech platform.", grade: "Two or more sources",
    note: "No amount stated. The round type is stated by Tech in Africa only (an equity stake). Communique's entry cites an Impacc letter of 28 September confirming completion. Segment is a judgement call.",
    source: "https://www.techinafrica.com/impacc-leads-new-funding-in-kenyas-hustlesasa/", publisher: "Tech in Africa",
    second: "https://thecondia.com/hustlesasa-impacc-funding/",
  },
  {
    date: "2026-05-07", company: "Mdundo", base: "Founded in Kenya; listed in Copenhagen", segment: "Music streaming", type: "Rights issue (equity)",
    reported: "About DKK 8.9M (roughly $1.4M), 87.3% of the DKK 10.2M target", countedM: 1.4, funders: "Existing shareholders and new investors, unnamed",
    funds: "Not stated.", grade: "Two or more sources",
    note: "The USD figure is the source's own approximation. A separate non-binding proposal for up to 40% of the company is not counted. Dated 7 May by the company's results announcement; Communique's entry records completion on 13 May and converts DKK 8.9M to $1,395,006; the database dates it 8 May, the date Music In Africa published.",
    source: "https://www.musicinafrica.net/magazine/mdundo-receives-investment-proposal-rights-issue-raises-14m", publisher: "Music In Africa",
    second: "https://www.musicbusinessworldwide.com/africa-focused-streamer-mdundo-receives-non-binding-investment-proposal-that-could-hand-third-party-up-to-40-stake/",
  },
  {
    date: "2026-01-22", company: "KNOT Technologies", base: "Egypt and the UK", segment: "Ticketing", type: "Pre-seed equity",
    reported: "$1M", countedM: 1.0, funders: "A15",
    funds: "Product, international expansion and live-events integrations.", grade: "Two or more sources",
    note: "Founded in London in 2025 per one source (Daba Finance, 27 January). Counted because both sources place operations in Egypt; no other investors named. Dated 22 January by the article read; the Deal Intelligence database dates it 19 January from earlier Wamda and Arageek feed entries.",
    source: "https://disruptafrica.com/2026/01/22/egyptian-online-ticketing-startup-knot-raises-1m-pre-seed-funding/", publisher: "Disrupt Africa",
    second: "https://dabafinance.com/en/news/knot-technologies-pre-seed-a15-ticketing",
  },
  {
    date: "2025-08-05", company: "Filmmakers Mart", base: "Nigeria (release dateline Lagos; headquarters not stated)", segment: "Film technology", type: "Investment, instrument not stated",
    reported: "Undisclosed", countedM: 0, funders: "IFC; Sony Innovation Fund Africa",
    funds: "Expansion across five markets, subscriptions and post-production tools.", grade: "One source",
    note: "An investor release; no amount.",
    source: "https://www.ifc.org/en/pressroom/2025/ifc-strengthens-support-for-africa-s-creative-economy-with-investment-in-filmmaker", publisher: "IFC",
  },
  {
    date: "2025-07-09", company: "Helios Sports and Entertainment Group", base: "Pan-Africa (no headquarters stated)", segment: "Sports and entertainment", type: "Equity commitment",
    reported: "Up to $50M (IFC up to $30M, Proparco up to $20M)", countedM: 0, funders: "IFC; Proparco",
    funds: "Sports IP, events, infrastructure and related businesses.", grade: "Two or more sources",
    note: "Not counted: both figures are maximums and the text does not confirm disbursement. Broader than pure creative businesses.",
    source: "https://www.ifc.org/en/pressroom/2025/boosting-job-creation-in-africa-s-sports-sector", publisher: "IFC",
    second: "https://proparco.fr/en/news/ifc-and-proparco-back-helios-drive-job-growth-africas-sport-sector-and-creative-industries",
  },
  {
    date: "2025-05-29", company: "Beemi", base: "Ethiopia", segment: "Livestreaming", type: "Seed",
    reported: "$1M in one outlet; amount not disclosed in the other", countedM: 0, funders: "Renew Capital (named by one outlet only)",
    funds: "Scaling a gamified livestreaming platform and creator partnerships.", grade: "Sources conflict",
    note: "Not counted: the two sources disagree on whether an amount was disclosed, and only one names the investor. Africa Private Equity News (29 May 2025, the earliest page read) names Renew Capital and gives no amount; Shega (16 June 2025) gives $1M and a seed round and names no investor.",
    source: "https://www.shega.co/news/beemi-raises-1m-to-scale-ethiopias-first-gamified-livestreaming-platform-across-africa", publisher: "Shega",
    second: "https://www.africaprivateequitynews.com/p/ethiopia-renew-capital-invests-in",
  },
  {
    date: "2025-08-18", company: "Hypeo Ai", base: "Morocco", segment: "Creator economy, AI influencer marketing", type: "Equity investment, round not named",
    reported: "Undisclosed", countedM: 0, funders: "Renew Capital",
    funds: "Platform growth and creator onboarding; Wamda adds brands and the Middle East, while Tech in Africa adds AI-powered wellness coaching products.", grade: "Two or more sources",
    note: "Not counted: no amount is disclosed. Wamda (18 August, a press release) and Tech in Africa (20 August) both say Morocco. Neither states the instrument or the stage.",
    source: "https://www.wamda.com/2025/08/hypeoai-secures-investment-simplify-brand-creator-collaborations", publisher: "Wamda",
    second: "https://www.techinafrica.com/moroccan-ai-startup-attracts-investment-to-revolutionize-influencer-marketing-operations/",
  },
  {
    date: "2026-04-21", company: "Sinai.ai", base: "Egypt", segment: "Creative technology, AI-native books and publishing", type: "Pre-seed equity",
    reported: "$1.45M pre-seed", countedM: 1.45, funders: "KAUST Innovation Ventures and DisrupTech Ventures (co-leads), Maza Ventures, YOUXEL Ventures, angels",
    funds: "Core technology, AI infrastructure, user acquisition and content licensing for an interactive-book platform.", grade: "Two or more sources",
    note: "Counted: amount and Egypt are stated by both sources. A borderline fit for the creative economy (publishing and reading technology). The lead investors are not African. Also held by the Deal Intelligence database, dated 22 April.",
    source: "https://www.wamda.com/2026/04/egypts-sinaiai-raises-1-45-million-pre-seed-build-interactive-ai-native-books", publisher: "Wamda",
    second: "https://technext24.com/news/sinai-ai-lands-1-45m-convert-books-to-ai/",
  },
];

export const CE_OWNERSHIP: CeOwnership[] = [
  {
    date: "2026-12-10", target: "Radio Africa Limited", base: "Kenya", segment: "Radio and media",
    acquirer: "Century Ventures Limited (UAE)", reported: "Price not disclosed; 60.22% stake",
    status: "Kenya's competition authority approved it unconditionally on 9 December 2026; completion not stated", grade: "One source",
    note: "Sellers and price not disclosed. The article names no headquarters city for the target.",
    source: "https://biznakenya.com/cak-approves-acquisition-of-radio-africa-group/", publisher: "Bizna Kenya",
  },
  {
    date: "2026-10-05", target: "Ticketpro", base: "South Africa", segment: "Ticketing",
    acquirer: "A women-owned broad-based black economic empowerment consortium, not named in the article (seller: Blu Label)", reported: "Undisclosed; a R35M net outflow relating to the disposal is noted in Blu Label's statements",
    status: "Sale dated May 2026 per the article; completion not stated outright (Blu Label executives left the board in June)", grade: "One source",
    note: "The R35M is an outflow, not a confirmed price, and is not converted. The article does not state where Ticketpro is based; South Africa rests on the seller being JSE-listed Blu Label and the South African context, so a second source for the location is still wanted.",
    source: "https://www.dailymaverick.co.za/article/2026-10-05-gayton-mckenzie-ticketpro-cricket-south-africa/", publisher: "Daily Maverick",
  },
  {
    date: "2026-05-01", target: "Freedom Communications (Freedom FM)", base: "Liberia", segment: "Radio",
    acquirer: "Jonathan Fonati Koffa", reported: "Undisclosed; majority stake, percentage not given",
    status: "Completed, per the buyer", grade: "One source",
    note: "Syndicated copy of the original. The buyer is a sitting lawmaker and critics have raised conflict-of-interest concerns.",
    source: "https://allafrica.com/stories/202605010240.html", publisher: "AllAfrica",
  },
  {
    date: "2026-03-10", target: "Nation Media Group", base: "Kenya, Uganda, Tanzania", segment: "Print and digital media",
    acquirer: "Taarifa Ltd (Rostam Azizi), buying NPRT Holdings from the Aga Khan Fund for Economic Development", reported: "Undisclosed; 54.08% of the group",
    status: "Announced 10 March 2026; completion reported 31 August 2026 (Dealroom, single outlet)", grade: "Two or more sources",
    note: "The completion claim rests on the Dealroom page only. The March article is in the future tense and gives no price.",
    source: "https://allafrica.com/stories/202603110041.html", publisher: "AllAfrica",
    second: "https://dealroom.co/news/147769-taarifa-completes-54-nmg-buyout-ending-aga-khan-s-66-year-hold/",
  },
  {
    date: "2025-10-15", target: "Nairabox", base: "Nigeria", segment: "Ticketing",
    acquirer: "Wakanow Group", reported: "Not disclosed",
    status: "Completed, per the article", grade: "One source",
    note: "The page carries no date; it comes from the URL.",
    source: "https://www.thisdaylive.com/2025/10/15/wakanow-group-acquires-nairabox-to-broaden-portfolio", publisher: "ThisDay",
  },
  {
    date: "2025-09-22", target: "MultiChoice Group", base: "South Africa", segment: "Pay television",
    acquirer: "Canal+", reported: "$2.02B at completion per TVBEurope; $1.9B per GFMag (June 2025, before closing)",
    status: "Control completed in September 2025 (Canal+ at 46% per TVBEurope); Communique's public entry records 100% ownership and completion on 5 December 2025", grade: "Two or more sources",
    note: "The two figures come from different stages of the deal: GFMag was written before closing and also puts Canal+'s earlier holding at 45%. Communique's entry records no total value and says an offer price per share is not total consideration. Other outlets may cite other values, not reconciled here. Not a creative-economy deal in the narrow sense; shown because it is the largest media ownership change in the window.",
    source: "https://www.tvbeurope.com/business/canal-takes-control-of-south-africas-multichoice", publisher: "TVBEurope",
    second: "https://gfmag.com/capital-raising-corporate-finance/canal-buys-african-tv-group-as-telecom-deals-heat-up/",
  },
  {
    date: "2026-04-20", target: "Viral Wave", base: "UAE-headquartered, with an Egypt-based team", segment: "Music distribution",
    acquirer: "PopArabia", reported: "Not disclosed",
    status: "Announced as an exit by seller A15, its ninth",
    grade: "Two or more sources",
    note: "African location is weak: Wamda (A15's release) calls Viral Wave UAE-headquartered, and allAfrica (from Daba Finance, 28 April) says its Egypt-based team joins PopArabia. The seller, A15, is a Cairo venture firm. Shown for the Egyptian link, not as an African-headquartered target.",
    source: "https://www.wamda.com/2026/04/poparabia-acquires-viral-wave-marking-a15-ninth-exit", publisher: "Wamda",
    second: "https://allafrica.com/stories/202605010130.html",
  },
];

export const CE_FINANCINGS_SET_ASIDE = [
  "Fashion resale and retail platforms (Dabchy, Yaga, Kloset Klub, FARO): commerce platforms rather than creative production, and Yaga's headquarters is doubtful.",
  "Vanhu Vamwe and The Rad Black Kids (Silverbacks Holdings and ImpactHER): no African location or amount is stated for the deal.",
  "FAPA film grants (EUR 721,000 across 15 programmes): a grant round to many operators, with no per-company location.",
  "Popcorn AI Studio ($1M pre-seed): Dubai-headquartered with Egyptian founders; no African operating location is established.",
  "Chocolate City Founders Fund ($1M): a fund launch with no named recipient company.",
  "Storipod (FourthMainland Fund): the only source could not be read in full in this review. It does appear in a public creative-economy database.",
  "Hafrikplay ($5M): a planned raise with no investors named and no completion reported.",
  "Mdundo's non-binding proposal for up to 40% of the company: a proposal, not a transaction.",
  "EbonyLife and Logical African Partners Afro Film Fund ($50M): a target size only; no investors or commitments disclosed.",
  "Supercell grants programme: announced but not launched, with no recipients.",
  "Next Narrative Africa and HEVA fund; Afreximbank film fund: funds with no named company recipient.",
  "Several leads seen only in search snippets (for example Next Narrative Africa into AAA Entertainment): not read, so not listed.",
];

export const CE_OWNERSHIP_SET_ASIDE = [
  "eMedia Holdings and eMedia Investments: a share-for-share restructuring within one group, with no new outside capital.",
  "eMedia Investments' 30% of Pristine World Holdings and Spacetoon's stake in Samaka Studio: the targets' African location is not established.",
  "IMA's majority purchase of the VF! shopper-marketing agency: a retail marketing agency, outside the creative economy as defined here.",
  "Marketing & Media Solutions and the Olympic Games media rights for sub-Saharan Africa: a rights purchase, not equity or an acquisition of a business.",
  "Next Media and Capital FM (Uganda): the sources describe a strategic partnership, with no stake stated.",
  "Primedia and The Africa Channel; Known Associates Group's Spanish subsidiaries; Snapplify and Baobab: targets outside Africa, or sources that could not be read in full.",
  "Cloud9's purchase of the Kenyan ticketing platform M-Tickets (announced early May 2026; reported at about KES 100M, roughly $773K, all-stock, by one outlet read; no sellers named): found after the database match was run, so it is not matched against the public database and is held for the next edition.",
  "Ticketmaster's purchase of Quicket and UMG's investment in Mavin: announced before the window opened in January 2025.",
];

export const CE_COUNTED_RAISES = CE_FINANCINGS.filter((f) => f.countedM > 0).length;
export const CE_TOTAL_COUNTED_M = CE_FINANCINGS.reduce((s, f) => s + f.countedM, 0);

/** What Communique's own public database page showed on 21 December 2026 (their figures, not ours). */
export const CE_THEIR_DATABASE = {
  snapshot: "Africa Creative Economy Database, snapshot dated 20 December 2026",
  organisations: 1287,
  providers: 91,
  transactions: 237,
  grants: 165,
  grantsM: 5.8,
  completedInvestments: 27,
  completedInvestmentsWithValue: 13,
  completedInvestmentsM: 116.3,
  debt: 2,
  acquisitions: 14,
  announced: 12,
  undisclosed: 118,
  pending: 20,
  excluded: 3,
};

/** Our own database, checked by keyword search on 21 December 2026. */
export const CE_OUR_DATABASE = {
  held: 11,
  of: CE_FINANCINGS.length + CE_OWNERSHIP.length,
  text:
    "A keyword search of the Deal Intelligence database found 11 of these 21 records already held (Lagos Life, Eldera, Vibe Jungle, the CREAM stake, Helios, Beemi, MultiChoice, Radio Africa, Nation Media Group, Freedom Communications and Sinai.ai). The other ten were found only by this manual research: KNOT, Mdundo, HustleSasa, Rise of Fearless, the Google fund, Filmmakers Mart, Nairabox, Ticketpro, Hypeo Ai and Viral Wave. Automated ingestion is therefore a strong but incomplete net for this sector, and the register shows where manual reading adds records.",
};

/**
 * Name match against Communique's public Africa Creative Economy Database, 21 December 2026. Their directory of
 * 237 unique transaction entries (242 titles; five featured entries carry a second, longer title) was read by title only (not each entry's detail page). A record counts as present when an
 * entry carries the recipient's name; unmatched records were also searched by investor and acquirer names.
 */
export const CE_IN_THEIR_DB: Record<string, boolean> = {
  "Eldera": false,
  "Vibe Jungle": true,
  "CREAM platform (D'Kings Men Media)": false,
  "Rise of Fearless": true,
  "Google Play Indie Games Fund Africa, 2026 cohort (10 studios)": true,
  "Vatar (Lagos Life)": true,
  "HustleSasa": true,
  "Mdundo": true,
  "KNOT Technologies": false,
  "Filmmakers Mart": true,
  "Helios Sports and Entertainment Group": false,
  "Beemi": false,
  "Hypeo Ai": false,
  "Sinai.ai": false,
  "Radio Africa Limited": false,
  "Ticketpro": false,
  "Freedom Communications (Freedom FM)": false,
  "Nation Media Group": false,
  "Nairabox": false,
  "MultiChoice Group": true,
  "Viral Wave": false,
};
export const CE_MATCH_ENTRIES_READ = 237;
export const CE_NOT_IN_THEIR_DB = Object.values(CE_IN_THEIR_DB).filter((v) => !v).length;
export const CE_IN_THEIR_DB_COUNT = Object.values(CE_IN_THEIR_DB).filter((v) => v).length;

/**
 * Wider search of the same public database on 22 December 2026, using its own search box: alternate names, investor and
 * acquirer names and key words (for example Nation Media Group, Taarifa, NPRT, Radio Africa Group, Century Ventures, Wakanow,
 * PopArabia, A15, KenKo, Renew Capital, KAUST, Blu Label, Koffa). None returned a transaction entry for an unmatched record.
 * One nuance: Nation Media Group is listed as an organisation, but its 2026 ownership change is not recorded as a transaction.
 */
export const CE_WIDER_SEARCH_NOTE =
  "On 22 December 2026 the database's own search box was used again with alternate names, investor and acquirer names and key words (for example Nation Media Group, Taarifa, NPRT, Radio Africa Group, Century Ventures, Wakanow, PopArabia, A15, KenKo, Renew Capital, KAUST, Blu Label and Koffa). None returned a transaction entry for an unmatched record. Nation Media Group is listed as an organisation, but its 2026 ownership change is not recorded as a transaction.";

/** Instrument mix of the financing register. Categories were assigned by hand from each row's own note; every row appears once. */
export const CE_FINANCING_KIND: Record<string, string> = {
  "Eldera": "Amount undisclosed",
  "Vibe Jungle": "Package with an undisclosed cash portion",
  "CREAM platform (D'Kings Men Media)": "Amount undisclosed",
  "Rise of Fearless": "Amount stated, African location not established",
  "Google Play Indie Games Fund Africa, 2026 cohort (10 studios)": "Grant programme",
  "Vatar (Lagos Life)": "Amount stated, African location not established",
  "HustleSasa": "Amount undisclosed",
  "Mdundo": "Counted: stated USD figure and African location",
  "KNOT Technologies": "Counted: stated USD figure and African location",
  "Filmmakers Mart": "Amount undisclosed",
  "Helios Sports and Entertainment Group": "Ceiling, not a disbursement",
  "Beemi": "Sources conflict on the amount",
  "Hypeo Ai": "Amount undisclosed",
  "Sinai.ai": "Counted: stated USD figure and African location",
};

/** Scale of the Deal Intelligence database, counted on 22 December 2026 (live records only: excluded records are not counted). */
export const CE_OUR_SCALE = { records: 5210, targets: 4132, sinceJan2025: 2518, counted: "22 December 2026" };

export type CeBenchmarkStatus = "Held" | "Held, excluded" | "Not held";
export type CeBenchmarkRow = { event: string; theirs: string; status: CeBenchmarkStatus; note: string };

/**
 * Reverse benchmark, 22 December 2026. All 237 entries of Communique's public transactions directory were read (14 pages).
 * 57 are dated 2025 or 2026; 31 of those are grants to individual creators and projects, which the Deal Intelligence
 * database is not built to hold. The other 26 are non-grant entries; nine of them are the development slate of one fund
 * (Next Narrative Africa Fund), counted here as one event, which gives 18 events. Each was matched by company name against
 * the targets and headlines of the Deal Intelligence database from 1 January 2025. A record held under an unrelated name
 * would be missed. "Held, excluded" means the record exists but our ingest rules excluded it.
 */
export const CE_BENCHMARK: CeBenchmarkRow[] = [
  { event: "Aktivate (Aries Media Ventures)", theirs: "2026, Nigeria, investment, announced, undisclosed", status: "Not held", note: "" },
  { event: "Book Mahali (Aries Media Ventures)", theirs: "2026, Kenya, investment, announced, undisclosed", status: "Not held", note: "" },
  { event: "MultiChoice (Canal+)", theirs: "2025, South Africa, acquisition, completed, undisclosed", status: "Held", note: "Held as four separate records for the stages of one deal; counted once." },
  { event: "Vallesse Éditions (CDC-CI Capital)", theirs: "2025, Côte d'Ivoire, financing agreement, signed, XOF 800m", status: "Not held", note: "" },
  { event: "Storipod (FourthMainland Fund)", theirs: "2026, Nigeria, investment, announced, undisclosed", status: "Not held", note: "Our creative-economy register set it aside because its only source could not be read in full." },
  { event: "Google Play Indie Games Fund Africa", theirs: "2026, fund commitment, announced, $1m", status: "Held, excluded", note: "Excluded under our rule that a fund launch is not a capital raise." },
  { event: "HustleSasa (Impacc)", theirs: "2026, Kenya, investment, completed, undisclosed", status: "Not held", note: "" },
  { event: "Royal Apparel Group (IFC and Canada GROW)", theirs: "2026, Kenya, debt financing, completed, $15m", status: "Not held", note: "An apparel manufacturer, so possibly outside a narrow creative definition." },
  { event: "Filmmakers Mart (IFC and Sony Innovation Fund)", theirs: "2025, Nigeria, investment, announced, undisclosed", status: "Not held", note: "" },
  { event: "Mdundo", theirs: "2026, Kenya, rights issue, completed, DKK 8.9m", status: "Held", note: "" },
  { event: "Next Narrative Africa Fund development slate", theirs: "2026, nine project entries, announced, undisclosed", status: "Not held", note: "Nine entries counted as one event." },
  { event: "Popcorn AI Studio", theirs: "2026, pre-seed funding package, announced, $1m", status: "Held", note: "Our creative-economy register sets it aside because its headquarters is in Dubai." },
  { event: "Rise of Fearless (Epic Edges Capital)", theirs: "2026, SAFE, announced, $1m", status: "Held, excluded", note: "Excluded by an automatic check on the company name." },
  { event: "Twiva (Sony Innovation Fund)", theirs: "2025, Kenya, investment, announced, undisclosed", status: "Not held", note: "" },
  { event: "Stitches Africa", theirs: "2025, Nigeria, programme financing, signed, $50m", status: "Held", note: "Held from a French-language report." },
  { event: "Vatar (Lagos Life)", theirs: "2026, Nigeria, angel round, completed, $500K", status: "Held", note: "Held as three records for one round; counted once." },
  { event: "Vibe Jungle", theirs: "2026, Nigeria, investment package, announced, $400K", status: "Held", note: "" },
  { event: "Africori (Warner Music)", theirs: "2025, South Africa, acquisition, completed, undisclosed", status: "Not held", note: "" },
];
export const CE_BENCHMARK_SCOPE = { entries: 237, in_window: 57, grants: 31, nonGrant: 26, slateEntries: 9 };

export type CeCoverageEvent = { event: string; theirs: boolean; ours: boolean; oursKnown?: boolean; narrow: boolean };

/**
 * Every distinct event known to either list (31). "theirs" = a non-grant 2025 or 2026 entry in Communique's public
 * transactions directory (18 events, the nine Next Narrative slate entries counted as one). "ours" = a record in this
 * register (21). "oursKnown" = an event this team holds or knew of but set aside of the register (Popcorn AI Studio
 * and Storipod). "narrow" = inside a stricter scope that leaves out grant programmes, project slates and fashion
 * manufacturing or commerce, which the register's segments do not cover.
 */
export const CE_COVERAGE_EVENTS: CeCoverageEvent[] = [
  { event: "Aktivate", theirs: true, ours: false, narrow: true },
  { event: "Book Mahali", theirs: true, ours: false, narrow: true },
  { event: "MultiChoice", theirs: true, ours: true, narrow: true },
  { event: "Vallesse Éditions", theirs: true, ours: false, narrow: true },
  { event: "Storipod", theirs: true, ours: false, oursKnown: true, narrow: true },
  { event: "Google Play Indie Games Fund Africa", theirs: true, ours: true, narrow: false },
  { event: "HustleSasa", theirs: true, ours: true, narrow: true },
  { event: "Royal Apparel Group", theirs: true, ours: false, narrow: false },
  { event: "Filmmakers Mart", theirs: true, ours: true, narrow: true },
  { event: "Mdundo", theirs: true, ours: true, narrow: true },
  { event: "Next Narrative Africa Fund slate", theirs: true, ours: false, narrow: false },
  { event: "Popcorn AI Studio", theirs: true, ours: false, oursKnown: true, narrow: true },
  { event: "Rise of Fearless", theirs: true, ours: true, narrow: true },
  { event: "Twiva", theirs: true, ours: false, narrow: true },
  { event: "Stitches Africa", theirs: true, ours: false, narrow: false },
  { event: "Vatar (Lagos Life)", theirs: true, ours: true, narrow: true },
  { event: "Vibe Jungle", theirs: true, ours: true, narrow: true },
  { event: "Africori", theirs: true, ours: false, narrow: true },
  { event: "Eldera", theirs: false, ours: true, narrow: true },
  { event: "CREAM platform", theirs: false, ours: true, narrow: true },
  { event: "KNOT Technologies", theirs: false, ours: true, narrow: true },
  { event: "Helios Sports and Entertainment", theirs: false, ours: true, narrow: true },
  { event: "Beemi", theirs: false, ours: true, narrow: true },
  { event: "Hypeo Ai", theirs: false, ours: true, narrow: true },
  { event: "Sinai.ai", theirs: false, ours: true, narrow: true },
  { event: "Radio Africa", theirs: false, ours: true, narrow: true },
  { event: "Ticketpro", theirs: false, ours: true, narrow: true },
  { event: "Freedom Communications", theirs: false, ours: true, narrow: true },
  { event: "Nation Media Group", theirs: false, ours: true, narrow: true },
  { event: "Nairabox", theirs: false, ours: true, narrow: true },
  { event: "Viral Wave", theirs: false, ours: true, narrow: true },
];

export type CeCoverage = {
  label: string; theirs: number; ours: number; both: number; union: number;
  estimate: number; low: number; high: number; theirsShare: number; oursShare: number; unionShare: number;
};

/** Chapman estimator of the total number of events from two lists, with a 95 percent range from its standard error. */
export function ceCoverage(label: string, scope: (e: CeCoverageEvent) => boolean, oursOf: (e: CeCoverageEvent) => boolean): CeCoverage {
  const ev = CE_COVERAGE_EVENTS.filter(scope);
  const n1 = ev.filter((e) => e.theirs).length;
  const n2 = ev.filter((e) => oursOf(e)).length;
  const m = ev.filter((e) => e.theirs && oursOf(e)).length;
  const union = ev.filter((e) => e.theirs || oursOf(e)).length;
  const est = ((n1 + 1) * (n2 + 1)) / (m + 1) - 1;
  const variance = ((n1 + 1) * (n2 + 1) * (n1 - m) * (n2 - m)) / (((m + 1) ** 2) * (m + 2));
  const se = Math.sqrt(variance);
  return {
    label, theirs: n1, ours: n2, both: m, union, estimate: est,
    low: Math.max(union, est - 1.96 * se), high: est + 1.96 * se,
    theirsShare: n1 / est, oursShare: n2 / est, unionShare: union / est,
  };
}
export const CE_COVERAGE: CeCoverage[] = [
  ceCoverage("Broad scope: all 18 of their events and all 21 of our records", () => true, (e) => e.ours),
  ceCoverage("Narrow scope: grants, project slates and fashion left out", (e) => e.narrow, (e) => e.ours),
  ceCoverage("Narrow scope, counting two events we also knew of", (e) => e.narrow, (e) => e.ours || !!e.oursKnown),
];

/** Names that appear on more than one row of this register (checked against the rows above). */
export const CE_REPEAT_NAMES = [
  { name: "Renew Capital", rows: "Beemi (named by one outlet) and Hypeo Ai" },
  { name: "IFC", rows: "Filmmakers Mart and Helios" },
  { name: "A15", rows: "KNOT Technologies (investor) and Viral Wave (seller in an exit)" },
];

export type CeComparison = {
  record: string;
  theirs: string;
  ours: string;
  result: string;
  amountAgrees: boolean;
  dateAgrees: boolean;
  typeAgrees: boolean;
  placeAgrees: boolean;
};

/**
 * Transaction-level comparison for the records found by name. Each matched entry's own public detail page in the Africa
 * Creative Economy Database (last verified 17 or 20 December 2026 on those pages) was opened on 22 December 2026 and its
 * stated fields were set beside this register's row. "Agrees" means the same amount treatment, the same event date,
 * a compatible instrument and the same location reading. Where the two differ, neither side is assumed right.
 */
export const CE_TRANSACTION_COMPARISON: CeComparison[] = [
  {
    record: "Vibe Jungle",
    theirs: "Announced 30 Oct 2026. USD 400,000. Mixed cash, technology, creative assets and IP. Nigeria. Investors and cash share undisclosed. Cites an earlier sourced report of 30 Oct.",
    ours: "16 Nov 2026 (earliest page read). $400K package. Lagos. Cash share undisclosed, so not counted.",
    result: "Amount, instrument and place agree. The date differs because their entry rests on an earlier report that could not be read in full in this review; this register keeps the date of the earliest page it read.",
    amountAgrees: true, dateAgrees: false, typeAgrees: true, placeAgrees: true,
  },
  {
    record: "Rise of Fearless",
    theirs: "Announced 3 Nov 2026. USD 1,000,000 SAFE. Geography: Ethiopia, UAE (HQ), African markets.",
    ours: "3 Nov 2026. $1M SAFE. Base not established, so not counted.",
    result: "Amount, date and instrument agree. They record an Ethiopian link; the two pages read here name no African location, so this register does not count it.",
    amountAgrees: true, dateAgrees: true, typeAgrees: true, placeAgrees: false,
  },
  {
    record: "Google Play Indie Games Fund Africa",
    theirs: "Announced 28 Oct 2026. USD 1,000,000 programme commitment. Ghana, Kenya, Nigeria, South Africa. No per-studio allocations.",
    ours: "28 Oct 2026. $1M in total as grants, never added to raise totals. Sub-Saharan Africa.",
    result: "Agrees on all four fields.",
    amountAgrees: true, dateAgrees: true, typeAgrees: true, placeAgrees: true,
  },
  {
    record: "Vatar (Lagos Life)",
    theirs: "Completed, announced 9 Oct 2026. USD 500,000 angel round. Nigeria. Three individual investors named.",
    ours: "9 Oct 2026. $500K, pre-seed per both pages read. Location not established, so not counted.",
    result: "Amount and date agree. They label it an angel round and place it in Nigeria; both pages read here say pre-seed and none states a Nigerian location.",
    amountAgrees: true, dateAgrees: true, typeAgrees: false, placeAgrees: false,
  },
  {
    record: "HustleSasa",
    theirs: "Completed, announced 10 Sep 2026. Amount undisclosed. Venture investment led by Impacc. Kenya. Cites an Impacc letter of 28 Sep confirming completion.",
    ours: "10 Sep 2026. Undisclosed. Equity per one page read. Kenya.",
    result: "Agrees on all four fields. Their entry adds a completion source that this register had not seen.",
    amountAgrees: true, dateAgrees: true, typeAgrees: true, placeAgrees: true,
  },
  {
    record: "Mdundo",
    theirs: "Announced 7 May 2026, completed 13 May. DKK 8.9M, converted to USD 1,395,006 at 6.3799 DKK per USD (Federal Reserve H.10, 13 May). Kenya and Denmark-listed issuer.",
    ours: "7 May 2026. About DKK 8.9M, roughly $1.4M by the source's own approximation. Counted.",
    result: "Agrees on all four fields. The two USD figures differ only by rounding.",
    amountAgrees: true, dateAgrees: true, typeAgrees: true, placeAgrees: true,
  },
  {
    record: "Filmmakers Mart",
    theirs: "Announced 5 Aug 2025. Amount undisclosed. IFC and Sony Innovation Fund Africa. Nigeria.",
    ours: "5 Aug 2025. Undisclosed. IFC and Sony Innovation Fund Africa. Nigeria (release dateline Lagos).",
    result: "Agrees on all four fields. Neither side states the instrument.",
    amountAgrees: true, dateAgrees: true, typeAgrees: true, placeAgrees: true,
  },
  {
    record: "MultiChoice Group",
    theirs: "Completed 5 Dec 2025 at 100% through a mandatory cash offer and compulsory acquisition; control announced 22 Sep 2025. Total consideration undisclosed, and an offer price per share is not treated as the total.",
    ours: "Control completed Sept 2025 at 46% per TVBEurope, with $2.02B reported there.",
    result: "The two describe different stages. Their entry records the later 100% completion and no total value; this register's row records the September control step and the value that one outlet reported. The status line now cites both.",
    amountAgrees: false, dateAgrees: false, typeAgrees: false, placeAgrees: true,
  },
];
