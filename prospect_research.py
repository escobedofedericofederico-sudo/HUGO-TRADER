"""HUGO MONEY prospect research: evidence-backed local leads and unsent proposal drafts.

This module stores public business information supplied by the operator.
It does not browse the web, contact businesses, publish, or process payments.
Python 3.10+, standard library only.
"""
from __future__ import annotations

import argparse
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path


@dataclass(frozen=True)
class Prospect:
    name: str
    area: str
    category: str
    evidence: str
    evidence_url: str
    public_contact: str = ""
    hypothesis: str = "Possible need to improve product promotion; not yet validated."
    status: str = "candidate"

    def validate(self) -> None:
        for field in ("name", "area", "category", "evidence", "evidence_url"):
            if not getattr(self, field).strip():
                raise ValueError(f"{field} cannot be empty")
        if self.status not in {"candidate", "reviewed", "contacted", "interested", "declined", "client"}:
            raise ValueError("invalid prospect status")


class ProspectResearch:
    """Small CRM for evidence, hypotheses and proposal drafts; no outbound actions."""

    def __init__(self, database: str | Path = "hugo_income.sqlite3") -> None:
        self.database = str(database)
        if self.database != ":memory:":
            Path(self.database).parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS prospects (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    area TEXT NOT NULL,
                    category TEXT NOT NULL,
                    evidence TEXT NOT NULL,
                    evidence_url TEXT NOT NULL,
                    public_contact TEXT NOT NULL DEFAULT '',
                    hypothesis TEXT NOT NULL,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
            """)

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.database)
        db.row_factory = sqlite3.Row
        return db

    def add(self, prospect: Prospect) -> int:
        prospect.validate()
        with self._connect() as db:
            cursor = db.execute(
                """INSERT INTO prospects
                (name, area, category, evidence, evidence_url, public_contact,
                 hypothesis, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (prospect.name.strip(), prospect.area.strip(), prospect.category.strip(),
                 prospect.evidence.strip(), prospect.evidence_url.strip(),
                 prospect.public_contact.strip(), prospect.hypothesis.strip(),
                 prospect.status, datetime.now(timezone.utc).isoformat()),
            )
            return int(cursor.lastrowid)

    def get(self, prospect_id: int) -> dict[str, str | int]:
        with self._connect() as db:
            row = db.execute("SELECT * FROM prospects WHERE id = ?", (prospect_id,)).fetchone()
        if row is None:
            raise KeyError(f"prospect {prospect_id} does not exist")
        return dict(row)

    def list(self) -> list[dict[str, str | int]]:
        with self._connect() as db:
            return [dict(row) for row in db.execute(
                "SELECT * FROM prospects ORDER BY id"
            ).fetchall()]

    @staticmethod
    def fit_score(prospect: dict[str, str | int]) -> int:
        """Transparent 0-4 research-priority score, not likelihood of purchase."""
        score = 1  # a specific, source-backed business was identified
        if prospect["public_contact"].strip():
            score += 1
        if prospect["evidence_url"].startswith(("https://", "http://")):
            score += 1
        if prospect["hypothesis"].strip():
            score += 1
        return score

    @staticmethod
    def product_post(prospect: dict[str, str | int], product: str, price_ars: int) -> str:
        if not product.strip():
            raise ValueError("product cannot be empty")
        if price_ars <= 0:
            raise ValueError("price_ars must be greater than zero")
        return (
            f"{product.strip()} 🦖\\n"
            f"Precio publicado: ${price_ars:,.0f}\\n"
            "Consultá disponibilidad y coordiná retiro o envío directamente con el comercio.\\n"
            f"{prospect['name']} · {prospect['area']}"
        )

    @staticmethod
    def proposal_draft(prospect: dict[str, str | int]) -> str:
        return (
            f"Hola, ¿cómo están? Soy Federico. Vi la información pública de "
            f"{prospect['name']} y me llamó la atención su propuesta de {prospect['category'].lower()}. "
            "Estoy ofreciendo una prueba chica para comercios: preparar tres publicaciones "
            "promocionales listas para Instagram o WhatsApp, usando productos y datos que ustedes "
            "me indiquen. Antes de hacer nada, les mostraría una muestra para que evalúen el estilo. "
            "Si les sirve, coordinamos alcance y precio; si no, no hay compromiso. "
            "¿Les interesaría que les pase una idea?"
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="HUGO MONEY prospect research (drafts only)")
    parser.add_argument("--db", default="hugo_income.sqlite3")
    commands = parser.add_subparsers(dest="command", required=True)
    add = commands.add_parser("add", help="store a public, source-backed prospect")
    for name in ("name", "area", "category", "evidence", "evidence-url"):
        add.add_argument("--" + name, required=True)
    add.add_argument("--public-contact", default="")
    add.add_argument("--hypothesis", default="Possible need to improve product promotion; not yet validated.")
    draft = commands.add_parser("draft", help="print an unsent proposal draft")
    draft.add_argument("--id", type=int, required=True)
    post = commands.add_parser("post", help="create an unsent product-post draft")
    post.add_argument("--id", type=int, required=True)
    post.add_argument("--product", required=True)
    post.add_argument("--price", type=int, required=True)
    listing = commands.add_parser("list", help="list stored prospects")
    args = parser.parse_args()
    research = ProspectResearch(args.db)

    if args.command == "add":
        prospect_id = research.add(Prospect(
            name=args.name, area=args.area, category=args.category,
            evidence=args.evidence, evidence_url=args.evidence_url,
            public_contact=args.public_contact, hypothesis=args.hypothesis,
        ))
        print(f"Prospect recorded: #{prospect_id}. No contact was made.")
    elif args.command == "draft":
        prospect = research.get(args.id)
        print(f"Evidence completeness: {research.fit_score(prospect)}/4 (not a sales probability)")
        print("Evidence:", prospect["evidence"])
        print("Hypothesis:", prospect["hypothesis"])
        print("\\nUNSENT DRAFT\\n")
        print(research.proposal_draft(prospect))
    elif args.command == "post":
        prospect = research.get(args.id)
        print("UNSENT PRODUCT POST\\n")
        print(research.product_post(prospect, args.product, args.price))
    else:
        for prospect in research.list():
            print(f"#{prospect['id']} {prospect['name']} | {prospect['area']} | "
                  f"priority={research.fit_score(prospect)}/4 | status={prospect['status']}")
        print("No prospects were contacted.")


if __name__ == "__main__":
    main()
