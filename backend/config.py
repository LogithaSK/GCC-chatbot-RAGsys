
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

# Authentication configuration

AUTH_JWT_SECRET = os.getenv("AUTH_JWT_SECRET", "")

AUTH_JWT_ALGORITHM = os.getenv(
    "AUTH_JWT_ALGORITHM",
    "HS256"
)

AUTH_TOKEN_EXPIRE_MINUTES = int(
    os.getenv("AUTH_TOKEN_EXPIRE_MINUTES", "60")
)

AUTH_REFRESH_TOKEN_EXPIRE_DAYS = int(
    os.getenv("AUTH_REFRESH_TOKEN_EXPIRE_DAYS", "7")
)

AUTH_REFRESH_COOKIE_NAME = os.getenv(
    "AUTH_REFRESH_COOKIE_NAME",
    "gcc_refresh_token"
)

AUTH_COOKIE_SECURE = (
    os.getenv("AUTH_COOKIE_SECURE", "false").lower() == "true"
)

AUTH_DEV_OTP_ENABLED = (
    os.getenv("AUTH_DEV_OTP_ENABLED", "false").lower() == "true"
)

DEV_OTP_CODE = os.getenv("DEV_OTP_CODE", "")

OTP_EXPIRE_MINUTES = int(
    os.getenv("OTP_EXPIRE_MINUTES", "5")
)

OTP_MAX_ATTEMPTS = int(
    os.getenv("OTP_MAX_ATTEMPTS", "5")
)

# Privacy and Terms document versions

PRIVACY_NOTICE_VERSION = os.getenv(
    "PRIVACY_NOTICE_VERSION",
    "1.0"
)


PRIVACY_NOTICE_VERSION = os.getenv("PRIVACY_NOTICE_VERSION", "1.0")
TERMS_CONDITIONS_VERSION = os.getenv("TERMS_CONDITIONS_VERSION", "1.0")