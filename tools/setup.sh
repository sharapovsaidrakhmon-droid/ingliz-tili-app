#!/usr/bin/env bash
# One-time setup for making lessons: Python packages + two Russian Piper voices (ONNX, ~63 MB each, from Hugging Face).
# The voices are data files (ONNX), not code. Run the Python tools with `python3 -I`.
set -euo pipefail
TTS="${TTS_DIR:-$HOME/.cache/rus-tts}"
mkdir -p "$TTS"
python3 -c "import piper_tts, numpy" 2>/dev/null || pip install --quiet --break-system-packages "piper-tts==1.9.0"
python3 -c "import playwright" 2>/dev/null || pip install --quiet --break-system-packages playwright
for v in irina dmitri; do
  for f in "ru_RU-$v-medium.onnx" "ru_RU-$v-medium.onnx.json"; do
    if [ ! -s "$TTS/$f" ]; then
      curl -sSL --fail --retry 3 -o "$TTS/$f.part" "https://huggingface.co/rhasspy/piper-voices/resolve/main/ru/ru_RU/$v/medium/$f"
      mv "$TTS/$f.part" "$TTS/$f"
    fi
  done
done
command -v ffmpeg >/dev/null || { echo "ffmpeg is required" >&2; exit 1; }
echo "ready: Russian voices in $TTS"
