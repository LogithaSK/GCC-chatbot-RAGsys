
# backend/scripts/build_kb.py

import json
import sys
from collections import Counter
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from config import FAQ_PATH, METADATA_PATH


def build_kb():
    with open(FAQ_PATH, "r", encoding="utf-8") as file:
        faqs = json.load(file)

    documents = []

    for faq in faqs:
        keywords = faq.get("keywords", [])

        document = {
            "id": faq["faq_id"],
            "category": faq["category"],
            "subcategory": faq.get("subcategory", ""),
            "question": faq["question"],
            "answer": faq["answer"],
            "keywords": keywords
        }

        documents.append(document)

    categories = Counter(
        faq["category"]
        for faq in faqs
    )

    metadata = {
        "version": "0.3.1",
        "source": "PGR_KBD.docx",
        "total_faqs": len(faqs),
        "categories": dict(categories)
    }

    METADATA_PATH.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with open(
        METADATA_PATH,
        "w",
        encoding="utf-8"
    ) as file:
        json.dump(
            metadata,
            file,
            indent=2,
            ensure_ascii=False
        )

    print("Knowledge base built.")
    print("Total FAQs:", len(documents))
    print("Metadata:", METADATA_PATH)


if __name__ == "__main__":
    build_kb()
