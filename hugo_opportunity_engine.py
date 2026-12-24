"""HUGO Opportunity Engine: rank declared opportunities without inventing income.

Input is a JSON list exported from sources the operator is allowed to use.
The engine estimates net value only when budget, fees and hours are supplied.
It never applies, accepts work, creates accounts, contacts people or moves funds.
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

SCAM_TERMS = (
    "pay to apply", "upfront fee", "buy gift card", "gift card",
    "receive and forward money", "money mule", "bank login",
    "seed phrase", "guaranteed profit", "deposit to unlock",
    "crypto deposit", "pay for training",
)
PHONE_ONLY_TERMS = ("telegram only", "whatsapp only")


def dec(value: Any, field: str, default: str | None = None) -> Decimal | None:
    if value in (None, ""):
        return Decimal(default) if default is not None else None
    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ValueError(f"{field}: número inválido") from exc
    if not result.is_finite() or result < 0:
        raise ValueError(f"{field}: debe ser finito y no negativo")
    return result


def evaluate(item: dict[str, Any], available_equipment=("mobile_phone",)) -> dict[str, Any]:
    title = str(item.get("title", "")).strip()
    description = str(item.get("description", "")).strip()
    combined = f"{title} {description}".lower()
    flags = [term for term in SCAM_TERMS + PHONE_ONLY_TERMS if term in combined]
    requirements = {str(x).lower() for x in item.get("required_equipment", [])}
    available = {str(x).lower() for x in available_equipment}
    missing = sorted(requirements - available)
    budget = dec(item.get("budget"), "budget")
    fees = dec(item.get("fees"), "fees", "0")
    costs = dec(item.get("costs"), "costs", "0")
    hours = dec(item.get("estimated_hours"), "estimated_hours")
    net = budget - fees - costs if budget is not None else None
    hourly = net / hours if net is not None and hours is not None and hours > 0 else None
    blockers = []
    if not item.get("url"):
        blockers.append("missing_url")
    if budget is None:
        blockers.append("budget_not_declared")
    if hours is None or hours <= 0:
        blockers.append("hours_not_declared")
    if missing:
        blockers.append("equipment_missing")
    if flags:
        blockers.append("risk_flag")
    if net is not None and net <= 0:
        blockers.append("non_positive_net")
    eligible = not flags and not missing and bool(item.get("url")) and net is not None and net > 0
    return {
        "id": str(item.get("id", "")),
        "title": title or "(untitled)",
        "url": str(item.get("url", "")),
        "platform": str(item.get("platform", "unknown")),
        "currency": str(item.get("currency", "ARS")),
        "gross_budget": str(budget) if budget is not None else None,
        "fees": str(fees),
        "other_costs": str(costs),
        "estimated_net": str(net) if net is not None else None,
        "estimated_hours": str(hours) if hours is not None else None,
        "estimated_net_per_hour": str(hourly.quantize(Decimal("0.01"))) if hourly is not None else None,
        "risk_flags": flags,
        "missing_equipment": missing,
        "blockers": blockers,
        "status": "READY_FOR_HUMAN_REVIEW" if eligible else "INCOMPLETE_OR_BLOCKED",
        "decision": "DRAFT_ONLY",
    }


def build_report(input_path: str | Path, output_path: str | Path,
                 available_equipment=("mobile_phone",)) -> dict:
    source = Path(input_path)
    raw = json.loads(source.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise ValueError("La entrada debe ser una lista JSON")
    results = []
    seen = set()
    for item in raw:
        if not isinstance(item, dict) or not item.get("id"):
            continue
        ident = str(item["id"])
        if ident in seen:
            continue
        seen.add(ident)
        results.append(evaluate(item, available_equipment))
    results.sort(
        key=lambda x: (
            x["status"] == "READY_FOR_HUMAN_REVIEW",
            Decimal(x["estimated_net_per_hour"]) if x["estimated_net_per_hour"] else Decimal("-1"),
            Decimal(x["estimated_net"]) if x["estimated_net"] else Decimal("-1"),
        ),
        reverse=True,
    )
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "input_count": len(raw),
        "unique_opportunities": len(results),
        "ready_for_human_review": sum(x["status"] == "READY_FOR_HUMAN_REVIEW" for x in results),
        "applications_sent": 0,
        "contracts_accepted": 0,
        "payments_received": 0,
        "transfers_made": 0,
        "opportunities": results,
        "disclaimer": "Los importes son estimaciones basadas en datos declarados. No son ofertas verificadas ni ingresos. Toda postulación y aceptación requiere revisión humana.",
    }
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Clasifica oportunidades y calcula neto estimado")
    parser.add_argument("input")
    parser.add_argument("--output", default="state/opportunity_report.json")
    args = parser.parse_args()
    print(json.dumps(build_report(args.input, args.output), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
