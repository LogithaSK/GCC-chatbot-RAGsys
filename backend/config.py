"""Central configuration. Every value can be overridden in backend/.env"""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

FAQ_PATH = BASE_DIR / "data" / "faqs.json"
CHROMA_DIR = BASE_DIR / "chroma_db"
COLLECTION_NAME = "gcc_faqs"

# --- Ollama (Qwen for answers, an embedding model for retrieval) ---
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434")
CHAT_MODEL = os.getenv("OLLAMA_CHAT_MODEL", "qwen2.5:7b")
# "nomic-embed-text" is English-focused. For Tamil-script questions try a multilingual
# model such as "bge-m3" (ollama pull bge-m3, set OLLAMA_EMBED_MODEL in .env). Changing the
# model needs a new index: the app re-indexes on start, or run `python build_index.py`.
# Compare models first with `python test_multilingual.py` (see that file).
EMBED_MODEL = os.getenv("OLLAMA_EMBED_MODEL", "nomic-embed-text")
OLLAMA_TIMEOUT = float(os.getenv("OLLAMA_TIMEOUT", "120"))

# --- Retrieval ---
TOP_K = int(os.getenv("TOP_K", "4"))
# Cosine distance (0 = identical). Matches farther than this are ignored.
# Tuned for nomic-embed-text; re-check it (test_multilingual.py prints distances) after
# switching the embedding model.
MAX_VECTOR_DISTANCE = float(os.getenv("MAX_VECTOR_DISTANCE", "0.55"))
# Minimum cosine similarity for the keyword fallback retriever.
MIN_LEXICAL_SCORE = float(os.getenv("MIN_LEXICAL_SCORE", "0.12"))

# --- Conversation memory (per session, in-process) ---
MAX_HISTORY_TURNS = int(os.getenv("MAX_HISTORY_TURNS", "4"))
MAX_SESSIONS = int(os.getenv("MAX_SESSIONS", "500"))

# --- CORS (only needed if the frontend does not use the Vite proxy) ---
CORS_ORIGINS = [
    o.strip()
    for o in os.getenv(
        "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    ).split(",")
    if o.strip()
]

HELPLINE_NOTE = "You can also call the GCC helpline at 1913 or visit your nearest ward office."
