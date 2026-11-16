
# backend/scripts/verify_kb.py

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from config import BM25_PATH
from retriever import Retriever


def verify_kb():
    if not BM25_PATH.exists():
        raise FileNotFoundError(
            "BM25 index missing."
        )

    retriever = Retriever()

    count = retriever.collection.count()

    if count == 0:
        raise RuntimeError(
            "ChromaDB collection is empty."
        )

    retriever.load_bm25()

    if len(retriever.faqs) != count:
        raise RuntimeError(
            "BM25 and Chroma FAQ counts differ."
        )

    print("Knowledge base verification passed.")
    print("FAQ count:", count)


if __name__ == "__main__":
    verify_kb()
