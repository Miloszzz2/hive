#!/usr/bin/env bash
# Run the API and the Vite dev server together. Ctrl-C stops both.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
cd "$root"

python3 -m uvicorn server.app:app --host 127.0.0.1 --port 8000 &
api_pid=$!
cleanup() {
  kill "$api_pid" 2>/dev/null || true
}
trap cleanup EXIT

cd web
if [[ ! -d node_modules ]]; then
  npm install
fi
npm run dev
