
# backend/config.py

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent

load_dotenv(ROOT_DIR / "backend" / ".env")


def get_path(variable: str, default: str) -> Path:
    value = os.getenv(variable, default)
    path = Path(value)

    if not path.is_absolute():
        path = ROOT_DIR / path

    return path.resolve()


OLLAMA_BASE_URL = os.getenv(
    "OLLAMA_BASE_URL",
    "http://localhost:11434"
)

LLM_MODEL = os.getenv(
    "LLM_MODEL",
    "qwen2.5:7b"
)

EMBEDDING_MODEL = os.getenv(
    "EMBEDDING_MODEL",
    "nomic-embed-text"
)

FAQ_PATH = get_path(
    "FAQ_PATH",
    "knowledge_base/processed/faqs.json"
)

METADATA_PATH = get_path(
    "METADATA_PATH",
    "knowledge_base/processed/faq_metadata.json"
)

SYNONYMS_PATH = get_path(
    "SYNONYMS_PATH",
    "knowledge_base/processed/query_synonyms.json"
)

CHROMA_PATH = get_path(
    "CHROMA_PATH",
    "chroma_db"
)

BM25_PATH = get_path(
    "BM25_PATH",
    "backend/artifacts/bm25_index.pkl"
)

RETRIEVAL_TOP_K = int(
    os.getenv("RETRIEVAL_TOP_K", "5")
)

RETRIEVAL_THRESHOLD = float(
    os.getenv("RETRIEVAL_THRESHOLD", "0.65")
)

MAX_HISTORY_MESSAGES = int(
    os.getenv("MAX_HISTORY_MESSAGES", "12")
)

MYSQL_HOST = os.getenv("MYSQL_HOST", "localhost")

MYSQL_PORT = int(
    os.getenv("MYSQL_PORT", "3306")
)

MYSQL_DATABASE = os.getenv(
    "MYSQL_DATABASE",
    "gcc_chatbot"
)

MYSQL_USER = os.getenv(
    "MYSQL_USER",
    "gcc_chatbot_user"
)

MYSQL_PASSWORD = os.getenv(
    "MYSQL_PASSWORD",
    ""
)

APP_HOST = os.getenv("APP_HOST", "127.0.0.1")

APP_PORT = int(
    os.getenv("APP_PORT", "8000")
)

DEBUG = os.getenv(
    "DEBUG",
    "false"
).lower() == "true"
