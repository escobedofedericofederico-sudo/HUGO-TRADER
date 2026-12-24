"""HUGO income engine: rank legitimate gigs and track verified receipts.

This module does not create accounts, accept contracts, perform work, or move money.
It ranks opportunities supplied by the user and keeps an auditable payment ledger.
Python 3.10+, standard library only.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path


@dataclass(frozen=True)
class Opportunity:
    id: str
    title: str
    source: str
    payout_ars: float
    hours: float
    expenses_ars: float = 0.0
    fee_pct: float = 0.0
    remote: bool = False
    legitimate_source: bool = False
    details: str = ""

    @property
    def net_ars(self) -> float:
        return self.payout_ars * (1.0 - self.fee_pct / 100.0) - self.expenses_ars

    @property
    def hourly_net_ars(self) -> float:
        return self.net_ars / self.hours


def load_opportunities(path: str | Path) -> list[Opportunity]:
    items: list[Opportunity] = []
    with open(path, newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        required = {"id", "title", "source", "payout_ars", "hours"}
        if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
            raise ValueError("CSV requiere: id,title,source,payout_ars,hours")
        for row in reader:
            try:
                item = Opportunity(
                    id=row["id"].strip(),
                    title=row["title"].strip(),
                    source=row["source"].strip(),
                    payout_ars=float(row["payout_ars"]),
                    hours=float(row["hours"]),
                    expenses_ars=float(row.get("expenses_ars") or 0),
                    fee_pct=float(row.get("fee_pct") or 0),
                    remote=str(row.get("remote", "")).strip().lower() in {"1", "true", "si", "sí", "yes"},
                    legitimate_source=str(row.get("legitimate_source", "")).strip().lower() in {"1", "true", "si", "sí", "yes"},
                    details=(row.get("details") or "").strip(),
                )
            except (TypeError, ValueError) as exc:
                raise ValueError(f"Fila inválida: {row}") from exc
            if not item.id or not item.title or not item.source:
                raise ValueError(f"Faltan identificadores o fuente: {row}")
            numbers = (item.payout_ars, item.hours, item.expenses_ars, item.fee_pct)
            if any(not math.isfinite(x) for x in numbers):
                raise ValueError(f"Importes no finitos: {row}")
            if item.payout_ars <= 0 or item.hours <= 0 or item.expenses_ars < 0 or not 0 <= item.fee_pct < 100:
                raise ValueError(f"Importes, horas o comisión fuera de rango: {row}")
            if item.net_ars <= 0:
                raise ValueError(f"La oportunidad no deja ingreso neto positivo: {row}")
            items.append(item)
    if len({x.id for x in items}) != len(items):
        raise ValueError("Los ID de oportunidades deben ser únicos")
    return items


def rank_opportunities(items: list[Opportunity], minimum_net_ars: float = 1000.0) -> list[dict]:
    if not math.isfinite(minimum_net_ars) or minimum_net_ars < 0:
        raise ValueError("minimum_net_ars debe ser finito y no negativo")
    ranked = []
    for item in items:
        eligible = item.net_ars >= minimum_net_ars and item.legitimate_source
        ranked.append({
            **asdict(item),
            "net_ars": round(item.net_ars, 2),
            "hourly_net_ars": round(item.hourly_net_ars, 2),
            "eligible": eligible,
            "reason": (
                "Fuente declarada legítima y neto mínimo alcanzado"
                if eligible else
                "No elegible: verificar fuente legítima y/o alcanzar el neto mínimo"
            ),
        })
    return sorted(ranked, key=lambda x: (x["eligible"], x["hourly_net_ars"], x["net_ars"]), reverse=True)


def append_payment(
    ledger_path: str | Path,
    opportunity_id: str,
    amount_ars: float,
    evidence_reference: str,
) -> dict:
    """Record a payment only after the user has independently confirmed receipt."""
    if not opportunity_id.strip() or not evidence_reference.strip():
        raise ValueError("Se requiere ID y referencia de comprobante")
    if not math.isfinite(amount_ars) or amount_ars <= 0:
        raise ValueError("El pago debe ser finito y mayor que cero")
    path = Path(ledger_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    if path.exists():
        rows = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(rows, list):
            raise ValueError("El libro de pagos existente no tiene formato válido")
    entry = {
        "opportunity_id": opportunity_id,
        "amount_ars": round(amount_ars, 2),
        "evidence_reference": evidence_reference,
        "recorded_at_utc": datetime.now(timezone.utc).isoformat(),
        "status": "USER_CONFIRMED_RECEIVED",
    }
    rows.append(entry)
    path.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    return entry


def main() -> None:
    parser = argparse.ArgumentParser(description="HUGO — motor de oportunidades e ingresos (sin ejecución automática)")
    sub = parser.add_subparsers(dest="command", required=True)
    rank = sub.add_parser("rank", help="Ordenar oportunidades desde un CSV")
    rank.add_argument("csv")
    rank.add_argument("--minimum-net", type=float, default=1000.0)
    rank.add_argument("--json", action="store_true")
    paid = sub.add_parser("record-payment", help="Registrar un pago ya recibido y comprobado por el usuario")
    paid.add_argument("--ledger", default="state/income_ledger.json")
    paid.add_argument("--opportunity-id", required=True)
    paid.add_argument("--amount-ars", type=float, required=True)
    paid.add_argument("--evidence-reference", required=True, help="Referencia local del comprobante; no subir datos bancarios")
    args = parser.parse_args()

    if args.command == "rank":
        results = rank_opportunities(load_opportunities(args.csv), args.minimum_net)
        if args.json:
            print(json.dumps(results, ensure_ascii=False, indent=2))
        else:
            print("HUGO — OPORTUNIDADES ORDENADAS")
            for item in results:
                status = "APTA PARA REVISIÓN" if item["eligible"] else "NO APTA"
                print(f'{status} | {item["title"]} | neto ARS {item["net_ars"]:,.2f} | ARS {item["hourly_net_ars"]:,.2f}/h | {item["source"]}')
                print(f'  {item["reason"]}')
    else:
        print(json.dumps(append_payment(args.ledger, args.opportunity_id, args.amount_ars, args.evidence_reference), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
