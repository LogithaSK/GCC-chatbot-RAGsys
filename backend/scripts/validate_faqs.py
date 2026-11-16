
# backend/scripts/validate_faqs.py

import json
import sys
from collections import Counter
from pathlib import Path

# Add backend directory to Python import path
BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from config import FAQ_PATH


REQUIRED_FIELDS = [
    "faq_id",
    "category",
    "question",
    "answer"
]


def validate_faqs():
    if not FAQ_PATH.exists():
        raise FileNotFoundError(
            f"FAQ file not found: {FAQ_PATH}"
        )

    with open(FAQ_PATH, "r", encoding="utf-8") as file:
        faqs = json.load(file)

    if not isinstance(faqs, list):
        raise ValueError(
            "FAQ dataset must be a JSON array."
        )

    errors = []
    warnings = []

    ids = []
    questions = []

    for index, faq in enumerate(faqs):

        if not isinstance(faq, dict):
            errors.append(
                f"FAQ {index}: Expected JSON object."
            )
            continue

        for field in REQUIRED_FIELDS:
            if not faq.get(field):
                errors.append(
                    f"FAQ {index}: Missing {field}"
                )

        faq_id = faq.get("faq_id")
        question = faq.get("question")

        if faq_id:
            ids.append(faq_id)

        if question:
            questions.append(
                question.strip().lower()
            )

        if not isinstance(
            faq.get("answer", ""),
            str
        ):
            errors.append(
                f"FAQ {index}: Answer must be string."
            )

        if not isinstance(
            faq.get("keywords", []),
            list
        ):
            errors.append(
                f"FAQ {index}: Keywords must be list."
            )

        if not faq.get("keywords"):
            warnings.append(
                f"FAQ {faq_id}: No keywords."
            )

    duplicate_ids = [
        item for item, count
        in Counter(ids).items()
        if count > 1
    ]

    duplicate_questions = [
        item for item, count
        in Counter(questions).items()
        if count > 1
    ]

    if duplicate_ids:
        errors.append(
            f"Duplicate FAQ IDs: {duplicate_ids}"
        )

    if duplicate_questions:
        warnings.append(
            f"Duplicate questions: {duplicate_questions}"
        )

    print(f"FAQ count: {len(faqs)}")
    print(f"Errors: {len(errors)}")
    print(f"Warnings: {len(warnings)}")

    for warning in warnings:
        print("WARNING:", warning)

    for error in errors:
        print("ERROR:", error)

    if errors:
        print("\nFAQ VALIDATION FAILED")
        return False

    print("\nFAQ VALIDATION PASSED")
    return True


if __name__ == "__main__":
    success = validate_faqs()

    sys.exit(0 if success else 1)
