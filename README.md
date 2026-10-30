# GCC Public Grievance Chatbot

React (Vite) frontend + FastAPI backend, merged into one project.

```
Browser :5173  --/api/*-->  Vite proxy  -->  FastAPI :8000
                                              ├─ retriever.py  (ChromaDB, keyword fallback)
                                              └─ llm.py        (Qwen via Ollama, FAQ fallback)
```

## One-time setup
1. Install Ollama, then: `ollama pull qwen2.5:7b` and `ollama pull nomic-embed-text`
2. `backend/.env.example` is copied to `backend/.env` automatically on first run.

## Run
- Windows: double-click `start.bat`
- macOS/Linux: `./start.sh`

Then open http://localhost:5173.

### Manual run
```
cd backend  && pip install -r requirements.txt && uvicorn main:app --reload --port 8000
cd frontend && npm install && npm run dev
```

## Notes
- If Ollama is not running, the bot still answers using the best-matching FAQ.
- Backend health: http://127.0.0.1:8000/api/health
- Rebuild the vector index after editing `backend/data/faqs.json`: `python build_index.py`
