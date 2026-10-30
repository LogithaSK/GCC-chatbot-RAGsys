"""Rebuild the vector index from data/faqs.json:  python build_index.py"""
import logging

from retriever import Retriever

logging.basicConfig(level=logging.INFO)

r = Retriever()
ok = r.build_index(force=True)
print("Vector index built." if ok else "Vector index NOT built (is Ollama running with the embedding model pulled?).")
