#!/usr/bin/env python3
"""HUGO Work: safe opportunity triage and proposal drafting.

This first version works with JSON exports from platform-approved sources.
It does not scrape sites, create accounts, accept contracts, submit proposals,
send messages, handle credentials, or move money.
Python 3.10+, standard library only.
"""
from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

STATE = Path("state/hugo_work_state.json")
OUTBOX = Path("state/work_outbox")
SUPPORTED = {
    "data entry": 5, "excel": 5, "spreadsheet": 5, "google sheets": 5,
    "virtual assistant": 4, "product listing": 4, "data cleaning": 4,
    "spanish": 4, "transcription": 3, "customer support": 3,
    "web research": 3, "copywriting": 2, "video editing": 1,
}
RED_FLAGS = (
    "pay to apply", "buy equipment from us", "gift card", "crypto deposit",
    "seed phrase", "bank login", "receive and forward money", "money mule",
    "telegram only", "whatsapp only", "guaranteed daily profit",
)
PROFILE = (
    "Soy una persona responsable y práctica, con experiencia en atención al "
    "cliente, ventas y tareas operativas. Puedo seguir instrucciones, organizar "
    "información y mantener una comunicación clara en español. Antes de empezar "
    "confirmo el alcance, el plazo y el formato de entrega."
)


def load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def save_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def score_job(job: dict[str, Any]) -> tuple[int, list[str], list[str]]:
    text = " ".join(str(job.get(k, "")) for k in ("title", "description", "skills")).lower()
    hits = [skill for skill, weight in SUPPORTED.items() if skill in text]
    flags = [flag for flag in RED_FLAGS if flag in text]
    score = sum(SUPPORTED[h] for h in hits)
    if not job.get("url"):
        score -= 2
    if not job.get("budget") and not job.get("hourly_rate"):
        score -= 1
    if flags:
        score = -100
    return score, hits, flags


def assess_feasibility(job: dict[str, Any], available_equipment: tuple[str, ...] = ("mobile_phone",)) -> tuple[str, list[str]]:
    """Check explicit equipment requirements; never assume unknown requirements are met."""
    required = {str(x).strip().lower() for x in job.get("required_equipment", [])}
    text = " ".join(str(job.get(k, "")) for k in ("title", "description", "requirements")).lower()
    if any(term in text for term in ("computer required", "laptop required", "desktop required",
                                     "must have a computer", "pc required", "computer is required")):
        required.add("computer")
    aliases = {"pc": "computer", "desktop": "computer", "laptop": "computer",
               "notebook": "computer", "phone": "mobile_phone", "smartphone": "mobile_phone"}
    required = {aliases.get(x, x) for x in required}
    available = {aliases.get(str(x).strip().lower(), str(x).strip().lower())
                 for x in available_equipment}
    missing = sorted(required - available)
    return ("BLOCKED" if missing else "FEASIBLE"), missing


def make_proposal(job: dict[str, Any], hits: list[str]) -> str:
    title = str(job.get("title", "el proyecto")).strip()
    skills = ", ".join(hits[:4]) if hits else "tareas operativas"
    return (
        f"Hola. Me interesa colaborar en {title}.\\n\\n"
        f"Mi experiencia en ventas, atención al cliente y tareas operativas "
        f"me ayuda a trabajar con orden y responsabilidad. Vi que el proyecto "
        f"requiere {skills}; puedo seguir el proceso indicado y entregar el "
        f"trabajo en el formato acordado.\\n\\n"
        "Para confirmar que entendí bien: ¿cuál es el resultado esperado y "
        "cuál es el plazo?\\n\\n"
        "Saludos."
    )

def scan(input_path: Path, min_score: int) -> int:
    jobs = load_json(input_path, [])
    if not isinstance(jobs, list):
        raise SystemExit("El archivo debe contener una lista JSON de oportunidades.")
    state = load_json(STATE, {"seen": [], "history": []})
    seen = set(state.get("seen", []))
    ranked = []
    now = datetime.now(timezone.utc).isoformat()
    for job in jobs:
        if not isinstance(job, dict) or not job.get("id"):
            continue
        jid = str(job["id"])
        score, hits, flags = score_job(job)
        feasibility, missing_equipment = assess_feasibility(job)
        if jid in seen or score < min_score or feasibility == "BLOCKED":
            continue
        ranked.append({
            "id": jid, "platform": job.get("platform", "unknown"),
            "title": job.get("title", "(sin título)"), "url": job.get("url", ""),
            "score": score, "matched_skills": hits, "risk_flags": flags,
            "budget": job.get("budget", job.get("hourly_rate", "No informado")),
            "proposal_draft": make_proposal(job, hits),
            "feasibility": feasibility, "missing_equipment": missing_equipment,
            "status": "DRAFT_REVIEW_REQUIRED", "scanned_at": now,
        })
        seen.add(jid)
    ranked.sort(key=lambda x: x["score"], reverse=True)
    OUTBOX.mkdir(parents=True, exist_ok=True)
    for item in ranked:
        safe_id = re.sub(r"[^A-Za-z0-9_.-]", "_", item["id"])[:80]
        save_json(OUTBOX / f"{safe_id}.json", item)
    state["seen"] = sorted(seen)
    state.setdefault("history", []).append({
        "scanned_at": now, "input": str(input_path),
        "new_drafts": len(ranked),
    })
    save_json(STATE, state)
    print(json.dumps({"new_drafts": len(ranked), "outbox": str(OUTBOX),
                      "items": ranked}, ensure_ascii=False, indent=2))
    return len(ranked)


def report() -> None:
    files = sorted(OUTBOX.glob("*.json")) if OUTBOX.exists() else []
    items = [load_json(p, {}) for p in files]
    print(json.dumps({
        "drafts_waiting_for_review": len(items),
        "platform_submissions": 0,
        "contracts_accepted": 0,
        "payments_received": 0,
        "money_transferred": 0,
        "note": "Los borradores no son postulaciones ni ingresos cobrados.",
    }, ensure_ascii=False, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser(description="HUGO Work: oportunidades y borradores seguros")
    sub = parser.add_subparsers(dest="command", required=True)
    p_scan = sub.add_parser("scan", help="Evalúa un JSON obtenido por una fuente permitida")
    p_scan.add_argument("input", type=Path)
    p_scan.add_argument("--min-score", type=int, default=4)
    sub.add_parser("report", help="Muestra el estado del módulo")
    args = parser.parse_args()
    if args.command == "scan":
        scan(args.input, args.min_score)
    else:
        report()


if __name__ == "__main__":
    main()
