"""
Last checks on an extracted deal, from an audit of the records collected in late November 2026. Applied when a
deal is extracted and again to stored records on every ingestion run (deals.reclassify), so a fix here also
cleans what is already stored. Reviewed records are never changed.

review(deal) returns None (nothing to change), {"excluded": reason}, or the corrected fields.
"""
from __future__ import annotations

import re
from typing import Optional

_PROPER = r"[A-Z][\w&'’.-]*(?:\s+(?:[A-Z][\w&'’.-]*|of|de|du|&))*"

# ── Not transactions ─────────────────────────────────────────────────────────

_SOCIAL = re.compile(
    r"(?i)\b(?:girls?|boys|women['’]?s\s+(?:sport|football|team|league)|volleyball|basketball|netball|rugby|athletics|"
    r"journalists|traditional\s+ruler|member\s+associations|scholarships?|bursar(?:y|ies)|orphans?|"
    r"orphanages?|widows)\b")
_GUIDE = re.compile(r"(?i)\b(?:a\s+\d{4}\s+guide|guide\s+to|(?<!\w)guide$|explainer|checklist|what\s+to\s+know|"
                    r"how\s+to\s+(?:buy|sell|invest|acquire|raise))\b|\bguide\b(?=.*\b(?:risk|closing|price)\b)")
_CUMULATIVE = re.compile(
    r"(?i)\bover\s+(?:the\s+)?(?:past\s+|last\s+)?\d+\s+years\b|"
    r"(?<!list\s)(?<!ipo\s)\bin\s+(?:the\s+)?(?:past\s+|last\s+)?(?:\d+|two|three|four|five|six|seven|eight|nine|ten)\s+years"
    r"(?:\s+of\s+\w+)?\s*(?:[—–,-]|$|\bsays\b)|"
    r"\bhas\s+(?:injected|poured|invested)\s+(?:more\s+than|over|about|nearly)?\b|"
    r"\bsince\s+(?:inception|its\s+founding|its\s+launch)\b|\bso\s+far\s+this\s+year\b|\bto\s+date\b")
# A site's category or tag page ("Vote buying Archives", "Tag: Dangote", "Category Archives: Banking") is a listing,
# never an article, so no transaction can be read from it.
_ARCHIVE_PAGE = re.compile(r"(?i)^\s*(?:category|tag|author)\s*(?:archives?)?\s*:|\barchives?\s*$|^\s*archives?\s*[:\-|]")
# A lecture, a sports recruitment or a student-loan payout reuses deal words ("acquisition", "snap up", "disburses")
# without any company changing hands or being funded.
_LECTURE = re.compile(r"(?i)\b(?:inaugural|convocation|public|keynote|valedictory)\s+lecture\b")
_SPORTS_RECRUIT = re.compile(r"(?i)\b(?:univers\w+|college)\b.{0,40}\b(?:snaps?\s+up|signs?|signed|lands?|commits?|recruits?)\b"
                             r".{0,40}\b(?:forward|striker|midfielder|goalkeeper|guard|sprinter|athlete|player|hurdler|jumper|"
                             r"thrower|[A-Z][a-z]+,\s+[A-Z][a-z]+)\b|\b(?:snaps?\s+up|signs?)\s+[A-Z][a-z]+,\s+[A-Z][a-z]+\b")
_STUDENT_LOAN_PAYOUT = re.compile(r"(?i)\bnelfund\b.{0,60}\b(?:disburs\w+|releases?|pays?|remits?|receives?)\b|"
                                  r"\b(?:disburs\w+|releases?|pays?|remits?)\b.{0,60}\bstudent\s+loans?\b")
# Pension and gratuity payouts to retirees ("PenCom: 14,883 Police Retirees Get N2.8bn Enhanced Pensions") name an
# amount and a group of people, not a company being funded. A pension fund as an investor is left alone.
_PENSION_PAYOUT = re.compile(r"(?i)\b(?:retirees?|pensioners?)\b|\b(?:enhanced|monthly|minimum)\s+pensions?\b|"
                             r"\bgratuit(?:y|ies)\b|\bpension\s+arrears\b")
# Monthly sharing of federal revenue among federal, state and local governments ("FAAC: States get N3.81tn for
# infrastructure, security") is a government revenue allocation. No company raised, borrowed or bought anything.
_REVENUE_ALLOCATION = re.compile(r"(?i)\bfaac\b|\bfederation\s+account\b|\bstatutory\s+allocations?\b|"
                                 r"\b(?:monthly\s+)?(?:federal|revenue)\s+allocations?\b")
# A headline about the allocation that also names a financing act ("Acme Bank raises N50bn ... FAAC receipts") is left
# to the other checks. Investor and buyer fields are not consulted: the pipeline can attach an unrelated company from the
# article text (a brewer named as the "buyer" of a state's monthly FAAC allocation).
_FINANCING_WORDS = re.compile(r"(?i)\b(?:raises?|raised|acquires?|acquired|acquisition|bonds?|loans?|facility|"
                              r"borrow\w*|stake|equity|ipo|rights\s+issue|private\s+placement|buys?|bought|merger)\b")
# "Bancshares", "Bancorp" and "Bankshares" are naming conventions of US bank holding companies. A bank sharing a name
# with an African lender ("Fidelity Bank Completes the Acquisition of Affinity Bancshares, Inc.") is a US deal.
_US_BANK_HOLDING = re.compile(r"(?i)\b(?:bancshares|bancorp|bankshares)\b")
# A group of people or a public facility named as the "target" ("Fidelity Bank deepens investment in Staff", "invests in
# Gwira Banso Police Station renovation") is a staff programme or a community project, not a company being financed.
_PEOPLE_TARGET = re.compile(r"(?i)^(?:the\s+)?(?:(?:nigerian|african|local|young|home-?grown)\s+)?(?:talents?|players?|athletes?|footballers?|staff|employees|workers|teachers|lecturers|nurses|students|youths?|women|"
                            r"civil\s+servants|beneficiaries|households|residents|communities|veterans)$")
# A government taking a public facility over for another public body ("FG takes over Yariman Bakura Hospital for
# federal varsity") is a transfer between public bodies, not a sale or a financing.
_PUBLIC_TRANSFER = re.compile(r"(?i)^\s*(?:fg|federal\s+government|state\s+government|govt?|governor\s+\w+)\s+(?:takes?\s+over|hands?\s+over|"
                              r"transfers?|converts?|cedes?)\b.{0,80}\b(?:hospital|clinic|school|college|campus|stadium)\b.{0,60}"
                              r"\bfor\s+(?:the\s+)?(?:a\s+)?(?:federal|state)?\s*(?:varsity|universit\w+|polytechnic|college)\b")
# An executive's pay is a governance story, not a transaction ("MTN South Africa CEO receives R18 million pay package").
_US_WEALTH_BUYER = re.compile(r"(?i)\bunited\s+capital\b.{0,60}\b(?:RIA|advis(?:ory|ors?)|wealth|financial\s+(?:partners|advisors)|"
                              r"practice|shopping\s+center|resort|new\s+jersey|\bNJ\b|miami|texas|virginia|us-based|flexscore|claris)\b")
_EXEC_PAY = re.compile(r"(?i)\b(?:ceo|chief\s+executive|managing\s+director|chairman|executives?|directors?)\b.{0,50}\b(?:pay\s+package|"
                       r"remuneration|salary|salaries|bonus(?:es)?|compensation|earns?|paid)\b|"
                       r"\b(?:pay\s+package|remuneration)\b.{0,40}\b(?:ceo|chief\s+executive|managing\s+director|chairman)\b")
_FACILITY_TARGET = re.compile(r"(?i)\b(?:police|fire|bus)\s+(?:station|post)\b|\bborehole\b|\bclassroom\s+block\b")
# A quoted statement with an attribution ("'One day, NPFL players will win CAF Awards' – Rangers CEO backs Nigerian talent")
# is an interview or a comment piece, and football league stories reuse "backs" for support, not funding.
_QUOTED_STATEMENT = re.compile(r"^\s*['\u2018\u201c\"].{12,}['\u2019\u201d\"]\s*[\u2013\u2014-]\s*\S")
_FOOTBALL_STORY = re.compile(r"(?i)\b(?:NPFL|CAF\s+awards?|AFCON|premier\s+league|la\s+liga|champions\s+league|"
                             r"super\s+eagles|super\s+falcons)\b")
_INVESTITURE = re.compile(r"(?i)\binvesti(?:t|r|e|ture)\b.{0,90}\bchef\b|\bchef\s+(?:central|supérieur|de\s+canton|"
                          r"traditionnel|coutumier)\b")
# "CIS invests Sanwo-Olu as Fellow": to invest a person is to confer an honour or office on them, not to fund a
# company. The honour or office must follow, and no money figure may sit between the verb and it, so
# "Fund invests $5m in X as lead investor" is untouched.
HONOUR_INVESTITURE = re.compile(
    r"(?i)\binvest(?:s|ed|ing)\b(?![^.;:]{0,80}?(?:US\$|\$|€|£|₦|USD|EUR|NGN)\s?\d)[^.;:]{0,100}?"
    r"\bas\s+(?:an?\s+|the\s+)?(?:honou?rary\s+|distinguished\s+|life\s+)?"
    r"(?:fellows?|patron|chancellor|ambassador|chief(?!\s+(?:backer|investor|financier|sponsor|shareholder|funder|lender|partner))|knight|member\s+of\s+the\s+(?:institute|order))\b"
    r"|\binvestiture\s+(?:ceremony|of)\b")
# "Tinubu takes personal interest in Ajaokuta Steel revival": an official's attention to a company, with no
# transaction, amount or counterparty.
_OFFICIAL_INTEREST = re.compile(
    r"(?i)\b(?:takes?|taking|took|shows?|showing|has|have|expresse[sd]?)\s+(?:a\s+)?(?:personal|keen|close|special|great)\s+"
    r"interest\s+in\b")
# A court awarding a bank money against its debtors is debt recovery, not a financing the bank received ("Keystone Bank
# secures N19.9bn judgement against five debtors"). Advice to borrowers is not a loan either ("Lagos SMEs urged to secure
# structured financing ahead of the festive rush").
_COURT_JUDGEMENT = re.compile(r"(?i)\bjudg(?:e)?ments?\b\s+(?:against|over)\b|\bjudg(?:e)?ments?\b.{0,30}\bagainst\b")
_ADVICE_TO_BORROW = re.compile(r"(?i)\b(?:urged|urges|advised|advises|encouraged|encourages)\s+(?:to|businesses\s+to|smes\s+to)\s+"
                               r"(?:secure|access|seek|obtain|borrow|raise|get|take)\b")
# Bonds issued under Nigeria's power sector arrears programme ("NBET raises N501bn in first tranche of N4trn power sector
# bond"): the issue is made to generation companies in settlement of what they are owed, so it refinances sector debt and
# finances no asset. Read from the issuer's own reporting; the headline names NBET and a bond.
_ARREARS_BOND = re.compile(r"(?i)\bnbet\b[^.;]{0,80}\bbonds?\b|\bbonds?\b[^.;]{0,80}\bnbet\b|"
                           r"\bnigeria\s+bulk\s+electricity\b[^.;]{0,80}\bbonds?\b|\bpower\s+sector\s+debt\s+(?:reduction|clearance)\b")
# "Acumen raises $250m for solar energy in sub-Saharan Africa": money raised for a theme across a region, with no
# round wording and no named investor, is a pool to be deployed (a fund or initiative), not an equity round into a company.
_POOLED_RAISE = re.compile(r"(?i)\braises?\s+(?:[$€£]|US\$)\s?[\d.,]+\s?(?:m|mn|million|b|bn|billion)\s+for\s+(?:[\w-]+\s+){1,4}"
                           r"(?:in|across)\s+(?:sub-saharan\s+africa|(?:west|east|southern|north|central)\s+africa|africa)\b")
_ROUND_WORDS = re.compile(r"(?i)\b(?:seed|pre-?seed|series\s+[a-z]|round|equity|stake|valuation|ipo|listing)\b")
_HEDGE = re.compile(r"(?i)\b(?:hedge|hedging|currency\s+swap|cross[- ]currency\s+swap|interest[- ]rate\s+swap)\b")
_COMMENTARY = re.compile(r"(?i)\b(?:claims?|alleges?|accuses?|slams?|denies|blasts)\b.{0,60}['‘’\"“”]|"
                         r"\bmust\s+be\s+judged\b|\bshould\s+be\s+judged\b|\bop-?ed\b|\bopinion\s*:")
_ROUNDUP = re.compile(r"(?i)\bas\s+(?:africa|african\s+startups?)(?:,|\s+and)\s+(?:the\s+)?(?:mid-?east|middle\s+east|"
                      r"mena|gulf)\s+raise\b")
_ASSET_SPEND = re.compile(r"(?i)\b(?:airport|seaport|port|stadium|hospital|refinery|mine|plant|factory|unit|"
                          r"facility|road|bridge|railway|terminal|campus|headquarters)$")
_GENERIC_TARGET = re.compile(r"(?i)^(?:one\s+of\s+)?(?:(?:\w+['’]s)\s+)?(?:biggest|largest|leading|top|oldest|"
                             r"popular|famous)\b|^(?:\w+\s+)?smes?$|^(?:\w+\s+)?sme\s+platform$")
_PROSE_WORDS = {"just", "those", "these", "this", "that", "they", "we", "you", "it", "who", "what", "which"}
_DEMONYM_PLURAL = re.compile(r"^(?:Kenyans|Nigerians|Ghanaians|South\s+Africans|Egyptians|Moroccans|Ugandans|"
                             r"Tanzanians|Rwandans|Ethiopians|Zambians|Zimbabweans|Senegalese|Ivorians|Africans|"
                             r"Investors|Shareholders|Locals|Citizens)$")
_GENERIC_BUYER = re.compile(r"(?i)^(?:(?:top|leading|unnamed|undisclosed|local|foreign|an?)\s+)?"
                            r"(?:(?:african|tanzanian|kenyan|nigerian|ghanaian|egyptian|moroccan|south\s+african|"
                            r"ugandan|ethiopian|chinese|indian|gulf|emirati|saudi|us|uk|european|american|british)\s+)?"
                            r"(?:africa\s+)?(?:billionaire|tycoon|businessman|businesswoman|investor|investors|firm|"
                            r"company|fund\s+manager|buyer|consortium|group|bidder)$")

# ── Corrections ───────────────────────────────────────────────────────────────

_ADVERB_TAIL = re.compile(r"\s+(?:Reportedly|Officially|Formally|Quietly|Finally|Now|Also)$")
_VERB_TAIL = re.compile(r"\s+(?:And|To)\s+(?:Expand|Grow|Boost|Strengthen|Enter|Launch|Scale|Build|Deepen|Accelerate|"
                        r"Drive|Support)\b.*$")
# A company being paid what it is owed ("Globeleq receives CFA28 billion in payments from Socadel"): a receivable
# settled under a supply contract, not funding.
_PAYMENT_RECEIPT = re.compile(r"(?i)\b(?:receives?|received|gets?|collects?)\b[^.;]{0,40}\bpayments?\b[^.;]{0,30}\bfrom\b|"
                              r"\bunpaid\s+(?:bills?|invoices?|arrears)\b|\b(?:arrears|outstanding\s+(?:bills?|invoices?))\b")
# A fund being closed is a fund raise, not an equity round into a company ("Saviu secures $43.6 million fund").
_FUND_CLOSE = re.compile(r"(?i)\b(?:secures?|closes?|raises?|completes?|announces?)\s+(?:a\s+|an\s+|its\s+)?"
                         r"(?:[$€£₦]|US\$|KSh|R)?\s?[\d.,]+\s?(?:million|billion|mn|bn|m|b)?\s+"
                         r"(?:(?:final|first|second|third|debut|maiden|new)\s+)?(?:(?!(?:from|by|with|to|for|in|of)\b)[\w-]+\s+){0,2}fund\b|"
                         r"\bfund\s+(?:raises?|secures?|closes?|reaches|completes?)\s+(?:over\s+|more\s+than\s+|about\s+)?"
                         r"(?:[$€£₦]|US\$)\s?[\d.,]+")
# "First Circle Capital: Austrian Investor Raises $26 Million": the name before the colon is the company, and the
# description after it ("Austrian Investor") is what it is, not a second company.
_NAME_COLON_DESCRIBED = re.compile(
    r"^(?P<n>[A-Z][\w&'’.-]*(?:\s+[A-Z][\w&'’.-]*){0,3}):\s+(?:An?\s+)?(?P<d>(?:[A-Z][\w-]*\s+){0,2}"
    r"(?:Investor|Investors|Firm|Manager|Lender|Venture\s+Firm|Fund\s+Manager))\s+(?:Raises?|Secures?|Closes?|Launches?)\b")
_BANK_FINANCING = re.compile(r"(?i)\b(?:financing|facility|loan|credit\s+line|syndicated)\b")
_FROM_BANK = re.compile(r"(?i)\bfrom\s+[^,;]{0,40}\b(?:bank|banque|nbe|cib|afreximbank|ecobank|stanbic|absa|"
                        r"standard\s+chartered|ifc|afdb|ebrd|eib|bii|fmo|proparco|dfc)\b")
_IPO = re.compile(r"(?i)\blève\b.{0,50}\ben\s+bourse\b|\braises?\b.{0,50}\b(?:on\s+the\s+(?:\w+\s+)?(?:stock\s+)?exchange|"
                  r"in\s+(?:its\s+|an?\s+)?(?:ipo|initial\s+public\s+offering|listing))\b|\bipo\s+raises?\b")
_PLANNED = re.compile(r"(?i)\b(?:plans?|seeks?|aims?|targets?|looks?|hopes?|wants?|intends?)\s+to\s+raise\b|"
                      r"\bto\s+raise\b.{0,60}\b(?:in|by)\s+20\d\d\b")
_STAKE_IN = re.compile(r"\bstake\s+in\s+(?P<t>[A-Z][\w'’&-]*(?:\s+(?:[A-Z][\w'’&-]*|refinery|bank|plc))*)")
_LENDER_NAME = re.compile(r"(?i)(?:bank|banque)\b|\b(?:fund|fonds|afreximbank|ifc|afdb|ebrd|eib|bii|fmo|proparco|dfc|nbe|cib|"
                          r"ecobank|stanbic|absa|nedbank|kcb|exim|development\s+finance|investment\s+corporation)\b|"
                          r"\b(?:hungary|china|india|japan|korea|saudi|kuwait|abu\s+dhabi|qatar|uae|france|germany)\b")
_VERB_AFTER_SUBJECT = re.compile(r"\s+(?:raises?|secures?|lands?|closes?|bags?|gets?|doubles?|extends?|obtains?|"
                                 r"announces?)\b")


_NOT_A_NAME = re.compile(r"(?i)^(?:just|this|that|now|also|has|have|is)\b|\b(?:raised?|raises|secures?|secured|lands?|"
                         r"landed|closes?|closed|gets?|got|bags?|bagged|usd|million|billion)\b")


# ── Asset deals ───────────────────────────────────────────────────────────────
# A stake in a licence, block, field, mine, project or spectrum is a transaction between companies even though the
# thing changing hands is not a company ("QatarEnergy to acquire 25% stake in Namibia's PEL82").
# "OMLs 86, 88" and "OML 86 and 88" are a plural reference to two licences.
_LICENCE_CODE = re.compile(r"\b(?:(?:Offshore|Onshore|Deepwater)\s+)?(?:Block\s+[A-Z0-9][\w/.-]*|(?:PEL|OPL|OML|PPL|PML|EL|ML|PL|KON|CI|"
                           r"WAB|SL|OPIC)s?\s?-?\s?\d+[A-Z]?(?:/\d+[A-Z]?)?(?:(?:\s*,\s*|\s+and\s+|\s*&\s*)\d+[A-Z]?)*)")
_PROJECT_ASSET = re.compile(r"(?P<n>(?:[A-Z][\w'’-]*\s+){1,4}?(?:(?:Rare\s+Earths?|Gold|Lithium|Copper|Graphite|Uranium|Nickel|"
                            r"Manganese|Iron\s+Ore|Phosphate|Oil|Gas|Solar|Wind|Hydro)\s+)?"
                            r"(?i:project|mine|field|fields|deposit|prospect|concession|licen[cs]e|permit|tenement))\b"
                            r"(?!\s+(?:manage\w*|financ\w*|develop\w*|consult\w*|engineer\w*|logistics|firm|company|group|services|"
                            r"delivery|controls?))")
# A power plant named by its capacity ("54MW Bangweulu solar PV power plant"): the whole phrase is the asset, read from the
# headline because the party extractor stops at the first lowercase word and leaves "54MW Bangweulu".
_CAPACITY_TARGET = re.compile(r"^\d[\d,.]*\s?(?:MWp?|GW|kW)\b", re.I)
_CAPACITY_ASSET = re.compile(
    r"(?P<n>\d[\d,.]*\s?(?:MWp?|GW|kW)\s+(?:[A-Za-z'’-]+\s+){0,4}?"
    r"(?:(?:PV|power|plants?|projects?|farms?|parks?|stations?|systems?|facilit(?:y|ies)|expansion)\b\s?)+)", re.I)
_LEAD_VERB = re.compile(r"^(?:(?:to|will)\s+)?(?:Acquires?|Buys?|Sells?|Takes?|Completes?|Agrees?|Farms?|Enters?|Signs?|Enhanc\w+|"
                        r"Accelerat\w+|Advanc\w+|Boost\w*|Develop\w*|Expand\w*|Fund\w*)\s+", re.I)
_SPECTRUM = re.compile(r"(?i)\b(?P<n>\d+\s?MHz\s+of\s+(?:5G\s+|4G\s+)?spectrum|(?:5G|4G|LTE)\s+spectrum|spectrum\s+licen[cs]e)\b")
_ASSET_TYPES = (("licence", _LICENCE_CODE), ("spectrum", _SPECTRUM))
_ADJECTIVES = re.compile(r"^(?:(?:Highly\s+)?Prospective|Advanced|High-Grade|Flagship|Giant|Major|Key|Prolific|World-Class|Tier-One|Tier\s+1)\s+", re.I)
_SELLER_SUBJECT = re.compile(r"^(?P<s>[A-Z][\w&'’.-]*(?:\s+[A-Z][\w&'’.-]*){0,3})\s+(?:sells|divests|offloads|exits|"
                             r"farms\s+out|agrees\s+to\s+sell|to\s+sell|completes\s+sale\s+of)\b")
_BUYER_TO = re.compile(r"\bto\s+(?:[A-Z][\w'’]*['’]s\s+)?(?P<b>[A-Z][\w&'’.-]*(?:\s+[A-Z][\w&'’.-]*){0,2})\s*$")


def asset_deal(deal: dict) -> Optional[dict]:
    """The asset changing hands in an acquisition, sale or stake deal: {"asset_type", "asset"}, or None. Used to
    keep such deals although their target is not a company, provided a company is buying or selling."""
    if deal.get("deal_type") not in ("acquisition", "merger", "exit", "equity_funding"):
        return None
    h = str(deal.get("headline") or "")
    for kind, rx in _ASSET_TYPES:
        if (m := rx.search(h)):
            return {"asset_type": kind, "asset": (m.groupdict().get("n") or m.group(0)).strip()}
    target = deal.get("target").strip() if isinstance(deal.get("target"), str) else ""
    buyer = deal.get("buyer").strip() if isinstance(deal.get("buyer"), str) else ""
    if buyer and target.lower().startswith(buyer.lower() + " "):
        target = target[len(buyer):].strip()        # a size-only asset already named after its owner stays an asset
    if target and _CAPACITY_TARGET.match(target) and (m := _CAPACITY_ASSET.search(h)):
        from src.data.africa_countries import COUNTRIES
        name = re.sub(r"\s+", " ", m.group("n")).strip()
        for c in sorted(COUNTRIES, key=lambda c: -len(c.name)):          # the record's country field already says where
            name = re.sub(rf"(?i)\b{re.escape(c.name)}\b\s*", "", name)
        name = name.strip()
        if name.lower().endswith(" pv"):
            name += " project"                                           # "185MW Solar PV" names a technology, not an asset
        if len(name.split()) >= 2:
            return {"asset_type": "project", "asset": name}
    if (m := _PROJECT_ASSET.search(h)):
        name = _ADJECTIVES.sub("", _LEAD_VERB.sub("", m.group("n").strip()))
        name = re.sub(r"^[\w-]+['’]s\s+", "", name)               # "DRC's Manono West project"
        name = re.sub(r"\b(project|mine|field|fields|deposit|prospect|concession|licen[cs]e|permit|tenement)$",
                      lambda k: k.group(1).title(), name)
        kind = re.search(r"(?i)(project|mine|field|deposit|prospect|concession|licen[cs]e|permit|tenement)s?$", name)
        if re.search(r"\b(?:For|From|By|With|To|Via|Amid)\b", name):
            return None                                           # "BII For Carbon Removal Project": a clause, not a name
        if len(name.split()) >= 2:
            return {"asset_type": (kind.group(1).lower() if kind else "project").replace("license", "licence"),
                    "asset": name}
    return None


def asset_fix(deal: dict) -> Optional[dict]:
    """For an asset deal: the asset as the target, and the seller or buyer the headline names."""
    a = asset_deal(deal)
    if not a:
        return None
    h = str(deal.get("headline") or "")
    from src.engines.deals import fix_target          # a subject cut at "&" leaves "Gas Acquires Liberia Deepwater Prospect"
    name, drop = fix_target(a["asset"])
    if drop or not name:
        return None
    fix: dict = {**a, "asset": name, "target": name}
    if (m := _SELLER_SUBJECT.match(h)) and not deal.get("seller"):
        fix["seller"] = m.group("s")
        if deal.get("buyer") == m.group("s"):
            fix["buyer"] = None
        if not deal.get("buyer") and (b := _BUYER_TO.search(h)):
            fix["buyer"] = b.group("b")
    parties = [fix.get("buyer", deal.get("buyer")), fix.get("seller", deal.get("seller")), *(deal.get("investors") or [])]
    if not any(isinstance(p, str) and p.strip() for p in parties):
        return None                              # nobody named on either side: not a usable deal record
    return fix


def _excluded(reason: str) -> dict:
    return {"excluded": f"reviewed: {reason}"}


# What a confirmation flag (deal_confirm) proves once its quoted sentence is stored: the record is not new financing of
# an asset. Only a flag that carries its sentence counts, and the sentence must have given the stored amount.
_EXCLUDING_FLAGS = {
    "refinancing_arrears": "refinancing of arrears or existing debts, not new financing of an asset",
    "pooled_capital_total": "a total of pooled capital across vehicles, not one financing",
    "ceiling_not_commitment": "a ceiling per party, not a committed total",
}


def _names_african_country(text: str) -> bool:
    from src.data.africa_countries import countries_in_text
    return bool(countries_in_text(text))


def review(deal: dict) -> Optional[dict]:
    """Corrections or an exclusion for one deal; None when it stands. Reviewed records are left alone."""
    if deal.get("reviewed_on"):
        return None
    h = str(deal.get("headline") or "")
    dtype = deal.get("deal_type")
    target = deal.get("target") if isinstance(deal.get("target"), str) else None
    buyer = deal.get("buyer") if isinstance(deal.get("buyer"), str) else None

    # Not transactions.
    if _ARCHIVE_PAGE.search(h):
        return _excluded("a site archive or tag page, not an article")
    if _LECTURE.search(h):
        return _excluded("a lecture, not a transaction")
    if _SPORTS_RECRUIT.search(h):
        return _excluded("a sports recruitment, not a transaction")
    if _STUDENT_LOAN_PAYOUT.search(h):
        return _excluded("a student-loan payout, not a company financing")
    if _PENSION_PAYOUT.search(h):
        return _excluded("a pension or gratuity payout to retirees, not a company financing")
    if _REVENUE_ALLOCATION.search(h) and not _FINANCING_WORDS.search(h):
        return _excluded("a government revenue allocation to states, not a company financing")
    if (_US_BANK_HOLDING.search(h) or (target and _US_BANK_HOLDING.search(target))) and not _names_african_country(h):
        return _excluded("a US bank holding company deal, not an African transaction")
    if _QUOTED_STATEMENT.search(h):
        return _excluded("a quoted statement or interview, not a transaction")
    if _FOOTBALL_STORY.search(h) and dtype in ("equity_funding", "acquisition", "debt_financing") \
            and not deal.get("investors") and deal.get("amount_usd") is None:
        return _excluded("a football story with no amount or named investor, not a company financing")
    if target and _PEOPLE_TARGET.search(target.strip()):
        return _excluded("a group of people, not a company")
    if target and _FACILITY_TARGET.search(target):
        return _excluded("a community facility project, not a company financing")
    if dtype in ("acquisition", "merger") and _PUBLIC_TRANSFER.search(h):
        return _excluded("a government handing a public facility to another public body, not a transaction")
    if dtype in ("acquisition", "merger") and _US_WEALTH_BUYER.search(h):
        return _excluded("a United States wealth manager's purchase, not Nigeria's United Capital Plc and not an African deal")
    if _EXEC_PAY.search(h) and dtype in ("equity_funding", "acquisition", "debt_financing") and not deal.get("investors") \
            and not deal.get("buyer"):
        return _excluded("executive pay, not a company transaction")
    if _INVESTITURE.search(h):
        return _excluded("an enthronement (investir un chef), not an investment")
    if HONOUR_INVESTITURE.search(h):
        return _excluded("an honour conferred on a person (investiture), not an investment")
    if _GUIDE.search(h):
        return _excluded("an explainer or guide, not a transaction")
    if _COMMENTARY.search(h):
        return _excluded("commentary, not a transaction")
    if _ROUNDUP.search(h):
        return _excluded("a funding roundup, not one transaction")
    if dtype == "investment_opportunity":
        return None                              # solicitations follow their own rules
    for f in ((deal.get("confirmation") or {}).get("flags") or []):
        if f.get("check") in _EXCLUDING_FLAGS and (f.get("quote") or "").strip():
            return _excluded(_EXCLUDING_FLAGS[f["check"]])
    if _ARREARS_BOND.search(h) and dtype in ("debt_financing", "fund_raise", None):
        return _excluded("a bond that settles sector arrears, refinancing and not new financing of an asset")
    if _COURT_JUDGEMENT.search(h) and dtype in ("debt_financing", "equity_funding", "fund_raise", None):
        return _excluded("a court judgement or debt recovery, not a financing")
    if _ADVICE_TO_BORROW.search(h) and not deal.get("investors") and not deal.get("buyer") \
            and dtype in ("debt_financing", "equity_funding", "fund_raise", None):
        return _excluded("advice to borrowers, not a completed financing")
    if _SOCIAL.search(h) or (re.search(r"(?i)\bstadium\b", h) and dtype != "debt_financing"):
        return _excluded("social spending or sponsorship, not a transaction")
    if _CUMULATIVE.search(h):
        return _excluded("a cumulative total over years, not one transaction")
    if _HEDGE.search(h):
        return _excluded("a currency or rate hedge, not funding")
    if _OFFICIAL_INTEREST.search(h) and not deal.get("amount_usd") and not (deal.get("investors") or []):
        return _excluded("an official's interest in a company, not a transaction")
    if _PAYMENT_RECEIPT.search(h) and dtype in ("equity_funding", "debt_financing", "fund_raise", None):
        return _excluded("payment under a commercial contract, not a funding transaction")
    for name in (target, buyer):
        if name and name.strip().lower() in _PROSE_WORDS:
            return _excluded("a sentence, not a named party")
    from src.engines import deals as dl
    # "Preserving Nigerian Stories Through Investment in Theatre": a name ending in a preposition is a headline
    # fragment, never a company.
    parties = [n for n in [target, buyer, *(deal.get("investors") or [])] if isinstance(n, str) and n.strip()]
    if any(n.split()[-1].lower() in dl._DANGLING_END for n in parties):
        return _excluded("a headline fragment, not a named party")
    # "Lagos Airport Gets N740bn Upgrade": money for a project, with nobody named as the funder.
    if dtype in ("equity_funding", "debt_financing") and not buyer and not (deal.get("investors") or []):
        m = re.search(r"(?i)\b(?:gets?|receives?|secures?|bags?|lands?|attracts?|nets?)\s+(?P<rest>\S.*)", h)
        if m:
            lead = dl._AMOUNT_LEAD.match(m.group("rest"))
            if lead and dl._PROJECT_WORD.match(m.group("rest")[lead.end():]):
                return _excluded("public project spending with no funder named, not a funding transaction")

    fix: dict = {}
    if (m := _NAME_COLON_DESCRIBED.match(h)) and target and target.strip().lower() == m.group("d").strip().lower():
        fix["target"] = target = m.group("n").strip()
        if dtype == "equity_funding":
            fix["deal_type"] = dtype = "fund_raise"       # an investor raising money is raising a fund
    if (af := asset_fix(deal)):
        fix.update(af)
        target = fix["target"]
        buyer = fix.get("buyer", buyer)
    # "Kenyans secure ... stake in Dangote refinery": the people are the buyers, the company the target.
    if target and _DEMONYM_PLURAL.match(target.strip()):
        m = _STAKE_IN.search(h)
        if not m:
            return _excluded("a group of people, not a named company")
        who = target.strip()
        fix["target"] = m.group("t")
        fix["buyer"] = (who[:-1] if who.endswith("s") and not who.endswith("ese") else who) + " investors"
        target = fix["target"]
    if target and _GENERIC_TARGET.search(target.strip()):
        m = re.search(re.escape(target) + r"\s+(?P<n>" + _PROPER + r")", h)
        if m and not _NOT_A_NAME.search(m.group("n")):
            fix["target"] = target = re.split(r"\s+(?:Acquired|Bought|Sold|Raises|Secures)\b", m.group("n"))[0]
        else:
            return _excluded("a description, not a named company")
    # A company named after its description ("back Kenyan beverage maker African Originals"), or the headline's
    # subject ("Aeon doubles pre-seed funding ... back Nigerian cyber defence startup").
    if target and target.lower().startswith("undisclosed "):
        desc = target[len("undisclosed "):]
        m = re.search(r"(?i:" + re.escape(desc) + r")\s+(?P<n>" + _PROPER + r")", h)
        named = m.group("n") if m and not _NOT_A_NAME.search(m.group("n")) else None
        if not named:
            s = re.match(r"^(?P<n>[A-Z][\w&'’.-]*(?:\s+[A-Z][\w&'’.-]*){0,2})" + _VERB_AFTER_SUBJECT.pattern, h)
            named = s.group("n") if s else None
        if named and not _NOT_A_NAME.search(named):
            fix["target"] = re.sub(r"\s+(?:with|for|in|to|as|on)$", "", named).strip()
            target = fix["target"]
    # "Biochar Carbon Removal By AirSmat": the company is after "by".
    if target and (m := re.search(re.escape(target) + r"\s+[Bb]y\s+(?P<n>[A-Z][\w&'’.-]*(?:\s+[A-Z][\w&'’.-]*){0,2})", h)):
        fix["target"] = m.group("n")
        target = fix["target"]
    if target and (cut := _VERB_TAIL.sub("", target)) != target:
        fix["target"] = target = cut
    # Words lost from the front of a name: "China–Africa Development Fund", "African Development Partners IV",
    # "Health Textiles Nigeria".
    for key, name in (("target", target), ("buyer", buyer)):
        if not name:
            continue
        m = re.search(r"(?P<p>[A-Z][\w]*)[–-]" + re.escape(name) + r"\b", h)
        if m:
            fix[key] = f"{m.group('p')}–{name}"
            continue
        m = re.search(r"\b(?P<p>Africa|African)\s+" + re.escape(name) + r"\b", h)
        if m and re.match(r"(?i)(?:development|capital|partners|infrastructure|investment|finance|fund|equity)", name):
            fix[key] = f"{m.group('p')} {name}"
            continue
        subj = re.match(r"^(?P<s>(?:[A-Z][\w&.-]*\s+){1,3})" + re.escape(name) + _VERB_AFTER_SUBJECT.pattern, h)
        if key == "target" and subj:
            from src.engines import deals as dl
            words = subj.group("s").split()
            # Only plain name words: no possessive, place, demonym or description ("Nigeria's", "Kenyan startup").
            plain = not any(dl._is_place(w) or dl._is_descriptor(w) or w.lower() in dl._DEMONYM_WORDS for w in words)
            # A name ending in its country ("Health Textiles Nigeria") keeps a leading sector word, though never a
            # nationality or a role ("Kenyan", "startup").
            national = dl._is_place(name.split()[-1]) and not any(
                w.lower() in dl._DEMONYM_WORDS or w.lower() in dl._ROLE_WORDS or dl._is_place(w) for w in words)
            if plain or national:
                fix[key] = f"{subj.group('s').strip()} {name}"
    if buyer:
        cleaned = _ADVERB_TAIL.sub("", buyer)
        if _GENERIC_BUYER.match(cleaned.strip()) and not cleaned.strip().endswith(" investors"):
            fix["buyer"] = None
            fix["buyer_description"] = cleaned.strip()
        elif cleaned != buyer:
            fix["buyer"] = cleaned
    # An IPO belongs to the market of the company listing ("Coris launches $105 million Ivorian bank IPO"), not to
    # the nationality of its owner ("Burkinabe tycoon").
    if fix.get("deal_type", dtype) == "ipo":
        from src.engines.deals import countries_in_text
        m = re.search(r"\b(?P<d>[A-Z][\w’']+(?:\s+[A-Z][\w’']+)?)\s+(?:[a-z]+\s+){0,2}(?:IPO|listing|flotation)\b", h)
        found = [c.iso2 for c in countries_in_text(m.group("d"))] if m else []
        if len(found) == 1 and found[0] != deal.get("country"):
            fix["country"] = found[0]
            fix["countries"] = list(dict.fromkeys([found[0], *(deal.get("countries") or [])]))
    # Deal types.
    if _IPO.search(h) and dtype in ("equity_funding", "fund_raise"):
        fix["deal_type"] = "ipo"
    elif dtype == "debt_financing" and dl._IPO_WORDS.search(h) and not dl._DEBT_WORDS.search(h) \
            and not dl._PRE_IPO.search(h) and not dl._IPO_PLANNED.search(h):
        fix["deal_type"] = "ipo"                          # a bank listing its shares "raises", but it is not borrowing
    elif dtype == "equity_funding" and _FUND_CLOSE.search(h):
        fix["deal_type"] = "fund_raise"
    elif dtype == "equity_funding" and _POOLED_RAISE.search(h) and not _ROUND_WORDS.search(h) \
            and not (deal.get("investors") or []) and not buyer:
        fix["deal_type"] = "fund_raise"                   # a pool raised for a theme and a region, not a company round
    elif dtype == "equity_funding" and _BANK_FINANCING.search(h) and (
            _FROM_BANK.search(h) or (buyer and _LENDER_NAME.search(buyer))):
        fix["deal_type"] = "debt_financing"
    # A national-currency amount names the market of a listing: where one story says "raises GHS1.65bn" (Ghana) and a stray market
    # came only from a company name shared with another country, the markets the titles and the currency support stay.
    titles = [h, *(str(x.get("title") or "") for x in deal.get("sources") or [] if isinstance(x, dict))]
    cur = next((c for c in (dl.currency_country(t) for t in titles) if c), None)
    have = list(deal.get("countries") or [])
    if cur and cur in have and len(have) > 1 and fix.get("deal_type", dtype) == "ipo":     # a listing belongs to one market
        named = {c.iso2 for t in titles for c in dl.countries_in_text(t)}
        keep = [c for c in have if c == cur or c in named]
        if keep != have:
            fix["countries"] = keep
            if deal.get("country") not in keep:
                fix["country"] = keep[0]
    if _PLANNED.search(h) and deal.get("stage") != "rumoured" and fix.get("deal_type", dtype) in (
            "equity_funding", "debt_financing", "fund_raise"):
        fix["stage"] = "rumoured"
        fix["stage_note"] = "a plan to raise, not a completed or agreed transaction"
    # A loan with no borrower named: "AfDB approves credit line for SMEs via BCI" names the bank it goes through;
    # otherwise only a lender is known ("Tinubu commits Nigeria to World Bank loan") and it is not a company deal.
    if dtype == "debt_financing" and not fix.get("target", target):
        via = re.search(r"\bvia\s+(?P<n>[A-Z][\w&'’.-]*(?:\s+[A-Z][\w&'’.-]*){0,3})", h)
        if via:
            fix["target"] = via.group("n")
        elif not (buyer and _LENDER_NAME.search(buyer)):
            return _excluded("a loan with no named borrower or lender")
    # Sector from the company, not from its lender: "Horizon Egypt secures financing from NBE" is not banking.
    from src.engines import deals as dl
    name = fix.get("target", target)
    if deal.get("sector") == "banking" and _FROM_BANK.search(h) and not (name and _LENDER_NAME.search(name)):
        fix["sector"] = dl.classify_sector(_FROM_BANK.sub(" ", h))
    # Spending on an asset by its owner, with no investor: capital expenditure, not a deal.
    final_target = fix.get("target", target)
    has_party = fix.get("buyer", buyer) or fix.get("buyer_description") or deal.get("buyer_description") or deal.get("investors")
    if dtype == "equity_funding" and final_target and _ASSET_SPEND.search(final_target.strip()) and not has_party \
            and re.search(r"(?i)\b(?:investment|expansion)\b", h) \
            and not re.search(r"(?i)\b(?:financ\w*|loan|credit|lève|raises?|secures?|bonds?)\b", h):
        return _excluded("spending on an asset, not a transaction")
    # Investor names an earlier reader left unclean: a name run into the next clause ("Zedcrest Capital\u2014also") is
    # cut at the dash; a fragment ("Development"), a name another entry extends ("QED" beside "QED Investors") and
    # an investor whose only evidence is a loan or grant sentence read by the model are dropped.
    # A buyer that is only a nationality or an amount word ("Dutch" from "Dutch lender", "Million" from "$40 Million") names nobody.
    b = deal.get("buyer")
    if isinstance(b, str) and _NOT_AN_INVESTOR.match(b.strip()):
        fix["buyer"] = None
    # No country on a deal whose target is a company with a known home ("MTN's fintech business"): the home country.
    if "country" in deal and not deal.get("country") and not fix.get("country") and target:
        from src.engines import investor_origin as _io
        home = _io._hq_country(_io._company_home(target))
        if home:
            fix["country"] = home
    names = deal.get("investors")
    if isinstance(names, list) and names:
        fixed = _clean_investor_names(names, deal.get("investor_evidence"), fix.get("target", target), dtype)
        if fixed != names:
            fix["investors"] = fixed
            if isinstance(deal.get("lead_investors"), list):
                leads = [n for n in deal["lead_investors"] if n in fixed]
                if leads != deal["lead_investors"]:
                    fix["lead_investors"] = leads
    return fix or None


_FRAGMENTS = {"development", "capital", "ventures", "fund", "funds", "bank", "partners", "investors", "group",
              "holdings", "management", "finance", "investment", "investments"}


_NOT_AN_INVESTOR = re.compile(r"(?i)^(?:jointly|together|alongside|also|others?|existing|new|small\s+share\s+of\s+\w+(?:\s+\w+)?|(?:pre-?)?seed|series\s+[a-z]|round|million|billion|trillion|dutch|german|french|british|swiss|danish|swedish|norwegian|finnish|chinese|american|european)$")
_DANGLING_TAIL = re.compile(r"(?i)\s+(?:the|and|of|with|for|to|a|an)$")
_COMPOUND = re.compile(r"\s(?:and|&)\s")


def _clean_investor_names(names: list, evidence, target: str = "", dtype: str = "") -> list:
    from src.engines import investors as _inv
    from src.engines.round_parties import DEBT_SENTENCE
    cleaned = [n.split("\u2014")[0].strip() for n in names if isinstance(n, str)]
    # An equity round's own company is not its investor (kept when it is the only name, and for loans, where the
    # target field itself is often the lender); a connective left on the end of a name ("Partech and") is cut off;
    # a stray word ("Jointly", "Small Share of Global", "Series A") is not a firm name.
    own = (target or "").strip().lower()
    cleaned = [_DANGLING_TAIL.sub("", n).strip() for n in cleaned if n and not _NOT_AN_INVESTOR.match(n)]
    cleaned = [n for n in cleaned if n and not _NOT_AN_INVESTOR.match(n)]
    if dtype == "equity_funding" and own and any(n.lower() != own for n in cleaned):
        cleaned = [n for n in cleaned if n.lower() != own]
    # The same firm under two spellings ("MaC VC", "MaC Venture Capital") is listed once, under its registry name.
    best: dict = {}
    for n in cleaned:
        key = _inv.canonical(n).lower()
        if key not in best or len(n) > len(best[key]):
            best[key] = n
    cleaned = list(best.values())
    # Several shorthand spellings of one joint name ("Beltone and Verod-Kepple") give way to the longest.
    pairs = [n for n in cleaned if _COMPOUND.search(n)]
    drop = {n for n in pairs if any(o != n and len(o) > len(n) and o.split()[0].lower() == n.split()[0].lower() for o in pairs)}
    cleaned = [n for n in cleaned if n not in drop]
    debt_only = set()
    for n in cleaned:
        ev = [e for e in (evidence or []) if isinstance(e, dict) and e.get("name") == n]
        if ev and all(e.get("method") == "model" and DEBT_SENTENCE.search(e.get("sentence") or "")
                      and not re.search(r"(?i)\bequity\b", e.get("sentence") or "") for e in ev):
            debt_only.add(n)
    cleaned = [n for n in dict.fromkeys(cleaned) if n and n.lower() not in _FRAGMENTS and n not in debt_only]
    return [n for n in cleaned
            if not any(o != n and o.lower().startswith(n.lower() + " ") for o in cleaned)]
