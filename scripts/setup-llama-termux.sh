#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
LLAMA_DIR="$ROOT/llama.cpp"
MODEL_DIR="$ROOT/models"
MODEL="$MODEL_DIR/qwen2.5-0.5b-instruct-q4_k_m.gguf"
MODEL_URL="https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/main/qwen2.5-0.5b-instruct-q4_k_m.gguf"
MODEL_SHA256="74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db"
TMP_MODEL="$MODEL.tmp"

cleanup() { rm -f "$TMP_MODEL"; }
trap cleanup EXIT

pkg update -y
pkg install -y cmake clang git wget curl coreutils termux-api libandroid-spawn

# Compilar puede consumir varios GB entre fuentes y archivos temporales.
AVAILABLE_KB="$(df -Pk "$ROOT" | awk 'NR==2 {print $4}')"
if [ -z "$AVAILABLE_KB" ] || [ "$AVAILABLE_KB" -lt 3145728 ]; then
  echo "Espacio insuficiente: se recomiendan al menos 3 GiB libres antes de compilar." >&2
  exit 1
fi

if [ ! -d "$LLAMA_DIR/.git" ]; then
  git clone https://github.com/ggml-org/llama.cpp "$LLAMA_DIR"
fi
cmake -S "$LLAMA_DIR" -B "$LLAMA_DIR/build" -DCMAKE_BUILD_TYPE=Release
cmake --build "$LLAMA_DIR/build" --config Release -j2

mkdir -p "$MODEL_DIR"
if [ ! -s "$MODEL" ]; then
  wget -O "$TMP_MODEL" "$MODEL_URL"
  mv "$TMP_MODEL" "$MODEL"
fi

# Verificar tanto descargas nuevas como modelos que ya estaban en disco.
if ! echo "$MODEL_SHA256  $MODEL" | sha256sum -c -; then
  rm -f "$MODEL"
  echo "El modelo no pasó la verificación SHA-256. Volvé a ejecutar el instalador." >&2
  exit 1
fi

echo "Instalación terminada. Modelo verificado: $MODEL"
echo "Iniciá con: bash scripts/hugo-watchdog.sh"
