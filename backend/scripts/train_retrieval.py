
# backend/scripts/train_retrieval.py

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from retriever import Retriever


def train_retrieval():
    retriever = Retriever()

    print("Loading FAQs...")
    retriever.load_faqs()

    print("Building BM25...")
    retriever.build_bm25()
    retriever.save_bm25()

    print("Building ChromaDB...")
    retriever.rebuild_chroma()

    print("Retrieval preparation completed.")

    print(
        "BM25 documents:",
        len(retriever.faqs)
    )

    print(
        "Chroma documents:",
        retriever.collection.count()
    )


if __name__ == "__main__":
    train_retrieval()
