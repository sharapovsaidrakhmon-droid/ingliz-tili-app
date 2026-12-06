#!/usr/bin/env bash
# One-time setup for making lessons: Python packages + two German Piper voices (ONNX, from Hugging Face):
# de_DE-thorsten-medium (a man: words, sentences, questions, dialog A lines) and de_DE-kerstin-low (a woman: answers, dialog B).
# The voices are data files (ONNX), not code. Run the Python tools with `python3 -I`.
set -euo pipefail
TTS="${TTS_DIR:-$HOME/.cache/de-tts}"
mkdir -p "$TTS"
python3 -c "import piper_tts, numpy" 2>/dev/null || pip install --quiet --break-system-packages "piper-tts==1.9.0"
python3 -c "import playwright" 2>/dev/null || pip install --quiet --break-system-packages playwright
for vq in thorsten/medium kerstin/low; do
  v="${vq%/*}"; q="${vq#*/}"
  for f in "de_DE-$v-$q.onnx" "de_DE-$v-$q.onnx.json"; do
    if [ ! -s "$TTS/$f" ]; then
      curl -sSL --fail --retry 3 -o "$TTS/$f.part" "https://huggingface.co/rhasspy/piper-voices/resolve/main/de/de_DE/$v/$q/$f"
      mv "$TTS/$f.part" "$TTS/$f"
    fi
  done
done
command -v ffmpeg >/dev/null || { echo "ffmpeg is required" >&2; exit 1; }
echo "ready: German voices in $TTS"
