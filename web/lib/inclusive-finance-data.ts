/**
 * Snapshot behind the report on disclosed capital into African financial service providers. Taken 19 December 2026 from the deals database:
 * visible records announced 17 December 2025 to 17 December 2026, African country, equity or debt or fund raise, with a stated amount of at least
 * $100,000, tagged fintech or insurance or carrying a financial-services keyword in the headline. The decision on each record, its group, status,
 * instrument and any adjusted amount are an analyst reading, shown deal by deal. Figures are fixed on purpose.
 */
export type InstrumentKind = "Debt" | "Equity" | "Mixed" | "Not stated";

export type InclusionRow = {
  id: string; announced: string; target: string; country: string; type: InstrumentKind;
  reportedM: number; countedM: number; debtM: number | null; equityM: number | null;
  financiers: string; group: string; publishers: number; status: string; excluded: string; note: string; article: string; cats: string[];
  /** True where the record was checked by hand against at least one further public source. */
  hand: boolean;
};

export const COUNTRIES: Record<string, string> = {
  ZA: "South Africa", EG: "Egypt", KE: "Kenya", NG: "Nigeria", GH: "Ghana", TZ: "Tanzania", ZM: "Zambia", CM: "Cameroon", GA: "Gabon",
  TN: "Tunisia", SN: "Senegal", GN: "Guinea", RW: "Rwanda", SD: "Sudan", UG: "Uganda", MA: "Morocco", CD: "DR Congo", CI: "Cote d'Ivoire",
  MZ: "Mozambique", MR: "Mauritania",
};

export const G_PAY = "Payments, wallets and cross-border infrastructure";
export const G_CREDIT = "Credit to consumers and small businesses";
export const G_BANK = "Banks and lenders: on-lending and capital lines";
export const G_INS = "Insurance";
export const G_OTHER = "Not classified from the record";

export const X_PROVIDER = "Not a financing of a provider";
export const X_FUND = "Capital raised by a fund, not a provider";
export const X_GUARANTEE = "Guarantee, not funding";
export const X_NOTFIN = "Not a financial services provider";
export const X_DUP = "Duplicate or re-dated record";
export const X_PROPOSED = "Proposed or not reported closed";
export const X_UNVERIFIED = "Not verified in this review";

const D = (id: string) => `https://deal-intelligence.app/deals/${id}`;

/* id, announced, target, country, type, reported, counted, debt, equity, financiers, group, publishers, status, excluded, note, article, cats, hand */
type T = [string, string, string, string, InstrumentKind, number, number, number | null, number | null, string, string, number, string, string, string, string, string[], boolean];

const RAW: T[] = [
  /* Banks and lenders */
  ["82ff91f086ea9071", "2026-07-31", "Standard Bank", "ZA", "Debt", 332, 332, null, null, "African Development Bank", G_BANK, 2, "Issued, per the issuer's release", "", "A social bond and capital markets security subscribed by the African Development Bank, confirmed from Standard Bank's own release.", D("82ff91f086ea9071"), ["DFI"], true],
  ["03f9251255d05ff7", "2026-11-12", "Equity Bank", "KE", "Debt", 150.81, 150, null, null, "African Development Bank", G_BANK, 3, "Board approval reported", "", "An eight-year subordinated loan. Reports date the approval 30 October or 10 November 2026. Stored at 150.81, counted at the stated 150.", D("03f9251255d05ff7"), ["DFI"], true],
  ["1aef28ee7b986989", "2026-11-06", "Zanaco", "ZM", "Debt", 105, 35, null, null, "Swedfund", G_BANK, 2, "Facility reported", "", "One outlet (Dealroom) gives $105M. Swedfund's own release supports $35M, backed by an EU guarantee, so $35M is counted. The database tags this record logistics.", D("1aef28ee7b986989"), ["DFI"], true],
  ["cb820ca961d7bb87", "2026-11-08", "Tanzania Agricultural Development Bank", "TZ", "Debt", 60, 60, null, null, "African Development Bank; Japan", G_BANK, 4, "Approval reported", "", "Agricultural lending line. Not checked against a further source.", D("cb820ca961d7bb87"), ["DFI"], false],
  ["7fbc89641e82076f", "2026-12-09", "FCMB", "NG", "Debt", 40, 40, null, null, "IFC", G_BANK, 1, "Facility reported", "", "IFC loan from its IDA private sector window for micro and small business lending. One publisher.", D("7fbc89641e82076f"), ["DFI"], true],
  ["fb1a7689bac3485a", "2026-10-14", "Alios Finance Cameroon", "CM", "Debt", 11.7, 11.7, null, null, "IFC", G_BANK, 1, "Disclosed by IFC", "", "Up to XAF 6.6bn (about $11.7M) of five-year senior unsecured notes, an anchor position in a bond of up to XAF 13.2bn, to scale leasing and lending to micro, small and medium enterprises. Stored as equity. The October date rests on one outlet. IFC's early-warning list shows an approval date in June 2026.", "https://disclosures.ifc.org/project-detail/SII/51984/dcm-mfp-bop-alios-bond", ["DFI"], true],
  ["e7c902f3e0f3b0d4", "2026-10-21", "Bamboo Microfinance", "GA", "Debt", 7.73, 7.73, null, null, "Not named", G_BANK, 1, "Bond reported", "", "Microfinance bond. One publisher. Not checked against a further source.", D("e7c902f3e0f3b0d4"), [], false],
  ["48d8f527efa979bc", "2026-12-16", "DAAM", "TN", "Debt", 4.8, 4.8, null, null, "EBRD", G_BANK, 1, "Up to, approval or offer", "", "Tunisian microlender. The amount is an upper limit. One publisher.", D("48d8f527efa979bc"), ["DFI"], false],
  ["fdc2ad87552b02dd", "2026-06-22", "Advans Nigeria", "NG", "Debt", 3.95, 3.95, null, null, "Not named", G_BANK, 1, "Commercial paper reported", "", "About N6bn of commercial paper from a microfinance bank. A second record of the same issue exists and is counted once, here.", D("fdc2ad87552b02dd"), [], false],

  /* Credit to consumers and small businesses */
  ["74fadd0c05e1daf4", "2026-10-02", "MNT-Halan", "EG", "Debt", 82, 82, null, null, "Not named", G_CREDIT, 6, "Three securitised issuances reported", "", "Issuances of about $24.6M, $46.8M and $10.8M.", "https://weetracker.com/2026/10/09/mnt-halan-raises-82m-securitised-debt/", [], true],
  ["6ca76dbb38157f4d", "2026-04-01", "MNT-Halan", "EG", "Debt", 41.3, 41.3, null, null, "Not named", G_CREDIT, 2, "Securitisation reported", "", "The date is not independently confirmed. Counted separately from the October issuances. An overlap is not ruled out.", D("6ca76dbb38157f4d"), [], false],
  ["206e26d30fdaca61", "2026-01-20", "ValU", "EG", "Debt", 63, 63, null, null, "National Bank of Egypt", G_CREDIT, 1, "Facility reported, up to", "", "Up to EGP 3bn (about $63.6M) short-term facility from the National Bank of Egypt. Consumer buy now pay later lender.", D("206e26d30fdaca61"), ["CB"], true],
  ["a9fbcff1d0aa0b92", "2026-02-25", "Fido Ghana", "GH", "Debt", 5.5, 5.5, null, null, "Symbiotics", G_CREDIT, 3, "Facility reported", "", "Digital lender. Not checked against a further source.", D("a9fbcff1d0aa0b92"), ["VC"], false],
  ["e7a83ccbf2e1e21e", "2026-02-13", "Lupiya", "ZM", "Equity", 11.2, 11.2, null, null, "IDF Capital; INOKS Capital", G_CREDIT, 2, "Round reported", "", "Instrument as recorded. Not checked against a further source.", D("e7a83ccbf2e1e21e"), ["VC"], false],
  ["54feab95df948d60", "2026-02-03", "Lula", "ZA", "Debt", 21, 10, null, null, "FMO", G_CREDIT, 5, "Facility reported, part committed", "", "The press reported about R340M (about $21M). FMO's project page lists up to $20M, of which $10M is committed (MASSIF) and $10M is uncommitted. Counted at the $10M committed.", D("54feab95df948d60"), ["DFI"], true],
  ["4868d33651e8462f", "2026-07-05", "Bridgement", "ZA", "Not stated", 20, 20.3, null, null, "Rand Merchant Bank; Standard Bank", G_CREDIT, 5, "Facility reported", "", "R330M (about $20.3M) from Rand Merchant Bank and Standard Bank for a small business financier. The instrument is not stated in reporting. The database tags this record media and technology.", D("4868d33651e8462f"), ["CB"], true],
  ["82cc236ebe0171fb", "2026-04-09", "Shona Capital Zambia", "ZM", "Debt", 5, 5, null, null, "TLG Capital", G_CREDIT, 1, "Facility reported", "", "One publisher. Not checked against a further source.", D("82cc236ebe0171fb"), ["VC"], false],
  ["2f69fa67ac3c0fde", "2026-01-19", "MyCredit", "KE", "Debt", 3, 3, null, null, "Not named", G_CREDIT, 2, "Facility reported", "", "Digital lender. Not checked against a further source.", D("2f69fa67ac3c0fde"), [], false],

  /* Payments, wallets and cross-border infrastructure */
  ["75ff2d62c163e716", "2026-11-09", "Yoco", "ZA", "Debt", 100, 100, null, null, "Victory Park Capital", G_PAY, 10, "Facility announced", "", "Private credit facility for a merchant payments and lending business.", "https://launchbaseafrica.com/2026/11/09/sa-fintech-yoco-snags-100m-private-credit-facility", ["VC"], true],
  ["94d89f0a6468f495", "2026-08-04", "Yellow Card", "KE", "Equity", 40, 40, null, null, "SC Ventures; Sony Innovation Fund; Polychain Capital; Blockchain Capital", G_PAY, 4, "Strategic equity reported", "", "Business-to-business stablecoin payments infrastructure. The reporting does not call it a Series C.", D("94d89f0a6468f495"), ["VC", "CORP"], true],
  ["0795cae1ecf13c77", "2026-09-21", "Paymob", "EG", "Equity", 35, 35, null, null, "British International Investment; Global Ventures", G_PAY, 4, "Round reported", "", "Pre-Series C round. Not checked against a further source.", D("0795cae1ecf13c77"), ["DFI", "VC"], false],
  ["89ee244253ab693a", "2026-12-15", "Axis", "EG", "Equity", 34.5, 34.5, null, null, "EBRD; Al Mada Ventures; SANAD Fund for MSME; Endeavor Catalyst", G_PAY, 27, "Series A reported", "", "Led by the EBRD, with Al Mada Ventures and SANAD co-leading. A wallet provider, remittance aggregator and wallet acquirer licensed by the Central Bank of Egypt.", "https://techcabal.com/2026/12/16/egypts-axis-raises-34-5-million/", ["DFI", "VC"], true],
  ["eeb31115edbf929e", "2026-08-04", "Moment", "ZA", "Equity", 22, 22, null, null, "AlphaCode Venture Partners; General Catalyst; MultiChoice; Canal+", G_PAY, 10, "Series A reported", "", "AlphaCode led the round. The stored investor list omits the lead.", "https://fintech.global/2026/08/04/moment-closes-22m-round-to-scale-african-payments/", ["VC", "CORP"], true],
  ["b899f93ef196132d", "2026-05-29", "NALA", "TZ", "Debt", 50, 25, null, null, "Mars Growth Capital", G_PAY, 2, "Facility reported, first tranche", "", "Up to $50M facility. The initial $25M tranche is counted. Cross-border remittances.", D("b899f93ef196132d"), ["VC"], true],
  ["7689be6907854a34", "2026-09-10", "Zeal", "EG", "Equity", 10, 10, null, null, "Not disclosed in most reports", G_PAY, 3, "Round reported", "", "Payment terminal software with loyalty tools. Some outlets say Series A, most do not. Dates range from 10 to 14 September.", "https://allafrica.com/stories/202609150014.html", [], true],
  ["d94b57163ccccd3a", "2026-11-04", "Enza", "EG", "Equity", 6, 6, null, null, "4DX Ventures; British International Investment", G_PAY, 8, "Round reported", "", "Not checked against a further source.", "https://launchbaseafrica.com/2026/11/04/enza-raises-6mn-as-investors-bet-on-africas-paymen", ["DFI", "VC"], false],
  ["a3b8ffa1c04534a4", "2026-09-03", "Nomba", "NG", "Debt", 3, 3, null, null, "Not named", G_PAY, 10, "Facility reported", "", "Not checked against a further source.", D("a3b8ffa1c04534a4"), [], false],
  ["7558956567a4e1a6", "2026-01-23", "OneDosh", "NG", "Equity", 3, 3, null, null, "Not named", G_PAY, 2, "Round reported", "", "Cross-border payments. Not checked against a further source.", D("7558956567a4e1a6"), [], false],
  ["96f4fb50e6f89c16", "2026-06-14", "Stabyl", "NG", "Equity", 2.7, 2.7, null, null, "Konga", G_PAY, 6, "Round reported", "", "Not checked against a further source.", D("96f4fb50e6f89c16"), ["CORP"], false],
  ["d5e853ef9e5c7518", "2026-01-15", "NjiaPay", "ZA", "Equity", 2.1, 2.1, null, null, "Newion", G_PAY, 5, "Round reported", "", "Not checked against a further source.", D("d5e853ef9e5c7518"), ["VC"], false],
  ["2c56f65c3f07f458", "2026-11-10", "Cashi", "SD", "Equity", 0.65, 0.65, null, null, "Proparco", G_PAY, 11, "Investment reported", "", "Reports give about EUR 600,000 or $690,000. Stored at $0.65M and counted as stored.", "https://techmoran.com/2026/11/12/proparco-invests-690000-into-sudans-fintech-cashi/", ["DFI"], false],
  ["88e814c2ba8789b7", "2026-09-03", "Seevcash", "GH", "Equity", 0.33, 0.33, null, null, "Stellar Community Fund", G_PAY, 2, "Round reported", "", "Not checked against a further source.", D("88e814c2ba8789b7"), ["VC"], false],

  /* Insurance */
  ["d788fc9efb5ba4b3", "2026-12-09", "Agrails", "KE", "Equity", 3.2, 3.2, null, null, "Catalyst Fund; Enza Capital; Novastar Ventures; Mercy Corps Ventures", G_INS, 7, "Round reported", "", "Agricultural insurance technology. Not checked against a further source.", "https://techmoran.com/2026/12/16/agrails-raises-3-2-million-to-expand-ai-powered-insurance", ["VC"], false],
  ["5cd792922d6ea80d", "2026-08-17", "Universal Insurance", "NG", "Equity", 4.68, 4.68, null, null, "Not named", G_INS, 1, "Recapitalisation reported", "", "About N7.1bn recapitalisation. One publisher.", D("5cd792922d6ea80d"), [], false],

  /* Not classified from the record */
  ["cc897349e99e6771", "2026-06-08", "Blnk", "EG", "Mixed", 37, 37.1, 24.6, 12.5, "Algebra Ventures; SANAD Fund for MSME; Endeavor Catalyst; local banks", G_OTHER, 2, "Round and debt reported", "", "Reporting splits it into $12.5M equity (Algebra Ventures led) and $24.6M debt from local banks, which sums to $37.1M against $37M stored.", D("cc897349e99e6771"), ["VC", "CB"], true],
  ["2a117db4651a3423", "2026-09-22", "Mission Mobile", "ZA", "Mixed", 30.9, 30.9, null, null, "DNI", G_OTHER, 4, "Facility and equity reported, up to", "", "R500M (about $30.9M), mostly debt with a minority equity stake. The split is not stated. The amount is an upper limit.", D("2a117db4651a3423"), [], true],
  ["178f87c96e2d2401", "2026-04-06", "Lucky", "EG", "Mixed", 23, 23, null, null, "Disruptech Ventures; DPI Nclude; Suez Canal Bank; OneStop", G_OTHER, 7, "Series B reported", "", "A mix of equity and debt. The split is not stated.", D("178f87c96e2d2401"), ["VC", "CB"], true],
  ["c8aee2822f659723", "2026-04-06", "littlefish", "ZA", "Equity", 9.5, 9.5, null, null, "Partech; TLcom Capital; Flourish Ventures; Proparco", G_OTHER, 1, "Series A reported", "", "Stored as an undisclosed South African fintech. Reporting names littlefish and a Partech-led Series A announced in late March 2026.", D("c8aee2822f659723"), ["VC", "DFI"], true],
  ["f504685de06bba2c", "2026-12-16", "Bokra", "EG", "Equity", 7.4, 7.4, null, null, "Sawari Ventures; Ventures Platform; Ingressive Capital; M-Empire; DisrupTech Ventures", G_OTHER, 21, "Announced, subject to regulatory approval", "", "A Sharia-compliant investment platform. Final approval from Egypt's Financial Regulatory Authority was still pending.", "https://thecondia.com/bokra-raises-pre-series-a-nigeria-expansion/", ["VC"], true],
  ["5aa11f7612f8cf22", "2026-04-02", "Kulipa", "KE", "Equity", 6.2, 6.2, null, null, "Flourish Ventures; White Star Capital; Fabric Ventures", G_OTHER, 2, "Round reported", "", "Not checked against a further source.", D("5aa11f7612f8cf22"), ["VC"], false],
  ["d43bf97ef2096c19", "2026-11-10", "Lumepay", "ZA", "Equity", 6, 6, null, null, "Not named", G_OTHER, 16, "Pre-seed reported", "", "A second record of the same round carries a Mozambique country and is set aside below.", "https://launchbaseafrica.com/2026/11/10/south-african-fintech-lumepay-raises-6m-pre-seed-t", [], false],
  ["5295d494c8dcd7d3", "2026-03-23", "Happy Pay", "ZA", "Equity", 5, 5, null, null, "Futuregrowth Asset Management; 4Di Capital; E4E Africa; Equitable Ventures", G_OTHER, 5, "Round reported", "", "Not checked against a further source.", D("5295d494c8dcd7d3"), ["VC"], false],
  ["4506bd18775e731f", "2026-10-09", "WalaPay", "ZA", "Equity", 4.6, 4.6, null, null, "4DX Ventures; JAM Fund", G_OTHER, 2, "Seed reported", "", "Not checked against a further source.", "https://weetracker.com/2026/10/09/walapay-raises-4-6-million-seed-funding/", ["VC"], false],
  ["4c6d539402abfeb3", "2025-12-28", "KaliSpot", "SN", "Equity", 4, 4, null, null, "500 Global", G_OTHER, 2, "Round reported", "", "Not checked against a further source.", D("4c6d539402abfeb3"), ["VC"], false],
  ["eee12570fdca1bbc", "2026-02-25", "WafR", "MA", "Equity", 4, 4, null, null, "LoftyInc Capital; Attijariwafa Ventures; Almada Ventures", G_OTHER, 1, "Round reported", "", "One publisher. Not checked against a further source.", D("eee12570fdca1bbc"), ["VC", "CB"], false],
  ["6e4e0230d44fb136", "2026-10-07", "NeoFleet Capital", "SN", "Equity", 4, 4, null, null, "Mark Loughran", G_OTHER, 6, "Pre-seed reported", "", "Not checked against a further source.", "https://thecondia.com/neofleet-capital-raises-pre-seed/", ["CORP"], false],
  ["270514f2d92a7186", "2026-11-18", "Connect Money", "EG", "Equity", 3.5, 3.5, null, null, "Not named", G_OTHER, 13, "Pre-Series A reported", "", "Not checked against a further source.", "https://weetracker.com/2026/11/20/connect-money-raises-3-5m-pre-series-a-expansion/", [], false],
  ["73a5167eb6631f60", "2026-04-23", "Bfree", "NG", "Not stated", 3.1, 3.1, null, null, "AfricInvest", G_OTHER, 8, "Round reported", "", "AI-driven loan recovery for lenders. TechCabal says AfricInvest led through its Financial Inclusion Vehicle. Dates run from late April to early May 2026. Stored as debt, but the instrument is not stated in reporting.", "https://techmoran.com/2026/05/03/bfree-raises-3-1-million-to-expand-ai-driven-loan-recovery-across-africa/", ["VC"], true],
  ["35e09e6862547f68", "2026-06-24", "Daya", "NG", "Equity", 2.4, 2.4, null, null, "Aptos", G_OTHER, 6, "Round reported", "", "Not checked against a further source.", D("35e09e6862547f68"), ["CORP"], false],
  ["3371dd920430b688", "2026-01-15", "Cardtonic", "NG", "Equity", 2.1, 2.1, null, null, "Not named", G_OTHER, 3, "Round reported", "", "Not checked against a further source.", D("3371dd920430b688"), [], false],
  ["ee32390b6e31cd07", "2026-05-11", "Cauridor", "GN", "Equity", 2, 2, null, null, "Proparco", G_OTHER, 3, "Investment reported", "", "Not checked against a further source.", D("ee32390b6e31cd07"), ["DFI"], false],
  ["d98eb4ad4f0502d4", "2025-12-17", "Kayko", "RW", "Equity", 1.2, 1.2, null, null, "Burrow Capital; Luxembourg Development Agency; Madica; Impacc", G_OTHER, 10, "Round reported", "", "Announced on the first day of the window. Not checked against a further source.", D("d98eb4ad4f0502d4"), ["VC", "DFI"], false],
  ["395ff61e1ebc0114", "2026-10-06", "Cloud9", "KE", "Equity", 0.5, 0.5, null, null, "Alliance", G_OTHER, 7, "Pre-seed reported", "", "Not checked against a further source.", "https://thecondia.com/alliance-gives-cloud9-500k-pre-seed/", ["VC"], false],
  ["4c75957fd3d91927", "2026-04-14", "NectarFi", "NG", "Equity", 0.17, 0.17, null, null, "Not named", G_OTHER, 3, "Round reported", "", "Not checked against a further source.", D("4c75957fd3d91927"), [], false],

  /* Set aside */
  ["317a913dfa16a03b", "2026-11-23", "Federal Government of Nigeria loan (stored without a target)", "NG", "Debt", 500, 0, null, null, "World Bank", G_OTHER, 1, "Sovereign loan reported", X_PROVIDER, "A sovereign borrowing. It is not capital raised by a financial service provider.", D("317a913dfa16a03b"), ["DFI"], false],
  ["d83f4e172b53a57d", "2026-12-03", "Visa accelerator programme", "NG", "Equity", 150, 0, null, null, "Not named", G_OTHER, 1, "Cumulative figure reported", X_PROVIDER, "A cumulative, self-reported programme total and not a transaction.", D("d83f4e172b53a57d"), [], false],
  ["ecd2d69c095f1f20", "2026-12-02", "Rawbank", "CD", "Debt", 100, 0, null, null, "ATF Finance (arranger)", G_BANK, 1, "Signed 3 December 2026", X_PROVIDER, "A trade finance syndication, not lending to households or small businesses.", D("ecd2d69c095f1f20"), [], true],
  ["672c252d636657cc", "2026-12-02", "Snags", "CD", "Debt", 100, 0, null, null, "Not named", G_BANK, 1, "Duplicate", X_DUP, "A second record of the Rawbank syndication, stored under another name.", D("672c252d636657cc"), [], true],
  ["26401d2454d3c96d", "2026-11-18", "First Circle Capital", "EG", "Equity", 26, 0, null, null, "IFC; Bpifrance; FSD Africa", G_OTHER, 29, "Fund close reported", X_FUND, "A fund close. The capital goes to investees, not to a provider here.", "https://techcabal.com/2026/11/18/first-circle-capital-raises-26-million/", ["DFI"], false],
  ["5516d60ef03f85a9", "2026-04-08", "Growth Investment Partners (Ghana)", "GH", "Equity", 20, 0, null, null, "Norfund; Axis Pension Trust", G_OTHER, 3, "Commitments reported", X_FUND, "Norfund ($15M) and Axis Pension Trust ($5M) committed to a fund, which is stored as debt.", D("5516d60ef03f85a9"), ["DFI"], true],
  ["8520cceaa89605a0", "2026-05-16", "MSME facility, Rwanda", "RW", "Equity", 28, 0, null, null, "Proparco", G_OTHER, 1, "Guarantee reported", X_GUARANTEE, "A guarantee supporting MSME lending, stored as equity. A guarantee is not funding.", D("8520cceaa89605a0"), ["DFI"], false],
  ["acc91da92532ff1b", "2026-12-09", "Globeleq", "CM", "Equity", 48.12, 0, null, null, "Socadel", G_OTHER, 1, "Reported", X_NOTFIN, "A power company. The record concerns payment for power and is tagged fintech.", D("acc91da92532ff1b"), [], false],
  ["1f5050b92fef3858", "2026-01-27", "Yakeey", "MA", "Equity", 15, 0, null, null, "Not named", G_OTHER, 3, "Round reported", X_NOTFIN, "A property technology company tagged fintech.", D("1f5050b92fef3858"), [], false],
  ["9dc514e7f9d56d79", "2026-08-11", "Peach Cars", "KE", "Debt", 4, 0, null, null, "Japanese lenders", G_OTHER, 2, "Facility reported", X_NOTFIN, "A used-car marketplace.", D("9dc514e7f9d56d79"), [], false],
  ["0d3fd1a1494edba8", "2026-01-29", "Imara", "KE", "Debt", 1, 0, null, null, "Not named", G_OTHER, 1, "Facility reported", X_NOTFIN, "A gold mining company tagged fintech.", D("0d3fd1a1494edba8"), [], false],
  ["fee96b8bcc216751", "2025-12-25", "Naked Insurtech", "ZA", "Equity", 38, 0, null, null, "BlueOrchard", G_INS, 1, "Re-dated record", X_DUP, "Describes the Series B2 announced in January 2025, stored with a December 2025 date.", D("fee96b8bcc216751"), [], true],
  ["5fe49b1f674df2f4", "2026-02-02", "Naked Insurance", "ZA", "Equity", 17, 0, null, null, "IFC", G_INS, 1, "Re-dated record", X_DUP, "Describes a Series B from February 2023, stored with a February 2026 date.", D("5fe49b1f674df2f4"), ["DFI"], true],
  ["9675ba65ebecaba3", "2026-11-25", "Sul-Africana", "MZ", "Equity", 6, 0, null, null, "Not named", G_OTHER, 1, "Duplicate", X_DUP, "A second record of the Lumepay round, stored with a Mozambique country.", D("9675ba65ebecaba3"), [], true],
  ["a4b2fccfa03ec732", "2026-07-21", "Djamo", "CI", "Equity", 40, 0, null, null, "Not named", G_OTHER, 1, "Target stated", X_PROPOSED, "A raise target mentioned in an interview. No closing was reported.", D("a4b2fccfa03ec732"), [], true],
  ["13e173d48c3429d1", "2026-02-19", "Standard Bank (second record)", "ZA", "Debt", 111.8, 0, null, null, "Not named", G_BANK, 2, "Reported", X_UNVERIFIED, "A second Standard Bank record that was not read against a further source.", D("13e173d48c3429d1"), [], false],
  ["f1ed33c980cbd044", "2026-06-25", "Kappa Pay", "CM", "Equity", 20, 0, null, null, "Not named", G_OTHER, 3, "Reported", X_UNVERIFIED, "Only French-language sources were found and the date is unconfirmed.", D("f1ed33c980cbd044"), [], false],
  ["670ab075fda26e0c", "2026-12-01", "BCI Mauritania", "MR", "Debt", 13.6, 0, null, null, "African Development Bank", G_BANK, 10, "Reported", X_UNVERIFIED, "The article link on the record points to an unrelated article, so the record was set aside.", D("670ab075fda26e0c"), ["DFI"], false],
  ["a7d2bd7c56fb3549", "2026-11-04", "Bank of Industry", "NG", "Debt", 50, 0, null, null, "IFC", G_BANK, 9, "Loan signed, reported", X_UNVERIFIED, "Purpose and end use were not reviewed. The database tags this record energy.", "https://www.premiumtimesng.com/business/business-news/922643-boi-ifc-sign-50-million-loan-", ["DFI"], false],
  ["f4534cfa2df64410", "2026-02-26", "Platinum Credit Uganda", "UG", "Debt", 4, 0, null, null, "Symbiotics", G_CREDIT, 3, "Reported", X_UNVERIFIED, "Not reviewed. The database tags this record mining.", D("f4534cfa2df64410"), ["VC"], false],
  ["d847b5eedd5e486d", "2026-11-19", "Export capacity facility (Egypt)", "EG", "Debt", 30, 0, null, null, "Afreximbank", G_OTHER, 1, "Reported", X_UNVERIFIED, "An export finance facility whose purpose was not reviewed.", D("d847b5eedd5e486d"), ["DFI"], false],
];

export const INCLUSION_ROWS: InclusionRow[] = RAW.map((t) => ({
  id: t[0], announced: t[1], target: t[2], country: t[3], type: t[4], reportedM: t[5], countedM: t[6], debtM: t[7], equityM: t[8],
  financiers: t[9], group: t[10], publishers: t[11], status: t[12], excluded: t[13], note: t[14], article: t[15], cats: t[16], hand: t[17],
}));
