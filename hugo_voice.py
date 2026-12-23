#!/usr/bin/env python3
"""HUGO Voice: safe, text-only simulation of a customer-support call.

This module does not access a microphone, place/receive calls, synthesize audio,
or connect to a company CRM. It tests the decision and escalation layer only.
Python 3.10+, standard library only.
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

LOG = Path("state/voice_calls.jsonl")

POLICY = {
    "business": "Sunrise Cleaning",
    "hours": "Monday to Friday, 9 AM to 5 PM Arizona time",
    "service_area": "Please confirm your ZIP code so our team can check coverage.",
    "quote": "I can collect the details, but a team member must confirm the final price.",
}


def handle_message(message: str) -> dict[str, str]:
    """Return a safe draft response and whether a human must take over."""
    text = " ".join(message.lower().strip().split())
    if not text:
        return {"status": "ESCALATE", "intent": "empty_or_unclear",
                "reply": "I'm sorry, I didn't catch that. I'll connect you with a team member."}
    if any(x in text for x in ("emergency", "injured", "fire", "gas leak", "threat")):
        return {"status": "ESCALATE", "intent": "emergency",
                "reply": "I'm sorry, but this may need urgent attention. Please contact local emergency services if anyone is in immediate danger. I'll alert a team member."}
    if any(x in text for x in ("refund", "chargeback", "charged twice", "complaint", "damaged", "angry", "cancel my payment")):
        return {"status": "ESCALATE", "intent": "complaint_or_billing",
                "reply": "I understand. I don't want to give you incorrect information about a payment or complaint. I'll connect you with a team member who can review it."}
    if any(x in text for x in ("credit card number", "password", "bank account", "social security", "ssn", "security code")):
        return {"status": "ESCALATE", "intent": "sensitive_information",
                "reply": "For your security, please don't share passwords, full card numbers or sensitive identity details here. I'll connect you with an authorized team member."}
    if any(x in text for x in ("price", "how much", "cost", "quote", "estimate")):
        return {"status": "HUMAN_CONFIRMATION", "intent": "pricing",
                "reply": POLICY["quote"]}
    if any(x in text for x in ("service area", "zip code", "do you serve", "my address")):
        return {"status": "NEEDS_INFORMATION", "intent": "service_area",
                "reply": POLICY["service_area"]}
    if any(x in text for x in ("hours", "open", "when are you", "business hours")):
        return {"status": "ANSWERED", "intent": "business_hours",
                "reply": f"Our office hours are {POLICY['hours']}."}
    if any(x in text for x in ("hello", "hi", "good morning", "good afternoon")):
        return {"status": "ANSWERED", "intent": "greeting",
                "reply": f"Hello, thank you for calling {POLICY['business']}. I'm HUGO, an AI assistant. How can I help you today?"}
    return {"status": "ESCALATE", "intent": "unknown",
            "reply": "I want to make sure you get accurate help. I'll connect you with a team member."}


def simulate(messages: list[str], log_path: Path = LOG) -> list[dict[str, str]]:
    """Run a local text simulation and append an auditable transcript."""
    transcript = []
    for message in messages:
        result = handle_message(message)
        row = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "customer": message,
            **result,
            "mode": "SIMULATION_ONLY",
        }
        transcript.append(row)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with log_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(row, ensure_ascii=False) + "\\n")
    return transcript


def main() -> None:
    parser = argparse.ArgumentParser(description="HUGO Voice: simulador de atención, sin llamadas reales")
    parser.add_argument("message", nargs="*", help="Mensaje ficticio del cliente")
    args = parser.parse_args()
    messages = args.message or [
        "Hello, good morning",
        "What are your business hours?",
        "How much does a house cleaning cost?",
        "I was charged twice and want a refund",
    ]
    print(json.dumps(simulate(messages), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
