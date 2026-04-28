from __future__ import annotations

import json
import logging
import os
import re
from dataclasses import dataclass
from typing import Any, Dict, Optional

import requests
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)
logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))


@dataclass
class LLMConfig:
    provider: str = os.getenv("LLM_PROVIDER", "openrouter")
    model: str = os.getenv("MODEL_NAME", "qwen/qwen-2.5-72b-instruct")
    api_key: Optional[str] = (
        os.getenv("LLM_API_KEY")
        or os.getenv("OPENAI_API_KEY")
        or os.getenv("OPENROUTER_API_KEY")
    )
    base_url: str = os.getenv("LLM_BASE_URL", "https://openrouter.ai/api/v1")
    site_url: str = os.getenv("OPENROUTER_SITE_URL", "http://localhost")
    app_name: str = os.getenv("OPENROUTER_APP_NAME", "Mumzworld Email Triage")
    temperature: float = float(os.getenv("LLM_TEMPERATURE", "0.2"))
    timeout_connect: int = int(os.getenv("LLM_TIMEOUT_CONNECT", "10"))
    timeout_read: int = int(os.getenv("LLM_TIMEOUT_READ", "60"))


class LLMClient:
    def __init__(self, config: Optional[LLMConfig] = None):
        self.config = config or LLMConfig()

    def available(self) -> bool:
        return bool(self.config.api_key and self.config.provider.lower() != "mock")

    def _build_headers(self) -> Dict[str, str]:
        headers = {
            "Authorization": f"Bearer {self.config.api_key}",
            "Content-Type": "application/json",
        }

        if "openrouter" in self.config.base_url.lower():
            headers["HTTP-Referer"] = self.config.site_url
            headers["X-Title"] = self.config.app_name

        return headers

    def _extract_json(self, text: str) -> Dict[str, Any]:
        """
        Attempts to extract JSON from:
        - raw JSON
        - fenced code blocks
        - model output with leading/trailing prose
        """
        text = text.strip()

        # Direct JSON first
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass

        # Try fenced code block
        fence_match = re.search(r"```(?:json)?\s*(.*?)```", text, re.DOTALL | re.IGNORECASE)
        if fence_match:
            candidate = fence_match.group(1).strip()
            try:
                return json.loads(candidate)
            except json.JSONDecodeError:
                pass

        # Try to locate first JSON object in the text
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1 and end > start:
            candidate = text[start : end + 1]
            try:
                return json.loads(candidate)
            except json.JSONDecodeError:
                pass

        raise ValueError(f"Invalid JSON returned by model:\n{text}")

    def _post_chat_completions(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        url = self.config.base_url.rstrip("/") + "/chat/completions"
        headers = self._build_headers()
        timeout = (self.config.timeout_connect, self.config.timeout_read)

        last_error: Optional[Exception] = None
        for attempt in range(3):
            try:
                logger.info(
                    "Calling LLM provider=%s model=%s attempt=%s",
                    self.config.provider,
                    self.config.model,
                    attempt + 1,
                )
                resp = requests.post(url, headers=headers, json=payload, timeout=timeout)
                resp.raise_for_status()
                return resp.json()
            except Exception as e:
                last_error = e
                logger.warning("LLM call failed on attempt %s: %s", attempt + 1, e)

        raise RuntimeError(f"LLM call failed after retries: {last_error}")

    def generate_json(
        self,
        system_prompt: str,
        user_prompt: str,
        schema_hint: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        OpenAI-compatible JSON generation.
        Falls back to mock behavior if no key is configured.
        """
        if not self.available():
            raise RuntimeError("LLM not configured; use fallback path")

        payload: Dict[str, Any] = {
            "model": self.config.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": self.config.temperature,
            "response_format": {"type": "json_object"},
        }

        data = self._post_chat_completions(payload)

        try:
            content = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as e:
            raise ValueError(f"Unexpected LLM response shape: {data}") from e

        parsed = self._extract_json(content)

        # Optional lightweight schema hint check
        # (kept simple so this file stays dependency-light)
        for key in schema_hint.keys():
            if key not in parsed:
                logger.warning("Missing expected key in model output: %s", key)

        return parsed

    def generate_text(self, system_prompt: str, user_prompt: str) -> str:
        """
        Plain text fallback if you want to debug before enforcing JSON.
        """
        if not self.available():
            raise RuntimeError("LLM not configured; use fallback path")

        payload: Dict[str, Any] = {
            "model": self.config.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": self.config.temperature,
        }

        data = self._post_chat_completions(payload)

        try:
            return data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as e:
            raise ValueError(f"Unexpected LLM response shape: {data}") from e


def mock_reply_bundle(
    language: str,
    intent: str,
    urgency: str,
    escalate: bool,
    reason: str,
) -> Dict[str, Any]:

    en_templates = {
        "delivery_delay": "Thanks for reaching out. I’m sorry for the delay. Please share your order ID so we can check the status and help you right away.",
        "refund": "Thanks for contacting us. I’m sorry for the inconvenience. Please share your order number and we’ll review your refund request.",
        "cancel_order": "Thanks for your message. Please share your order ID as soon as possible so we can check whether cancellation is still possible.",
        "damaged_item": "I’m sorry the item arrived damaged. Please share your order ID and a photo of the item so we can assist you quickly.",
        "product_question": "Thanks for your question. Please share the product name or link so we can help with the correct details.",
        "return_request": "Thanks for reaching out. Please share your order ID and we’ll guide you through the return process.",
        "account_issue": "Thanks for reaching out. Please share a brief description of the issue and we’ll help you resolve it.",
        "other": "Thanks for contacting us. Please share a few more details so we can help you properly.",
    }

    ar_templates = {
        "delivery_delay": "شكرًا لتواصلك معنا، ونأسف للتأخير. فضلاً أرسلي رقم الطلب لنتمكن من التحقق من حالة الشحنة ومساعدتك بسرعة.",
        "refund": "شكرًا لتواصلك معنا، ونأسف للإزعاج. فضلاً أرسلي رقم الطلب حتى نراجع طلب الاسترجاع الخاص بك.",
        "cancel_order": "شكرًا لرسالتك. فضلاً أرسلي رقم الطلب في أقرب وقت حتى نتحقق من إمكانية الإلغاء.",
        "damaged_item": "نأسف جدًا لوصول المنتج بحالة غير سليمة. فضلاً أرسلي رقم الطلب وصورة للمنتج لنساعدك بسرعة.",
        "product_question": "شكرًا لسؤالك. فضلاً أرسلي اسم المنتج أو الرابط حتى نتمكن من مساعدتك بالمعلومة الصحيحة.",
        "return_request": "شكرًا لتواصلك معنا. فضلاً أرسلي رقم الطلب وسنرشدك إلى خطوات الإرجاع.",
        "account_issue": "شكرًا لتواصلك معنا. فضلاً أرسلي وصفًا مختصرًا للمشكلة وسنساعدك في حلها.",
        "other": "شكرًا لتواصلك معنا. فضلاً أرسلي تفاصيل أكثر حتى نتمكن من مساعدتك بشكل أفضل.",
    }

    # ------------------------------------------------
    # Escalation case → no auto reply
    # ------------------------------------------------
    if escalate:
        return {
            "reply_en": None,
            "reply_ar": None,
            "reason": reason,
            "escalate": True,
            "confidence_note": "route=escalate",
            "language": language,
            "intent": intent,
            "urgency": urgency,
        }

    # ------------------------------------------------
    # Language-aware reply generation
    # ------------------------------------------------

    reply_en = None
    reply_ar = None

    if language == "EN":
        reply_en = en_templates.get(intent, en_templates["other"])

    elif language == "AR":
        reply_ar = ar_templates.get(intent, ar_templates["other"])

    elif language == "MIXED":
        reply_en = en_templates.get(intent, en_templates["other"])
        reply_ar = ar_templates.get(intent, ar_templates["other"])

    else:
        # UNKNOWN → safer to escalate
        return {
            "reply_en": None,
            "reply_ar": None,
            "reason": "Language unclear; routed to support agent",
            "escalate": True,
            "confidence_note": "route=escalate_unknown_language",
            "language": language,
            "intent": intent,
            "urgency": urgency,
        }

    return {
        "reply_en": reply_en,
        "reply_ar": reply_ar,
        "reason": reason,
        "escalate": False,
        "confidence_note": "route=auto_reply",
        "language": language,
        "intent": intent,
        "urgency": urgency,
    }


def normalize_confidence(value: Any) -> float:
    try:
        confidence = float(value)
    except (TypeError, ValueError):
        return 0.0
    return max(0.0, min(1.0, confidence))


def route_by_confidence(
    confidence: Any,
    min_auto_reply_confidence: float = 0.75,
) -> bool:
    """
    Returns True if the case should be escalated.
    """
    return normalize_confidence(confidence) < min_auto_reply_confidence


def build_system_prompt() -> str:
    return """
You are an AI customer support triage system for an e-commerce company.
Return ONLY valid JSON.
Do not invent facts.
Do not hallucinate missing values.
Use null when information is unavailable.
If the input is unclear or confidence is low, recommend escalation.
Never invent order IDs, dates, or product details.
Arabic must sound natural and customer-support friendly, not literal translation.
""".strip()


def build_user_prompt(email_text: str) -> str:
    return f"""
You are an AI customer support triage system for Mumzworld.

Analyze the customer email below and return ONLY valid JSON.

Customer Email:
{email_text}

STRICT RULES:

1. Use ONLY these exact values for "intent":
- delivery_delay
- refund
- cancel_order
- damaged_item
- product_question
- return_request
- account_issue
- other

Do NOT invent new intent labels.

2. Use ONLY these exact values for "urgency":
- low
- medium
- high

3. "confidence" must be a FLOAT between 0.0 and 1.0

Correct Example:
0.87

Wrong Examples:
"high"
"medium"
"low"

4. "entities" must NEVER be null

Always return:

"entities": {{
  "order_id": null,
  "product_name": null,
  "delivery_date": null,
  "amount_aed": null,
  "misc": null
}}

Even if information is missing.

5. "reason" must NEVER be null

Always provide a short explanation string.

Examples:
- "Customer is asking for refund"
- "Delivery issue with urgent baby product"
- "Low confidence due to unclear message"

6. Use null for unknown values

Never invent:
- order IDs
- refund amounts
- product names
- dates

7. If the email is unclear, unsupported, or confidence is low:

Set:
- escalate = true
- reply_en = null
- reply_ar = null

8. Arabic reply must sound natural and professional,
not literal translation.

9. Return ONLY JSON

No markdown  
No explanation  
No extra text  
No code blocks

Required JSON keys exactly:

- language
- intent
- urgency
- confidence
- entities
- escalate
- reason
- reply_en
- reply_ar

Now return the JSON response.
""".strip()