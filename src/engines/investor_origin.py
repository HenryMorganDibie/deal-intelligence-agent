"""
Where a deal's money comes from: the home countries of its investors, lenders and buyers.

Two kinds of evidence, both from what is already stored with the deal:
- the investor registry's head office ("Washington, DC, United States" for IFC, "London, United Kingdom" for BII);
- the headline's own description of a party ("US-based Visa", "UAE's AD Ports", "French investor Meridiam",
  "Japanese trading house Sumitomo").

Only the money side counts: the company receiving the investment is African by construction, and a target's
nationality says nothing about who invested. A party with neither kind of evidence is left unplaced rather than
guessed, so a brief on "US investors" lists deals that verifiably involve one.
"""
from __future__ import annotations

import re
from typing import Iterable, Optional

from src.data import africa_countries as ac

# Investor home countries offered outside Africa: ISO code -> (name, words a headline uses for it).
FOREIGN: dict[str, tuple[str, tuple[str, ...]]] = {
    "US": ("United States", ("US", "U.S.", "USA", "American", "United States")),
    "GB": ("United Kingdom", ("UK", "U.K.", "British", "United Kingdom", "Britain")),
    "FR": ("France", ("French", "France")),
    "DE": ("Germany", ("German", "Germany")),
    "NL": ("Netherlands", ("Dutch", "Netherlands")),
    "CH": ("Switzerland", ("Swiss", "Switzerland")),
    "SE": ("Sweden", ("Swedish", "Sweden")),
    "NO": ("Norway", ("Norwegian", "Norway")),
    "DK": ("Denmark", ("Danish", "Denmark")),
    "BE": ("Belgium", ("Belgian", "Belgium")),
    "LU": ("Luxembourg", ("Luxembourg",)),
    "ES": ("Spain", ("Spanish", "Spain")),
    "IT": ("Italy", ("Italian", "Italy")),
    "CA": ("Canada", ("Canadian", "Canada")),
    "AE": ("United Arab Emirates", ("UAE", "Emirati", "United Arab Emirates", "Abu Dhabi", "Dubai")),
    "SA": ("Saudi Arabia", ("Saudi", "Saudi Arabia")),
    "QA": ("Qatar", ("Qatari", "Qatar")),
    "CN": ("China", ("Chinese", "China")),
    "JP": ("Japan", ("Japanese", "Japan")),
    "IN": ("India", ("Indian", "India")),
    "SG": ("Singapore", ("Singaporean", "Singapore")),
    "KR": ("South Korea", ("Korean", "South Korea")),
    "TR": ("Turkey", ("Turkish", "Turkey", "Türkiye")),
    # Further home countries for the owner's review list. Headline words are kept to unambiguous nationalities and
    # country names, so a person's surname or a US state is never read as a country.
    "AU": ("Australia", ("Australian", "Australia")),
    "NZ": ("New Zealand", ("New Zealand",)),
    "IE": ("Ireland", ("Irish", "Ireland")),
    "FI": ("Finland", ("Finnish", "Finland")),
    "AT": ("Austria", ("Austrian", "Austria")),
    "PT": ("Portugal", ("Portuguese", "Portugal")),
    "GR": ("Greece", ("Greek", "Greece")),
    "PL": ("Poland", ("Polish", "Poland")),
    "CZ": ("Czechia", ("Czech", "Czechia")),
    "RU": ("Russia", ("Russian", "Russia")),
    "UA": ("Ukraine", ("Ukrainian", "Ukraine")),
    "IS": ("Iceland", ("Icelandic", "Iceland")),
    "MT": ("Malta", ("Maltese", "Malta")),
    "CY": ("Cyprus", ("Cypriot", "Cyprus")),
    "IL": ("Israel", ("Israeli", "Israel")),
    "KW": ("Kuwait", ("Kuwaiti", "Kuwait")),
    "BH": ("Bahrain", ("Bahraini", "Bahrain")),
    "OM": ("Oman", ("Omani", "Oman")),
    "JO": ("Jordan", ("Jordanian",)),
    "LB": ("Lebanon", ("Lebanese", "Lebanon")),
    "PK": ("Pakistan", ("Pakistani", "Pakistan")),
    "HK": ("Hong Kong", ("Hong Kong",)),
    "TW": ("Taiwan", ("Taiwanese", "Taiwan")),
    "TH": ("Thailand", ("Thai", "Thailand")),
    "MY": ("Malaysia", ("Malaysian", "Malaysia")),
    "ID": ("Indonesia", ("Indonesian", "Indonesia")),
    "PH": ("Philippines", ("Filipino", "Philippines")),
    "VN": ("Vietnam", ("Vietnamese", "Vietnam")),
    "KZ": ("Kazakhstan", ("Kazakh", "Kazakhstan")),
    "BR": ("Brazil", ("Brazilian", "Brazil")),
    "MX": ("Mexico", ("Mexican", "Mexico")),
    "AR": ("Argentina", ("Argentine", "Argentinian", "Argentina")),
    "CL": ("Chile", ("Chilean", "Chile")),
    "CO": ("Colombia", ("Colombian", "Colombia")),
    "KY": ("Cayman Islands", ("Cayman",)),
}
_BY_NAME = {name.lower(): code for code, (name, _) in FOREIGN.items()}
# Head offices of companies and groups that invest but are companies first (MTN, Old Mutual, Naspers). They stay out of
# the investor registry, which other features read as "this name is an investor, not a company".
COMPANY_HOMES: dict[str, str] = {
    "Goldman Sachs": "New York, United States",
    "Harith General Partners": "Johannesburg, South Africa",
    "Harith": "Johannesburg, South Africa",
    "Stanlib": "Johannesburg, South Africa",
    "Old Mutual": "Johannesburg, South Africa",
    "Old Mutual Limited": "Johannesburg, South Africa",
    "Sanlam": "Cape Town, South Africa",
    "Sanlam Group": "Cape Town, South Africa",
    "Google": "Mountain View, United States",
    "Alphabet": "Mountain View, United States",
    "Microsoft": "Redmond, United States",
    "Visa": "San Francisco, United States",
    "Visa Inc": "San Francisco, United States",
    "Mastercard": "Purchase, New York, United States",
    "Uber": "San Francisco, United States",
    "Robinhood Ventures": "Menlo Park, United States",
    "Naspers": "Cape Town, South Africa",
    "Prosus": "Amsterdam, Netherlands",
    "Danone": "Paris, France",
    "Orange": "Paris, France",
    "Orange Group": "Paris, France",
    "Orange SA": "Paris, France",
    "QatarEnergy": "Doha, Qatar",
    "Sumitomo Corporation": "Tokyo, Japan",
    "Sumitomo": "Tokyo, Japan",
    "Mitsui & Co": "Tokyo, Japan",
    "Mitsui": "Tokyo, Japan",
    "Toyota Tsusho": "Nagoya, Japan",
    "Asahi Group": "Tokyo, Japan",
    "Asahi": "Tokyo, Japan",
    "Epiroc": "Stockholm, Sweden",
    "FLSmidth": "Copenhagen, Denmark",
    "MTN Group": "Johannesburg, South Africa",
    "MTN": "Johannesburg, South Africa",
    "Safaricom": "Nairobi, Kenya",
    "Tencent": "Shenzhen, China",
    "PepsiCo": "Purchase, New York, United States",
    "Coca-Cola": "Atlanta, United States",
    "Shell": "London, United Kingdom",
    "TotalEnergies": "Courbevoie, France",
    "Oando": "Lagos, Nigeria",
    "Eskom": "Johannesburg, South Africa",
    "United Bank for Africa": "Lagos, Nigeria",
    "UBA": "Lagos, Nigeria",
    "Moniepoint": "Lagos, Nigeria",
    # BEGIN researched
    "Diageo": "London, United Kingdom",
    "Canal+": "Issy-les-Moulineaux, France",
    "Nipco": "Lagos, Nigeria",
    "MTN Nigeria": "Lagos, Nigeria",
    "Nubank": "Sao Paulo, Brazil",
    "Vivo Energy": "London, United Kingdom",
    "Axian": "Antananarivo, Madagascar",
    "Axian Telecom": "Ebene, Mauritius",
    "BUA Foods": "Lagos, Nigeria",
    "Castel": "Bordeaux, France",
    "Centum": "Nairobi, Kenya",
    "Chevron": "Houston, United States",
    "Eni": "Rome, Italy",
    "Fawry": "Cairo, Egypt",
    "Flexport": "San Francisco, United States",
    "NNPC": "Abuja, Nigeria",
    "Rainbow Tourism Group": "Harare, Zimbabwe",
    "Taifa Gas": "Dar es Salaam, Tanzania",
    "Wilmar": "Singapore, Singapore",
    "Advtech": "Johannesburg, South Africa",
    "Airlink": "Johannesburg, South Africa",
    "Autochek": "Lagos, Nigeria",
    "Axa Mansard": "Lagos, Nigeria",
    "Botswana Diamonds": "Dublin, Ireland",
    "BUA Group": "Lagos, Nigeria",
    "CFAO Kenya": "Nairobi, Kenya",
    "Cloud9": "Nairobi, Kenya",
    "Dangote Cement": "Lagos, Nigeria",
    "ECG": "Accra, Ghana",
    "Guinness Nigeria": "Lagos, Nigeria",
    "JSE": "Johannesburg, South Africa",
    "Marubeni": "Tokyo, Japan",
    "Meituan-Dianping": "Beijing, China",
    "Mercuria": "Geneva, Switzerland",
    "Multichoice": "Randburg, South Africa",
    "NGX Group": "Lagos, Nigeria",
    "Presco": "Benin City, Nigeria",
    "PZ Cussons": "Manchester, United Kingdom",
    "Sanofi": "Paris, France",
    "SBI Group": "Tokyo, Japan",
    "Shoprite": "Brackenfell, South Africa",
    "Air Liquide": "Paris, France",
    "Ardova": "Lagos, Nigeria",
    "Arifpay": "Addis Ababa, Ethiopia",
    "BBC Worldwide": "London, United Kingdom",
    "CCECC": "Beijing, China",
    "Choppies": "Gaborone, Botswana",
    "Cipla": "Mumbai, India",
    "Clal Insurance": "Tel Aviv, Israel",
    "Custodian Investment": "Lagos, Nigeria",
    "Customs World": "Dubai, United Arab Emirates",
    "Dalmia Bharat Sugar": "New Delhi, India",
    "Dow": "Midland, United States",
    "East African Breweries": "Nairobi, Kenya",
    "Enapor": "Mindelo, Cabo Verde",
    "Engie": "Courbevoie, France",
    "ExxonMobil": "Spring, United States",
    "Frasers Group": "Shirebrook, United Kingdom",
    "Holcim": "Zug, Switzerland",
    "Hollard": "Johannesburg, South Africa",
    "Holmarcom": "Casablanca, Morocco",
    "HOSTAFRICA": "Somerset West, South Africa",
    "Iamgold": "Toronto, Canada",
    "IBM": "Armonk, United States",
    "IHS Towers": "London, United Kingdom",
    "IRH": "Abu Dhabi, United Arab Emirates",
    "Lami": "Nairobi, Kenya",
    "LVRN": "Atlanta, United States",
    "Marsa Maroc": "Casablanca, Morocco",
    "Meta": "Menlo Park, United States",
    "National Cement": "Nairobi, Kenya",
    "Norsk Renewables": "Stavanger, Norway",
    "NOTS Solar Lamps": "Amsterdam, Netherlands",
    "O&L": "Windhoek, Namibia",
    "OCP Group": "Casablanca, Morocco",
    "Octopus Energy Group": "London, United Kingdom",
    "Olam": "Singapore, Singapore",
    "OLX Group": "Amsterdam, Netherlands",
    "Opera": "Oslo, Norway",
    "Paypal": "San Jose, United States",
    "Pearson": "London, United Kingdom",
    "Pepkor": "Cape Town, South Africa",
    "Royal Group": "Abu Dhabi, United Arab Emirates",
    "Rubis": "Paris, France",
    "S&P Global": "New York, United States",
    "Safran": "Paris, France",
    "Saipem": "Milan, Italy",
    "Sapetro": "Lagos, Nigeria",
    "SIAT NV": "Sint-Stevens-Woluwe (Zaventem), Belgium",
    "Sonatel": "Dakar, Senegal",
    "Stellantis": "Amsterdam, Netherlands",
    "Stitch": "Cape Town, South Africa",
    "STUDI International": "Tunis, Tunisia",
    "Swissport": "Opfikon, Switzerland",
    "Synlab": "Munich, Germany",
    "Telecom Namibia": "Windhoek, Namibia",
    "Telkom": "Centurion, South Africa",
    "Teraco": "Johannesburg, South Africa",
    "TGS": "Oslo, Norway",
    "Tiger Brands": "Johannesburg, South Africa",
    "Tolaram": "Singapore, Singapore",
    "UAC Nigeria": "Lagos, Nigeria",
    "Ultimate Safaris": "Windhoek, Namibia",
    "Universal Music Group": "Hilversum, Netherlands",
    "Zimplats": "Harare, Zimbabwe",
    "Adam Foods": "Barcelona, Spain",
    "Adani Ports": "Ahmedabad, India",
    "ADNOC": "Abu Dhabi, United Arab Emirates",
    "ADNOC Distribution": "Abu Dhabi, United Arab Emirates",
    "Africa Oil Corporation": "Vancouver, Canada",
    "Afrimat": "Bellville, South Africa",
    "Afriquia (Akwa Group)": "Casablanca, Morocco",
    "AIICO Insurance": "Lagos, Nigeria",
    "Air Mauritius": "Port Louis, Mauritius",
    "Air Peace": "Lagos, Nigeria",
    "Airtel Kenya": "Nairobi, Kenya",
    "AITEO": "Lagos, Nigeria",
    "Ajinomoto": "Tokyo, Japan",
    "AkzoNobel": "Amsterdam, Netherlands",
    "Albwardy Investment": "Dubai, United Arab Emirates",
    "Alexander Forbes": "Sandton, South Africa",
    "Alexander Forbes Group Holdings": "Sandton, South Africa",
    "Allied Gold": "Toronto, Canada",
    "Alpla": "Hard, Austria",
    "Alstom": "Saint-Ouen-sur-Seine, France",
    "Alteo": "St Pierre, Mauritius",
    "Amsterdam University Press": "Amsterdam, Netherlands",
    "Andermatt Group": "Grossdietwil, Switzerland",
    "Aradei Capital": "Casablanca, Morocco",
    "ArcelorMittal South Africa": "Vanderbijlpark, South Africa",
    "ARM Holding": "Lagos, Nigeria",
    "Artefact": "Paris, France",
    "Asante Gold": "Vancouver, Canada",
    "Asante Gold Corporation": "Vancouver, Canada",
    "Asian Paints": "Mumbai, India",
    "Aspen Pharmacare Holdings": "Durban, South Africa",
    "Assala Energy Holdings": "London, United Kingdom",
    "AXA Group": "Paris, France",
    "Aya Gold": "Montreal, Canada",
    "AYO Technology": "Cape Town, South Africa",
    "Azule Energy": "Luanda, Angola",
    "BA Glass": "Avintes, Portugal",
    "Bannerman Energy": "Perth, Australia",
    "BAS Group": "Lagos, Nigeria",
    "Bel": "Suresnes, France",
    "Beltone Holding": "Cairo, Egypt",
    "BG Group": "Reading, United Kingdom",
    "Bidco": "Thika, Kenya",
    "Bidvest": "Johannesburg, South Africa",
    "Bidvest Group": "Johannesburg, South Africa",
    "Bitso": "Mexico City, Mexico",
    "Blue Label": "Johannesburg, South Africa",
    "Bounty Oil & Gas": "Sydney, Australia",
    "Bounty Oil And Gas": "Sydney, Australia",
    "BP": "London, United Kingdom",
    "Brenntag": "Essen, Germany",
    "Caminhos de Ferro de Moçambique": "Maputo, Mozambique",
    "Cap Holding": "Casablanca, Morocco",
    "Car&General": "Nairobi, Kenya",
    "Cardtronics": "Houston, United States",
    "Carlsberg": "Copenhagen, Denmark",
    "Carry1st": "Cape Town, South Africa",
    "CCBA": "Gqeberha, South Africa",
    "Cellulant": "Nairobi, Kenya",
    "Cementos Molins": "Sant Vicenc dels Horts, Spain",
    "CEVA Logistics": "Marseille, France",
    "Champion Breweries": "Uyo, Nigeria",
    "Cheiron": "Cairo, Egypt",
    "Chery": "Wuhu, China",
    "China Molybdenum": "Luoyang, China",
    "Chinalco": "Beijing, China",
    "Ciments du Maroc": "Casablanca, Morocco",
    "Clarke Energy": "Liverpool, United Kingdom",
    "CMGP": "Casablanca, Morocco",
    "Coca-Cola HBC": "Zug, Switzerland",
    "Cornerstone Insurance": "Lagos, Nigeria",
    "Cox Water": "Seville, Spain",
    "CreditChek": "Lagos, Nigeria",
    "Crown Paints": "Nairobi, Kenya",
    "Dai Nippon Printing": "Tokyo, Japan",
    "Dallah Al-Baraka": "Jeddah, Saudi Arabia",
    "Dangote Sugar": "Lagos, Nigeria",
    "Deel": "San Francisco, United States",
    "Delta Corporation": "Harare, Zimbabwe",
    "DHL Supply Chain": "Bonn, Germany",
    "Dislog": "Casablanca, Morocco",
    "Dislog Group": "Casablanca, Morocco",
    "Distell": "Stellenbosch, South Africa",
    "Dolidol": "Casablanca, Morocco",
    "DP World": "Dubai, United Arab Emirates",
    "DPO": "Nairobi, Kenya",
    "DRDGOLD": "Johannesburg, South Africa",
    "Dsquares": "Cairo, Egypt",
    "DSV Panalpina": "Hedehusene, Denmark",
    "Dundee Precious Metals": "Toronto, Canada",
    "EDF": "Paris, France",
    "EDF Group": "Paris, France",
    "Egyptian Modern Education Systems": "Cairo, Egypt",
    "Elsewedy": "Cairo, Egypt",
    "Envoy Global": "Chicago, United States",
    "Equatorial Coca-Cola Bottling": "Casablanca, Morocco",
    "Equinix": "Redwood City, United States",
    "Ethio telecom": "Addis Ababa, Ethiopia",
    "Famous Brands": "Midrand, South Africa",
    "Fortuna Mining": "Vancouver, Canada",
    "Fosun": "Shanghai, China",
    "FrieslandCampina WAMCO": "Lagos, Nigeria",
    "Galaxy Digital": "New York, United States",
    "Galp": "Lisbon, Portugal",
    "Genel Energy": "London, United Kingdom",
    "Ghana Gas": "Accra, Ghana",
    "GNPC": "Tema, Ghana",
    "Godrej Consumer": "Mumbai, India",
    "Golden Goliath": "Vancouver, Canada",
    "Gozem": "Lome, Togo",
    "Grand Parade": "Cape Town, South Africa",
    "Grit": "Grand Baie, Mauritius",
    "Grit Real Estate": "Grand Baie, Mauritius",
    "Grit Real Estate Group": "Grand Baie, Mauritius",
    "Growthpoint Properties": "Sandton, South Africa",
    "GSK Nigeria": "Lagos, Nigeria",
    "H&M Group": "Stockholm, Sweden",
    "Hapag-Lloyd": "Hamburg, Germany",
    "Hassan Allam": "Cairo, Egypt",
    "Heirs Holdings": "Lagos, Nigeria",
    "Hollywoodbets": "Durban, South Africa",
    "Honeywell Group": "Lagos, Nigeria",
    "HPS": "Casablanca, Morocco",
    "Hummingbird Resources": "London, United Kingdom",
    "Hyprop Investments": "Johannesburg, South Africa",
    "IBC SOLAR": "Bad Staffelstein, Germany",
    "ICTSI": "Manila, Philippines",
    "Inetum": "Saint-Ouen, France",
    "Innscor": "Harare, Zimbabwe",
    "Innscor Africa": "Harare, Zimbabwe",
    "InterBrand": "New York, United States",
    "Ionic Rare Earths": "Melbourne, Australia",
    "IQSTEL": "Coral Gables, United States",
    "Isuzu Motors": "Yokohama, Japan",
    "Japan Tobacco": "Tokyo, Japan",
    "JBS": "Sao Paulo, Brazil",
    "JamboPay": "Nairobi, Kenya",
    "Iwosan Healthcare Systems Limited": "Lagos, Nigeria",
    "JLL": "Chicago, United States",
    "Jobberman Nigeria": "Lagos, Nigeria",
    "JSW Steel": "Mumbai, India",
    "Kagera Sugar": "Bukoba, Tanzania",
    "Kavango Resources": "London, United Kingdom",
    "Kazera": "London, United Kingdom",
    "KBRA": "New York, United States",
    "Kenya Reinsurance": "Nairobi, Kenya",
    "Kerry Group": "Tralee, Ireland",
    "Kinross": "Toronto, Canada",
    "Kirloskar Oil Engines": "Pune, India",
    "Kitea": "Casablanca, Morocco",
    "Konga.com": "Lagos, Nigeria",
    "KPC": "Nairobi, Kenya",
    "Krones": "Neutraubling, Germany",
    "Laprophan": "Casablanca, Morocco",
    "Lesaka": "Johannesburg, South Africa",
    "Letshego": "Gaborone, Botswana",
    "Liberty Kenya": "Nairobi, Kenya",
    "Life Healthcare": "Johannesburg, South Africa",
    "LINK Mobility": "Oslo, Norway",
    "Longhorn Publishers": "Nairobi, Kenya",
    "Lucapa": "Perth, Australia",
    "Lukoil": "Moscow, Russia",
    "M3": "Tokyo, Japan",
    "Maaden": "Riyadh, Saudi Arabia",
    "Mace": "London, United Kingdom",
    "Magasin Général": "Tunis, Tunisia",
    "Managem": "Casablanca, Morocco",
    "Marriott International": "Bethesda, United States",
    "Mascom": "Gaborone, Botswana",
    "Match Group": "Dallas, United States",
    "Maurel & Prom": "Paris, France",
    "Meikles": "Harare, Zimbabwe",
    "Meituan": "Beijing, China",
    "Melcom Group of Companies": "Accra, Ghana",
    "Metrofile": "Johannesburg, South Africa",
    "Millicom": "Luxembourg City, Luxembourg",
    "Mimecast Ltd": "London, United Kingdom",
    "Minemakers": "Perth, Australia",
    "Minor Hotels": "Bangkok, Thailand",
    "MMG": "Melbourne, Australia",
    "Moab": "Perth, Australia",
    "MOL": "Tokyo, Japan",
    "Motorola Solutions": "Chicago, United States",
    "Moove": "Lagos, Nigeria",
    "Moonstake": "Singapore, Singapore",
    "MRI Software": "Solon, Ohio, United States",
    "MSC Group": "Geneva, Switzerland",
    "Mubawab": "Casablanca, Morocco",
    "MyDawa": "Nairobi, Kenya",
    "Nampak": "Johannesburg, South Africa",
    "Nebras Power": "Doha, Qatar",
    "Netflix": "Los Gatos, United States",
    "Network International": "Dubai, United Arab Emirates",
    "New Mauritius Hotels Limited": "Curepipe, Mauritius",
    "Nissan": "Yokohama, Japan",
    "Novartis": "Basel, Switzerland",
    "NTT Data": "Tokyo, Japan",
    "Octodec": "Pretoria, South Africa",
    "OLA Energy": "Dubai, United Arab Emirates",
    "Old Mutual Namibia": "Windhoek, Namibia",
    "OneFi": "Lagos, Nigeria",
    "OR Royalties": "Montreal, Canada",
    "Oranto Petroleum": "Abuja, Nigeria",
    "Oryx Properties": "Windhoek, Namibia",
    "Osino Resources": "Vancouver, Canada",
    "Outsourcia": "Casablanca, Morocco",
    "PASS Holdco": "Dubai, United Arab Emirates",
    "Peach Payments": "Cape Town, South Africa",
    "Peak and Dale Group": "Nairobi, Kenya",
    "Peleza": "Nairobi, Kenya",
    "PetroNor": "Oslo, Norway",
    "Pickalbatros": "Hurghada, Egypt",
    "Piggyvest": "Lagos, Nigeria",
    "Platnova": "Lagos, Nigeria",
    "Poulina Group Holding": "Ezzahra, Tunisia",
    "Pramac": "Casole d'Elsa, Italy",
    "Premium Nickel Resources": "Toronto, Canada",
    "Prudential Financial": "Newark, United States",
    "PSG Group": "Stellenbosch, South Africa",
    "Publicis": "Paris, France",
    "Puratos": "Groot-Bijgaarden, Belgium",
    "Qalaa Holdings": "Cairo, Egypt",
    "Qatar Airways": "Doha, Qatar",
    "Quantum Leap Energy": "Austin, United States",
    "R&R Ice Cream": "Leeming Bar, United Kingdom",
    "Raenest": "Lagos, Nigeria",
    "Rainoil": "Lagos, Nigeria",
    "Ralph Lauren": "New York, United States",
    "Raya Holding": "Cairo, Egypt",
    "RCL Foods": "Westville (Durban), South Africa",
    "Redefine": "Johannesburg, South Africa",
    "Remgro": "Stellenbosch, South Africa",
    "Replit": "Foster City, United States",
    "Rheinmetall": "Düsseldorf, Germany",
    "Rhenus": "Holzwickede, Germany",
    "Riot Games": "Los Angeles, United States",
    "RioZim": "Harare, Zimbabwe",
    "Risk X Group": "Cape Town, South Africa",
    "Royal Swinkels": "Lieshout, Netherlands",
    "SALIC": "Riyadh, Saudi Arabia",
    "Sandvik": "Stockholm, Sweden",
    "Santam": "Cape Town, South Africa",
    "Sarrai": "Kampala, Uganda",
    "Saudi Agriculture & Livestock Investment Co": "Riyadh, Saudi Arabia",
    "SEACOM": "Ebene, Mauritius",
    "Securitas": "Stockholm, Sweden",
    "Selcom Tanzania": "Dar es Salaam, Tanzania",
    "Shandong Iron and Steel": "Jinan, China",
    "Shearwater Geo": "Bergen, Norway",
    "Sibanye-Stillwater": "Johannesburg, South Africa",
    "Sidi Kerir Petrochemicals": "Alexandria, Egypt",
    "Singapore Telecommunications": "Singapore, Singapore",
    "Sinopec": "Beijing, China",
    "Socfinaf": "Luxembourg, Luxembourg",
    "Sonangol": "Luanda, Angola",
    "Soren Investment": "Dubai, United Arab Emirates",
    "South African Airways": "Kempton Park, South Africa",
    "South Atlantic Petroleum": "Lagos, Nigeria",
    "South32": "Perth, Australia",
    "Spear REIT": "Cape Town, South Africa",
    "SS&C": "Windsor, United States",
    "Star Times": "Beijing, China",
    "StarkWare": "Netanya, Israel",
    "Sterling Oil": "Lagos, Nigeria",
    "Street Wallet": "Cape Town, South Africa",
    "Strides": "Bengaluru, India",
    "SUJÁN": "New Delhi, India",
    "Suntory Beverage & Food": "Tokyo, Japan",
    "Takealot": "Cape Town, South Africa",
    "Talan": "Paris, France",
    "Tanzania Breweries": "Dar es Salaam, Tanzania",
    "Tenaris": "Luxembourg, Luxembourg",
    "Teranga Gold": "Toronto, Canada",
    "TFG": "Cape Town, South Africa",
    "Ticketmaster": "Beverly Hills, United States",
    "Tokyo Gas": "Tokyo, Japan",
    "Tongaat Hulett": "Tongaat, South Africa",
    "Transcorp Hotels": "Abuja, Nigeria",
    "Traxtion": "Johannesburg, South Africa",
    "Triton Minerals": "Perth, Australia",
    "TrueLayer": "London, United Kingdom",
    "TVS Motor": "Chennai, India",
    "UAC": "Lagos, Nigeria",
    "UEM Sunrise": "Kuala Lumpur, Malaysia",
    "Unifreight": "Harare, Zimbabwe",
    "United Capital": "Lagos, Nigeria",
    "UNOC": "Kampala, Uganda",
    "VARO Energy": "Baar, Switzerland",
    "VFS Global": "Dubai, United Arab Emirates",
    "Vishnu Chemicals": "Hyderabad, India",
    "Vivo Energy Rwanda": "Kigali, Rwanda",
    "VRA": "Accra, Ghana",
    "Vukile Property Fund": "Johannesburg, South Africa",
    "Vumatel": "Johannesburg, South Africa",
    "Wakanow": "Lagos, Nigeria",
    "Warner Music Group": "New York, United States",
    "WASSHA": "Tokyo, Japan",
    "Weetabix": "Burton Latimer, United Kingdom",
    "West China Cement": "Xi'an, China",
    "WhoGoHost": "Lagos, Nigeria",
    "WIOCC": "Ebene, Mauritius",
    "Woodside Energy": "Perth, Australia",
    "Woolworths": "Cape Town, South Africa",
    "WorldRemit": "London, United Kingdom",
    "WPP Scangroup": "Nairobi, Kenya",
    "Yahsat": "Abu Dhabi, United Arab Emirates",
    "Yango Group": "Dubai, United Arab Emirates",
    "Yassir": "Algiers, Algeria",
    "Yilport": "Istanbul, Turkey",
    "Yoco": "Cape Town, South Africa",
    "Yusen Logistics": "Tokyo, Japan",
    "Zahid Group": "Jeddah, Saudi Arabia",
    "Zambeef Products": "Lusaka, Zambia",
    "Zeepay": "Accra, Ghana",
    "Zemen Insurance": "Addis Ababa, Ethiopia",
    "Zenobē Energy": "London, United Kingdom",
    "Zeus Resources": "South Perth, Australia",
    "Zijin Gold": "Hong Kong, China",
    "Zijin Mining Group": "Shanghang, China",
    # END researched
    "Heineken": "Amsterdam, Netherlands",
    "Varun Beverages": "Gurugram, India",
    "Bharti Airtel": "New Delhi, India",
    "Airtel Africa": "London, United Kingdom",
    "Seplat": "Lagos, Nigeria",
    "Seplat Energy": "Lagos, Nigeria",
    "Tullow": "London, United Kingdom",
    "Tullow Oil": "London, United Kingdom",
    "Savannah Energy": "London, United Kingdom",
    "FedEx": "Memphis, United States",
    "Allianz": "Munich, Germany",
    "FirstRand": "Johannesburg, South Africa",
    "Nedbank": "Johannesburg, South Africa",
    "KCB": "Nairobi, Kenya",
    "KCB Group": "Nairobi, Kenya",
    "Ecobank": "Lome, Togo",
    "Attijariwafa Bank": "Casablanca, Morocco",
    "Maroc Telecom": "Rabat, Morocco",
    "Gold Fields": "Johannesburg, South Africa",
    "Equinor": "Stavanger, Norway",
    "Helios Towers": "London, United Kingdom",
    "Ethiopian Airlines": "Addis Ababa, Ethiopia",
    "Flour Mills": "Lagos, Nigeria",
    "Leadway Holdings": "Lagos, Nigeria",
    "Aradel Holdings": "Lagos, Nigeria",
    "Huaxin Cement": "Wuhan, China",
    "Total": "Courbevoie, France",
    "Vodacom": "Johannesburg, South Africa",
    "Vodacom Group": "Johannesburg, South Africa",
    "Dangote Group": "Lagos, Nigeria",
    "Dangote": "Lagos, Nigeria",
    "Dangote Industries": "Lagos, Nigeria",
    "Amsons Group": "Dar es Salaam, Tanzania",
    "Amsons": "Dar es Salaam, Tanzania",
    "Wafa Assurance": "Casablanca, Morocco",
    "Al Mada": "Casablanca, Morocco",
    "Al Mada Ventures": "Casablanca, Morocco",
}

# International institutions belong to no one country: IFC sits in Washington and the EBRD in London, but neither
# is an American or British investor. National development banks (BII, Proparco, DFC) do count for their country.
_INTERNATIONAL = {"International Finance Corporation", "MIGA", "World Bank"}

# Countries set in the investor_homes table (the owner's review list and the article reader), by normalised name.
# A None country means the owner marked the investor as belonging to no single country. Loaded by the API.
_homes: dict[str, Optional[str]] = {}


def use_homes(rows: Iterable[dict]) -> None:
    """Install the investor_homes rows: [{name_key, country}, ...]."""
    global _homes
    _homes = {str(r["name_key"]): r.get("country") for r in rows if r.get("name_key")}


def name_key(name: str) -> str:
    from src.engines.deals import normalise_name
    return normalise_name(name)


# The parties that put money in; the target is excluded on purpose.
_MONEY_ROLES = {"investor", "lender", "acquirer", "buyer", "lp"}


def country_code(value: Optional[str]) -> Optional[str]:
    """An investor home country from an ISO code or a name: any of FOREIGN, or an African country."""
    v = (value or "").strip()
    if not v:
        return None
    if v.upper() in FOREIGN:
        return v.upper()
    if v.lower() in _BY_NAME:
        return _BY_NAME[v.lower()]
    african = ac.get(v)
    if african:
        return african.iso2
    named = ac.countries_in_text(v)
    return named[0].iso2 if len(named) == 1 and len(v) <= 40 else None


def country_name(code: Optional[str]) -> Optional[str]:
    if not code:
        return None
    if code in FOREIGN:
        return FOREIGN[code][0]
    african = ac.get(code)
    return african.name if african else None


def _hq_country(hq: Optional[str]) -> Optional[str]:
    """The country of a registry head office written "City, Country"."""
    if not hq:
        return None
    return country_code(hq.split(",")[-1].strip())


def _company_home(name: str) -> Optional[str]:
    from src.engines.deals import normalise_name
    key = normalise_name(name)
    return next((hq for n, hq in COMPANY_HOMES.items() if normalise_name(n) == key), None)


# Cities that stand for a country in "London-based X" or "based in San Francisco".
_CITIES: dict[str, str] = {
    "London": "GB", "Edinburgh": "GB", "New York": "US", "San Francisco": "US", "Silicon Valley": "US", "Boston": "US",
    "Washington": "US", "Palo Alto": "US", "Menlo Park": "US", "Austin": "US", "Chicago": "US", "Los Angeles": "US",
    "Paris": "FR", "Berlin": "DE", "Munich": "DE", "Hamburg": "DE", "Frankfurt": "DE", "Amsterdam": "NL",
    "The Hague": "NL", "Zurich": "CH", "Geneva": "CH", "Stockholm": "SE", "Oslo": "NO", "Copenhagen": "DK",
    "Brussels": "BE", "Madrid": "ES", "Barcelona": "ES", "Milan": "IT", "Rome": "IT", "Toronto": "CA", "Montreal": "CA",
    "Dubai": "AE", "Abu Dhabi": "AE", "Riyadh": "SA", "Jeddah": "SA", "Doha": "QA", "Beijing": "CN", "Shanghai": "CN",
    "Shenzhen": "CN", "Tokyo": "JP", "Mumbai": "IN", "Bengaluru": "IN", "Bangalore": "IN", "New Delhi": "IN",
    "Singapore": "SG", "Seoul": "KR", "Istanbul": "TR",
    "Houston": "US", "Dallas": "US", "Miami": "US", "Seattle": "US", "Denver": "US", "Atlanta": "US",
    "Philadelphia": "US", "Manchester": "GB", "Lyon": "FR", "Cologne": "DE", "Düsseldorf": "DE", "Vancouver": "CA",
    "Sydney": "AU", "Melbourne": "AU", "Dublin": "IE", "Tel Aviv": "IL", "Helsinki": "FI", "Vienna": "AT",
    "Lisbon": "PT", "Athens": "GR", "Warsaw": "PL", "Moscow": "RU", "Valletta": "MT", "Nicosia": "CY", "Limassol": "CY",
    "Kuwait City": "KW", "Manama": "BH", "Muscat": "OM", "Amman": "JO", "Beirut": "LB", "Karachi": "PK",
    "Hong Kong": "HK", "Taipei": "TW", "Bangkok": "TH", "Kuala Lumpur": "MY", "Jakarta": "ID", "Auckland": "NZ",
    "São Paulo": "BR", "Sao Paulo": "BR", "Mexico City": "MX",
}
_PLACE = r"(?P<place>[A-Z][\w'’.-]*(?:\s+[A-Z][\w'’.-]*){0,2})"


def place_country(place: str) -> Optional[str]:
    """The country a place phrase names: a country, a nationality, a known city, or an African country or city."""
    p = place.strip(" ,.")
    if p in _CITIES:
        return _CITIES[p]
    for code, (_, words) in FOREIGN.items():
        if p in words:
            return code
    found = ac.countries_in_text(p)
    return found[0].iso2 if len(found) == 1 else None


def _described_countries(text: str, party: str) -> set[str]:
    """Countries a sentence gives a party by description: "Lagos-based X", "X, a London-based fund",
    "X, based in Paris", "X, a French investor"."""
    p = re.escape(party)
    out: set[str] = set()
    patterns = (
        rf"{_PLACE}-(?:based|headquartered)\s+(?:(?:[a-z][\w-]*|VC|PE)\s+){{0,4}}{p}\b",
        rf"\b{p},?\s+(?:an?|the)\s+(?:[\w-]+\s+){{0,5}}?{_PLACE}-(?:based|headquartered)\b",
        rf"\b{p},?\s+(?:(?:an?|the)\s+(?:[\w-]+\s+){{0,5}}?)?(?:based|headquartered)\s+in\s+{_PLACE}",
    )
    for pattern in patterns:
        for m in re.finditer(pattern, text):
            code = place_country(m.group("place"))
            if code:
                out.add(code)
    for m in re.finditer(rf"\b{p},\s+(?:an?|the)\s+(?P<place>[A-Z][\w'’-]+)\s+(?:[a-z][\w-]*\s+){{0,3}}"
                         r"(?:investor|fund|firm|bank|lender|group|company|manager|investment)", text):
        code = place_country(m.group("place"))
        if code:
            out.add(code)
    return out


def _headline_countries(headline: str, party: str) -> set[str]:
    """Countries a headline attaches to one party: "US-based X", "UAE's X", "French investor X"."""
    out: set[str] = set()
    p = re.escape(party)
    for code, (_, words) in FOREIGN.items():
        for w in words:
            word = re.escape(w)
            # The descriptor right before the name, allowing up to three role words between
            # ("Japanese trading house Sumitomo", "US investment firm Helios").
            pattern = (rf"(?<![\w.]){word}(?:['’]s|-based|-headquartered|-listed)?\s+(?:[a-z][\w-]*\s+){{0,3}}{p}\b")
            if re.search(pattern, headline):
                out.add(code)
                break
    return out


def deal_investor_countries(deal: dict) -> set[str]:
    """ISO codes of the home countries of a deal's investors, lenders and buyers, where known."""
    from src.engines import investors
    headline = " ".join(filter(None, [deal.get("headline"),
                                      *[(s or {}).get("title") for s in (deal.get("sources") or [])][:5]]))
    # The sentence each investor was read from in the article (round_parties), where one was stored.
    sentences: dict[str, str] = {}
    for e in deal.get("investor_evidence") or []:
        if isinstance(e, dict) and e.get("name") and e.get("sentence"):
            k = name_key(str(e["name"]))
            sentences[k] = (sentences.get(k, "") + " " + str(e["sentence"]))[:2000]
    out: set[str] = set()
    for name, role in investors.parties(deal):
        if role not in _MONEY_ROLES:
            continue
        key = name_key(name)
        if key in _homes:                              # the owner's or the article reader's answer decides
            if _homes[key]:
                out.add(_homes[key])
            continue
        entry = investors.registry_entry(name)
        if entry and (entry.kind == "multilateral" or entry.name in _INTERNATIONAL):
            continue
        code = _hq_country(entry.hq) if entry else _hq_country(_company_home(name))
        if code:
            out.add(code)
        if headline:
            out |= _headline_countries(headline, name) | _described_countries(headline, name)
        if key in sentences:
            out |= _headline_countries(sentences[key], name) | _described_countries(sentences[key], name)
    return out


def from_country(deals: Iterable[dict], code: str) -> list[dict]:
    """The deals with at least one investor, lender or buyer from the given country."""
    return [d for d in deals if code in deal_investor_countries(d)]


def money_parties(deal: dict) -> list[str]:
    from src.engines import investors
    return [name for name, role in investors.parties(deal) if role in _MONEY_ROLES]


_AMOUNT_WORDS = {"mn", "m", "bn", "k", "million", "billion", "thousand"}
_NOT_PARTIES = {"interim dividend", "asset sales", "brigade", "commercial bank", "reps", "gov t", "washington"}


def looks_like_party(name: str) -> bool:
    """False for fragments the extractor lifted out of a sentence ("Mn", "000", "Interim Dividend", a whole clause):
    they are not investors, so they stay out of the owner's review list rather than waiting for a country."""
    key = name_key(name)
    words = key.split()
    if not words or len(words) > 6 or len(key) < 2:
        return False
    if all(w in _AMOUNT_WORDS or w.isdigit() for w in words) or key in _NOT_PARTIES:
        return False
    return not re.match(r"(?:sale|stock exchange|purchase) of\b|stock exchange\b", key)


def unplaced_investors(deals: Iterable[dict], limit: int = 100) -> list[dict]:
    """Investors with no known home country, most frequent first, with a sample headline: the owner's review list."""
    from src.engines import investors
    counts: dict[str, dict] = {}
    for d in deals:
        for name in money_parties(d):
            key = name_key(name)
            if not key or key in _homes or not looks_like_party(name):
                continue
            entry = investors.registry_entry(name)
            if entry and (entry.kind == "multilateral" or entry.name in _INTERNATIONAL or _hq_country(entry.hq)):
                continue
            if _hq_country(_company_home(name)):
                continue
            if deal_investor_countries({**d, "buyer": name, "investors": [], "deal_type": "equity_funding"}):
                continue                                # the headline already places this party
            row = counts.setdefault(key, {"name_key": key, "name": name, "deals": 0, "example": d.get("headline")})
            row["deals"] += 1
    return sorted(counts.values(), key=lambda r: (-r["deals"], r["name"].lower()))[:limit]


# ── Reading source articles (weekly job) ─────────────────────────────────────



def article_sentences(html: str, party: str) -> list[str]:
    """The sentences of an article page that mention the party."""
    from src.company_live import _Page
    page = _Page("https://example.invalid/")
    try:
        page.feed(html[:2_000_000])
    except Exception:                               # noqa: BLE001 - a malformed page yields nothing
        return []
    text = re.sub(r"\s+", " ", page.text())
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if party in s][:12]


def home_from_article(html: str, party: str) -> Optional[tuple[str, str]]:
    """(country, sentence) when the article describes the party's home unambiguously, else None."""
    found: dict[str, str] = {}
    for sentence in article_sentences(html, party):
        for code in _described_countries(sentence, party) | _headline_countries(sentence, party):
            found.setdefault(code, sentence)
    if len(found) != 1:                             # nothing, or conflicting descriptions: leave it to the owner
        return None
    code, sentence = next(iter(found.items()))
    return code, sentence[:400]


def read_articles(deals: Iterable[dict], fetch, record, max_fetches: int = 200) -> dict:
    """For investors with no known home, read their deals' source articles (fetch(url) -> the page's HTML or text, or
    None; the caller resolves news links) and record unambiguous descriptions with record(...)."""
    fetched = recorded = 0
    done: set[str] = set()
    for d in deals:
        parties = [n for n in money_parties(d) if name_key(n) not in _homes and name_key(n) not in done]
        parties = [n for n in parties if not deal_investor_countries({**d, "buyer": n, "investors": [],
                                                                      "deal_type": "equity_funding"})]
        if not parties:
            continue
        for src in (d.get("sources") or [])[:3]:
            url = (src or {}).get("url") or ""
            if not url.startswith("http"):
                continue
            if fetched >= max_fetches:
                return {"fetched": fetched, "recorded": recorded, "stopped": "fetch limit"}
            html = fetch(url)
            fetched += 1
            if not html:
                continue
            for party in list(parties):
                hit = home_from_article(html, party)
                if hit:
                    record(name_key(party), party, hit[0], hit[1], url)
                    recorded += 1
                    done.add(name_key(party))
                    parties.remove(party)
            if not parties:
                break
    return {"fetched": fetched, "recorded": recorded}
