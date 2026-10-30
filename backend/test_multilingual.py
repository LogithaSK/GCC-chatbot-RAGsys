"""Check retrieval (and optionally full answers) for English, Tamil and Tanglish questions.

  python test_multilingual.py          # retrieval only; needs Ollama + embedding model
  python test_multilingual.py --chat   # also calls the running API (uvicorn main:app)

Retrieval table shows the raw cosine distance of the top FAQs. A match counts only if
it is at or below MAX_VECTOR_DISTANCE, exactly like the real chatbot.
Run it once per embedding model (set OLLAMA_EMBED_MODEL in .env) and compare.
"""
import json
import re
import sys
import urllib.request

import config
from retriever import Retriever

API = "http://127.0.0.1:8000/api/chat"

# (language, question, FAQ ids that are acceptable answers)
CASES = [
    ("en", "A streetlight is not working. How can I report it?", {"FAQ_042"}),
    ("ta", "தெருவிளக்கு எரியவில்லை. புகார் அளிப்பது எப்படி?", {"FAQ_042"}),
    ("tanglish", "Street light eriyala. Epdi complaint podradhu?", {"FAQ_042"}),
    ("en", "Garbage has not been collected in my street.", {"FAQ_023", "FAQ_088"}),
    ("ta", "எங்கள் தெருவில் குப்பை சேகரிக்கப்படவில்லை.", {"FAQ_023", "FAQ_088"}),
    ("tanglish", "Enga street-la garbage collect pannala.", {"FAQ_023", "FAQ_088"}),
]


def language_ok(language: str, text: str) -> bool:
    tamil = len(re.findall(r"[\u0B80-\u0BFF]", text))
    letters = len(re.findall(r"[A-Za-z\u0B80-\u0BFF]", text)) or 1
    return tamil / letters > 0.5 if language == "ta" else tamil == 0


def retrieval(r: Retriever) -> int:
    print(f"Embedding model: {config.EMBED_MODEL} | vector search: {r.vector_ready} | "
          f"threshold: {config.MAX_VECTOR_DISTANCE}\n")
    failures = 0
    for lang, question, expected in CASES:
        print(f"[{lang}] {question}")
        if r.vector_ready:
            res = r.collection.query(query_embeddings=r._embed([question]), n_results=config.TOP_K)
            rows = list(zip(res["ids"][0], res["distances"][0]))
        else:
            rows = [(h.faq["faq_id"], 1 - h.score) for h in r.search(question)]
            print("   (keyword fallback in use)")
        found = False
        for faq_id, dist in rows:
            inside = dist <= config.MAX_VECTOR_DISTANCE
            found |= inside and faq_id in expected
            print(f"   {faq_id}  dist={dist:.3f} {'ok ' if inside else 'OUT'} {r.by_id[faq_id]['question'][:70]}")
        print(f"   -> {'PASS' if found else 'FAIL'} (expected one of {sorted(expected)})\n")
        failures += not found
    return failures


def chat() -> None:
    print("Full answers via", API, "\n")
    for lang, question, _ in CASES:
        body = json.dumps({"session_id": "test-multilingual", "message": question, "language": lang}).encode()
        req = urllib.request.Request(API, body, {"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=180) as resp:
            data = json.load(resp)
        print(f"[{lang}] mode={data['mode']} language_ok={language_ok(lang, data['answer'])} "
              f"sources={[s['faq_id'] for s in data['sources']]}")
        print(data["answer"], "\n")


if __name__ == "__main__":
    retriever = Retriever()
    retriever.build_index()
    failed = retrieval(retriever)
    if "--chat" in sys.argv:
        chat()
    sys.exit(1 if failed else 0)
