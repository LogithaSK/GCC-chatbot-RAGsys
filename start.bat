@echo off
REM Starts backend (port 8000) and frontend (port 5173) in two windows.
start "GCC Backend" cmd /k "cd /d %~dp0backend && (if not exist .env copy .env.example .env) && python -m venv .venv 2>nul & .venv\Scripts\python -m pip install -q -r requirements.txt && .venv\Scripts\python -m uvicorn main:app --reload --port 8000"
start "GCC Frontend" cmd /k "cd /d %~dp0frontend && npm install && npm run dev"
echo Open http://localhost:5173  (make sure Ollama is running: ollama serve)
