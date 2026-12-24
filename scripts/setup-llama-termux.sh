#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
LLAMA_DIR="$ROOT/llama.cpp"
MODEL_DIR="$ROOT/models"
MODEL="$MODEL_DIR/qwen2.5-0.5b-instruct-q4_k_m.gguf"

pkg update -y
pkg install -y cmake clang git wget curl termux-api libandroid-spawn
if [ ! -d "$LLAMA_DIR/.git" ]; then
  git clone https://github.com/ggml-org/llama.cpp "$LLAMA_DIR"
fi
cmake -S "$LLAMA_DIR" -B "$LLAMA_DIR/build" -DCMAKE_BUILD_TYPE=Release
cmake --build "$LLAMA_DIR/build" --config Release -j2
mkdir -p "$MODEL_DIR"
if [ ! -s "$MODEL" ]; then
  wget -O "$MODEL.tmp" "https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/main/qwen2.5-0.5b-instruct-q4_k_m.gguf"
  echo "74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db  $MODEL.tmp" | sha256sum -c -
  mv "$MODEL.tmp" "$MODEL"
fi
echo "Instalación terminada. Modelo: $MODEL"
echo "Iniciá con: bash scripts/hugo-watchdog.sh"
