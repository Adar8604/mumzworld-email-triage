from __future__ import annotations

from enum import Enum
from typing import Optional, Dict, Any

from pydantic import BaseModel, Field


# -----------------------------------
# Enums
# -----------------------------------

class Language(str, Enum):
    EN = "EN"
    AR = "AR"
    MIXED = "MIXED"
    UNKNOWN = "UNKNOWN"


class Intent(str, Enum):
    delivery_delay = "delivery_delay"
    refund = "refund"
    cancel_order = "cancel_order"
    damaged_item = "damaged_item"
    product_question = "product_question"
    return_request = "return_request"
    account_issue = "account_issue"
    other = "other"


class Urgency(str, Enum):
    low = "low"
    medium = "medium"
    high = "high"


# -----------------------------------
# Extracted Entities
# -----------------------------------

class ExtractedEntities(BaseModel):
    order_id: Optional[str] = Field(
        default=None,
        description="Customer order ID if mentioned"
    )

    product_name: Optional[str] = Field(
        default=None,
        description="Product name if mentioned"
    )

    delivery_date: Optional[str] = Field(
        default=None,
        description="Delivery or expected delivery date"
    )

    amount_aed: Optional[float] = Field(
        default=None,
        description="Refund/payment amount in AED if mentioned"
    )

    misc: Optional[str] = Field(
        default=None,
        description="Any additional extracted notes"
    )


# -----------------------------------
# Final Triage Output
# -----------------------------------

class TriageOutput(BaseModel):
    language: Language = Field(
        ...,
        description="Detected customer email language"
    )

    intent: Intent = Field(
        ...,
        description="Main customer support issue type"
    )

    urgency: Urgency = Field(
        ...,
        description="Priority level of issue"
    )

    confidence: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Confidence score between 0 and 1"
    )

    entities: ExtractedEntities = Field(
        ...,
        description="Structured extracted fields"
    )

    escalate: bool = Field(
        ...,
        description="Whether human support escalation is needed"
    )

    reason: str = Field(
        ...,
        description="Why the classification/escalation happened"
    )

    reply_en: Optional[str] = Field(
        default=None,
        description="Suggested English support reply"
    )

    reply_ar: Optional[str] = Field(
        default=None,
        description="Suggested Arabic support reply"
    )

    raw_model_output: Optional[Dict[str, Any]] = Field(
        default_factory=dict,
        description="Raw LLM response for debugging and evaluation"
    )

    model_config = {
        "use_enum_values": False,
        "validate_assignment": True,
        "extra": "ignore"
    }