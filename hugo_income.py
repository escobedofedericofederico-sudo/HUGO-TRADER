"""HUGO income evidence ledger.

A receipt is only recorded as pending review. Approval is an explicit human
attestation after checking the payment in the provider account. This module
does not connect to Mercado Pago, verify provider transactions, or move funds.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import tempfile
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

DEFAULT = {"version": 1, "currency": "ARS", "payments": []}


def _amount(value: Any) -> Decimal:
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ValueError("Monto inválido") from exc
    if not amount.is_finite() or amount <= 0:
        raise ValueError("El monto debe ser mayor que cero y finito")
    return amount.quantize(Decimal("0.01"))


def _load(path: str | Path) -> dict:
    target = Path(path)
    if not target.exists():
        return json.loads(json.dumps(DEFAULT))
    data = json.loads(target.read_text(encoding="utf-8"))
    if data.get("version") != 1 or not isinstance(data.get("payments"), list):
        raise ValueError("Libro de ingresos inválido")
    return data


def _save(path: str | Path, data: dict) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=target.name, dir=str(target.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
        os.replace(temp_name, target)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)


def record_payment(path: str | Path, transaction_id: str, amount: Any,
                   payer: str, source: str, evidence_file: str | Path) -> dict:
    """Record evidence for human review; does not count it as received cash."""
    transaction_id = str(transaction_id).strip()
    payer, source = str(payer).strip(), str(source).strip()
    if not transaction_id or not payer or not source:
        raise ValueError("ID, pagador y plataforma son obligatorios")
    evidence = Path(evidence_file)
    if not evidence.is_file() or evidence.stat().st_size == 0:
        raise ValueError("La evidencia debe ser un archivo existente y no vacío")
    digest = hashlib.sha256(evidence.read_bytes()).hexdigest()
    data = _load(path)
    if any(p["transaction_id"] == transaction_id for p in data["payments"]):
        raise ValueError("ID de transacción duplicado")
    item = {
        "transaction_id": transaction_id,
        "amount": str(_amount(amount)),
        "payer": payer,
        "source": source,
        "evidence_file": str(evidence),
        "evidence_sha256": digest,
        "status": "PENDING_HUMAN_REVIEW",
        "recorded_at": datetime.now(timezone.utc).isoformat(),
        "approved_at": None,
        "approval_basis": None,
    }
    data["payments"].append(item)
    _save(path, data)
    return item


def approve_payment(path: str | Path, transaction_id: str,
                    confirm_received: bool = False) -> dict:
    """Human-attest a payment after checking it in the actual provider account."""
    if confirm_received is not True:
        raise ValueError("Se requiere confirmación explícita de recepción real")
    data = _load(path)
    for item in data["payments"]:
        if item["transaction_id"] == transaction_id:
            if item["status"] != "PENDING_HUMAN_REVIEW":
                raise ValueError("La transacción ya fue revisada")
            evidence = Path(item["evidence_file"])
            if not evidence.is_file() or hashlib.sha256(evidence.read_bytes()).hexdigest() != item["evidence_sha256"]:
                raise ValueError("La evidencia falta o fue modificada")
            item["status"] = "HUMAN_ATTESTED_RECEIVED"
            item["approved_at"] = datetime.now(timezone.utc).isoformat()
            item["approval_basis"] = "Operator confirmed receipt in provider account"
            _save(path, data)
            return item
    raise ValueError("Transacción no encontrada")


def report(path: str | Path) -> dict:
    data = _load(path)
    pending = sum(1 for p in data["payments"] if p["status"] == "PENDING_HUMAN_REVIEW")
    attested = [p for p in data["payments"] if p["status"] == "HUMAN_ATTESTED_RECEIVED"]
    total = sum((_amount(p["amount"]) for p in attested), Decimal("0.00"))
    return {
        "currency": data["currency"],
        "pending_review": pending,
        "human_attested_payments": len(attested),
        "human_attested_total": str(total),
        "provider_api_verified": False,
        "transfers_to_mercado_pago": 0,
        "note": "La aprobación es una declaración humana tras revisar la cuenta; no es verificación por API ni una transferencia.",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Registro auditable de ingresos de HUGO")
    parser.add_argument("--ledger", default="state/hugo_income.json")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("record")
    p.add_argument("transaction_id"); p.add_argument("amount")
    p.add_argument("payer"); p.add_argument("source"); p.add_argument("evidence_file")
    p = sub.add_parser("approve")
    p.add_argument("transaction_id")
    p.add_argument("--confirm-received", action="store_true")
    sub.add_parser("report")
    args = parser.parse_args()
    if args.command == "record":
        result = record_payment(args.ledger, args.transaction_id, args.amount,
                                args.payer, args.source, args.evidence_file)
    elif args.command == "approve":
        result = approve_payment(args.ledger, args.transaction_id, args.confirm_received)
    else:
        result = report(args.ledger)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
