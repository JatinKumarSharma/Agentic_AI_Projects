#!/usr/bin/env bash
# Start PVSE Studio locally.
#   --desktop  open the PVSE Studio desktop window (Electron starts the engine itself)
#   (default)  engine API on :8000 and the web UI on :3000
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
MODE="${1:-}"

PY="${PVSE_PYTHON:-}"
if [ -z "$PY" ]; then
  for candidate in "$ROOT/.venv/bin/python" "$ROOT/.venv/Scripts/python.exe"; do
    if [ -x "$candidate" ]; then PY="$candidate"; break; fi
  done
fi
PY="${PY:-python3}"

API_PORT="${PVSE_API_PORT:-8000}"
UI_PORT="${PVSE_UI_PORT:-3000}"

if [ ! -d "$ROOT/pvse-studio/node_modules" ]; then
  echo "Installing studio UI packages..."
  npm --prefix "$ROOT/pvse-studio" install --no-audit --no-fund
fi
if [ ! -f "$ROOT/renderer/dist/render-worker.js" ]; then
  echo "Installing and building the video renderer..."
  (cd "$ROOT/renderer" && npm install --no-audit --no-fund && npm run build)
fi

if [ "$MODE" = "--desktop" ]; then
  if [ ! -f "$ROOT/pvse-studio/dist/main/index.js" ] || [ ! -f "$ROOT/pvse-studio/dist/renderer/index.html" ]; then
    echo "Building the PVSE Studio desktop app..."
    npm --prefix "$ROOT/pvse-studio" run build:main
    npm --prefix "$ROOT/pvse-studio" run build:web
  fi
  ELECTRON="$ROOT/pvse-studio/node_modules/.bin/electron"
  if [ ! -x "$ELECTRON" ]; then
    echo "Electron is not installed; run npm install in pvse-studio." >&2
    exit 1
  fi
  cd "$ROOT/pvse-studio"
  shift
  PVSE_ROOT="$ROOT" PVSE_API_PORT="$API_PORT" exec "$ELECTRON" . "$@"
fi

API_PID=""
if curl -fsS "http://127.0.0.1:$API_PORT/api/v1/health" >/dev/null 2>&1; then
  echo "Engine API is already running on http://127.0.0.1:$API_PORT."
else
  echo "Starting engine API on http://127.0.0.1:$API_PORT ..."
  "$PY" -m uvicorn pvse.api.main:app --host 127.0.0.1 --port "$API_PORT" &
  API_PID=$!
fi
trap 'if [ -n "$API_PID" ]; then kill "$API_PID" 2>/dev/null || true; fi' EXIT INT TERM

for _ in $(seq 1 60); do
  if curl -fsS "http://127.0.0.1:$API_PORT/api/v1/health" >/dev/null 2>&1; then break; fi
  sleep 0.5
done

echo "Open http://127.0.0.1:$UI_PORT in your browser (Ctrl+C stops both servers)."
PVSE_API_URL="http://127.0.0.1:$API_PORT" npm --prefix "$ROOT/pvse-studio" run dev -- \
  --host 127.0.0.1 --port "$UI_PORT" --strictPort
