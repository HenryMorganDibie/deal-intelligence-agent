/**
 * Snapshot behind the report "Where the money went: disclosed financing into African energy and infrastructure".
 * Taken 17 December 2026 from the deals database: visible records announced 17 December 2025 to 17 December 2026,
 * tagged energy or infrastructure, equity or debt, with a stated amount and a "confirmed" article check. The group
 * and segment are an analyst reading of each headline. Figures are fixed on purpose: a dated publication must not
 * change when the database does. Each id opens the live public record page.
 */
export type EnergyFlowRow = {
  id: string;
  announced: string;
  target: string;
  type: "Debt" | "Equity";
  usdM: number;
  country: string;
  financiers: string;
  group: "Transition" | "Adjacent";
  segment: string;
  /** The article the confirmation check read. */
  article: string;
  /** Distinct outlets reporting the deal. */
  outlets: number;
};

export const ENERGY_FLOW_ROWS: EnergyFlowRow[] = [
  {
    "id": "76a20f7aa3cd2d8f",
    "announced": "2026-11-13",
    "target": "Shokeir Wind Energy",
    "type": "Debt",
    "usdM": 588.0,
    "country": "Egypt",
    "financiers": "",
    "group": "Transition",
    "segment": "Wind and storage",
    "article": "https://www.zawya.com/en/capital-markets/egypts-shokeir-wind-energy-signs-588mln-loan-deal-2271506",
    "outlets": 2
  },
  {
    "id": "319d2e8b02d95878",
    "announced": "2026-12-10",
    "target": "AMEA Power (battery storage)",
    "type": "Debt",
    "usdM": 326.0,
    "country": "Egypt",
    "financiers": "ILX Funds, Commercial International Bank",
    "group": "Transition",
    "segment": "Wind and storage",
    "article": "https://africanminingmarket.com/amea-power-secures-usd326-million-financing-for-egypts-first-standalone-bess-projects/27874/",
    "outlets": 8
  },
  {
    "id": "8d4744621167bf59",
    "announced": "2026-10-15",
    "target": "Afrochine Smelting (solar plant)",
    "type": "Equity",
    "usdM": 155.5,
    "country": "Zimbabwe",
    "financiers": "",
    "group": "Transition",
    "segment": "Solar, hydro and renewable platforms",
    "article": "https://solarquarter.com/2026/10/15/afrochine-smelting-secures-us155-5-million-for-115-mw-solar-power-plant-in-zimbabwe/",
    "outlets": 1
  },
  {
    "id": "6e5b6ae2f5af1bee",
    "announced": "2026-06-13",
    "target": "Solarcentury Africa",
    "type": "Debt",
    "usdM": 80.0,
    "country": "Regional or not placed",
    "financiers": "FMO",
    "group": "Transition",
    "segment": "Solar, hydro and renewable platforms",
    "article": "https://www.greenbuildingafrica.co.za/fmo-backs-solarcentury-africa-with-us80-million-financing-for-southern-africa-solar-expansion/",
    "outlets": 1
  },
  {
    "id": "7e13d9d66dcc8edf",
    "announced": "2026-06-16",
    "target": "Axian Energy",
    "type": "Debt",
    "usdM": 60.0,
    "country": "Regional or not placed",
    "financiers": "",
    "group": "Transition",
    "segment": "Solar, hydro and renewable platforms",
    "article": "https://www.billionaires.africa/2026/06/16/madagascar-billionaire-hassanein-hiridjees-axian-energy-raises-60-million-to-expand-renewable-power-across-africa/",
    "outlets": 1
  },
  {
    "id": "6cf33a8dc5d629a4",
    "announced": "2026-07-07",
    "target": "Sistema.bio",
    "type": "Equity",
    "usdM": 53.0,
    "country": "Regional or not placed",
    "financiers": "",
    "group": "Transition",
    "segment": "Off-grid, mini-grid and productive use",
    "article": "https://technext24.com/news/sistema-bio-raises-53-cheap-clean-energy/",
    "outlets": 1
  },
  {
    "id": "0e94666587401a86",
    "announced": "2025-12-24",
    "target": "PowerGen",
    "type": "Equity",
    "usdM": 50.0,
    "country": "Kenya",
    "financiers": "",
    "group": "Transition",
    "segment": "Solar, hydro and renewable platforms",
    "article": "https://www.techinafrica.com/powergen-raises-50m-scale-renewable-energy-kenya/",
    "outlets": 1
  },
  {
    "id": "4749e66d9e3a297e",
    "announced": "2026-10-30",
    "target": "AXIAN (Benin solar plants)",
    "type": "Equity",
    "usdM": 34.0,
    "country": "Madagascar",
    "financiers": "FMO",
    "group": "Transition",
    "segment": "Solar, hydro and renewable platforms",
    "article": "https://www.billionaires.africa/2026/10/30/madagascar-billionaire-hassanein-hiridjees-axian-secures-34-million-for-four-benin-solar-plants/",
    "outlets": 1
  },
  {
    "id": "944b0f8d0c1b3e3f",
    "announced": "2026-06-25",
    "target": "Undisclosed mini-grid operator",
    "type": "Equity",
    "usdM": 31.0,
    "country": "Nigeria",
    "financiers": "",
    "group": "Transition",
    "segment": "Off-grid, mini-grid and productive use",
    "article": "https://leadership.ng/solar-mini-grid-operator-secures-31m-for-nigerian-expansion/",
    "outlets": 1
  },
  {
    "id": "a4dacb76d3214a3c",
    "announced": "2026-05-28",
    "target": "Anzana (hydropower)",
    "type": "Debt",
    "usdM": 20.0,
    "country": "Kenya",
    "financiers": "BII",
    "group": "Transition",
    "segment": "Solar, hydro and renewable platforms",
    "article": "https://innovation-village.com/anzana-secures-20-million-debt-facility-from-bii-to-expand-hydropower-across-africa/",
    "outlets": 6
  },
  {
    "id": "2b2c103a64a4a0b7",
    "announced": "2026-11-17",
    "target": "LMI Holdings",
    "type": "Equity",
    "usdM": 18.2,
    "country": "Ghana",
    "financiers": "EAAIF, Ninety One",
    "group": "Transition",
    "segment": "Solar, hydro and renewable platforms",
    "article": "https://innovation-village.com/lmi-holdings-secures-18-15m-funding-from-eaaif-and-ninety-one-for-major-solar-power-plant-in-ghana/",
    "outlets": 1
  },
  {
    "id": "6d03e3d95c198129",
    "announced": "2026-06-25",
    "target": "Crossboundary Access",
    "type": "Equity",
    "usdM": 10.0,
    "country": "Regional or not placed",
    "financiers": "IFC",
    "group": "Transition",
    "segment": "Solar, hydro and renewable platforms",
    "article": "https://solarquarter.com/2026/06/29/ifc-invests-10-million-in-crossboundary-access-to-expand-renewable-energy-across-sub-saharan-africa/",
    "outlets": 3
  },
  {
    "id": "ddb26229bccd7b22",
    "announced": "2026-09-24",
    "target": "SunCulture",
    "type": "Debt",
    "usdM": 10.0,
    "country": "Kenya",
    "financiers": "Mirova",
    "group": "Transition",
    "segment": "Off-grid, mini-grid and productive use",
    "article": "https://www.africaprivateequitynews.com/p/sunculture-closes-10m-solar-irrigation",
    "outlets": 3
  },
  {
    "id": "3b005ef4be94aed3",
    "announced": "2026-02-27",
    "target": "Wits (hydrogen localisation)",
    "type": "Equity",
    "usdM": 5.6,
    "country": "South Africa",
    "financiers": "Air Liquide",
    "group": "Transition",
    "segment": "Hydrogen research",
    "article": "https://www.engineeringnews.co.za/article/air-liquide-invests-r100m-in-wits-south-africa-hydrogen-localisation-initiative-2026-02-27",
    "outlets": 1
  },
  {
    "id": "ec722bb3ec662ea2",
    "announced": "2026-12-09",
    "target": "Miale Solar",
    "type": "Equity",
    "usdM": 5.5,
    "country": "Kenya",
    "financiers": "Hivos-Triodos Fonds",
    "group": "Transition",
    "segment": "Solar, hydro and renewable platforms",
    "article": "https://www.techinafrica.com/kenyas-miale-solar-secures-5-5-million-from-hivos-triodos-fonds-to-add-9-mw-of-solar-capacity/",
    "outlets": 1
  },
  {
    "id": "f72a811090113bc0",
    "announced": "2026-12-04",
    "target": "Renewvia",
    "type": "Debt",
    "usdM": 3.0,
    "country": "Nigeria",
    "financiers": "",
    "group": "Transition",
    "segment": "Off-grid, mini-grid and productive use",
    "article": "https://www.prnewswire.com/news-releases/renewvia-raises-usd-3m-to-power-32-000-in-niger-delta-with-commercially-viable-mesh-grid-tech-302957450.html",
    "outlets": 10
  },
  {
    "id": "cdff9dc29d2268c9",
    "announced": "2026-10-27",
    "target": "NoorNation (solar irrigation)",
    "type": "Equity",
    "usdM": 1.05,
    "country": "Egypt",
    "financiers": "Linah Farms, Catalyst Fund, KBW Ventures",
    "group": "Transition",
    "segment": "Off-grid, mini-grid and productive use",
    "article": "https://techbuild.africa/egypts-noornation-1-05m-solar-powered-irrigation/",
    "outlets": 16
  },
  {
    "id": "2631179733a79afa",
    "announced": "2026-01-20",
    "target": "AXIAN Energy",
    "type": "Equity",
    "usdM": 1.0,
    "country": "Regional or not placed",
    "financiers": "",
    "group": "Transition",
    "segment": "Solar, hydro and renewable platforms",
    "article": "https://leadership.ng/axian-energy-raises-1m-to-expand-africas-energy-transition/",
    "outlets": 1
  },
  {
    "id": "1b2a8fbe2f3c72ba",
    "announced": "2025-12-21",
    "target": "Heirs Energies",
    "type": "Debt",
    "usdM": 750.0,
    "country": "Nigeria",
    "financiers": "Afreximbank",
    "group": "Adjacent",
    "segment": "Diversified energy holding",
    "article": "https://africa.businessinsider.com/local/markets/tony-elumelus-heirs-energies-secures-dollar750-million-from-afreximbank-in-major/2c3v81l",
    "outlets": 4
  },
  {
    "id": "18d70881ae3f013a",
    "announced": "2025-12-19",
    "target": "Lobito Corridor",
    "type": "Debt",
    "usdM": 553.0,
    "country": "Angola",
    "financiers": "US government",
    "group": "Adjacent",
    "segment": "Transport infrastructure",
    "article": "https://trendsnafrica.com/u-s-backs-lobito-corridor-with-usd-553-mn-loan-to-revive-angolas-benguela-railway/",
    "outlets": 1
  },
  {
    "id": "0380e4f82cb0c2d6",
    "announced": "2026-11-13",
    "target": "Jindal Power",
    "type": "Debt",
    "usdM": 470.0,
    "country": "Botswana",
    "financiers": "Indian banks",
    "group": "Adjacent",
    "segment": "Coal-fired power (per press)",
    "article": "https://economictimes.indiatimes.com/industry/energy/power/indias-jindal-power-gets-470-million-loan-for-botswana-project/articleshow/135789888.cms",
    "outlets": 13
  },
  {
    "id": "c0b0e5903258d87f",
    "announced": "2026-01-09",
    "target": "Levene Energy (Axxela stake)",
    "type": "Debt",
    "usdM": 64.0,
    "country": "Nigeria",
    "financiers": "Afreximbank",
    "group": "Adjacent",
    "segment": "Diversified energy holding",
    "article": "https://www.billionaires.africa/2026/01/09/nigerian-entrepreneur-nzan-ogbes-levene-energy-secures-64m-afreximbank-loan-for-axxela-stake/",
    "outlets": 2
  }
];
