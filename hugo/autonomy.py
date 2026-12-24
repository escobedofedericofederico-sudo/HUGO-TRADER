"""Bounded, persistent autonomy loop for HUGO.

HUGO chooses and records its next local planning task. It does not execute
shell commands, access accounts, send messages, accept work, or move money.
"""
from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from .local_llm import ask

ACTIONS = {"research_income", "review_learning", "improve_project", "rest"}
DEFAULT_GOAL = (
    "Encontrar caminos legales, realistas y de bajo costo para generar ingresos "
    "desde un teléfono Android, priorizando tareas verificables y evitando estafas."
)


def _read_state(path: Path) -> dict:
    if not path.exists():
        return {"goal": DEFAULT_GOAL, "cycles": [], "completed_tasks": []}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("state root must be an object")
        data.setdefault("goal", DEFAULT_GOAL)
        data.setdefault("cycles", [])
        data.setdefault("completed_tasks", [])
        return data
    except (OSError, json.JSONDecodeError, ValueError):
        backup = path.with_suffix(path.suffix + ".corrupt")
        if not backup.exists():
            path.replace(backup)
        return {"goal": DEFAULT_GOAL, "cycles": [], "completed_tasks": []}


def _parse_decision(raw: str) -> dict:
    text = raw.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[-1].rsplit("```", 1)[0].strip()
    try:
        item = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError("El modelo no devolvió JSON válido.") from exc
    if not isinstance(item, dict):
        raise ValueError("La decisión debe ser un objeto JSON.")
    action = str(item.get("action", "rest")).strip()
    if action not in ACTIONS:
        action = "rest"
    clean = {
        "action": action,
        "reason": str(item.get("reason", "Sin explicación."))[:600],
        "next_task": str(item.get("next_task", "Revisar el objetivo y definir el siguiente paso."))[:600],
        "success_check": str(item.get("success_check", "Resultado verificable registrado."))[:300],
    }
    if action == "rest":
        clean["next_task"] = "Esperar nueva información o una nueva ejecución del ciclo."
    return clean


def run_cycle(goal: str = DEFAULT_GOAL, state_dir: str | Path = "state",
              ask_fn: Callable[[str], str] = ask) -> dict:
    directory = Path(state_dir)
    directory.mkdir(parents=True, exist_ok=True)
    state_path = directory / "autonomy_state.json"
    log_path = directory / "autonomy_log.jsonl"
    state = _read_state(state_path)
    history = state["cycles"][-5:]
    prompt = (
        "Elegí la siguiente tarea útil para HUGO. Respondé SOLO un objeto JSON "
        "con claves action, reason, next_task, success_check. "
        "action debe ser una de: research_income, review_learning, improve_project, rest. "
        "Elegí research_income para investigar oportunidades legítimas de ingreso; "
        "review_learning para revisar resultados de simulación; improve_project "
        "para proponer una mejora técnica pequeña; rest si falta información. "
        "No afirmes que investigaste, ejecutaste, cobraste o modificaste nada. "
        "No pidas credenciales. No propongas transferencias, trading real, "
        "crear cuentas, aceptar contratos ni enviar mensajes. Solo elegí y "
        "describí una tarea local que una persona pueda verificar.\n"
        f"OBJETIVO: {goal}\nHISTORIAL RECIENTE: "
        f"{json.dumps(history, ensure_ascii=False)}\n"
        f"TAREAS MARCADAS COMO COMPLETADAS: "
        f"{json.dumps(state['completed_tasks'][-10:], ensure_ascii=False)}"
    )
    try:
        decision = _parse_decision(ask_fn(prompt))
        model_error = None
    except (RuntimeError, ValueError, OSError) as exc:
        decision = {
            "action": "rest",
            "reason": "No hubo una respuesta válida del modelo local.",
            "next_task": "Comprobar que llama.cpp esté activo y volver a ejecutar el ciclo.",
            "success_check": "python -m hugo pulse muestra el servidor en línea.",
        }
        model_error = str(exc)[:300]

    cycle = {
        "cycle": len(state["cycles"]) + 1,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "goal": goal,
        **decision,
        "executed": False,
        "execution_note": "Decisión registrada; no se ejecutaron acciones externas ni comandos.",
    }
    if model_error:
        cycle["model_error"] = model_error
    state["goal"] = goal
    state["cycles"].append(cycle)
    state["cycles"] = state["cycles"][-100:]
    state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with log_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(cycle, ensure_ascii=False) + "\n")
    return cycle


def run_loop(goal: str = DEFAULT_GOAL, state_dir: str | Path = "state",
             interval_seconds: int = 300, max_cycles: int = 0,
             cycle_fn: Callable[..., dict] = run_cycle,
             sleep_fn: Callable[[float], None] = time.sleep,
             emit_fn: Callable[[dict], None] | None = None) -> int:
    """Repeat local planning; max_cycles=0 runs until interrupted.

    A 5-minute default interval limits heat, battery drain and repeated inference.
    Three consecutive local-model failures stop the loop instead of spinning.
    """
    if interval_seconds < 60:
        raise ValueError("El intervalo mínimo es 60 segundos para cuidar el teléfono.")
    if max_cycles < 0:
        raise ValueError("--cycles no puede ser negativo.")
    completed = 0
    consecutive_errors = 0
    while max_cycles == 0 or completed < max_cycles:
        result = cycle_fn(goal, state_dir)
        completed += 1
        if emit_fn:
            emit_fn(result)
        if result.get("model_error"):
            consecutive_errors += 1
            if consecutive_errors >= 3:
                break
        else:
            consecutive_errors = 0
        if max_cycles and completed >= max_cycles:
            break
        sleep_fn(interval_seconds)
    return completed


def main() -> None:
    import argparse
    parser = argparse.ArgumentParser(description="Ciclo autónomo local y acotado de HUGO")
    parser.add_argument("--goal", default=DEFAULT_GOAL)
    parser.add_argument("--state-dir", default="state")
    args = parser.parse_args()
    result = run_cycle(args.goal, args.state_dir)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
