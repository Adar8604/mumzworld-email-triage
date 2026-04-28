from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, List, Tuple

from .schemas import Intent, Urgency


INTENT_KEYWORDS: Dict[Intent, List[str]] = {
    Intent.delivery_delay: ["delivered", "delivery", "late", "not arrived", "still waiting", "where is my order", "shipped", "shipment", "tracking"],
    Intent.refund: ["refund", "money back", "chargeback", "reimburse"],
    Intent.cancel_order: ["cancel order", "cancel my order", "stop order"],
    Intent.damaged_item: ["damaged", "broken", "cracked", "leaking", "defective", "torn"],
    Intent.product_question: ["does this", "is this", "what size", "ingredient", "safe for", "recommend", "difference", "compare"],
    Intent.return_request: ["return", "exchange", "replace", "send back"],
    Intent.account_issue: ["login", "password", "account", "otp", "card", "payment failed"],
}

URGENCY_HIGH = ["urgent", "asap", "immediately", "today", "baby needs", "need this now", "critical", "important", "must have"]
URGENCY_MEDIUM = ["soon", "please reply", "when possible", "sometime", "waiting"]

ORDER_RE = re.compile(r"\b(?:order\s*#?|order\s*id\s*#?|#)([A-Z0-9-]{4,})\b", re.I)
AMOUNT_RE = re.compile(r"(?:AED|د\.إ|DH|DIRHAM)\s*([0-9]+(?:\.[0-9]+)?)", re.I)
DATE_RE = re.compile(r"\b(?:\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{4}-\d{2}-\d{2})\b")
PRODUCT_RE = re.compile(r"(?:product|item|order for|bought|purchased)\s+([A-Za-z0-9\-\s]{3,40})", re.I)


def infer_intent(text: str) -> Tuple[Intent, float, List[str]]:
    text_l = (text or "").lower()
    scores = {intent: 0 for intent in Intent}
    reasons: List[str] = []

    for intent, kws in INTENT_KEYWORDS.items():
        for kw in kws:
            if kw in text_l:
                scores[intent] += 1
                reasons.append(f"matched intent keyword: {kw}")

    best_intent = Intent.other
    best_score = 0
    for intent, score in scores.items():
        if score > best_score:
            best_intent = intent
            best_score = score

    confidence = min(0.55 + 0.15 * best_score, 0.95) if best_score else 0.35
    return best_intent, confidence, reasons


def infer_urgency(text: str) -> Tuple[Urgency, float, List[str]]:
    text_l = (text or "").lower().strip()
    reasons: List[str] = []

    # ------------------------------------------------
    # High urgency signals
    # ------------------------------------------------
    if any(x in text_l for x in URGENCY_HIGH):
        reasons.append("high urgency keyword detected")
        return Urgency.high, 0.90, reasons

    # ------------------------------------------------
    # Medium urgency signals
    # ------------------------------------------------
    if any(x in text_l for x in URGENCY_MEDIUM):
        reasons.append("medium urgency keyword detected")
        return Urgency.medium, 0.70, reasons

    # ------------------------------------------------
    # Very short unclear messages
    # Example:
    # "Refund please"
    # "My order late"
    # "zzzz qqqq 1234"
    #
    # Safer production behavior:
    # unclear cases → medium
    # not low
    # ------------------------------------------------
    if len(text_l) < 25:
        reasons.append("short or unclear message → safer medium urgency")
        return Urgency.medium, 0.60, reasons

    # ------------------------------------------------
    # Default fallback
    # ------------------------------------------------
    reasons.append("default medium urgency")
    return Urgency.medium, 0.55, reasons


def extract_entities(text: str) -> Dict[str, object]:
    text = text or ""
    entities: Dict[str, object] = {
        "order_id": None,
        "product_name": None,
        "delivery_date": None,
        "amount_aed": None,
        "misc": {},
    }
    order_m = ORDER_RE.search(text)
    if order_m:
        entities["order_id"] = order_m.group(1)

    amount_m = AMOUNT_RE.search(text)
    if amount_m:
        try:
            entities["amount_aed"] = float(amount_m.group(1))
        except ValueError:
            pass

    date_m = DATE_RE.search(text)
    if date_m:
        entities["delivery_date"] = date_m.group(0)

    product_m = PRODUCT_RE.search(text)
    if product_m:
        entities["product_name"] = product_m.group(1).strip(" .,:;-")

    return entities
