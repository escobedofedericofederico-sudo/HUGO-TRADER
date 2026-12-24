#!/data/data/com.termux/files/usr/bin/bash
# Mantiene llama-server activo con reintentos limitados y backoff.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SERVER="$ROOT/llama.cpp/build/bin/llama-server"
MODEL="$ROOT/models/qwen2.5-0.5b-instruct-q4_k_m.gguf"
LOG="$ROOT/state/llama-server.log"
mkdir -p "$ROOT/state"
if [ ! -x "$SERVER" ] || [ ! -s "$MODEL" ]; then
  echo "Falta compilar llama.cpp o descargar el modelo. Ejecutá: bash scripts/setup-llama-termux.sh" >&2
  exit 1
fi
WAKELOCK=0
if command -v termux-wake-lock >/dev/null 2>&1; then termux-wake-lock && WAKELOCK=1 || true; fi
cleanup() {
  if [ "$WAKELOCK" -eq 1 ] && command -v termux-wake-unlock >/dev/null 2>&1; then termux-wake-unlock || true; fi
}
trap cleanup EXIT INT TERM
DELAY=5
for attempt in 1 2 3 4 5; do
  echo "[$(date -Iseconds)] Inicio llama-server, intento $attempt" >> "$LOG"
  "$SERVER" -m "$MODEL" --host 127.0.0.1 --port 8080 -t 2 -c 1024 >> "$LOG" 2>&1
  code=$?
  echo "[$(date -Iseconds)] llama-server terminó (código $code)" >> "$LOG"
  [ "$attempt" -eq 5 ] && break
  sleep "$DELAY"
  DELAY=$((DELAY * 2))
  [ "$DELAY" -gt 60 ] && DELAY=60
done
echo "Se agotaron los 5 intentos. Revisá $LOG" >&2
exit 1
