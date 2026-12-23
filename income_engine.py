"""HUGO MONEY: safe, local tracking for zero-upfront-cost income opportunities.

This module does not contact prospects, publish content, spend money, or move funds.
It stores ideas and human-verified outcomes so later automation can be measured.
Python 3.10+, standard library only.
"""
from __future__ import annotations

import argparse
import math
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

STATUSES = {"new", "researching", "ready_for_review", "contacted", "won", "lost", "rejected"}


@dataclass(frozen=True)
class Opportunity:
    title: str
    source: str
    details: str = ""
    upfront_cost_ars: float = 0.0
    expected_revenue_ars: float = 0.0
    variable_cost_ars: float = 0.0
    confidence: float = 0.25
    status: str = "new"
    opportunity_id: int | None = None

    def validate(self) -> None:
        if not self.title.strip():
            raise ValueError("title cannot be empty")
        if not self.source.strip():
            raise ValueError("source cannot be empty")
        for name in ("upfront_cost_ars", "expected_revenue_ars", "variable_cost_ars"):
            value = getattr(self, name)
            if not math.isfinite(value) or value < 0:
                raise ValueError(f"{name} must be finite and non-negative")
        if not math.isfinite(self.confidence) or not 0 <= self.confidence <= 1:
            raise ValueError("confidence must be between 0 and 1")
        if self.status not in STATUSES:
            raise ValueError(f"status must be one of: {', '.join(sorted(STATUSES))}")

    @property
    def estimated_net_ars(self) -> float:
        return self.expected_revenue_ars - self.variable_cost_ars

    @property
    def zero_upfront(self) -> bool:
        return self.upfront_cost_ars == 0

    @property
    def conservative_score(self) -> float:
        """A sorting heuristic, not a probability or promise of earnings."""
        return self.estimated_net_ars * self.confidence


class IncomeLedger:
    """SQLite ledger for opportunities; never executes commercial actions."""

    def __init__(self, database: str | Path = "hugo_income.sqlite3") -> None:
        self.database = str(database)
        if self.database != ":memory:":
            Path(self.database).parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS opportunities (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    source TEXT NOT NULL,
                    details TEXT NOT NULL DEFAULT '',
                    upfront_cost_ars REAL NOT NULL CHECK(upfront_cost_ars >= 0),
                    expected_revenue_ars REAL NOT NULL CHECK(expected_revenue_ars >= 0),
                    variable_cost_ars REAL NOT NULL CHECK(variable_cost_ars >= 0),
                    confidence REAL NOT NULL CHECK(confidence >= 0 AND confidence <= 1),
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS payments (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    opportunity_id INTEGER NOT NULL REFERENCES opportunities(id),
                    amount_ars REAL NOT NULL CHECK(amount_ars > 0),
                    note TEXT NOT NULL DEFAULT '',
                    received_at TEXT NOT NULL
                )
                """
            )

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def add(self, opportunity: Opportunity) -> int:
        opportunity.validate()
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO opportunities
                (title, source, details, upfront_cost_ars, expected_revenue_ars,
                 variable_cost_ars, confidence, status, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    opportunity.title.strip(), opportunity.source.strip(),
                    opportunity.details.strip(), opportunity.upfront_cost_ars,
                    opportunity.expected_revenue_ars, opportunity.variable_cost_ars,
                    opportunity.confidence, opportunity.status, now, now,
                ),
            )
            return int(cursor.lastrowid)

    def list(self, *, zero_upfront_only: bool = False) -> list[Opportunity]:
        query = "SELECT * FROM opportunities"
        if zero_upfront_only:
            query += " WHERE upfront_cost_ars = 0"
        query += " ORDER BY (expected_revenue_ars - variable_cost_ars) * confidence DESC, id"
        with self._connect() as connection:
            rows = connection.execute(query).fetchall()
        return [
            Opportunity(
                title=row["title"], source=row["source"], details=row["details"],
                upfront_cost_ars=row["upfront_cost_ars"],
                expected_revenue_ars=row["expected_revenue_ars"],
                variable_cost_ars=row["variable_cost_ars"],
                confidence=row["confidence"], status=row["status"],
                opportunity_id=row["id"],
            )
            for row in rows
        ]

    def set_status(self, opportunity_id: int, status: str) -> None:
        if status not in STATUSES:
            raise ValueError(f"status must be one of: {', '.join(sorted(STATUSES))}")
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as connection:
            cursor = connection.execute(
                "UPDATE opportunities SET status = ?, updated_at = ? WHERE id = ?",
                (status, now, opportunity_id),
            )
            if cursor.rowcount == 0:
                raise KeyError(f"opportunity {opportunity_id} does not exist")

    def record_payment(self, opportunity_id: int, amount_ars: float, note: str = "") -> int:
        """Record money actually received; this never initiates a payment."""
        if not math.isfinite(amount_ars) or amount_ars <= 0:
            raise ValueError("amount_ars must be finite and greater than zero")
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as connection:
            exists = connection.execute(
                "SELECT 1 FROM opportunities WHERE id = ?", (opportunity_id,)
            ).fetchone()
            if exists is None:
                raise KeyError(f"opportunity {opportunity_id} does not exist")
            cursor = connection.execute(
                "INSERT INTO payments (opportunity_id, amount_ars, note, received_at) VALUES (?, ?, ?, ?)",
                (opportunity_id, amount_ars, note.strip(), now),
            )
            return int(cursor.lastrowid)

    def summary(self) -> dict[str, float | int]:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT COUNT(*) AS total,
                       SUM(CASE WHEN upfront_cost_ars = 0 THEN 1 ELSE 0 END) AS zero_upfront,
                       SUM(CASE WHEN status = 'won' THEN 1 ELSE 0 END) AS won,
                       SUM(CASE WHEN status = 'won' THEN expected_revenue_ars - variable_cost_ars ELSE 0 END) AS estimated_net_ars_for_won
                FROM opportunities
                """
            ).fetchone()
            cash = connection.execute(
                "SELECT COALESCE(SUM(amount_ars), 0) AS cash_received_ars FROM payments"
            ).fetchone()
        return {
            "total": int(row["total"] or 0),
            "zero_upfront": int(row["zero_upfront"] or 0),
            "won": int(row["won"] or 0),
            "estimated_net_ars_for_won": float(row["estimated_net_ars_for_won"] or 0.0),
            "cash_received_ars": float(cash["cash_received_ars"] or 0.0),
        }


def zero_upfront_candidates(opportunities: Iterable[Opportunity]) -> list[Opportunity]:
    """Return ideas with no initial cost and a positive estimated net amount."""
    candidates = [
        item for item in opportunities
        if item.zero_upfront and item.estimated_net_ars > 0
        and item.status not in {"lost", "rejected"}
    ]
    return sorted(candidates, key=lambda item: item.conservative_score, reverse=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="HUGO MONEY opportunity ledger (no automatic actions)")
    parser.add_argument("--db", default="hugo_income.sqlite3", help="SQLite database path")
    subparsers = parser.add_subparsers(dest="command", required=True)

    add_parser = subparsers.add_parser("add", help="record an opportunity")
    add_parser.add_argument("--title", required=True)
    add_parser.add_argument("--source", required=True)
    add_parser.add_argument("--details", default="")
    add_parser.add_argument("--upfront-cost", type=float, default=0.0)
    add_parser.add_argument("--revenue", type=float, required=True)
    add_parser.add_argument("--variable-cost", type=float, default=0.0)
    add_parser.add_argument("--confidence", type=float, default=0.25)

    list_parser = subparsers.add_parser("list", help="list recorded opportunities")
    list_parser.add_argument("--zero-upfront", action="store_true")

    payment_parser = subparsers.add_parser("payment", help="record money already received")
    payment_parser.add_argument("--opportunity-id", type=int, required=True)
    payment_parser.add_argument("--amount", type=float, required=True)
    payment_parser.add_argument("--note", default="")

    subparsers.add_parser("summary", help="show ledger totals")
    args = parser.parse_args()
    ledger = IncomeLedger(args.db)

    if args.command == "add":
        item_id = ledger.add(Opportunity(
            title=args.title, source=args.source, details=args.details,
            upfront_cost_ars=args.upfront_cost, expected_revenue_ars=args.revenue,
            variable_cost_ars=args.variable_cost, confidence=args.confidence,
        ))
        print(f"Opportunity recorded: #{item_id}. No messages sent and no money spent.")
    elif args.command == "list":
        items = ledger.list(zero_upfront_only=args.zero_upfront)
        for item in items:
            print(
                f"#{item.opportunity_id} [{item.status}] {item.title} | "
                f"source={item.source} | estimated net ARS={item.estimated_net_ars:.2f} | "
                f"zero-upfront={item.zero_upfront}"
            )
        print(f"{len(items)} opportunity/ies")
    elif args.command == "payment":
        payment_id = ledger.record_payment(args.opportunity_id, args.amount, args.note)
        print(f"Payment #{payment_id} recorded as already received. No money was moved.")
    else:
        report = ledger.summary()
        print(
            f"Opportunities: {report['total']} | zero-upfront: {report['zero_upfront']} | "
            f"won leads: {report['won']} | estimated net on won leads ARS: "
            f"{report['estimated_net_ars_for_won']:.2f} | cash actually received ARS: "
            f"{report['cash_received_ars']:.2f}"
        )


if __name__ == "__main__":
    main()
