#!/usr/bin/env bash
# One-time setup for making lessons: Python packages + the Kokoro voice model (~350 MB, from GitHub releases).
set -euo pipefail
TTS="${TTS_DIR:-$HOME/.cache/ingliz-tts}"
mkdir -p "$TTS"
python3 -c "import kokoro_onnx, numpy" 2>/dev/null || pip install --quiet --break-system-packages "kokoro-onnx==0.6.1"
python3 -c "import playwright" 2>/dev/null || pip install --quiet --break-system-packages playwright
for f in kokoro-v1.0.onnx voices-v1.0.bin; do
  if [ ! -s "$TTS/$f" ]; then
    curl -sSL --fail --retry 3 -o "$TTS/$f.part" "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/$f"
    mv "$TTS/$f.part" "$TTS/$f"
  fi
done
command -v ffmpeg >/dev/null || { echo "ffmpeg is required" >&2; exit 1; }
echo "ready: voice model in $TTS"
