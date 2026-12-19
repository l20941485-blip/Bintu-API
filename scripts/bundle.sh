#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

HOST="${HOST:-127.0.0.1}"
PORT="${PORT:-8000}"
REBUILD_WEB="${REBUILD_WEB:-0}"

if [[ "${1:-}" == "--build" ]]; then
  REBUILD_WEB="1"
fi

if [[ -x ".venv1/Scripts/python.exe" ]]; then
  PYTHON_BIN=".venv1/Scripts/python.exe"
elif [[ -x ".venv1/bin/python" ]]; then
  PYTHON_BIN=".venv1/bin/python"
elif command -v python3 >/dev/null 2>&1; then
  PYTHON_BIN="python3"
else
  PYTHON_BIN="python"
fi

if [[ "$REBUILD_WEB" == "1" || ! -f "web/dist/index.html" ]]; then
  echo "Building Bintu web bundle (web/dist)..."
  (
    cd web
    if [[ ! -d "node_modules" ]]; then
      npm ci
    fi
    npm run build
  )
fi

echo "Starting unified Bintu server at http://${HOST}:${PORT}"
exec "$PYTHON_BIN" -m uvicorn main:app --host "$HOST" --port "$PORT"
