"""Retrieval over the FAQ knowledge base.

Primary:  ChromaDB vector search using Ollama embeddings.
Fallback: pure-Python TF-IDF keyword search, used automatically when
          Ollama / Chroma are unavailable so the chatbot still answers.
"""
import json
import logging
import math
import re
from collections import Counter
from dataclasses import dataclass

import ollama

import config

log = logging.getLogger("gcc.retriever")

_STOPWORDS = set(
    """a an the is are was were be been am do does did can could should would will
    shall may might i me my we our you your it its this that these those of to in
    on at for from with by and or but if so as how what when where which who whom
    why not no yes there here about into than then also any some please kindly
    have has had get got""".split()
)


@dataclass
class Hit:
    faq: dict
    score: float  # 0..1, higher = more relevant


_JOINED = [
    (r"pot[\s-]+holes?", "pothole"),
    (r"street[\s-]+lights?", "streetlight"),
    (r"street[\s-]+lamps?", "streetlight"),
    (r"drainage", "drain"),
]


# Keyword-fallback only: the TF-IDF index is English, so common Tamil-script and
# Tanglish words are mapped to the English words used in the FAQs. This is a small
# hand-made list, not translation; vector search (embeddings) is the main path.
_ALIASES = [
    (r"தெரு\s*விளக்கு|street[\s-]*light|street[\s-]*lamp", " streetlight "),
    (r"குப்பை|\bkuppai\b", " garbage "),
    (r"புகார்|\bpugar\b|\bpugaar\b", " complaint "),
    (r"சாலை|ரோடு|\brode\b", " road "),
    (r"பள்ளம்|\bpallam\b", " pothole "),
    (r"சாக்கடை|கழிவுநீர்|\bsakkadai\b", " drain "),
    (r"தண்ணீர்|\bthanni\b|\bthanneer\b", " water "),
    (r"எரியவில்லை|\beriyala\w*|வேலை\s*செய்யவில்லை|\bvelai\s+seiyala\w*", " not working "),
    (r"சேகரிக்கப்படவில்லை|எடுக்கப்படவில்லை|collect\s+pann?ala\w*|\bedukkala\w*", " not collected "),
    (r"கண்காணி|\btrack\b", " track "),
]
_ALIASES = [(re.compile(p), r) for p, r in _ALIASES]


def _stem(tok: str) -> str:
    if len(tok) > 4 and tok.endswith("ies"):
        return tok[:-3] + "y"
    if len(tok) > 3 and tok.endswith("s") and not tok.endswith("ss"):
        return tok[:-1]
    return tok


def _tokens(text: str) -> list[str]:
    text = text.lower()
    for pattern, repl in _ALIASES:
        text = pattern.sub(repl, text)
    for pattern, repl in _JOINED:
        text = re.sub(pattern, repl, text)
    return [_stem(t) for t in re.findall(r"[a-z0-9]+", text) if t not in _STOPWORDS]


def _doc_text(faq: dict) -> str:
    cat = " / ".join(x for x in (faq.get("category"), faq.get("subcategory")) if x)
    return f"Category: {cat}\nQuestion: {faq['question']}\nAnswer: {faq['answer']}"


class Retriever:
    def __init__(self) -> None:
        with open(config.FAQ_PATH, "r", encoding="utf-8") as f:
            self.faqs: list[dict] = json.load(f)
        self.by_id = {f["faq_id"]: f for f in self.faqs}

        self.client = ollama.Client(host=config.OLLAMA_HOST, timeout=config.OLLAMA_TIMEOUT)
        self.collection = None
        self.vector_ready = False
        self._build_lexical_index()

    # ------------------------------------------------------------ lexical
    def _build_lexical_index(self) -> None:
        self._doc_tf: list[Counter] = []
        df: Counter = Counter()
        for faq in self.faqs:
            # the question is the strongest signal, so count it 3x
            toks = (
                _tokens(faq["question"]) * 3
                + _tokens(faq.get("category") or "") * 2
                + _tokens(faq["answer"])
            )
            tf = Counter(toks)
            self._doc_tf.append(tf)
            df.update(tf.keys())
        n = len(self.faqs)
        self._idf = {t: math.log((n + 1) / (c + 0.5)) + 1 for t, c in df.items()}
        self._doc_norm = [
            math.sqrt(sum((c * self._idf[t]) ** 2 for t, c in tf.items())) or 1.0
            for tf in self._doc_tf
        ]

    def _lexical_search(self, query: str, k: int) -> list[Hit]:
        q_tf = Counter(_tokens(query))
        if not q_tf:
            return []
        q_norm = math.sqrt(sum((c * self._idf.get(t, 1.0)) ** 2 for t, c in q_tf.items())) or 1.0
        scored = []
        for i, tf in enumerate(self._doc_tf):
            dot = sum(
                c * self._idf.get(t, 1.0) * tf[t] * self._idf.get(t, 1.0)
                for t, c in q_tf.items()
                if t in tf
            )
            if dot:
                scored.append((dot / (q_norm * self._doc_norm[i]), i))
        scored.sort(reverse=True)
        return [
            Hit(self.faqs[i], s)
            for s, i in scored[:k]
            if s >= config.MIN_LEXICAL_SCORE
        ]

    # ------------------------------------------------------------- vector
    def _embed(self, texts: list[str]) -> list[list[float]]:
        resp = self.client.embed(model=config.EMBED_MODEL, input=texts)
        return resp["embeddings"]

    def build_index(self, force: bool = False) -> bool:
        """Create / refresh the Chroma collection. Returns True when vector search is usable."""
        try:
            import chromadb

            chroma = chromadb.PersistentClient(path=str(config.CHROMA_DIR))
            if force:
                try:
                    chroma.delete_collection(config.COLLECTION_NAME)
                except Exception:
                    pass
            col = chroma.get_or_create_collection(
                config.COLLECTION_NAME,
                metadata={
                    "hnsw:space": "cosine",
                    "embed_model": config.EMBED_MODEL,
                },
            )

            stale = (
                col.count() != len(self.faqs)
                or (col.metadata or {}).get("embed_model") != config.EMBED_MODEL
            )
            if stale:
                log.info("Indexing %d FAQs with %s ...", len(self.faqs), config.EMBED_MODEL)
                chroma.delete_collection(config.COLLECTION_NAME)
                col = chroma.create_collection(
                    config.COLLECTION_NAME,
                    metadata={
                        "hnsw:space": "cosine",
                        "embed_model": config.EMBED_MODEL,
                    },
                )
                batch = 32
                for s in range(0, len(self.faqs), batch):
                    chunk = self.faqs[s : s + batch]
                    col.add(
                        ids=[f["faq_id"] for f in chunk],
                        documents=[_doc_text(f) for f in chunk],
                        embeddings=self._embed([_doc_text(f) for f in chunk]),
                        metadatas=[
                            {
                                "category": f.get("category") or "",
                                "subcategory": f.get("subcategory") or "",
                            }
                            for f in chunk
                        ],
                    )
            self.collection = col
            self.vector_ready = True
            log.info("Vector index ready (%d records).", col.count())
        except Exception as exc:  # Ollama down, model missing, chroma error...
            self.collection = None
            self.vector_ready = False
            log.warning("Vector search unavailable (%s). Using keyword search.", exc)
        return self.vector_ready

    def _vector_search(self, query: str, k: int) -> list[Hit]:
        res = self.collection.query(query_embeddings=self._embed([query]), n_results=k)
        hits = []
        for faq_id, dist in zip(res["ids"][0], res["distances"][0]):
            if dist <= config.MAX_VECTOR_DISTANCE and faq_id in self.by_id:
                hits.append(Hit(self.by_id[faq_id], 1.0 - dist))
        return hits

    # ------------------------------------------------------------- public
    def search(self, query: str, k: int | None = None) -> list[Hit]:
        k = k or config.TOP_K
        if self.vector_ready:
            try:
                return self._vector_search(query, k)
            except Exception as exc:
                log.warning("Vector query failed (%s); falling back to keyword search.", exc)
                self.vector_ready = False
        return self._lexical_search(query, k)
