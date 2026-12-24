"""Local llama.cpp client. Uses only Python's standard library."""
from __future__ import annotations
import json
import os
import shutil
import subprocess
import urllib.error
import urllib.request
from pathlib import Path

BASE_URL = os.environ.get("HUGO_LLM_URL", "http://127.0.0.1:8080").rstrip("/")
MODEL_NAME = os.environ.get("HUGO_LLM_MODEL", "qwen2.5-0.5b-instruct-q4_k_m.gguf")


def server_status(timeout: float = 2.0) -> dict:
    try:
        req = urllib.request.Request(BASE_URL + "/health", headers={"Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as response:
            body = response.read(4096).decode("utf-8", "replace")
            return {"online": response.status == 200, "url": BASE_URL, "detail": body[:300]}
    except (OSError, urllib.error.URLError) as exc:
        return {"online": False, "url": BASE_URL, "detail": str(exc)}


def ask(prompt: str, attempts: int = 3, timeout: int = 90) -> str:
    prompt = str(prompt).strip()
    if not prompt:
        raise ValueError("La consulta está vacía.")
    if not 1 <= attempts <= 3:
        raise ValueError("Se permiten entre 1 y 3 intentos.")
    payload = json.dumps({
        "model": MODEL_NAME,
        "messages": [
            {"role": "system", "content": "Sos HUGO, un asistente útil. Respondé en español claro. No inventes acciones, ingresos ni resultados."},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.4,
        "max_tokens": 400,
        "stream": False,
    }).encode("utf-8")
    last_error = None
    for attempt in range(attempts):
        try:
            req = urllib.request.Request(
                BASE_URL + "/v1/chat/completions", data=payload,
                headers={"Content-Type": "application/json", "Accept": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=timeout) as response:
                data = json.loads(response.read().decode("utf-8"))
            return data["choices"][0]["message"]["content"].strip()
        except (OSError, urllib.error.URLError, KeyError, IndexError, ValueError) as exc:
            last_error = exc
    raise RuntimeError(f"No se pudo obtener respuesta tras {attempts} intentos: {last_error}")


def device_snapshot() -> dict:
    mem = {}
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            key, value = line.split(":", 1)
            if key in {"MemTotal", "MemAvailable"}:
                mem[key] = value.strip()
    except (OSError, ValueError):
        pass
    battery = {"available": False, "note": "Termux:API no disponible; batería desconocida."}
    if shutil.which("termux-battery-status"):
        try:
            result = subprocess.run(["termux-battery-status"], capture_output=True, text=True, timeout=4, check=True)
            battery = {"available": True, **json.loads(result.stdout)}
        except (OSError, subprocess.SubprocessError, json.JSONDecodeError):
            battery = {"available": False, "note": "No se pudo consultar la batería; estado desconocido."}
    return {"memory": mem or {"note": "Memoria no disponible"}, "battery": battery}
