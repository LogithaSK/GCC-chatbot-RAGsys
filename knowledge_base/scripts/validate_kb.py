
import json
from pathlib import Path
from collections import Counter
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
FAQ_FILE = BASE_DIR / "processed" / "faqs.json" 

REQUIRED_FIELDS = [
    "faq_id",
    "category",
    "subcategory",
    "question",
    "answer",
    "source_document",
    "source_type",
    "source_page",
    "keywords"
]


def main():
    with FAQ_FILE.open("r", encoding="utf-8") as file:
        faqs = json.load(file)

    if not isinstance(faqs, list):
        raise ValueError("FAQ JSON must contain a list of records.")

    errors = []
    warnings = []

    ids = []
    questions = []

    for index, faq in enumerate(faqs, start=1):

        if not isinstance(faq, dict):
            errors.append(f"Record {index}: Not a JSON object")
            continue

        # Check required fields
        for field in REQUIRED_FIELDS:
            if field not in faq:
                errors.append(
                    f"Record {index}: Missing field '{field}'"
                )

        # Validate FAQ ID
        faq_id = faq.get("faq_id")

        if isinstance(faq_id, str) and faq_id.strip():
            ids.append(faq_id.strip())
        else:
            errors.append(f"Record {index}: Invalid FAQ ID")

        # Validate required text fields
        for field in [
            "category",
            "question",
            "answer",
            "source_document",
            "source_type"
        ]:
            value = faq.get(field)

            if not isinstance(value, str) or not value.strip():
                errors.append(
                    f"Record {index}: Empty or invalid {field}"
                )

        # Validate subcategory
        subcategory = faq.get("subcategory")

        if subcategory is not None and not isinstance(subcategory, str):
            errors.append(
                f"Record {index}: Subcategory must be string or null"
            )

        # Validate keywords
        keywords = faq.get("keywords")

        if not isinstance(keywords, list):
            errors.append(
                f"Record {index}: Keywords must be a list"
            )

        elif not keywords:
            warnings.append(
                f"Record {index}: Keywords list is empty"
            )

        elif not all(
            isinstance(keyword, str) and keyword.strip()
            for keyword in keywords
        ):
            errors.append(
                f"Record {index}: Invalid keyword values"
            )

        # Validate source page
        source_page = faq.get("source_page")

        if source_page is not None and not isinstance(source_page, (int, str)):
            errors.append(
                f"Record {index}: Invalid source_page"
            )

        # Collect questions for duplicate checking
        question = faq.get("question")

        if isinstance(question, str):
            questions.append(question.strip().casefold())

    # Duplicate FAQ ID detection
    for faq_id, count in Counter(ids).items():
        if count > 1:
            errors.append(
                f"Duplicate FAQ ID: {faq_id} ({count} records)"
            )

    # Duplicate question detection
    for question, count in Counter(questions).items():
        if count > 1:
            warnings.append(
                f"Duplicate question detected: {question}"
            )

    print(f"\nTotal records: {len(faqs)}")
    print(f"Errors: {len(errors)}")
    print(f"Warnings: {len(warnings)}")

    if errors:
        print("\nERRORS:")
        for error in errors:
            print("-", error)

    if warnings:
        print("\nWARNINGS:")
        for warning in warnings:
            print("-", warning)

    if not errors:
        print("\nStructural validation passed.")

    if errors:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
