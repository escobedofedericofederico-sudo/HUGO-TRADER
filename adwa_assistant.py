"""Adwa task assistant for HUGO.

Prepares task checklists and truthful scripts. It never fabricates personal
recordings/photos, submits work, accepts consent, or accesses an Adwa account.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

MEDIA_RULES = {
    "selfie_video": {
        "needs_human_capture": True,
        "synthetic_submission_allowed": False,
        "note": "La persona colaboradora debe grabar su propio video y voz.",
    },
    "photo_capture": {
        "needs_human_capture": True,
        "synthetic_submission_allowed": False,
        "note": "Usar fotos originales tomadas del objeto/lugar solicitado.",
    },
    "voice_recording": {
        "needs_human_capture": True,
        "synthetic_submission_allowed": False,
        "note": "Grabar la voz real de la persona; no clonar ni sustituir la voz.",
    },
    "text_or_labeling": {
        "needs_human_capture": False,
        "synthetic_submission_allowed": False,
        "note": "Seguir la guía y responder con trabajo propio y verificable.",
    },
}


def classify_task(brief: str) -> str:
    text = brief.lower()
    if any(word in text for word in ("selfie", "on camera", "video de rostro", "cara a cámara")):
        return "selfie_video"
    if any(word in text for word in ("take photos", "photograph", "fotos", "fotografiar")):
        return "photo_capture"
    if any(word in text for word in ("voice", "read aloud", "aloud", "voz", "leer en voz")):
        return "voice_recording"
    return "text_or_labeling"


def build_task_plan(brief: str) -> dict:
    if not brief.strip():
        raise ValueError("La consigna de la tarea está vacía.")
    kind = classify_task(brief)
    rule = MEDIA_RULES[kind]
    return {
        "task_type": kind,
        "brief": brief.strip(),
        "human_capture_required": rule["needs_human_capture"],
        "synthetic_submission_allowed": rule["synthetic_submission_allowed"],
        "image_generation": (
            "Solo referencias de práctica; nunca reemplazar fotos reales solicitadas."
            if kind == "photo_capture" else
            "No generar imágenes para presentarlas como evidencia personal."
        ),
        "checklist": [
            "Leer la consigna completa, el pago, el plazo y el consentimiento.",
            "No aceptar la tarea hasta comprender el uso de los datos.",
            rule["note"],
            "Comprobar encuadre, luz, audio, duración y formato exigidos.",
            "Revisar el material antes de enviarlo desde la cuenta del colaborador.",
        ],
        "submission": "MANUAL_USER_REVIEW_REQUIRED",
        "payment": "NOT_EARNED_UNTIL_APPROVED",
    }


def save_plan(plan: dict, path: str | Path = "state/adwa_task_plan.json") -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="HUGO — preparador seguro de tareas Adwa")
    parser.add_argument("--brief", required=True, help="Texto de la consigna visible de Adwa")
    parser.add_argument("--output", default="state/adwa_task_plan.json")
    args = parser.parse_args()
    plan = build_task_plan(args.brief)
    save_plan(plan, args.output)
    print(json.dumps(plan, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
