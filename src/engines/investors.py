"""
Investors, funds, LPs and GP activity, built from the deals database.

Every party in a deal gets a role:
  investor   equity investor in a funding round (lead or participant)
  lender     provider of a loan, facility or bond
  acquirer   buyer in an acquisition or merger
  seller     seller in an exit or divestment
  lp         limited partner / anchor commitment to a fund
  gp         fund manager raising or closing a fund

A profile aggregates one party's deals: counts by role, disclosed US dollars,
sectors, countries, stages, co-investors and the most recent transactions.
A curated registry of Africa-focused investors supplies type, headquarters and
name variants ("BII" and "CDC Group" are British International Investment), so
reports under different names land on one profile.
"""
from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Iterable, Optional

from src.engines.deals import normalise_name


@dataclass(frozen=True)
class Investor:
    name: str
    kind: str                  # dfi, multilateral, private_equity, private_credit, venture_capital, growth, impact,
                               # sovereign, pension, bank, foundation, corporate_venture, accelerator
    hq: str
    aliases: tuple[str, ...] = ()


REGISTRY: tuple[Investor, ...] = (
    # Development finance institutions and multilaterals
    Investor("International Finance Corporation", "dfi", "Washington, DC, United States", ("IFC", "International Financing Corporation")),
    Investor("British International Investment", "dfi", "London, United Kingdom", ("BII", "CDC Group", "CDC")),
    Investor("Proparco", "dfi", "Paris, France"),
    Investor("FMO", "dfi", "The Hague, Netherlands", ("Dutch entrepreneurial development bank",)),
    Investor("Norfund", "dfi", "Oslo, Norway"),
    Investor("Swedfund", "dfi", "Stockholm, Sweden"),
    Investor("Finnfund", "dfi", "Helsinki, Finland"),
    Investor("DEG", "dfi", "Cologne, Germany", ("DEG - Deutsche Investitions- und Entwicklungsgesellschaft",)),
    Investor("U.S. International Development Finance Corporation", "dfi", "Washington, DC, United States",
             ("DFC", "OPIC", "Overseas Private Investment Corporation")),
    Investor("European Investment Bank", "multilateral", "Luxembourg", ("EIB",)),
    Investor("African Development Bank", "multilateral", "Abidjan, Côte d'Ivoire", ("AfDB", "BAD", "Banque africaine de développement")),
    Investor("Afreximbank", "multilateral", "Cairo, Egypt", ("African Export-Import Bank",)),
    Investor("Africa Finance Corporation", "multilateral", "Lagos, Nigeria", ("AFC",)),
    Investor("Africa50", "multilateral", "Casablanca, Morocco", ("Africa50 Infrastructure Acceleration Fund",)),
    Investor("Shelter Afrique", "multilateral", "Nairobi, Kenya"),
    Investor("Trade and Development Bank", "multilateral", "Nairobi, Kenya", ("TDB Group", "TDB")),
    Investor("Islamic Development Bank", "multilateral", "Jeddah, Saudi Arabia", ("IsDB",)),
    Investor("AgDevCo", "dfi", "London, United Kingdom"),
    Investor("European Bank for Reconstruction and Development", "multilateral", "London, United Kingdom", ("EBRD",)),
    Investor("KfW", "dfi", "Frankfurt, Germany", ("KfW Development Bank", "KfW Entwicklungsbank")),
    Investor("Agence Française de Développement", "dfi", "Paris, France", ("AFD",)),
    Investor("BIO", "dfi", "Brussels, Belgium", ("Belgian Investment Company for Developing Countries",)),
    Investor("IFU", "dfi", "Copenhagen, Denmark", ("Investment Fund for Developing Countries", "Impact Fund Denmark")),
    Investor("SIFEM", "dfi", "Bern, Switzerland", ("Swiss Investment Fund for Emerging Markets",)),
    Investor("Cofides", "dfi", "Madrid, Spain"),
    Investor("OeEB", "dfi", "Vienna, Austria", ("Development Bank of Austria",)),
    Investor("JICA", "dfi", "Tokyo, Japan", ("Japan International Cooperation Agency",)),
    Investor("JBIC", "dfi", "Tokyo, Japan", ("Japan Bank for International Cooperation",)),
    Investor("China Development Bank", "dfi", "Beijing, China"),
    Investor("Private Infrastructure Development Group", "dfi", "London, United Kingdom", ("PIDG",)),
    Investor("InfraCo Africa", "dfi", "London, United Kingdom"),
    Investor("GuarantCo", "dfi", "London, United Kingdom"),
    Investor("Emerging Africa Infrastructure Fund", "dfi", "London, United Kingdom", ("EAIF",)),
    Investor("Development Bank of Southern Africa", "dfi", "Midrand, South Africa", ("DBSA",)),
    Investor("Industrial Development Corporation", "dfi", "Johannesburg, South Africa", ("IDC",)),
    Investor("Bank of Industry", "dfi", "Lagos, Nigeria", ("BOI",)),
    Investor("Development Bank of Nigeria", "dfi", "Abuja, Nigeria", ("DBN",)),
    Investor("Fund for Export Development in Africa", "dfi", "Kigali, Rwanda", ("FEDA",)),
    Investor("AgriFI", "dfi", "Brussels, Belgium", ("EU AgriFI",)),
    Investor("African Development Fund", "multilateral", "Abidjan, Côte d'Ivoire"),
    Investor("West African Development Bank", "multilateral", "Lomé, Togo", ("BOAD",)),
    Investor("ECOWAS Bank for Investment and Development", "multilateral", "Lomé, Togo", ("EBID",)),
    Investor("New Development Bank", "multilateral", "Shanghai, China", ("NDB",)),
    Investor("OPEC Fund for International Development", "multilateral", "Vienna, Austria", ("OPEC Fund",)),
    Investor("Arab Bank for Economic Development in Africa", "multilateral", "Khartoum, Sudan", ("BADEA",)),
    Investor("Islamic Corporation for the Development of the Private Sector", "multilateral", "Jeddah, Saudi Arabia", ("ICD",)),
    Investor("International Islamic Trade Finance Corporation", "multilateral", "Jeddah, Saudi Arabia", ("ITFC",)),
    # Private equity and growth
    Investor("Helios Investment Partners", "private_equity", "London, United Kingdom", ("Helios",)),
    Investor("Development Partners International", "private_equity", "London, United Kingdom", ("DPI",)),
    Investor("Actis", "private_equity", "London, United Kingdom"),
    Investor("AfricInvest", "private_equity", "Tunis, Tunisia"),
    Investor("Adenia Partners", "private_equity", "Port Louis, Mauritius", ("Adenia",)),
    Investor("Amethis", "private_equity", "Paris, France"),
    Investor("Lightrock", "growth", "London, United Kingdom"),
    Investor("Ninety One", "private_equity", "London, United Kingdom"),
    Investor("Old Mutual Alternative Investments", "private_equity", "Cape Town, South Africa", ("OMAI",)),
    Investor("African Infrastructure Investment Managers", "private_equity", "Cape Town, South Africa", ("AIIM",)),
    Investor("Metier", "private_equity", "Johannesburg, South Africa", ("Metier Capital Growth Fund III",)),
    Investor("Mediterrania Capital Partners", "private_equity", "Barcelona, Spain", ("Mediterrania Capital",)),
    Investor("SPE Capital", "private_equity", "Tunis, Tunisia"),
    Investor("Inspired Evolution", "private_equity", "Cape Town, South Africa"),
    Investor("Adiwale Partners", "private_equity", "Abidjan, Côte d'Ivoire"),
    Investor("Sahel Capital", "private_equity", "Lagos, Nigeria"),
    Investor("Verod Capital", "private_equity", "Lagos, Nigeria", ("Verod Capital Management",)),
    Investor("Aruwa Capital Management", "private_equity", "Lagos, Nigeria", ("Aruwa Capital",)),
    Investor("CardinalStone", "private_equity", "Lagos, Nigeria", ("CardinalStone Capital Advisers",)),
    Investor("Denham Capital", "private_equity", "Boston, United States"),
    Investor("Emerging Capital Partners", "private_equity", "Washington, DC, United States", ("ECP",)),
    Investor("Apis Partners", "private_equity", "London, United Kingdom"),
    Investor("Abraaj", "private_equity", "Dubai, United Arab Emirates", ("Abraaj Group",)),
    Investor("Climate Fund Managers", "private_equity", "Rotterdam, Netherlands"),
    Investor("Phatisa", "private_equity", "Port Louis, Mauritius"),
    Investor("Alterra Capital Partners", "private_equity", "Washington, DC, United States"),
    Investor("Convergence Partners", "private_equity", "Johannesburg, South Africa"),
    Investor("Ethos Private Equity", "private_equity", "Johannesburg, South Africa", ("Ethos",)),
    Investor("Capitalworks", "private_equity", "Johannesburg, South Africa"),
    Investor("Sanari Capital", "private_equity", "Johannesburg, South Africa"),
    Investor("Kibo Capital Partners", "private_equity", "Port Louis, Mauritius"),
    Investor("Cauris Management", "private_equity", "Lomé, Togo"),
    Investor("Investisseurs & Partenaires", "private_equity", "Paris, France", ("I&P",)),
    Investor("Ascent Capital Africa", "private_equity", "Nairobi, Kenya"),
    Investor("Catalyst Principal Partners", "private_equity", "Nairobi, Kenya"),
    Investor("Fanisi Capital", "private_equity", "Nairobi, Kenya"),
    Investor("XSML Capital", "private_equity", "Amsterdam, Netherlands", ("XSML",)),
    Investor("DOB Equity", "private_equity", "Nijmegen, Netherlands"),
    Investor("Growth Investment Partners Ghana", "private_equity", "Accra, Ghana", ("GIP Ghana",)),
    Investor("Sango Capital", "private_equity", "Johannesburg, South Africa"),
    Investor("Enko Capital", "private_equity", "Johannesburg, South Africa"),
    Investor("Kasada Capital Management", "private_equity", "Paris, France", ("Kasada Capital", "Kasada")),
    Investor("Alcazar Energy Partners", "private_equity", "Dubai, United Arab Emirates"),
    Investor("LeapFrog Investments", "private_equity", "London, United Kingdom", ("LeapFrog",)),
    Investor("Carlyle", "private_equity", "Washington, DC, United States", ("Carlyle Group", "The Carlyle Group")),
    Investor("KKR", "private_equity", "New York, United States"),
    Investor("Blackstone", "private_equity", "New York, United States"),
    Investor("TPG", "private_equity", "Fort Worth, United States", ("TPG Rise", "The Rise Fund")),
    Investor("Warburg Pincus", "private_equity", "New York, United States"),
    Investor("General Atlantic", "growth", "New York, United States"),
    Investor("Tiger Global", "growth", "New York, United States", ("Tiger Global Management",)),
    Investor("SoftBank", "growth", "Tokyo, Japan", ("SoftBank Vision Fund", "SoftBank Group")),
    # Private credit
    Investor("Vantage Capital", "private_credit", "Johannesburg, South Africa"),
    Investor("Verdant Capital", "private_credit", "Johannesburg, South Africa"),
    Investor("TLG Capital", "private_credit", "London, United Kingdom", ("TLG",)),
    Investor("BluePeak Private Capital", "private_credit", "Luxembourg", ("BluePeak",)),
    Investor("African Local Currency Bond Fund", "private_credit", "Luxembourg", ("ALCB Fund",)),
    Investor("Africa Go Green Fund", "private_credit", "Luxembourg"),
    Investor("Symbiotics", "private_credit", "Geneva, Switzerland"),
    # Impact investors and foundations
    Investor("Acumen", "impact", "New York, United States", ("Acumen Fund",)),
    Investor("Mirova", "impact", "Paris, France"),
    Investor("Incofin", "impact", "Antwerp, Belgium", ("Incofin Investment Management",)),
    Investor("Bill & Melinda Gates Foundation", "foundation", "Seattle, United States", ("Gates Foundation",)),
    Investor("Mastercard Foundation", "foundation", "Toronto, Canada"),
    Investor("Rockefeller Foundation", "foundation", "New York, United States"),
    # Venture capital and accelerators
    Investor("Partech Africa", "venture_capital", "Paris, France", ("Partech",)),
    Investor("TLcom Capital", "venture_capital", "London, United Kingdom", ("TLcom",)),
    Investor("Novastar Ventures", "venture_capital", "Nairobi, Kenya", ("Novastar",)),
    Investor("Factor[e] Ventures", "venture_capital", "Washington, DC, United States", ("Factore Ventures", "Factor E Ventures")),
    Investor("4DX Ventures", "venture_capital", "Washington, DC, United States"),
    Investor("Ventures Platform", "venture_capital", "Abuja, Nigeria"),
    Investor("Future Africa", "venture_capital", "Lagos, Nigeria"),
    Investor("Norrsken22", "venture_capital", "Stockholm, Sweden"),
    Investor("Algebra Ventures", "venture_capital", "Cairo, Egypt"),
    Investor("Sawari Ventures", "venture_capital", "Cairo, Egypt"),
    Investor("Janngo Capital", "venture_capital", "Abidjan, Côte d'Ivoire", ("Janngo",)),
    Investor("Y Combinator", "accelerator", "San Francisco, United States", ("YC",)),
    Investor("Goodwell Investments", "venture_capital", "Amsterdam, Netherlands", ("Goodwell",)),
    Investor("AHL Venture Partners", "venture_capital", "Nairobi, Kenya"),
    Investor("Teranga Capital", "venture_capital", "Dakar, Senegal"),
    Investor("Saviu Ventures", "venture_capital", "Paris, France"),
    Investor("Breega", "venture_capital", "Paris, France"),
    Investor("P1 Ventures", "venture_capital", "Lagos, Nigeria"),
    Investor("Knife Capital", "venture_capital", "Cape Town, South Africa"),
    Investor("Greenhouse Capital", "venture_capital", "Lagos, Nigeria"),
    Investor("HAVAÍC", "venture_capital", "Cape Town, South Africa", ("Havaic",)),
    Investor("Renew Capital", "venture_capital", "Addis Ababa, Ethiopia"),
    Investor("Aqua-Spark", "venture_capital", "Utrecht, Netherlands"),
    Investor("MaC Venture Capital", "venture_capital", "Los Angeles, United States", ("Mac VC", "MaC VC")),
    Investor("Verod-Kepple Africa Ventures", "venture_capital", "Lagos, Nigeria"),
    Investor("Kepple Africa Ventures", "venture_capital", "Nairobi, Kenya"),
    Investor("Alumni Ventures", "venture_capital", "Manchester, United States"),
    Investor("Rebel Fund", "venture_capital", "San Francisco, United States"),
    Investor("Chui Ventures", "venture_capital", "Nairobi, Kenya"),
    Investor("Seedstars Ventures", "venture_capital", "Geneva, Switzerland", ("Seedstars",)),
    Investor("Bonfire Ventures", "venture_capital", "Los Angeles, United States"),
    Investor("MetaProp VC", "venture_capital", "New York, United States", ("Metaprop",)),
    Investor("Invenfin", "venture_capital", "Stellenbosch, South Africa"),
    Investor("DisrupTech Ventures", "venture_capital", "Giza, Egypt"),
    Investor("Raed Ventures", "venture_capital", "Riyadh, Saudi Arabia"),
    Investor("Voltron Capital", "venture_capital", "Lagos, Nigeria"),
    Investor("4Di Capital", "venture_capital", "Cape Town, South Africa"),
    Investor("Newfund Capital", "venture_capital", "Paris, France"),
    Investor("Soma Capital", "venture_capital", "San Francisco, United States"),
    Investor("500 Global", "venture_capital", "San Francisco, United States", ("500 Startups",)),
    Investor("Oikocredit", "impact", "Amersfoort, Netherlands"),
    Investor("Orange Ventures", "corporate_venture", "Paris, France"),
    Investor("Salesforce Ventures", "corporate_venture", "San Francisco, United States"),
    Investor("Maersk Growth", "corporate_venture", "Copenhagen, Denmark"),
    Investor("Speedinvest", "venture_capital", "Vienna, Austria"),
    Investor("Twin Path Ventures", "venture_capital", "London, United Kingdom"),
    Investor("Fuel Ventures", "venture_capital", "London, United Kingdom"),
    Investor("Acumen Resilient Agriculture Fund", "impact", "Nairobi, Kenya", ("ARAF",)),
    # BEGIN researched (sources kept in the research log)
    Investor("Techstars", "accelerator", "New York, United States"),
    Investor("Beco Capital", "venture_capital", "Dubai, United Arab Emirates"),
    Investor("E3 Capital", "venture_capital", "Nairobi, Kenya"),
    Investor("EAAIF", "private_credit", "London, United Kingdom"),
    Investor("All On", "impact", "Lagos, Nigeria"),
    Investor("A.P. Moller Capital", "private_equity", "Copenhagen, Denmark"),
    Investor("AMCON", "sovereign", "Abuja, Nigeria"),
    Investor("Beltone Venture Capital", "venture_capital", "Cairo, Egypt"),
    Investor("Madica", "venture_capital", "Nairobi, Kenya"),
    Investor("NSSF", "pension", "Kampala, Uganda"),
    Investor("VestedWorld", "venture_capital", "Chicago, United States", ("Vested World",)),
    Investor("54 Collective", "venture_capital", "Johannesburg, South Africa"),
    Investor("A15", "venture_capital", "Cairo, Egypt"),
    Investor("Africa Lighthouse Capital", "private_equity", "Gaborone, Botswana"),
    Investor("Appian", "private_equity", "London, United Kingdom"),
    Investor("Atlantica Ventures", "venture_capital", "Lagos, Nigeria"),
    Investor("Breyer Capital", "venture_capital", "Austin, United States"),
    Investor("Chan Zuckerberg Initiative", "foundation", "Redwood City, United States"),
    Investor("CommerzVentures", "corporate_venture", "Frankfurt, Germany"),
    Investor("EchoVC", "venture_capital", "Lagos, Nigeria"),
    Investor("Equitable Ventures", "venture_capital", "Calebasses, Mauritius"),
    Investor("FinDev Canada", "dfi", "Montreal, Canada"),
    Investor("Founder Collective", "venture_capital", "Cambridge, United States"),
    Investor("Kholo Capital", "private_credit", "Johannesburg, South Africa"),
    Investor("Lateral Capital", "venture_capital", "New York, United States"),
    Investor("Left Lane Capital", "growth", "New York, United States"),
    Investor("Maia Capital", "private_credit", "Johannesburg, South Africa"),
    Investor("MEST Africa", "accelerator", "Accra, Ghana"),
    Investor("Omidyar Network", "foundation", "Redwood City, United States"),
    Investor("Plug and Play", "accelerator", "Sunnyvale, United States"),
    Investor("Social Capital", "venture_capital", "Palo Alto, United States"),
    Investor("Wamda Capital", "venture_capital", "Dubai, United Arab Emirates"),
    Investor("Accel", "venture_capital", "Palo Alto, United States"),
    Investor("Arab Bank", "bank", "Amman, Jordan"),
    Investor("Baobab Network", "accelerator", "Nairobi, Kenya"),
    Investor("Blue Haven Initiative", "impact", "Cambridge, United States"),
    Investor("BlueOrchard", "impact", "Zurich, Switzerland"),
    Investor("Bpifrance", "dfi", "Maisons-Alfort, France"),
    Investor("CBA", "bank", "Nairobi, Kenya"),
    Investor("CMT Digital", "venture_capital", "Chicago, United States"),
    Investor("Cooperative Bank of Oromia", "bank", "Addis Ababa, Ethiopia"),
    Investor("Egypt Ventures", "venture_capital", "Cairo, Egypt"),
    Investor("Eos Capital", "private_equity", "Windhoek, Namibia"),
    Investor("Equator", "venture_capital", "Nairobi, Kenya"),
    Investor("Ethiopian Investment Holdings", "sovereign", "Addis Ababa, Ethiopia"),
    Investor("FCMB", "bank", "Lagos, Nigeria"),
    Investor("Firstminute Capital", "venture_capital", "London, United Kingdom"),
    Investor("FSD Africa", "impact", "Nairobi, Kenya"),
    Investor("Global Innovation Fund", "impact", "London, United Kingdom", ("GIF",)),
    Investor("Green Climate Fund", "multilateral", "Incheon, South Korea"),
    Investor("Helios Digital Ventures", "venture_capital", "London, United Kingdom"),
    Investor("HOF Capital", "venture_capital", "New York, United States"),
    Investor("Infra Impact Investment Managers", "impact", "Cape Town, South Africa"),
    Investor("LocalGlobe", "venture_capital", "London, United Kingdom", ("Phoenix Court Group",)),
    Investor("Lux Capital", "venture_capital", "New York, United States"),
    Investor("Mercy Corps Ventures", "impact", "Portland, United States"),
    Investor("New Forests", "private_equity", "Sydney, Australia"),
    Investor("Nuwa Capital", "venture_capital", "Dubai, United Arab Emirates"),
    Investor("Polychain Capital", "venture_capital", "San Francisco, United States"),
    Investor("SANAD Fund", "impact", "Bertrange, Luxembourg"),
    Investor("Sanlam Private Equity", "private_equity", "Bellville, South Africa"),
    Investor("Sequoia China", "venture_capital", "Beijing, China", ("HongShan",)),
    Investor("Untapped Global", "venture_capital", "San Francisco, United States"),
    Investor("US International Development Finance Corporation", "dfi", "Washington, DC, United States", ("US DFC", "DFC", "Development Finance Corporation",)),
    Investor("World Bank", "multilateral", "Washington, DC, United States", ("International Bank for Reconstruction and Development",)),
    Investor("Aavishkaar ESG First Fund", "impact", "Mumbai, India"),
    Investor("Acasia Ventures", "venture_capital", "Cairo, Egypt"),
    Investor("Adenia Capital", "private_equity", "Beau Plan, Mauritius"),
    Investor("Adjuvant Capital", "venture_capital", "New York, United States"),
    Investor("Admaius Capital", "private_equity", "Kigali, Rwanda", ("Admaius Capital Partners",)),
    Investor("Admaius Capital Partners", "private_equity", "Kigali, Rwanda"),
    Investor("Africa Infrastructure Investment Managers", "private_equity", "Cape Town, South Africa"),
    Investor("African Guarantee Fund", "dfi", "Nairobi, Kenya"),
    Investor("Avenir Growth", "growth", "New York, United States"),
    Investor("Banque Misr", "bank", "Cairo, Egypt"),
    Investor("Barclays", "bank", "London, United Kingdom"),
    Investor("Base10 Partners", "venture_capital", "San Francisco, United States"),
    Investor("Berkshire Partners", "private_equity", "Boston, United States"),
    Investor("Capitec", "bank", "Stellenbosch, South Africa"),
    Investor("Cathexis Ventures", "venture_capital", "Houston, United States"),
    Investor("Chandaria Capital", "venture_capital", "Nairobi, Kenya"),
    Investor("Chandaria Foundation", "foundation", "Nairobi, Kenya"),
    Investor("China–Africa Development Fund", "dfi", "Beijing, China"),
    Investor("Climate Investor Three Fund", "impact", "The Hague, Netherlands"),
    Investor("Commerce Ventures", "venture_capital", "San Francisco, United States"),
    Investor("Consonance", "growth", "Lagos, Nigeria"),
    Investor("Costanoa Ventures", "venture_capital", "Palo Alto, United States"),
    Investor("CRDB Bank of Tanzania", "bank", "Dar es Salaam, Tanzania"),
    Investor("Cygnum Capital", "private_credit", "London, United Kingdom"),
    Investor("Deutsche Bank", "bank", "Frankfurt, Germany"),
    Investor("Distributed Global", "venture_capital", "Los Angeles, United States"),
    Investor("DN Capital", "venture_capital", "London, United Kingdom"),
    Investor("ECOWAS Bank", "multilateral", "Lome, Togo"),
    Investor("ElectriFI", "dfi", "Brussels, Belgium"),
    Investor("Expert Dojo", "accelerator", "Santa Monica, United States"),
    Investor("FINCA Ventures", "impact", "Washington, DC, United States"),
    Investor("Fireball Capital", "venture_capital", "Cape Town, South Africa"),
    Investor("Foundation Ventures", "venture_capital", "Cairo, Egypt"),
    Investor("Founders Fund", "venture_capital", "San Francisco, United States"),
    Investor("GaoRong Capital", "venture_capital", "Beijing, China"),
    Investor("Gemcorp Capital", "private_credit", "London, United Kingdom"),
    Investor("KawiSafi Ventures", "venture_capital", "Nairobi, Kenya"),
    Investor("Ke Nako Capital", "private_equity", "Cape Town, South Africa"),
    Investor("Khosla Ventures", "venture_capital", "Menlo Park, United States"),
    Investor("Lattice Fund", "venture_capital", "San Francisco, United States"),
    Investor("Luminate", "foundation", "London, United Kingdom"),
    Investor("Maendeleo Bank", "bank", "Dar es Salaam, Tanzania"),
    Investor("Mangwana Capital", "private_equity", "Harare, Zimbabwe"),
    Investor("Maroc Numeric Fund", "venture_capital", "Casablanca, Morocco"),
    Investor("Meridiam", "private_equity", "Paris, France"),
    Investor("Next176", "venture_capital", "Johannesburg, South Africa"),
    Investor("Oman Technology Fund", "venture_capital", "Muscat, Oman"),
    Investor("Paradigm", "venture_capital", "San Francisco, United States"),
    Investor("RSSB", "pension", "Kigali, Rwanda"),
    Investor("Sahara Impact Ventures", "impact", "Accra, Ghana"),
    Investor("Samurai Incubate", "venture_capital", "Tokyo, Japan"),
    Investor("Saudi Fund", "dfi", "Riyadh, Saudi Arabia"),
    Investor("SBM Bank Kenya", "bank", "Nairobi, Kenya"),
    Investor("Shorooq", "venture_capital", "Abu Dhabi, United Arab Emirates"),
    Investor("Small Foundation", "foundation", "Dublin, Ireland"),
    Investor("Société Générale", "bank", "Paris, France"),
    Investor("Softbank Ventures Asia", "venture_capital", "Seoul, South Korea"),
    Investor("Soros Economic Development Fund", "impact", "New York, United States"),
    Investor("SOSV", "venture_capital", "Princeton, United States"),
    Investor("Specialist VC", "venture_capital", "Tallinn, Estonia"),
    Investor("Stanbic Bank Ghana", "bank", "Accra, Ghana"),
    Investor("Stellar Development Foundation Enterprise Fund", "foundation", "San Francisco, United States"),
    Investor("STV", "venture_capital", "Riyadh, Saudi Arabia"),
    Investor("Uncovered Fund", "venture_capital", "Tokyo, Japan"),
    Investor("Uqalo", "venture_capital", "Cape Town, South Africa"),
    Investor("VCTF", "venture_capital", "Accra, Ghana"),
    Investor("VentureSouq", "venture_capital", "Dubai, United Arab Emirates"),
    Investor("216 Capital", "venture_capital", "Tunis, Tunisia"),
    Investor("4DX", "venture_capital", "New York, United States"),
    Investor("8 Miles", "private_equity", "London, United Kingdom"),
    Investor("A15 Ventures", "venture_capital", "Cairo, Egypt"),
    Investor("ABC", "bank", "Manama, Bahrain"),
    Investor("Abu Dhabi Investment Authority", "sovereign", "Abu Dhabi, United Arab Emirates"),
    Investor("Absa CIB", "bank", "Johannesburg, South Africa"),
    Investor("Acrew Capital", "venture_capital", "San Francisco, United States"),
    Investor("Acumen Funds", "impact", "New York, United States"),
    Investor("Ada VC", "venture_capital", "London, United Kingdom"),
    Investor("Advent", "private_equity", "Boston, United States"),
    Investor("AFIG", "private_equity", "Dakar, Senegal"),
    Investor("African Climate Foundation (ACF)", "foundation", "Cape Town, South Africa"),
    Investor("African Rainbow Capital", "private_equity", "Johannesburg, South Africa"),
    Investor("AfricInvest FIVE", "private_equity", "Tunis, Tunisia"),
    Investor("AfricInvest Small Cap Fund", "private_equity", "Tunis, Tunisia"),
    Investor("Ajman Bank", "bank", "Ajman, United Arab Emirates"),
    Investor("Allan Gray Ventures", "corporate_venture", "Cape Town, South Africa"),
    Investor("Allianz X", "corporate_venture", "Munich, Germany"),
    Investor("Almada Ventures", "corporate_venture", "Casablanca, Morocco"),
    Investor("Alphavest Capital", "private_equity", "Casablanca, Morocco"),
    Investor("Amex Ventures", "corporate_venture", "New York, United States"),
    Investor("Angaza Capital", "growth", "Abu Dhabi, United Arab Emirates"),
    Investor("Antler East Africa", "venture_capital", "Nairobi, Kenya"),
    Investor("AP Moller Capital", "private_equity", "Copenhagen, Denmark"),
    Investor("Arab Energy Fund", "multilateral", "Riyadh, Saudi Arabia"),
    Investor("Argidius Foundation", "foundation", "Zug, Switzerland"),
    Investor("ARM Labs", "accelerator", "Lagos, Nigeria"),
    Investor("Arz Portföy", "venture_capital", "Istanbul, Turkey"),
    Investor("Ascension Capital", "private_equity", "Pretoria, South Africa"),
    Investor("Ascent Rift Valley Fund II", "private_equity", "Nairobi, Kenya"),
    Investor("Asime Ventures", "venture_capital", "Accra, Ghana"),
    Investor("Attijariwafa Ventures", "corporate_venture", "Casablanca, Morocco"),
    Investor("Averroes Ventures", "venture_capital", "Cairo, Egypt"),
    Investor("AXIAN Investment", "corporate_venture", "Antananarivo, Madagascar"),
    Investor("Axis Pensions", "pension", "Accra, Ghana"),
    Investor("BACKED VC", "venture_capital", "London, United Kingdom"),
    Investor("Bank of Africa", "bank", "Casablanca, Morocco"),
    Investor("Banque Centrale Populaire", "bank", "Casablanca, Morocco"),
    Investor("Beacon Securities", "bank", "Halifax, Canada"),
    Investor("Belief Capital", "venture_capital", "New York, United States"),
    Investor("Beltone VC", "venture_capital", "Cairo, Egypt"),
    Investor("BK", "bank", "Kigali, Rwanda"),
    Investor("BKR Capital", "venture_capital", "Toronto, Canada"),
    Investor("Blackbird VC", "venture_capital", "Sydney, Australia"),
    Investor("BMO Capital Markets", "bank", "Toronto, Canada"),
    Investor("BNP Paribas", "bank", "Paris, France"),
    Investor("Boehringer Ingelheim Foundation", "foundation", "Mainz, Germany"),
    Investor("BOND", "growth", "San Francisco, United States"),
    Investor("Bowery Capital", "venture_capital", "New York, United States"),
    Investor("Camel Ventures", "venture_capital", "Cairo, Egypt"),
    Investor("Capria Ventures", "venture_capital", "Seattle, United States"),
    Investor("Cartesian", "private_equity", "New York, United States"),
    Investor("CGD", "bank", "Lisbon, Portugal"),
    Investor("CIBC World Markets", "bank", "Toronto, Canada"),
    Investor("Cisco Investments", "corporate_venture", "San Jose, United States"),
    Investor("Class 5 Global", "venture_capital", "San Francisco, United States"),
    Investor("ClearBank", "bank", "London, United Kingdom"),
    Investor("Clocktower Technology Ventures", "venture_capital", "Santa Monica, United States"),
    Investor("Coinbase Ventures", "corporate_venture", "San Francisco, United States"),
    Investor("Commercial Bank of Ethiopia", "bank", "Addis Ababa, Ethiopia"),
    Investor("Concentric", "venture_capital", "London, United Kingdom"),
    Investor("Congruent Ventures", "venture_capital", "San Francisco, United States"),
    Investor("Consonance Investment", "growth", "Lagos, Nigeria"),
    Investor("Consonance Investment Managers", "growth", "Lagos, Nigeria"),
    Investor("Coris Bank", "bank", "Ouagadougou, Burkina Faso"),
    Investor("Costanoa", "venture_capital", "Palo Alto, United States"),
    Investor("Cur8 Capital", "venture_capital", "London, United Kingdom"),
    Investor("Currency Group", "venture_capital", "Stamford, Connecticut, United States"),
    Investor("CV VC Africa", "venture_capital", "Zug, Switzerland"),
    Investor("CVVC", "venture_capital", "Zug, Switzerland"),
    Investor("Cyberstarts", "venture_capital", "Tel Aviv, Israel"),
    Investor("DBL", "venture_capital", "San Francisco, United States"),
    Investor("DCM", "venture_capital", "Menlo Park, California, United States"),
    Investor("Diamond Trust Bank", "bank", "Nairobi, Kenya"),
    Investor("Drive Capital", "venture_capital", "Columbus, United States"),
    Investor("DRK Foundation", "foundation", "Menlo Park, United States"),
    Investor("DRONE FUND", "venture_capital", "Tokyo, Japan"),
    Investor("Dune Ventures", "venture_capital", "New York, United States"),
    Investor("Edgo VC", "corporate_venture", "Amman, Jordan"),
    Investor("EFG Hermes", "bank", "Cairo, Egypt"),
    Investor("Emurgo", "corporate_venture", "Singapore, Singapore"),
    Investor("Eniac Ventures", "venture_capital", "New York, United States"),
    Investor("Eterna Capital", "venture_capital", "London, United Kingdom"),
    Investor("Everywhere Ventures", "venture_capital", "New York, United States"),
    Investor("FBC Holdings Limited", "bank", "Harare, Zimbabwe"),
    Investor("FBN Holdings Plc", "bank", "Lagos, Nigeria"),
    Investor("FDH Bank Plc", "bank", "Blantyre, Malawi"),
    Investor("FFEM", "dfi", "Paris, France"),
    Investor("Fifty Years", "venture_capital", "San Francisco, United States"),
    Investor("Fintech Collective", "venture_capital", "New York, United States"),
    Investor("First Capital Bank", "bank", "Gaborone, Botswana"),
    Investor("FiTech Ventures", "venture_capital", "Johannesburg, South Africa"),
    Investor("FJ Labs", "venture_capital", "New York, United States"),
    Investor("Flexcap Ventures", "venture_capital", "New York, United States"),
    Investor("Fondation Botnar", "foundation", "Basel, Switzerland"),
    Investor("FoodLabs", "venture_capital", "Berlin, Germany"),
    Investor("Fortissimo Capital", "private_equity", "Tel Aviv, Israel"),
    Investor("Foundation Botnar", "foundation", "Basel, Switzerland"),
    Investor("Framework Ventures", "venture_capital", "San Francisco, United States"),
    Investor("French PE Firm Amethis Finance", "private_equity", "Paris, France"),
    Investor("FrontEnd Ventures", "venture_capital", "Nairobi, Kenya"),
    Investor("Gaingels", "venture_capital", "Burlington, United States"),
    Investor("General Catalyst", "venture_capital", "Cambridge, United States"),
    Investor("German Investment and Development Corporation", "dfi", "Cologne, Germany"),
    Investor("Global Brain Corporation", "venture_capital", "Tokyo, Japan"),
    Investor("Global Giving", "foundation", "Washington, DC, United States"),
    Investor("GOODsoil VC", "venture_capital", "London, United Kingdom"),
    Investor("Goodwater Capital", "venture_capital", "Burlingame, United States"),
    Investor("Grazia Equity", "venture_capital", "Stuttgart, Germany"),
    Investor("GTCO", "bank", "Lagos, Nigeria"),
    Investor("Guaranty Trust Holding Company", "bank", "Lagos, Nigeria"),
    Investor("Guaranty Trust Holding Company Plc", "bank", "Lagos, Nigeria"),
    Investor("Harlem Capital", "venture_capital", "New York, United States"),
    Investor("Hashkey", "venture_capital", "Hong Kong, China"),
    Investor("Hivemind Capital", "venture_capital", "New York, United States"),
    Investor("I&M", "bank", "Nairobi, Kenya"),
    Investor("ICBC", "bank", "Beijing, China"),
    Investor("IDH Farmfit Fund", "impact", "Utrecht, Netherlands"),
    Investor("ILX Funds", "private_credit", "Amsterdam, Netherlands"),
    Investor("In-Q-Tel", "corporate_venture", "McLean, United States"),
    Investor("INCO Ventures", "venture_capital", "Paris, France"),
    Investor("InfraCo", "dfi", "London, United Kingdom"),
    Investor("Injaro Investment Advisors", "impact", "Accra, Ghana"),
    Investor("INOKS Capital", "impact", "Geneva, Switzerland"),
    Investor("INOKS Capital SA", "impact", "Geneva, Switzerland"),
    Investor("Investcorp", "private_equity", "Manama, Bahrain"),
    Investor("Japan's Global Brain", "venture_capital", "Tokyo, Japan"),
    Investor("Itanna Capital Ventures", "corporate_venture", "Lagos, Nigeria"),
    Investor("Johnson & Johnson Foundation", "foundation", "New Brunswick, United States"),
    Investor("JPMorgan", "bank", "New York, United States"),
    Investor("Kalys Ventures", "venture_capital", "Casablanca, Morocco"),
    Investor("Kapor Capital", "venture_capital", "Oakland, United States"),
    Investor("KAUST Innovation Ventures", "venture_capital", "Thuwal, Saudi Arabia"),
    Investor("KBW Ventures", "venture_capital", "Dubai, United Arab Emirates"),
    Investor("KdT Ventures", "venture_capital", "Austin, United States"),
    Investor("Kenya Commercial Bank", "bank", "Nairobi, Kenya"),
    Investor("Kima Ventures", "venture_capital", "Paris, France"),
    Investor("Konvoy", "venture_capital", "Denver, United States"),
    Investor("Konvoy Ventures", "venture_capital", "Denver, United States"),
    Investor("Kora Capital", "venture_capital", "New York, United States"),
    Investor("Kraken Ventures", "corporate_venture", "San Francisco, United States"),
    Investor("Kreos Capital", "private_credit", "London, United Kingdom"),
    Investor("La Caisse", "pension", "Quebec City, Canada"),
    Investor("Lateral Frontiers", "venture_capital", "New York, United States"),
    Investor("Lateral Frontiers VC", "venture_capital", "New York, United States"),
    Investor("Levare Ventures", "venture_capital", "London, United Kingdom"),
    Investor("Levine Leichtman Capital Partners", "private_equity", "Beverly Hills, United States"),
    Investor("Liquid 2 Ventures", "venture_capital", "San Francisco, United States"),
    Investor("Long Journey Ventures", "venture_capital", "San Francisco, United States"),
    Investor("Lorax Capital Partners", "private_equity", "Cairo, Egypt"),
    Investor("Loyal VC", "venture_capital", "Toronto, Canada"),
    Investor("Luxembourg Development Agency", "dfi", "Luxembourg City, Luxembourg"),
    Investor("Manara Minerals", "sovereign", "Riyadh, Saudi Arabia"),
    Investor("Mauritius Commercial Bank", "bank", "Port Louis, Mauritius"),
    Investor("Maven 11", "venture_capital", "Amsterdam, Netherlands"),
    Investor("Maza Ventures", "venture_capital", "Amman, Jordan"),
    Investor("MCJ", "venture_capital", "Boston, United States"),
    Investor("Medu Capital", "private_equity", "Johannesburg, South Africa"),
    Investor("Menlo Ventures", "venture_capital", "Menlo Park, United States"),
    Investor("Mercy Corps", "impact", "Portland, United States"),
    Investor("MIGA", "multilateral", "Washington, United States"),
    Investor("Mirepa", "private_equity", "Accra, Ghana"),
    Investor("Moxxie Ventures", "venture_capital", "San Francisco, United States"),
    Investor("Motley Fool Ventures", "venture_capital", "Alexandria, United States"),
    Investor("MS&AD Ventures", "corporate_venture", "Menlo Park, United States"),
    Investor("National Bank of Malawi", "bank", "Blantyre, Malawi"),
    Investor("National Pension Scheme Authority Zambia", "pension", "Lusaka, Zambia"),
    Investor("NCBA", "bank", "Nairobi, Kenya"),
    Investor("NewSpace Capital", "growth", "Munsbach, Luxembourg"),
    Investor("Next Billion Ventures", "venture_capital", "Washington, DC, United States"),
    Investor("Next Road Ventures", "venture_capital", "Warsaw, Poland"),
    Investor("NGC Ventures", "venture_capital", "Singapore, Singapore"),
    Investor("Nissay Capital", "corporate_venture", "Tokyo, Japan"),
    Investor("Nordic Development Fund", "multilateral", "Helsinki, Finland"),
    Investor("Norinchukin Bank", "bank", "Tokyo, Japan"),
    Investor("Norrsken Accelerator", "accelerator", "Stockholm, Sweden"),
    Investor("Norrsken VC", "venture_capital", "Stockholm, Sweden"),
    Investor("OpenseedVC", "venture_capital", "London, United Kingdom"),
    Investor("Orange Collective", "venture_capital", "San Francisco, United States"),
    Investor("Osprey Foundation", "foundation", "Towson, Maryland, United States"),
    Investor("Outlierz Ventures", "venture_capital", "Casablanca, Morocco"),
    Investor("Outside VC", "venture_capital", "Denver, United States"),
    Investor("Pact VC", "venture_capital", "London, United Kingdom"),
    Investor("Pale Blue Dot", "venture_capital", "Malmo, Sweden"),
    Investor("Pantera Capital", "venture_capital", "Menlo Park, United States"),
    Investor("Pembani Remgro Infrastructure Managers", "private_equity", "Johannesburg, South Africa"),
    Investor("Phosphor Capital", "venture_capital", "San Francisco, United States"),
    Investor("Pi Campus", "venture_capital", "Rome, Italy"),
    Investor("Picus Capital", "venture_capital", "Munich, Germany"),
    Investor("Playground Global", "venture_capital", "Palo Alto, United States"),
    Investor("Plexo Capital", "venture_capital", "San Francisco, United States"),
    Investor("Premier Bank of Somalia", "bank", "Mogadishu, Somalia"),
    Investor("Providus Bank", "bank", "Lagos, Nigeria"),
    Investor("PSP Growth", "growth", "Chicago, United States"),
    Investor("Rally Cap Ventures", "venture_capital", "San Francisco, United States"),
    Investor("Raymond James", "bank", "St. Petersburg, Florida, United States"),
    Investor("Redpoint", "venture_capital", "Menlo Park, United States"),
    Investor("Redpoint China", "venture_capital", "Shanghai, China"),
    Investor("Resolute Ventures", "venture_capital", "San Francisco, United States"),
    Investor("Rheos Capital Works", "venture_capital", "Tokyo, Japan"),
    Investor("RightSide Capital Management", "venture_capital", "San Francisco, United States"),
    Investor("Ring Capital", "venture_capital", "Paris, France"),
    Investor("Riyad TAQNIA Fund", "venture_capital", "Riyadh, Saudi Arabia"),
    Investor("Rizq Investment", "venture_capital", "Lagos, Nigeria"),
    Investor("Root Capital", "impact", "Cambridge, United States"),
    Investor("Saison Capital", "corporate_venture", "Tokyo, Japan"),
    Investor("Salaam African Bank", "bank", "Djibouti, Djibouti"),
    Investor("Salus VC", "venture_capital", "Sydney, Australia"),
    Investor("Samurai Incubate Africa", "venture_capital", "Tokyo, Japan"),
    Investor("Sasfin", "bank", "Sandton, South Africa"),
    Investor("Scotia Capital", "bank", "Toronto, Canada"),
    Investor("SCP Resource Finance LP", "bank", "Toronto, Canada"),
    Investor("SEEDRA Ventures", "venture_capital", "Riyadh, Saudi Arabia"),
    Investor("SGInnovate", "venture_capital", "Singapore, Singapore"),
    Investor("Shinhan Bank", "bank", "Seoul, South Korea"),
    Investor("Shorooq Partners)", "venture_capital", "Abu Dhabi, United Arab Emirates"),
    Investor("Siinqee Bank", "bank", "Addis Ababa, Ethiopia"),
    Investor("Slauson & Co", "venture_capital", "Los Angeles, United States"),
    Investor("SMBC Venture Capital", "corporate_venture", "Tokyo, Japan"),
    Investor("Sony Innovation Fund", "corporate_venture", "Tokyo, Japan"),
    Investor("Spark Capital", "venture_capital", "Boston, United States"),
    Investor("Sparkmind", "venture_capital", "Helsinki, Finland"),
    Investor("Stanbic Bank Uganda", "bank", "Kampala, Uganda"),
    Investor("Startup Wise Guys", "accelerator", "Tallinn, Estonia"),
    Investor("Stellar Community Fund", "foundation", "San Francisco, United States"),
    Investor("Stellar Development Foundation", "foundation", "San Francisco, United States"),
    Investor("Sterling Bank", "bank", "Lagos, Nigeria"),
    Investor("Stoa Infra & Energie", "dfi", "Paris, France"),
    Investor("Suez Canal Bank", "bank", "Cairo, Egypt"),
    Investor("Susa Ventures", "venture_capital", "San Francisco, United States"),
    Investor("Susquehanna Foundation", "foundation", "Bala Cynwyd, United States"),
    Investor("TBD Angels", "venture_capital", "Boston, United States"),
    Investor("Technology Crossover Ventures", "growth", "Menlo Park, United States"),
    Investor("Thin Air Labs", "venture_capital", "Calgary, Canada"),
    Investor("Third Prime Ventures", "venture_capital", "New York, United States"),
    Investor("Tidal Ventures", "venture_capital", "Sydney, Australia"),
    Investor("Toyota Ventures", "corporate_venture", "Los Altos, California, United States"),
    Investor("Triple Jump", "impact", "Amsterdam, Netherlands"),
    Investor("Trucks VC", "venture_capital", "San Francisco, United States"),
    Investor("True Culture Fund", "venture_capital", "San Francisco, United States"),
    Investor("TTV Capital", "venture_capital", "Atlanta, United States"),
    Investor("Two Small Fish Ventures", "venture_capital", "Toronto, Canada"),
    Investor("U.S. International Development Finance Corporation (DFC)", "dfi", "Washington, DC, United States"),
    Investor("Union Bank of Cameroon", "bank", "Douala, Cameroon"),
    Investor("UTokyo Innovation Platform Co", "venture_capital", "Tokyo, Japan"),
    Investor("Variant", "venture_capital", "New York, United States"),
    Investor("Version One", "venture_capital", "Vancouver, Canada"),
    Investor("Victoria Commercial Bank", "bank", "Nairobi, Kenya"),
    Investor("ViKtoria Ventures", "venture_capital", "Nairobi, Kenya"),
    Investor("Villgro Africa", "accelerator", "Nairobi, Kenya"),
    Investor("Visa Ventures", "corporate_venture", "San Francisco, United States"),
    Investor("VNV Global", "venture_capital", "Stockholm, Sweden"),
    Investor("VoLo Earth Ventures", "venture_capital", "Snowmass Village, United States"),
    Investor("WaterEquity", "impact", "Kansas City, United States"),
    Investor("Wema Bank", "bank", "Lagos, Nigeria"),
    Investor("Women Entrepreneurs Finance Initiative", "multilateral", "Washington, United States"),
    Investor("Yara Growth Ventures", "corporate_venture", "Oslo, Norway"),
    Investor("YOUXEL Ventures", "venture_capital", "Dubai, United Arab Emirates"),
    # END researched
    Investor("LoftyInc Capital", "venture_capital", "Lagos, Nigeria", ("LoftyInc",)),
    Investor("Microtraction", "venture_capital", "Lagos, Nigeria"),
    Investor("Launch Africa Ventures", "venture_capital", "Port Louis, Mauritius", ("Launch Africa",)),
    Investor("Savannah Fund", "venture_capital", "Nairobi, Kenya"),
    Investor("Golden Palm Investments", "venture_capital", "Nairobi, Kenya", ("GPI",)),
    Investor("Raba Partnership", "venture_capital", "Port Louis, Mauritius", ("Raba",)),
    Investor("Quona Capital", "venture_capital", "Washington, DC, United States", ("Quona",)),
    Investor("QED Investors", "venture_capital", "Alexandria, United States", ("QED",)),
    Investor("Flourish Ventures", "venture_capital", "San Francisco, United States", ("Flourish",)),
    Investor("Global Ventures", "venture_capital", "Dubai, United Arab Emirates"),
    Investor("Endeavor Catalyst", "venture_capital", "New York, United States"),
    Investor("Timon Capital", "venture_capital", "Lagos, Nigeria"),
    Investor("Lightspeed Venture Partners", "venture_capital", "Menlo Park, United States", ("Lightspeed",)),
    Investor("Sequoia Capital", "venture_capital", "Menlo Park, United States", ("Sequoia",)),
    Investor("Andreessen Horowitz", "venture_capital", "Menlo Park, United States", ("a16z",)),
    Investor("Google for Startups Africa Investment Fund", "corporate_venture", "Mountain View, United States",
             ("Google's Africa Investment Fund", "Google’s Africa Investment Fund", "Google Africa Investment Fund")),
    Investor("J&J Impact Ventures", "corporate_venture", "New Brunswick, United States"),
    Investor("Catalyst Fund", "accelerator", "Boston, United States"),
    # Sovereign and pension
    Investor("Public Investment Corporation", "pension", "Pretoria, South Africa", ("PIC",)),
    Investor("Nigeria Sovereign Investment Authority", "sovereign", "Abuja, Nigeria", ("NSIA",)),
    Investor("Fonds Mohammed VI pour l'Investissement", "sovereign", "Rabat, Morocco", ("Fonds Mohammed VI",)),
    Investor("Mubadala", "sovereign", "Abu Dhabi, United Arab Emirates", ("Mubadala Investment Company",)),
    Investor("Qatar Investment Authority", "sovereign", "Doha, Qatar", ("QIA",)),
    Investor("Public Investment Fund", "sovereign", "Riyadh, Saudi Arabia", ("PIF",)),
    Investor("ADQ", "sovereign", "Abu Dhabi, United Arab Emirates"),
    Investor("Temasek", "sovereign", "Singapore"),
    Investor("GIC", "sovereign", "Singapore"),
    Investor("Ghana Infrastructure Investment Fund", "sovereign", "Accra, Ghana", ("GIIF",)),
    Investor("Minerals Income Investment Fund", "sovereign", "Accra, Ghana", ("MIIF",)),
    Investor("FONSIS", "sovereign", "Dakar, Senegal", ("Fonds Souverain d'Investissements Stratégiques",)),
    Investor("The Sovereign Fund of Egypt", "sovereign", "Cairo, Egypt", ("TSFE", "Sovereign Fund of Egypt")),
    Investor("Ithmar Capital", "sovereign", "Rabat, Morocco"),
    Investor("Caisse de Dépôt et de Gestion", "sovereign", "Rabat, Morocco", ("CDG",)),
    Investor("Government Employees Pension Fund", "pension", "Pretoria, South Africa", ("GEPF",)),
    Investor("SSNIT", "pension", "Accra, Ghana", ("Social Security and National Insurance Trust",)),
    # Banks active as lenders and investors
    Investor("Standard Bank", "bank", "Johannesburg, South Africa", ("Standard Bank Group",)),
    Investor("Absa", "bank", "Johannesburg, South Africa", ("Absa Group", "Absa Bank")),
    Investor("FirstRand", "bank", "Johannesburg, South Africa"),
    Investor("Rand Merchant Bank", "bank", "Johannesburg, South Africa", ("RMB",)),
    Investor("Nedbank", "bank", "Johannesburg, South Africa", ("Nedbank Group",)),
    Investor("Ecobank", "bank", "Lomé, Togo", ("Ecobank Transnational", "ETI")),
    Investor("Equity Bank", "bank", "Nairobi, Kenya", ("Equity Group", "Equity Group Holdings")),
    Investor("KCB Group", "bank", "Nairobi, Kenya", ("KCB", "KCB Bank")),
    Investor("Access Bank", "bank", "Lagos, Nigeria", ("Access Holdings", "Access Bank Plc")),
    Investor("Zenith Bank", "bank", "Lagos, Nigeria"),
    Investor("Stanbic IBTC", "bank", "Lagos, Nigeria"),
    Investor("Attijariwafa Bank", "bank", "Casablanca, Morocco", ("Attijariwafa",)),
    Investor("Farm Credit Canada", "bank", "Regina, Canada"),
    # Venture capital, accelerators and growth investors active in African deals
    Investor("Enza Capital", "venture_capital", "Nairobi, Kenya"),
    Investor("Antler", "venture_capital", "Singapore, Singapore"),
    Investor("Blockchain Capital", "venture_capital", "San Francisco, United States"),
    Investor("8VC", "venture_capital", "Austin, United States"),
    Investor("SV Angel", "venture_capital", "San Francisco, United States"),
    Investor("Hustle Fund", "venture_capital", "San Francisco, United States"),
    Investor("Pioneer Fund", "venture_capital", "San Francisco, United States"),
    Investor("20VC", "venture_capital", "London, United Kingdom"),
    Investor("Octopus Ventures", "venture_capital", "London, United Kingdom"),
    Investor("Ribbit Capital", "venture_capital", "Palo Alto, United States"),
    Investor("Valar Ventures", "venture_capital", "New York, United States"),
    Investor("Global Founders Capital", "venture_capital", "Berlin, Germany"),
    Investor("Kinnevik", "growth", "Stockholm, Sweden"),
    Investor("Seedstars", "venture_capital", "Geneva, Switzerland"),
    Investor("Algebra Ventures", "venture_capital", "Cairo, Egypt"),
    Investor("Flat6Labs", "accelerator", "Cairo, Egypt"),
    Investor("Founders Factory Africa", "accelerator", "Johannesburg, South Africa"),
    Investor("MEST", "accelerator", "Accra, Ghana", ("Meltwater Entrepreneurial School of Technology",)),
    Investor("Oui Capital", "venture_capital", "Lagos, Nigeria"),
    Investor("Ingressive Capital", "venture_capital", "Lagos, Nigeria"),
    Investor("Verod Capital", "private_equity", "Lagos, Nigeria", ("Verod Capital Management",)),
    Investor("African Capital Alliance", "private_equity", "Lagos, Nigeria"),
    Investor("Al Ahly Capital", "private_equity", "Cairo, Egypt", ("Al Ahly Capital Holding",)),
    Investor("CapVest", "private_equity", "London, United Kingdom"),
    Investor("Bamboo Capital Partners", "impact", "Luxembourg, Luxembourg", ("Bamboo Capital",)),
    Investor("Impacc", "impact", "Hamburg, Germany"),
    Investor("Chimera Investments", "sovereign", "Abu Dhabi, United Arab Emirates", ("Chimera",)),
    Investor("Fondaction", "pension", "Montreal, Canada"),
    Investor("National Social Security Authority", "pension", "Harare, Zimbabwe", ("NSSA",)),
    # Foundations
    Investor("Google.org", "foundation", "Mountain View, United States"),
    Investor("Shell Foundation", "foundation", "London, United Kingdom"),
    Investor("Breakthrough Energy", "foundation", "Kirkland, United States", ("Breakthrough Energy Ventures",)),
)

_ALIAS: dict[str, Investor] = {}
for _inv in REGISTRY:
    for _n in (_inv.name, *_inv.aliases):
        _ALIAS[normalise_name(_n)] = _inv


_ACRONYMS: dict[str, Investor] = {a: inv for inv in REGISTRY for a in inv.aliases
                                   if a.isupper() and len(a) >= 3 and a not in ("BID", "CDC")}


def canonical(name: Optional[str]) -> Optional[str]:
    """Registry name for a known investor, or the name as given, folded onto the one name the deal record
    uses for that firm when it appears in several spellings (see learn_variants)."""
    c = _canonical_raw(name)
    if c:
        c = _REVIEWED_SAME.get(normalise_name(c), c)    # a reviewed identity wins over every automatic rule
    return _VARIANTS.get(c, c) if c and not _LEARNING else c


def _canonical_raw(name: Optional[str]) -> Optional[str]:
    """Registry name for a known investor, or the name as given."""
    if not name:
        return None
    key = normalise_name(name)
    if key in _ALIAS:
        return _ALIAS[key].name
    # "World Bank's IFC": an upper-case registry acronym as a whole word (case-sensitive, so "bid" is not IsDB).
    for word in re.findall(r"[A-Za-z0-9]+", name):
        if word in _ACRONYMS:
            return _ACRONYMS[word].name
    # Multi-word registry names inside a longer name ("Helios Investment Partners Fund IV" -> Helios).
    for alias, inv in _ALIAS.items():
        if " " in alias and f" {alias} " in f" {key} ":
            return inv.name
    # A descriptor before a registry name: "French DFI Proparco", "Dutch lender FMO".
    words = name.strip().split()
    for k in (1, 2):
        tail = normalise_name(" ".join(words[-k:])) if len(words) > k else ""
        # A common word at the end of a name is not a registry name ("Grazia Equity" is not Equity Bank).
        if tail in _ALIAS and len(tail) >= 4 and tail not in _COMMON_WORDS:
            return _ALIAS[tail].name
    # A description before a name: "Billionaire Joe Lonsdale", "South African PE Firm Harith".
    described = _DESCRIPTOR.match(name.strip())
    if described and described.group("rest")[:1].isupper() and len(described.group("rest")) >= 3:
        return _canonical_raw(described.group("rest"))
    corporate = _CORPORATE_ALIASES.get(key)
    if corporate:
        return corporate
    # Unknown parties: one display form per company ("Standard Bank Group" and "Standard Bank" are one,
    # "NATCO Pharma" and "Natco Pharma" are one). A lone remaining word is kept only if distinctive.
    stripped = re.sub(r"(?:\s+(?:Group|Holdings?|Plc|PLC|Limited|Ltd\.?|Inc\.?|S\.?A\.?))+$", "", name.strip())
    if len(stripped.split()) < 2 and (not stripped or stripped.lower() in _COMMON_WORDS or len(stripped) < 4):
        stripped = name.strip()
    return _DISPLAY.setdefault(normalise_name(stripped), stripped)


_DISPLAY: dict[str, str] = {}

# ── One firm, several spellings ──────────────────────────────────────────────
# Headlines name the same investor in different ways: "Y Combinator" and "YCombinator", "DFS Lab" and
# "DFS Labs", "Ribbit" and "Ribbit Capital", "Novastar Ventures" and "Novastar fund". Without folding, each
# spelling became its own investor with a share of the firm's deals. Two names are one firm when, after
# spacing, punctuation, "African"/"Africa", a plural and trailing investment words (Capital, Partners,
# Ventures, Fund, Investments, Asset Management, Private Equity, VC) are set aside, the same distinctive core
# remains. A core that is an ordinary word is not evidence ("Play" and "Play Ventures", "ReNew" and "Renew
# Capital" are different businesses), and neither is a short one unless it is an acronym or has a digit.
_VARIANTS: dict[str, str] = {}


def _load_reviewed() -> tuple[dict[str, str], list[frozenset]]:
    """Reviewed identities (src/data/investor_identities.json): names verified to be one firm, and look-alikes
    verified to be different firms. Each entry carries its evidence and source."""
    import json
    from pathlib import Path
    try:
        data = json.loads((Path(__file__).resolve().parents[1] / "data" / "investor_identities.json").read_text())
    except (OSError, ValueError):
        return {}, []
    same = {normalise_name(n): e["use"] for e in data.get("same", []) for n in [e["use"], *e.get("names", [])]}
    different = [frozenset(normalise_name(n) for n in e.get("names", [])) for e in data.get("different", [])]
    return same, different


_REVIEWED_SAME, _REVIEWED_DIFFERENT = _load_reviewed()


def _reviewed_apart(a: str, b: str) -> bool:
    ka, kb = normalise_name(a), normalise_name(b)
    return any(ka in group and kb in group for group in _REVIEWED_DIFFERENT)


# A company and its investment arm ("Old Mutual" and "Old Mutual Private Equity", "Orange" and "Orange
# Ventures") are related but not one investor: the company buys and sells businesses, the arm invests. They are
# linked, never merged. A bare name that only ever invests ("Ribbit", "Novastar") is the firm's short form.
_RELATED: dict[str, list[dict]] = {}
_ARM_WORDS = {"capital", "partners", "ventures", "venture", "vc", "fund", "funds", "investment", "investments",
              "private", "equity", "asset", "management", "impact", "pe"}
_DEMONYMS = {"norwegian", "nigerian", "kenyan", "ghanaian", "egyptian", "moroccan", "ethiopian", "ugandan", "tanzanian",
             "rwandan", "zambian", "zimbabwean", "senegalese", "ivorian", "tunisian", "american", "british", "french",
             "german", "dutch", "chinese", "indian", "emirati", "saudi", "japanese", "swiss", "swedish", "danish",
             "canadian", "israeli", "mauritian", "south africa", "southafrica"}
_LEARNING = False
_LEARNED_FOR: Optional[tuple] = None
_FOLD_TAIL_PAIRS = (("private", "equity"), ("asset", "management"), ("venture", "capital"), ("venture", "partners"),
                    ("capital", "partners"), ("investment", "advisors"), ("investment", "advisers"),
                    ("investment", "managers"), ("investment", "partners"))
_FOLD_TAIL = {"capital", "partners", "partner", "ventures", "venture", "vc", "fund", "funds", "investment",
              "investments", "management", "managers", "advisors", "advisers", "llc", "lp", "llp", "bv"}
_AMBIGUOUS_CORES = {
    "play", "vision", "rise", "spark", "apex", "equator", "variant", "endeavor", "endeavour", "renew", "social",
    "village", "growth", "development", "finance", "platform", "south", "north", "european", "beyond", "glint",
    "distributed", "savannah", "savanna", "oppenheimer", "delta", "alpha", "omega", "nova", "zenith", "phoenix",
    "horizon", "frontier", "catalyst", "impact", "future", "momentum", "legacy", "pioneer", "crescent", "atlas",
    "titan", "vertex", "quantum", "unity", "harvest", "sahara", "nile", "black star", "blackstar", "public",
    "emerging", "new", "next", "seed", "angel", "angels", "investor", "investors", "partners", "ventures",
    # Common brand words more than one firm uses: "Greenlight" is not evidence that two Green Lights are one.
    "greenlight", "onestop", "one stop", "green light"}


_GENERIC_TOKENS = {"africa", "infrastructure", "energy", "climate", "green", "agri", "agriculture", "health",
                   "digital", "tech", "technology", "finance", "financial", "development", "impact", "growth",
                   "opportunity", "opportunities", "fintech", "sustainable", "renewable", "power", "mining", "real",
                   "estate", "property", "pan", "east", "west", "north", "south", "central", "southern", "northern",
                   "eastern", "western", "sub", "saharan", "sahel", "frontier", "emerging", "markets", "global",
                   "international", "world", "fund", "capital", "investment", "partners"}


def fold_key(name: Optional[str]) -> Optional[str]:
    """The firm a name refers to, for matching spellings; None when the remaining core is not distinctive."""
    if not name:
        return None
    tokens = re.sub(r"\bafrican\b", "africa", normalise_name(name)).split()
    full = list(tokens)
    while len(tokens) > 1:
        if tuple(tokens[-2:]) in _FOLD_TAIL_PAIRS:
            tokens = tokens[:-2]
        elif tokens[-1] in _FOLD_TAIL:
            tokens = tokens[:-1]
        else:
            break
    if tokens and all(t in _GENERIC_TOKENS for t in tokens):
        # "Africa Infrastructure" is a description shared by many funds: such names must match in full.
        tokens = full
    if len(tokens) >= 2 and len(tokens[-1]) > 3 and tokens[-1].endswith("s") and not tokens[-1].endswith("ss"):
        tokens[-1] = tokens[-1][:-1]                    # "DFS Labs" -> lab (a lone word: "Norwegians" is not a firm)
    core = " ".join(tokens)
    if core in _DEMONYMS or (len(tokens) == 1 and tokens[0] in _FOLD_TAIL | _ARM_WORDS | {"partner"}):
        return None                                     # a nationality or a bare "Partners" names nobody
    squashed = core.replace(" ", "")
    if not squashed or core in _AMBIGUOUS_CORES or squashed in _AMBIGUOUS_CORES or core in _COMMON_WORDS:
        return None
    acronym = bool(re.fullmatch(r"[A-Z0-9]{3,}", name.split()[0]))
    if len(squashed) < 5 and not any(ch.isdigit() for ch in squashed) and not acronym:
        return None
    return squashed


def learn_variants(deals: list[dict]) -> None:
    """Learn which spellings in these deals are one firm, and the name to show for it: the registry name when
    one spelling is a known investor, else the spelling used most (ties: the fuller name). Recomputed only
    when the deal record changes."""
    global _VARIANTS, _LEARNING, _LEARNED_FOR
    stamp = (len(deals), deals[0].get("id") if deals else None, deals[-1].get("id") if deals else None,
             sum(len(str(d.get("investors") or "")) for d in deals))
    if stamp == _LEARNED_FOR:
        return
    # (raw name, role) occurrences, with roles as parties() assigns them.
    raw_roles: Counter = Counter()
    for d in deals:
        t = d.get("deal_type")
        if t in ("equity_funding", "debt_financing"):
            role = "investor" if t == "equity_funding" else "lender"
            raw_roles[(d.get("buyer"), role)] += 1
            for raw in d.get("investors") or []:
                raw_roles[(raw, role)] += 1
        elif t in ("acquisition", "merger", "exit"):
            raw_roles[(d.get("buyer"), "acquirer")] += 1
            raw_roles[(d.get("seller"), "seller")] += 1
        elif t == "fund_raise":
            raw_roles[(d.get("target"), "gp")] += 1
            for raw in d.get("investors") or []:
                raw_roles[(raw, "lp")] += 1
        for raw in d.get("lead_investors") or []:
            raw_roles[(raw, "investor")] += 1
    _LEARNING = True
    try:
        resolved: dict[str, list[str]] = {}
        counts: Counter = Counter()
        roles: dict[str, Counter] = defaultdict(Counter)
        for (raw, role), k in raw_roles.items():
            if not isinstance(raw, str):
                continue
            if raw not in resolved:                     # each distinct spelling is resolved once
                resolved[raw] = split_names(raw)
            for c in resolved[raw]:
                counts[c] += k
                roles[c][role] += k
    finally:
        _LEARNING = False
    groups: dict[str, list[str]] = defaultdict(list)
    for name in counts:
        if (key := fold_key(name)):
            groups[key].append(name)
    variants: dict[str, str] = {}
    related: dict[str, list[dict]] = defaultdict(list)

    def corporate(name: str) -> bool:
        r = roles[name]
        return r["acquirer"] + r["seller"] >= r["investor"] + r["lender"] + r["lp"] + r["gp"] and \
            r["acquirer"] + r["seller"] > 0

    for names in groups.values():
        if len(names) < 2:
            continue
        # Look-alikes reviewed as different firms are never merged: keep the most-used name's group only.
        if any(_reviewed_apart(a, b) for a in names for b in names if a != b):
            continue
        # A bare company name next to "<name> Ventures/Private Equity/...": if the bare name mostly buys and
        # sells businesses it is the parent company, kept apart and linked to its investment arm.
        bare = min(names, key=lambda n: (len(normalise_name(n).split()), len(n)))
        bare_key = normalise_name(bare)
        arms = [n for n in names if n != bare and normalise_name(n).startswith(bare_key + " ")
                and set(normalise_name(n)[len(bare_key):].split()) <= _ARM_WORDS]
        if arms and corporate(bare):
            names = [n for n in names if n != bare]
            arm_display = max(names, key=lambda n: (counts[n], len(n), n))
            related[bare].append({"name": arm_display, "relation": "investment arm"})
            related[arm_display].append({"name": bare, "relation": "parent company"})
            if len(names) < 2:
                continue
        registered = [n for n in names if normalise_name(n) in _ALIAS]
        if len({_ALIAS[normalise_name(n)].name for n in registered}) > 1:
            continue                                    # two different registry investors: never merge them
        display = registered[0] if registered else max(names, key=lambda n: (counts[n], len(n), n))
        for n in names:
            if n != display:
                variants[n] = display
    global _RELATED
    _VARIANTS, _RELATED, _LEARNED_FOR = variants, dict(related), stamp

_DESCRIPTOR = re.compile(
    r"^(?:(?:South\s+African|Nigerian|Kenyan|Ghanaian|Egyptian|Moroccan|Ethiopian|Ugandan|Tanzanian|Rwandan|"
    r"Zambian|Zimbabwean|Senegalese|Ivorian|Tunisian|African|Pan-African|American|US|U\.S\.|UK|British|French|German|"
    r"Dutch|Chinese|Indian|Emirati|Saudi|Japanese|Swiss|Norwegian|Swedish|Danish|Canadian|Israeli|Mauritian)\s+)?"
    r"(?:(?:richest\s+man|richest\s+woman|pharma\s+tycoon|oil\s+tycoon)|billionaire|tycoon|businessman|businesswoman|investor|entrepreneur|PE\s+firm|private\s+equity\s+firm|VC|"
    r"VC\s+firm|venture\s+capital\s+firm|venture\s+firm|fund\s+manager|asset\s+manager|lender|DFI|"
    r"development\s+finance\s+institution|insurer|bank|miner|telco|operator)\s+(?P<rest>.+)$", re.IGNORECASE)
# One company reported under two names (a rename, or a holding company and its bank).
# Keys are normalised names ("Access Holdings" and "Equity Group" normalise to "access" and "equity").
_CORPORATE_ALIASES = {"total": "TotalEnergies", "totalenergies": "TotalEnergies",
                      "access": "Access Bank", "equity": "Equity Bank"}
_COMMON_WORDS = {"access", "equity", "standard", "first", "union", "national", "united", "sterling", "fidelity",
                 "heritage", "premier", "prime", "summit", "diamond", "royal", "liberty", "imperial", "capital",
                 "africa", "african", "global", "international"}

# Extraction fragments: a headline clause rather than a name ("Tolaram Welcomes IFC", "Why Uganda").
_FRAGMENT = re.compile(
    r"\b(welcomes?|makes?|confirms?|says?|plans?|eyes|backs?|announces?|secures?|raises?|signs?|seeks?|targets?|"
    r"invests?|wins?|gets?|bags?|joins?|launches?|unveils?|agreement|deal|move)\b|^(why|how|what|when|govt|others?|"
    r"other\s+investors|investors?|saudi\s+investor)\b|\.\s+\S",
    re.IGNORECASE,
)
_GENERIC_PARTY = re.compile(r"^(capital\s+market|investors?|others?|other\s+investors|govt|government|state|the\s+state)$",
                            re.IGNORECASE)
_GENERIC_PARTY_KEYS = {"public", "first", "million", "millions", "billion", "billions",
                       "company", "unknown", "president", "presidente", "une", "fund", "n a", "na"}


# Amounts, unnamed descriptions and markets are not parties: "USD 180m", "New York investment firm",
# "African Venture Capital Firm", "Foreign FIs", "Kenya-based", "LP".
_NOT_AN_ENTITY = re.compile(
    r"(?i)^(?:(?:US\$|USD|NGN|KES|ZAR|GHS|EUR|N|R|\$|€|£)\s*[\d.,]+\s*(?:m|bn|b|k|million|billion)?|[\d.,]+\s*(?:m|bn|million|billion))$"
    r"|^(?:(?:new\s+york|london|dubai|us|uk|african|foreign|local|global|international|unnamed|undisclosed)\s+)?"
    r"(?:investment\s+firm|venture\s+capital\s+firm|vc|vc\s+firm|pe\s+firm|investors?|fis?|lenders?|banks?|"
    r"funds?|consortium|firm|lp|lps|gp)$"
    r"|-based$|^(?:debt-strained|cash-strapped|struggling|operating)\s|^boost\s|^(?:largest|biggest|record|first)(?:-ever)?\b|-(?:ever|focused|backed|based)$|\s+and\s+(?:ethiopia|kenya|nigeria)$")


_PLACES = {
    "us", "u s", "usa", "uk", "u k", "eu", "uae", "lagos", "nairobi", "johannesburg", "cairo", "accra", "abuja", "kigali",
    "dakar", "casablanca", "addis ababa", "dar es salaam", "kampala", "london", "dubai", "washington", "paris", "beijing",
    "china", "chinese", "india", "indian", "japan", "japanese", "germany", "german", "france", "french", "netherlands",
    "dutch", "sweden", "swedish", "norway", "norwegian", "denmark", "danish", "finland", "finnish", "spain", "spanish",
    "italy", "italian", "russia", "russian", "turkey", "turkish", "qatar", "qatari", "saudi", "saudi arabia", "kuwait",
    "south korea", "korea", "korean", "brazil", "canada", "canadian", "switzerland", "swiss", "belgium", "belgian",
    "israel", "israeli", "united states", "united kingdom", "america", "american", "british", "emirati", "singapore",
    "australia", "australian", "gov t", "govt", "government", "dfi", "dfis", "capital", "private equity firm", "reps",
    "chinese firm", "foreign investors", "richest man", "richest woman", "state", "the state"}


def _is_place(name: str) -> bool:
    """A country or city on its own ("Kenya", "Lagos", "US") is not an investor."""
    from src.data.africa_countries import countries_in_text
    key = normalise_name(name)
    if key in _PLACES:
        return True
    found = countries_in_text(name)
    return bool(found) and normalise_name(" ".join(c.name for c in found)) == key


def split_names(name: Optional[str]) -> list[str]:
    """Canonical parties in an extracted party string: combined names are split ("IFC and Proparco" ->
    IFC, Proparco); headline fragments and generic phrases yield nothing, so no deal is credited to them."""
    if not name or not name.strip():
        return []
    raw = name.strip()
    parts = re.split(r"\s+(?:and|&|et|e)\s+|\s*,\s*", raw)
    if len(parts) > 1 and all(p.strip() for p in parts):
        # Split only when a part is a known investor: "Procter & Gamble" and "Johnson & Johnson" stay whole.
        if any(registry_entry(p) for p in parts):
            return [c for p in parts for c in split_names(p)]
    if _GENERIC_PARTY.match(raw) or not normalise_name(raw) or normalise_name(raw) in _GENERIC_PARTY_KEYS or _FRAGMENT.search(raw):
        return []
    # A name starts with a capital or digit ("eBay"-style brands aside); a lowercase start is a clause.
    if _NOT_AN_ENTITY.search(raw) or _is_place(raw) or not (raw[0].isupper() or raw[0].isdigit() or raw[1:2].isupper()):
        return []
    c = canonical(raw)
    return [c] if c else []


def registry_entry(name: str) -> Optional[Investor]:
    c = canonical(name)
    return _ALIAS.get(normalise_name(c)) if c else None


def company_home(name: str) -> Optional[str]:
    """Head office of a company that invests but is a company first (MTN, Sanlam), from the curated home list. Such
    names stay out of the registry; their type and head office are known, not inferred."""
    from src.engines import investor_origin
    return investor_origin._company_home(name)


def parties(deal: dict) -> list[tuple[str, str]]:
    """(canonical name, role) for every party of a deal."""
    t = deal.get("deal_type")
    out: list[tuple[str, str]] = []

    def add(name: Optional[str], role: str) -> None:
        for c in split_names(name):
            if (c, role) not in out:
                out.append((c, role))

    if t == "equity_funding":
        add(deal.get("buyer"), "investor")
        for n in deal.get("investors") or []:
            add(n, "investor")
    elif t == "debt_financing":
        add(deal.get("buyer"), "lender")
        for n in deal.get("investors") or []:
            add(n, "lender")
    elif t in ("acquisition", "merger"):
        add(deal.get("buyer"), "acquirer")
        add(deal.get("seller"), "seller")
    elif t == "exit":
        add(deal.get("seller"), "seller")
        add(deal.get("buyer"), "acquirer")
    elif t == "fund_raise":
        add(deal.get("target"), "gp")
        for n in deal.get("investors") or []:
            add(n, "lp")
    return out


def profiles(deals: Iterable[dict]) -> dict[str, dict]:
    """Every party's profile, keyed by canonical name."""
    deals = list(deals)
    learn_variants(deals)
    by_party: dict[str, list[tuple[dict, str]]] = defaultdict(list)
    for d in deals:
        for name, role in parties(d):
            by_party[name].append((d, role))
    out = {}
    for name, rows in by_party.items():
        out[name] = _profile(name, rows)
    return out


def _median(values: list[float]) -> Optional[float]:
    if not values:
        return None
    v = sorted(values)
    mid = len(v) // 2
    return round(v[mid] if len(v) % 2 else (v[mid - 1] + v[mid]) / 2)


def _stage(deal: dict) -> Optional[str]:
    """A round's stage, normalised ("Series A", "seed", "pre-seed")."""
    r = (deal.get("round") or "").strip().lower()
    if not r:
        return None
    m = re.match(r"(pre-seed|seed|pre-series\s+[a-f]|series\s+[a-f]|bridge|growth|extension)", r)
    return m.group(1).replace("  ", " ") if m else None


INVESTMENT_PERIOD_YEARS = 5      # a closed-end fund typically invests for about five years, then harvests


def portfolio(deals: list[dict], name: str) -> list[dict]:
    """Companies this party backed or bought, with what happened to each afterwards: a later round, an exit
    (sale, acquisition by someone else, IPO), or nothing recorded yet."""
    learn_variants(deals)
    name = canonical(name) or name
    rows = [(d, role) for d in deals for n, role in parties(d) if n == name and role in ("investor", "acquirer", "lender")]
    by_target: dict[str, dict] = {}
    for d, role in sorted(rows, key=lambda r: r[0].get("announced") or ""):
        target = d.get("target")
        # A target that is not a recognisable name ("Africa-focused", a headline clause) is left out.
        if not target or not split_names(target) or len(target.split()) > 6:
            continue
        key = normalise_name(target)
        by_target.setdefault(key, {"company": target, "first_deal": d.get("announced"), "role": role,
                                   "deal_id": d["id"], "sources": _source_links(d), "since": []})
    for d in deals:
        key = normalise_name(d.get("target"))
        entry = by_target.get(key)
        if not entry or not d.get("announced") or d["announced"] <= (entry["first_deal"] or ""):
            continue
        t = d.get("deal_type")
        event = ("raised again" if t == "equity_funding" else "listed" if t == "ipo"
                 else "exited" if t in ("exit", "acquisition", "merger") and name not in {n for n, _ in parties(d)} else None)
        if event:
            entry["since"].append({"event": event, "date": d["announced"], "deal_id": d["id"],
                                   "sources": _source_links(d)})
    out = []
    for e in by_target.values():
        latest = max(e["since"], key=lambda x: x["date"]) if e["since"] else None
        out.append({**{k: v for k, v in e.items() if k != "since"},
                    "status": latest["event"] if latest else "no later deal recorded",
                    "status_date": latest["date"] if latest else None,
                    "status_deal_id": latest["deal_id"] if latest else None,
                    "status_sources": latest["sources"] if latest else []})
    return sorted(out, key=lambda e: e["first_deal"] or "", reverse=True)


def _source_links(deal: dict) -> list[dict]:
    return [{"publisher": source.get("publisher"), "title": source.get("title"), "url": source.get("url")}
            for source in deal.get("sources") or []
            if isinstance(source, dict) and (source.get("url") or "").startswith(("http://", "https://"))][:5]


def fund_lifecycle(deals: list[dict], name: str, today: Optional[str] = None) -> Optional[dict]:
    """The latest fund this party raised as manager, and where it likely is in its life: investing (within
    about five years of the close) or harvesting (beyond it, when exits are due)."""
    from datetime import date
    learn_variants(deals)
    name = canonical(name) or name
    raised = [d for d in deals if d.get("deal_type") == "fund_raise" and d.get("announced")
              and name in {n for n, role in parties(d) if role == "gp"}]
    if not raised:
        return None
    latest = max(raised, key=lambda d: d["announced"])
    years = round((date.fromisoformat(today or date.today().isoformat()) - date.fromisoformat(latest["announced"][:10])).days / 365.25, 1)
    return {"fund": latest.get("target"), "announced": latest["announced"], "amount_usd": latest.get("amount_usd"),
            "stage": latest.get("stage"), "years_since": years,
            "phase": "investing" if years < INVESTMENT_PERIOD_YEARS else "harvesting",
            "note": f"Closed-end funds typically invest for about {INVESTMENT_PERIOD_YEARS} years, then sell; "
                    "this is an estimate from the fund's announcement date, not a reported fund term."}


def filter_deals(deals: Iterable[dict], sector: Optional[str] = None, country: Optional[str] = None,
                 stage: Optional[str] = None, deal_type: Optional[str] = None, since: Optional[str] = None,
                 until: Optional[str] = None, min_usd: Optional[float] = None, max_usd: Optional[float] = None) -> list[dict]:
    """The deals a screen covers; investors are then ranked on these deals only."""
    out = []
    for d in deals:
        if sector and d.get("sector") != sector:
            continue
        if country and country not in (d.get("countries") or [d.get("country")]):
            continue
        if stage and _stage(d) != stage.lower():
            continue
        if deal_type and d.get("deal_type") != deal_type:
            continue
        day = (d.get("announced") or "")[:10]
        if (since and (not day or day < since)) or (until and (not day or day > until)):
            continue
        amount = d.get("amount_usd")
        if (min_usd is not None and (amount is None or amount < min_usd)) or (max_usd is not None and (amount is None or amount > max_usd)):
            continue
        out.append(d)
    return out


def _profile(name: str, rows: list[tuple[dict, str]]) -> dict:
    entry = registry_entry(name)
    home = None if entry else company_home(name)
    roles = Counter(role for _, role in rows)
    disclosed = [d["amount_usd"] for d, _ in rows if d.get("amount_usd")]
    aliases = list(dict.fromkeys([
        *(entry.aliases if entry else ()),
        *(alias for alias, display in _VARIANTS.items() if display == name and alias != name),
    ]))
    unique_deals = {str(d.get("id") or id(d)): d for d, _ in rows}
    sourced_deals = sum(
        1 for d in unique_deals.values()
        if any(isinstance(s, dict) and (s.get("url") or "").startswith(("http://", "https://"))
               for s in d.get("sources") or [])
    )
    co = Counter()
    for d, _ in rows:
        for other, _role in parties(d):
            if other != name:
                co[other] += 1
    recent = sorted(rows, key=lambda r: r[0].get("announced") or "", reverse=True)
    return {
        "name": name,
        "related": _RELATED.get(name, []),
        "type": entry.kind if entry else ("corporate" if home else None),   # a type is shown only when it is known
        "type_inferred": False,
        "hq": entry.hq if entry else home,
        "in_registry": entry is not None,
        "aliases": aliases,
        "deal_count": len({d["id"] for d, _ in rows}),
        "source_coverage": {
            "deals_with_sources": sourced_deals,
            "deal_records": len(unique_deals),
            "pct": round(sourced_deals * 100 / len(unique_deals)) if unique_deals else 0,
        },
        "roles": dict(roles),
        "disclosed_usd": round(sum(disclosed)),
        "disclosed_count": len(disclosed),
        "sectors": dict(Counter(d.get("sector") for d, _ in rows if d.get("sector")).most_common(8)),
        "countries": dict(Counter(c for d, _ in rows for c in (d.get("countries") or [])).most_common(10)),
        "deal_types": dict(Counter(d.get("deal_type") for d, _ in rows)),
        "co_investors": [{"name": n, "deals": k} for n, k in co.most_common(10)],
        "first_seen": min((d.get("announced") for d, _ in rows if d.get("announced")), default=None),
        "last_seen": max((d.get("announced") for d, _ in rows if d.get("announced")), default=None),
        "lead_count": sum(1 for d, _ in rows if name in {canonical(n) for n in d.get("lead_investors") or []}),
        "activity_by_year": dict(sorted(Counter((d.get("announced") or "")[:4] for d, _ in rows
                                                if d.get("announced")).items())),
        "typical_round_usd": _median([d["amount_usd"] for d, role in rows
                                      if role == "investor" and d.get("deal_type") == "equity_funding" and d.get("amount_usd")]),
        "rounds_by_stage": dict(Counter(_stage(d) for d, role in rows if role == "investor" and _stage(d))),
        "recent": [{"id": d["id"], "role": role, "deal_type": d.get("deal_type"), "target": d.get("target"),
                    "amount_usd": d.get("amount_usd"), "announced": d.get("announced"), "country": d.get("country"),
                    "headline": d.get("headline"),
                    "sources": [{"publisher": s.get("publisher"), "title": s.get("title"), "url": s.get("url"),
                                 "date": s.get("date")}
                                for s in (d.get("sources") or [])
                                if isinstance(s, dict) and (s.get("url") or "").startswith(("http://", "https://"))][:5]}
                   for d, role in recent[:15]],
    }


def profile(deals: Iterable[dict], name: str) -> Optional[dict]:
    """One party's profile (any alias works), or None if it appears in no deal."""
    deals = list(deals)
    learn_variants(deals)
    target = canonical(name)
    rows = [(d, role) for d in deals for n, role in parties(d) if n == target]
    if not rows:
        key = normalise_name(name)
        rows = [(d, role) for d in deals for n, role in parties(d) if key and key in normalise_name(n)]
        if not rows:
            return None
        target = parties(rows[0][0])[0][0] if parties(rows[0][0]) else name
    return _profile(target, rows)


def _latest_fund_by_manager(deals: list[dict]) -> dict[str, dict]:
    """The most recent fund close announced for each manager, keyed by the manager's canonical name."""
    latest: dict[str, dict] = {}
    for d in deals:
        if d.get("deal_type") != "fund_raise" or not d.get("announced"):
            continue
        for name, role in parties(d):
            if role == "gp" and (name not in latest or d["announced"] > latest[name]["announced"]):
                latest[name] = d
    return latest


def fit(deals: Iterable[dict], sector: Optional[str] = None, country: Optional[str] = None,
        stage: Optional[str] = None, target_round_usd: Optional[float] = None,
        limit: int = 50, today: Optional[str] = None) -> list[dict]:
    """Rank investors against an opportunity using only their reported equity-round history.

    The score is a weighted evidence-fit score, not a probability that an investor will invest.
    Reported round sizes describe rounds joined, not the investor's cheque.
    """
    from datetime import date, timedelta

    if target_round_usd is not None and target_round_usd <= 0:
        raise ValueError("target_round_usd must be positive")
    deals = list(deals)
    learn_variants(deals)
    rows_by_investor: dict[str, list[dict]] = defaultdict(list)
    for deal in deals:
        if deal.get("deal_type") != "equity_funding":
            continue
        for name, role in parties(deal):
            if role == "investor":
                rows_by_investor[name].append(deal)

    criteria: list[tuple[str, int]] = []
    if sector:
        criteria.append(("sector", 30))
    if country:
        criteria.append(("country", 25))
    if stage:
        criteria.append(("stage", 20))
    if target_round_usd is not None:
        criteria.append(("round_size", 15))

    normalized_sector = (sector or "").strip().casefold()
    normalized_country = (country or "").strip().casefold()
    normalized_stage = (stage or "").strip().casefold()
    as_of = date.fromisoformat(today) if today else date.today()
    cutoff_12m = (as_of - timedelta(days=365)).isoformat()
    def evidence_ids(matches: list[dict]) -> list[str]:
        return [str(deal["id"]) for deal in matches[:3] if deal.get("id")]

    results = []
    for name, rows in rows_by_investor.items():
        rows.sort(key=lambda d: d.get("announced") or "", reverse=True)
        factors = []

        if sector:
            eligible = [d for d in rows if d.get("sector")]
            matches = [d for d in eligible if str(d.get("sector")).casefold() == normalized_sector]
            if eligible:
                factors.append({"key": "sector", "score": round(len(matches) * 100 / len(eligible)),
                                "evidence": f"{len(matches)} of {len(eligible)} reported rounds in {sector}",
                                "deal_ids": evidence_ids(matches)})
        if country:
            eligible = [d for d in rows if d.get("countries") or d.get("country")]
            matches = [d for d in eligible if normalized_country in {
                str(c).casefold() for c in (d.get("countries") or [d.get("country")]) if c
            }]
            if eligible:
                factors.append({"key": "country", "score": round(len(matches) * 100 / len(eligible)),
                                "evidence": f"{len(matches)} of {len(eligible)} reported rounds in {country}",
                                "deal_ids": evidence_ids(matches)})
        if stage:
            eligible = [d for d in rows if _stage(d)]
            matches = [d for d in eligible if _stage(d) == normalized_stage]
            if eligible:
                factors.append({"key": "stage", "score": round(len(matches) * 100 / len(eligible)),
                                "evidence": f"{len(matches)} of {len(eligible)} reported rounds at {stage}",
                                "deal_ids": evidence_ids(matches)})
        if target_round_usd is not None:
            amounts = [float(d["amount_usd"]) for d in rows if d.get("amount_usd") and d["amount_usd"] > 0]
            typical = _median(amounts)
            if typical:
                distance = abs(math.log2(typical / target_round_usd))
                score = round(max(0, 100 - 50 * distance))
                amount_deals = sorted(
                    [d for d in rows if d.get("amount_usd") and d["amount_usd"] > 0],
                    key=lambda d: abs(math.log2(float(d["amount_usd"]) / target_round_usd)),
                )
                factors.append({"key": "round_size", "score": score,
                                "evidence": f"Median reported round {round(typical):,} USD across {len(amounts)} rounds",
                                "deal_ids": evidence_ids(amount_deals)})
            else:
                typical = None
        else:
            typical = _median([float(d["amount_usd"]) for d in rows
                               if d.get("amount_usd") and d["amount_usd"] > 0])

        # A match needs at least one requested factor with direct evidence, rather than recency alone.
        if not any(f["score"] > 0 for f in factors):
            continue
        latest_date = next((str(d.get("announced") or "")[:10] for d in rows if d.get("announced")), None)
        if latest_date:
            try:
                age_years = max(0, (as_of - date.fromisoformat(latest_date)).days / 365.25)
                activity_score = round(100 / (1 + age_years / 3))
                factors.append({"key": "activity", "score": activity_score,
                                "evidence": f"Last reported equity round {latest_date}",
                                "deal_ids": evidence_ids(rows[:1])})
            except ValueError:
                latest_date = None
        weights = {**dict(criteria), "activity": 10}
        score = round(sum(f["score"] * weights[f["key"]] for f in factors) /
                      sum(weights[f["key"]] for f in factors))
        rounds_12m = len({str(d.get("id") or id(d)) for d in rows if str(d.get("announced") or "")[:10] >= cutoff_12m})
        overlap = None
        if sector or country:
            def _in_scope(d: dict) -> bool:
                if sector and str(d.get("sector") or "").casefold() != normalized_sector:
                    return False
                if country and normalized_country not in {
                        str(c).casefold() for c in (d.get("countries") or [d.get("country")]) if c}:
                    return False
                return True
            seen: dict[str, str] = {}
            for d in rows:                                    # rows are newest first
                target = str(d.get("target") or "").strip()
                if target and _in_scope(d) and target.casefold() not in seen:
                    seen[target.casefold()] = target
            overlap = {"companies": len(seen), "examples": list(seen.values())[:3],
                       "basis": "sector and country" if sector and country else ("sector" if sector else "country")}
        results.append({
            "name": name,
            "type": (registry_entry(name).kind if registry_entry(name) else ("corporate" if company_home(name) else None)),
            "hq": registry_entry(name).hq if registry_entry(name) else company_home(name),
            "fit_score": score,
            "deal_count": len({str(d.get("id") or id(d)) for d in rows}),
            "typical_round_usd": typical,
            "last_seen": latest_date,
            "rounds_last_12m": rounds_12m,
            "portfolio_overlap": overlap,
            "factors": factors,
            "recent": [{"id": d.get("id"), "target": d.get("target"), "announced": d.get("announced"),
                        "headline": d.get("headline")} for d in rows[:3]],
        })
    results.sort(key=lambda row: (row["fit_score"], row["deal_count"], row["last_seen"] or ""), reverse=True)
    results = results[:max(1, min(limit, 100))]
    funds = _latest_fund_by_manager(deals)
    for row in results:
        fund = funds.get(row["name"])
        years = round((as_of - date.fromisoformat(fund["announced"][:10])).days / 365.25, 1) if fund else None
        row["latest_fund"] = ({"fund": fund.get("target"), "announced": fund["announced"], "years_since": years,
                               "phase": "investing" if years < INVESTMENT_PERIOD_YEARS else "harvesting"}
                              if fund else None)
    return results


def leaderboard(deals: Iterable[dict], role: Optional[str] = None, kind: Optional[str] = None,
                limit: int = 50, lead_only: bool = False, query: Optional[str] = None) -> list[dict]:
    """Most active parties, optionally by role (investor, lender, acquirer, seller, lp, gp), registry type,
    only those that led a round, or a name/alias search."""
    rows = []
    needle = (query or "").strip().casefold()
    for p in profiles(deals).values():
        if role and not p["roles"].get(role):
            continue
        if lead_only and not p["lead_count"]:
            continue
        if kind and p["type"] != kind:
            continue
        if needle:
            names = [p["name"], *p["aliases"]]
            if not any(needle in n.casefold() for n in names):
                continue
        rows.append(p)
    rows.sort(key=lambda p: (p["roles"].get(role, 0) if role else p["deal_count"], p["disclosed_usd"]), reverse=True)
    return [{k: p[k] for k in ("name", "type", "type_inferred", "hq", "deal_count", "lead_count", "roles", "disclosed_usd",
                               "countries", "typical_round_usd", "last_seen")}
            for p in rows[:limit]]


def fund_activity(deals: Iterable[dict], name: str) -> list[dict]:
    """Fund raises where the investor is named as manager or LP/anchor."""
    deals = list(deals)
    learn_variants(deals)
    target = canonical(name) or name
    out = []
    for d in deals:
        if d.get("deal_type") != "fund_raise":
            continue
        role = next((role for party, role in parties(d) if party == target and role in ("gp", "lp")), None)
        if not role:
            continue
        out.append({
            "id": d["id"],
            "fund_or_manager": d.get("target"),
            "relation": "manager" if role == "gp" else "LP / anchor",
            "stage": d.get("stage"),
            "amount_usd": d.get("amount_usd"),
            "announced": d.get("announced"),
            "lps": [canonical(n) for n in d.get("investors") or []],
            "headline": d.get("headline"),
            "sources": [{"publisher": s.get("publisher"), "title": s.get("title"), "url": s.get("url")}
                        for s in (d.get("sources") or [])
                        if isinstance(s, dict) and (s.get("url") or "").startswith(("http://", "https://"))][:5],
        })
    return sorted(out, key=lambda row: row.get("announced") or "", reverse=True)


def funds(deals: Iterable[dict]) -> list[dict]:
    """Fund raises and closes (GP activity) with their LPs, newest first."""
    out = []
    for d in deals:
        if d.get("deal_type") != "fund_raise":
            continue
        out.append({"id": d["id"], "fund_or_manager": d.get("target"), "stage": d.get("stage"),
                    "amount_usd": d.get("amount_usd"), "lps": [canonical(n) for n in d.get("investors") or []],
                    "announced": d.get("announced"), "country": d.get("country"), "headline": d.get("headline"),
                    "sources": d.get("sources")})
    return sorted(out, key=lambda f: f.get("announced") or "", reverse=True)
