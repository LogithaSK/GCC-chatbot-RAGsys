#!/usr/bin/env bash
# Starts backend (port 8000) and frontend (port 5173). Ctrl+C stops both.
set -e
ROOT="$(cd "$(dirname "$0")" && pwd)"
trap 'kill 0' EXIT

cd "$ROOT/backend"
[ -f .env ] || cp .env.example .env
[ -d .venv ] || python3 -m venv .venv
.venv/bin/pip install -q -r requirements.txt
.venv/bin/python -m uvicorn main:app --reload --port 8000 &

cd "$ROOT/frontend"
npm install
npm run dev &

echo "Open http://localhost:5173  (make sure Ollama is running: ollama serve)"
wait
