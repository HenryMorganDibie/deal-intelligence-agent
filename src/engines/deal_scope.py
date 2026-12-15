"""Headlines that read like a deal but are spending or an unnamed raise, not a transaction.

Kept deliberately narrow. Sovereign borrowing, development-bank loans for public projects and "plans to" intentions
are NOT removed here: the product records them (classified, stage announced) and its tests require it, even though
the evaluation labelling guidelines treat them as out of scope. That difference is a definition to decide, not an
extractor error to patch (see evaluation/README.md).

  * spending and corporate social responsibility: capex, programmes, donations, trees, literacy drives;
  * a raise by an unnamed firm.
"""
from __future__ import annotations

import re
from typing import Optional

# The object of the "investment" is a purpose, not a company: it ends the clause, or a connecting word follows it
# ("African Development Partners IV" is a fund, so a name word after "development" keeps the record).
_PURPOSE = (r"(?:development|literacy|empowerment|initiative|reforestation|trees|tree\s+planting|scholarships?|"
            r"education|awareness|campaign|livestock|sustainability|assembly|data\s?cent(?:re|er)s?|summit|mentorship|"
            r"relief)")
_SPENDING_OBJECT = re.compile(
    r"(?i)\b(?:invest\w*|commit\w*|pledg\w*|inject\w*|donat\w*)\b.{0,50}\b(?:in|into|to|for)\s+(?:\S+\s+){0,6}?"
    rf"{_PURPOSE}(?=\s*(?:[,;:.]|$)|\s+(?:to|and|as|for|across|in|with|by|at|on|of)\b)")
_PLANT_TREES = re.compile(r"(?i)\bto\s+plant\s+[\d,]+\s+trees\b")
_GOODWILL = re.compile(r"(?i)\binvestit\b.{0,40}\b(?:en\s+tant\s+que|comme)\b")

_UNNAMED_FIRM = re.compile(
    r"(?i)^(?:(?:undisclosed|unnamed)\s+|an?\s+)(?:[\w-]+\s+){0,2}(?:firm|company|startup|start-up|group|lender)$")


def exclusion(title: str, deal: dict) -> Optional[str]:
    """Why this extracted record is not a transaction, or None when it stays."""
    t = re.sub(r"\s+", " ", title or "")
    target = str(deal.get("target") or "").strip()
    if deal.get("deal_type") in ("equity_funding", "investment") and (
            _SPENDING_OBJECT.search(t) or _PLANT_TREES.search(t) or _GOODWILL.search(t)):
        return "spending, not a transaction"
    if deal.get("deal_type") in ("equity_funding", "debt_financing") and _UNNAMED_FIRM.match(target):
        return "unnamed company"
    return None
