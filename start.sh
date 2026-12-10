#!/usr/bin/env bash
# Usage: ./start.sh          development (hot reload, UI on :5173, API on :8000)
#        ./start.sh --prod   production-style (built UI served by the API on :8000)
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

echo "=== AutoLogik ==="
echo "→ Installing Python dependencies..."
python3 -m pip install -r requirements.txt -q

if [[ "${1:-}" == "--prod" ]]; then
  echo "→ Building frontend..."
  (cd frontend && npm ci --silent && npm run build --silent)
  echo "→ AutoLogik on http://localhost:8000  (docs: /docs)"
  exec python3 -m uvicorn backend.main:app --host 0.0.0.0 --port 8000
fi

PIDS=()
cleanup() { kill "${PIDS[@]}" 2>/dev/null || true; echo "Stopped."; }
trap cleanup EXIT INT TERM

python3 -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000 &
PIDS+=($!)

echo "→ Installing frontend dependencies..."
(cd frontend && npm install --silent && exec npm run dev) &
PIDS+=($!)

echo ""
echo "  UI:       http://localhost:5173"
echo "  API docs: http://localhost:8000/docs"
echo "  Ctrl+C to stop"
wait
