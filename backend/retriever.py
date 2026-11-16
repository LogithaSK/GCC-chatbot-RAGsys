

# backend/retriever.py

import json
import pickle
import re
from pathlib import Path

import chromadb
import requests
from rank_bm25 import BM25Okapi

from config import (
    FAQ_PATH,
    CHROMA_PATH,
    BM25_PATH,
    EMBEDDING_MODEL,
    OLLAMA_BASE_URL,
    RETRIEVAL_TOP_K
)


def tokenize(text):
    """Convert text into lowercase searchable tokens."""
    return re.findall(r"[a-zA-Z0-9]+", text.lower())


def faq_to_document(faq):
    """Convert FAQ into searchable text safely."""

    fields = [
        faq.get("faq_id"),
        faq.get("category"),
        faq.get("subcategory"),
        faq.get("question"),
        faq.get("answer"),
        faq.get("keywords", []),
    ]

    text_parts = []

    for field in fields:
        if field is None:
            continue

        if isinstance(field, list):
            text_parts.extend(
                str(item) for item in field if item is not None
            )
        else:
            text_parts.append(str(field))

    return " ".join(text_parts)


def faq_to_metadata(faq):
    """Convert FAQ metadata into ChromaDB-compatible values."""

    metadata = {}

    for key, value in faq.items():
        if value is None:
            continue

        if isinstance(value, (str, int, float, bool)):
            metadata[key] = value

        elif isinstance(value, list):
            metadata[key] = " ".join(
                str(item) for item in value if item is not None
            )

        else:
            metadata[key] = str(value)

    return metadata

class RetrievalHit(dict):
    """Dictionary-compatible hit with convenient attribute access."""

    def __getattr__(self, name):
        if name == "faq_id":
            return self.get("faq", {}).get("faq_id")
        if name == "question":
            return self.get("faq", {}).get("question")
        if name == "source":
            return self.get("faq", {}).get("source_document")
        if name == "score":
            return self.get(
                "semantic_score",
                self.get("keyword_score", self.get("rrf_score", 0.0))
            )

        try:
            return self[name]
        except KeyError:
            raise AttributeError(name) from None


class Retriever:
    
    def __init__(self):
        self.faqs = []
        self.bm25 = None

        self.chroma_client = chromadb.PersistentClient(
            path=str(CHROMA_PATH)
       )
        
        self.collection = self.chroma_client.get_or_create_collection(
            name="gcc_faqs",
            metadata={"hnsw:space": "cosine"}
      )

        # Load canonical FAQs for standalone Retriever tests
        self.load_faqs()

        # Build BM25 if a saved index is unavailable
        if BM25_PATH.exists():
            self.load_bm25()
        else:self.build_bm25()



    def load_faqs(self):
        with open(
            FAQ_PATH,
            encoding="utf-8"
        ) as file:
            self.faqs = json.load(file)

    def build_bm25(self):
        documents = [
            faq_to_document(faq)
            for faq in self.faqs
        ]

        self.bm25 = BM25Okapi([
            tokenize(document)
            for document in documents
        ])

    def save_bm25(self):
        BM25_PATH.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        with open(BM25_PATH, "wb") as file:
            pickle.dump(
                {
                    "bm25": self.bm25,
                    "faqs": self.faqs
                },
                file
            )

    def load_bm25(self):
        with open(BM25_PATH, "rb") as file:
            data = pickle.load(file)

        self.bm25 = data["bm25"]
        self.faqs = data["faqs"]

    def embed_documents(self, documents):
        embeddings = []

        for start in range(
            0,
            len(documents),
            32
        ):
            batch = documents[
                start:start + 32
            ]

            response = requests.post(
                f"{OLLAMA_BASE_URL}/api/embed",
                json={
                    "model": EMBEDDING_MODEL,
                    "input": batch
                },
                timeout=180
            )

            response.raise_for_status()

            embeddings.extend(
                response.json()["embeddings"]
            )

        return embeddings

    def embed_query(self, query):
        response = requests.post(
            f"{OLLAMA_BASE_URL}/api/embed",
            json={
                "model": EMBEDDING_MODEL,
                "input": query
            },
            timeout=60
        )

        response.raise_for_status()

        return response.json()["embeddings"][0]

    def rebuild_chroma(self):
        try:
            self.chroma_client.delete_collection(
                "gcc_faqs"
            )
        except Exception:
            pass

        self.collection = self.chroma_client.create_collection(
            name="gcc_faqs",
            metadata={"hnsw:space": "cosine"}
        )

        documents = [
            faq_to_document(faq)
            for faq in self.faqs
        ]

        embeddings = self.embed_documents(
            documents
        )
        
        self.collection.add(
            ids=[faq["faq_id"] for faq in self.faqs],
            documents=[faq_to_document(faq) for faq in self.faqs],
            metadatas=[faq_to_metadata(faq) for faq in self.faqs],
            embeddings=embeddings
        )


    def keyword_search(
        self,
        query,
        top_k=RETRIEVAL_TOP_K
    ):
        scores = self.bm25.get_scores(
            tokenize(query)
        )

        ranked = sorted(
            range(len(scores)),
            key=lambda i: scores[i],
            reverse=True
        )[:top_k]

        return [
            {
                "faq": self.faqs[i],
                "score": float(scores[i]),
                "rank": rank + 1
            }
            for rank, i in enumerate(ranked)
        ]

    def semantic_search(
        self,
        query,
        top_k=RETRIEVAL_TOP_K
    ):
        embedding = self.embed_query(query)
        if self.collection.count() == 0:
            return []

        results = self.collection.query(
            query_embeddings=[embedding],
            n_results=min(
                top_k,
                self.collection.count()
            )
        )

        output = []

        for rank, faq_id in enumerate(
            results["ids"][0]
        ):
            faq = next(
                item for item in self.faqs
                if item["faq_id"] == faq_id
            )

            distance = results["distances"][0][rank]

            output.append({
                "faq": faq,
                "score": float(
                    max(0.0, 1.0 - distance)
                ),
                "rank": rank + 1
            })

        return output

    
    def search(
        self,
        query,
        top_k=RETRIEVAL_TOP_K,
        k=None
    ):
        if k is not None:
            top_k = k

        keyword_results = self.keyword_search(
            query,
            top_k
        )

        semantic_results = self.semantic_search(
            query,
            top_k
       )
 
        combined = {}
        rrf_k = 60

        for result in keyword_results:
            faq_id = result["faq"]["faq_id"]

            combined.setdefault(
                faq_id,
                {
                    "faq": result["faq"],
                    "rrf_score": 0.0,
                    "keyword_score": result["score"],
                    "semantic_score": 0.0
                }
            )

            combined[faq_id]["rrf_score"] += (
                1 / (rrf_k + result["rank"])
            )

        for result in semantic_results:
            faq_id = result["faq"]["faq_id"]

            combined.setdefault(
                faq_id,
                {
                    "faq": result["faq"],
                    "rrf_score": 0.0,
                    "keyword_score": 0.0,
                    "semantic_score": result["score"]
                }
            )
        

            combined[faq_id]["rrf_score"] += (
                1 / (rrf_k + result["rank"])
            )

            combined[faq_id]["semantic_score"] = (
                result["score"]
            )
            
        ranked = sorted(
            combined.values(),
            key=lambda item: item["rrf_score"],
            reverse=True
       )

        
        return [
            RetrievalHit(item)
            for item in ranked[:top_k]
        ]

 