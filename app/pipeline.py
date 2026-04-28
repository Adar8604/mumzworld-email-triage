from __future__ import annotations

from typing import Dict, Any

from .language import detect_language
from .intent_rules import extract_entities, infer_intent, infer_urgency
from .llm import (
    LLMClient,
    build_system_prompt,
    build_user_prompt,
    mock_reply_bundle,
    route_by_confidence,
)
from .schemas import TriageOutput


class EmailTriagePipeline:
    def __init__(self):
        self.llm = LLMClient()

    def process_email(self, email_text: str) -> Dict[str, Any]:
        """
        Production pipeline:
        Input
        → language detection
        → LLM extraction
        → schema validation
        → confidence routing
        → fallback handling
        """

        # ------------------------------------------------
        # Step 1: Deterministic Language Detection
        # ------------------------------------------------
        detected_language = detect_language(email_text)

        # ------------------------------------------------
        # Step 2: Try LLM-Based Structured Extraction
        # ------------------------------------------------
        try:
            result = self.llm.generate_json(
                system_prompt=build_system_prompt(),
                user_prompt=build_user_prompt(email_text),
                schema_hint={
                    "language": "",
                    "intent": "",
                    "urgency": "",
                    "confidence": 0.0,
                    "entities": {
                        "order_id": None,
                        "product_name": None,
                        "delivery_date": None,
                        "amount_aed": None,
                        "misc": None,
                    },
                    "reply_en": None,
                    "reply_ar": None,
                    "escalate": False,
                    "reason": "",
                },
            )

        # ------------------------------------------------
        # Step 3: Safe Fallback if LLM Fails
        # ------------------------------------------------
        except Exception:
            fallback_intent, _, _ = infer_intent(email_text)
            fallback_urgency, _, _ = infer_urgency(email_text)

            mock_result = mock_reply_bundle(
                language=detected_language.value,
                intent=fallback_intent.value,
                urgency=fallback_urgency.value,
                escalate=True,
                reason="Fallback path used because LLM was unavailable",
            )

            result = {
                "language": detected_language,
                "intent": fallback_intent,
                "urgency": fallback_urgency,
                "confidence": 0.60,
                "entities": extract_entities(email_text),
                **mock_result,
                "metadata": {
                    "source": "fallback_rule_engine"
                },
            }

        # ------------------------------------------------
        # Step 4: Override Language with Deterministic Result
        # ------------------------------------------------
        result["language"] = detected_language

        # ------------------------------------------------
        # Step 4.1: Enforce Language-Aware Replies
        # ------------------------------------------------
        # EN → only English reply
        # AR → only Arabic reply
        # MIXED → both replies allowed
        # UNKNOWN → safer to escalate

        if not result.get("escalate"):

            if detected_language.value == "EN":
                result["reply_ar"] = None

            elif detected_language.value == "AR":
                result["reply_en"] = None

            elif detected_language.value == "UNKNOWN":
                result["reply_en"] = None
                result["reply_ar"] = None
                result["escalate"] = True

                if not result.get("reason"):
                    result["reason"] = (
                        "Language unclear; routed to support agent"
                    )

        # ------------------------------------------------
        # Step 5: Confidence Routing
        # ------------------------------------------------
        should_escalate = route_by_confidence(
            result.get("confidence", 0.0)
        )

        if should_escalate:
            result["escalate"] = True
            result["reply_en"] = None
            result["reply_ar"] = None

            if not result.get("reason"):
                result["reason"] = (
                    "Low confidence prediction; routed to human support"
                )

        # ------------------------------------------------
        # Step 5.1: Force Medium Urgency for Unclear Cases
        # ------------------------------------------------
        # Example:
        # "zzzz qqqq 1234"
        #
        # If unclear/off-topic case is escalated and intent=other,
        # urgency should default to MEDIUM (not LOW)

        intent_value = result.get("intent")

        if hasattr(intent_value, "value"):
            intent_value = intent_value.value
        else:
            intent_value = str(intent_value)

        if (
            result.get("escalate") is True
            and intent_value == "other"
        ):
            result["urgency"] = "medium"

        # ------------------------------------------------
        # Step 5.2: Mixed Language + High Urgency
        # ------------------------------------------------
        if (
            detected_language.value == "MIXED"
            and str(result.get("urgency")).lower() == "high"
        ):
            result["escalate"] = True
            result["reply_en"] = None
            result["reply_ar"] = None
            result["reason"] = (
                "Mixed-language urgent request routed to human support"
            )

        # ------------------------------------------------
        # Step 5.3: Too Short / Too Little Context
        # Example: "Refund please"
        # ------------------------------------------------
        if len(email_text.split()) <= 2:
            result["escalate"] = True
            result["reply_en"] = None
            result["reply_ar"] = None
            result["reason"] = (
                "Too little context; routed for clarification"
            )

        # ------------------------------------------------
        # Step 5.4: Business-Critical Escalation Rules
        # ------------------------------------------------
        urgent_keywords = [
            "baby needs",
            "urgent",
            "formula urgently",
            "medical",
            "emergency",
        ]

        if any(keyword in email_text.lower() for keyword in urgent_keywords):
            result["escalate"] = True
            result["reply_en"] = None
            result["reply_ar"] = None
            result["reason"] = (
                "Urgent child-related request routed to priority human support"
            )

        # ------------------------------------------------
        # Step 5.5: Missing Critical Info / Off-topic Escalation
        # ------------------------------------------------

        # Off-topic informational queries should not auto-reply
        off_topic_keywords = [
            "weekend hours",
            "working hours",
            "opening hours",
            "store timings",
            "business hours",
        ]

        if any(keyword in email_text.lower() for keyword in off_topic_keywords):
            result["escalate"] = True
            result["reply_en"] = None
            result["reply_ar"] = None
            result["reason"] = (
                "Off-topic informational query routed to human support"
            )

        # Delivery / refund / cancel requests without order ID
        critical_intents = [
            "delivery_delay",
            "refund",
            "cancel_order",
            "return_request",
        ]

        entities = result.get("entities", {})

        current_intent = result.get("intent")
        if hasattr(current_intent, "value"):
            current_intent = current_intent.value
        else:
            current_intent = str(current_intent)

        if (
            current_intent in critical_intents
            and not entities.get("order_id")
        ):
            result["escalate"] = True
            result["reply_en"] = None
            result["reply_ar"] = None
            result["reason"] = (
                "Missing order details; routed for clarification"
            )

        # ------------------------------------------------
        # Step 5.6: Normalize Missing Fields
        # ------------------------------------------------
        if result.get("entities") is None:
            result["entities"] = {
                "order_id": None,
                "product_name": None,
                "delivery_date": None,
                "amount_aed": None,
                "misc": None,
            }

        if result.get("reason") is None:
            result["reason"] = "Model returned incomplete structured output"

        if result.get("confidence") is None:
            result["confidence"] = 0.0

        if result.get("intent") is None:
            result["intent"] = "other"

        if result.get("urgency") is None:
            result["urgency"] = "medium"

        if result.get("escalate") is None:
            result["escalate"] = True

        # ------------------------------------------------
        # Step 6: Final Schema Validation
        # ------------------------------------------------
        try:
            validated = TriageOutput(**result)

        except Exception as e:
            validated = TriageOutput(
                language=detected_language,
                intent="other",
                urgency="medium",
                confidence=0.0,
                entities={
                    "order_id": None,
                    "product_name": None,
                    "delivery_date": None,
                    "amount_aed": None,
                    "misc": None,
                },
                reply_en=None,
                reply_ar=None,
                escalate=True,
                reason=f"Schema validation failed: {str(e)}",
                raw_model_output={
                    "source": "schema_failure"
                },
            )

        # ------------------------------------------------
        # Step 7: Return Final JSON
        # ------------------------------------------------
        return validated.model_dump()