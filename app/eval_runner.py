from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

from app.pipeline import EmailTriagePipeline


EVAL_FILE = Path("evals/eval_cases.json")


def load_eval_cases() -> List[Dict[str, Any]]:
    if not EVAL_FILE.exists():
        raise FileNotFoundError(
            f"Evaluation file not found: {EVAL_FILE}"
        )

    with open(EVAL_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def normalize(value):
    if value is None:
        return None
    return str(value).strip().lower()


def clean_enum(value):
    """
    Convert Enum values like:
    Intent.delivery_delay -> delivery_delay
    Language.EN -> EN
    """
    if value is None:
        return None

    if hasattr(value, "value"):
        return value.value

    return str(value)


def check_entity_match(
    actual_entities: Dict[str, Any],
    expected_entities: Dict[str, Any],
) -> bool:
    """
    Checks only expected entity fields.
    If expected_entities is empty, automatically pass.
    """
    if not expected_entities:
        return True

    for key, expected_value in expected_entities.items():
        actual_value = actual_entities.get(key)

        if normalize(actual_value) != normalize(expected_value):
            return False

    return True


def evaluate_case(
    pipeline: EmailTriagePipeline,
    case: Dict[str, Any],
) -> Dict[str, Any]:
    email_text = case["email_text"]

    result = pipeline.process_email(email_text)

    # ------------------------------------------------
    # Expected values
    # ------------------------------------------------
    expected_language = case.get("expected_language")
    expected_intent = case.get("expected_intent")
    expected_urgency = case.get("expected_urgency")
    expected_escalate = case.get("expected_escalate")
    expected_entities = case.get("expected_entities", {})

    # ------------------------------------------------
    # Actual values
    # ------------------------------------------------
    actual_language = clean_enum(result.get("language"))
    actual_intent = clean_enum(result.get("intent"))
    actual_urgency = clean_enum(result.get("urgency"))
    actual_escalate = result.get("escalate")
    actual_entities = result.get("entities", {})

    # ------------------------------------------------
    # Scoring
    # ------------------------------------------------
    language_match = normalize(actual_language) == normalize(expected_language)
    intent_match = normalize(actual_intent) == normalize(expected_intent)
    urgency_match = normalize(actual_urgency) == normalize(expected_urgency)
    escalation_match = actual_escalate == expected_escalate
    entity_match = check_entity_match(
        actual_entities,
        expected_entities,
    )

    reply_present_when_expected = True

    if expected_escalate is False:
        reply_present_when_expected = bool(
            result.get("reply_en") or result.get("reply_ar")
        )

    overall_pass = all([
        language_match,
        intent_match,
        urgency_match,
        escalation_match,
        entity_match,
        reply_present_when_expected,
    ])

    return {
        "case_id": case["case_id"],
        "email_text": email_text,
        "expected": {
            "language": expected_language,
            "intent": expected_intent,
            "urgency": expected_urgency,
            "escalate": expected_escalate,
            "entities": expected_entities,
        },
        "actual": {
            "language": actual_language,
            "intent": actual_intent,
            "urgency": actual_urgency,
            "escalate": actual_escalate,
            "entities": actual_entities,
            "confidence": result.get("confidence"),
            "reason": result.get("reason"),
        },
        "scores": {
            "language_match": language_match,
            "intent_match": intent_match,
            "urgency_match": urgency_match,
            "escalation_match": escalation_match,
            "entity_match": entity_match,
            "reply_present_when_expected": reply_present_when_expected,
            "overall_pass": overall_pass,
        },
    }


def print_summary(results: List[Dict[str, Any]]) -> None:
    total = len(results)
    passed = sum(
        1 for r in results
        if r["scores"]["overall_pass"]
    )

    print("\n" + "=" * 70)
    print("MUMZWORLD EMAIL TRIAGE EVALUATION SUMMARY")
    print("=" * 70)

    print(f"Total Test Cases: {total}")
    print(f"Passed: {passed}")
    print(f"Failed: {total - passed}")
    print(f"Accuracy: {round((passed / total) * 100, 2)}%")

    print("\nDetailed Results:\n")

    for r in results:
        status = "PASS" if r["scores"]["overall_pass"] else "FAIL"

        print(f"[{status}] {r['case_id']}")
        print(f"Input: {r['email_text']}")

        print(
            f"Expected → "
            f"{r['expected']['intent']} | "
            f"{r['expected']['language']} | "
            f"{r['expected']['urgency']} | "
            f"escalate={r['expected']['escalate']}"
        )

        print(
            f"Actual   → "
            f"{r['actual']['intent']} | "
            f"{r['actual']['language']} | "
            f"{r['actual']['urgency']} | "
            f"escalate={r['actual']['escalate']}"
        )

        print(f"Confidence: {r['actual']['confidence']}")
        print(f"Reason: {r['actual']['reason']}")
        print("-" * 70)


def save_results(results: List[Dict[str, Any]]) -> None:
    output_path = Path("evals/eval_results.json")

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(
            results,
            f,
            indent=2,
            ensure_ascii=False,
        )

    print(
        f"\nSaved detailed results to: {output_path}"
    )


def main():
    print("Running evaluation suite...\n")

    pipeline = EmailTriagePipeline()
    cases = load_eval_cases()

    results = []

    for case in cases:
        try:
            result = evaluate_case(
                pipeline,
                case,
            )
            results.append(result)

        except Exception as e:
            results.append({
                "case_id": case.get("case_id", "unknown_case"),
                "email_text": case.get("email_text", ""),
                "expected": {
                    "language": case.get("expected_language"),
                    "intent": case.get("expected_intent"),
                    "urgency": case.get("expected_urgency"),
                    "escalate": case.get("expected_escalate"),
                    "entities": case.get("expected_entities", {})
                },
                "actual": {
                    "language": "ERROR",
                    "intent": "ERROR",
                    "urgency": "ERROR",
                    "escalate": True,
                    "entities": {},
                    "confidence": 0.0,
                    "reason": f"Evaluation crashed: {str(e)}"
                },
                "scores": {
                    "language_match": False,
                    "intent_match": False,
                    "urgency_match": False,
                    "escalation_match": False,
                    "entity_match": False,
                    "reply_present_when_expected": False,
                    "overall_pass": False
                }
            })

    print_summary(results)
    save_results(results)


if __name__ == "__main__":
    main()