from pathlib import Path
from docx import Document
import json
import re


# --------------------------------------------------
# 1. DEFINE FILE PATHS
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent.parent

DOCX_PATH = (
    BASE_DIR
    / "knowledge_base"
    / "PGR KBD_v0.3.docx"
)

OUTPUT_DIR = BASE_DIR / "backend" / "data"
OUTPUT_PATH = OUTPUT_DIR / "faqs.json"

SOURCE_DOCUMENT = "PGR KBD v0.3"


# --------------------------------------------------
# 2. IDENTIFY CATEGORY HEADINGS
# --------------------------------------------------

def get_category(text):
    """
    Recognizes category headings such as:
    Category: Garbage
    Category – Street Light

    The original category wording is preserved.
    """

    match = re.match(
        r"^\s*Category\s*[:\-–—]\s*(.*?)\s*$",
        text,
        re.IGNORECASE
    )

    if match:
        return match.group(1).strip()

    return None


# --------------------------------------------------
# 3. IDENTIFY SUBCATEGORY LABELS
# --------------------------------------------------

def is_subcategory(text):
    """
    Recognizes standalone labels in parentheses,
    such as:
    (Non-burning of Street Lights)
    (Pot hole fill up / Repairs to the damaged surface)
    """

    text = text.strip()

    return (
        text.startswith("(")
        and text.endswith(")")
        and len(text) < 180
    )


def clean_subcategory(text):
    text = text.strip()

    text = re.sub(
        r"^\(\s*Subcategory\s*:\s*",
        "",
        text,
        flags=re.IGNORECASE
    )

    if text.startswith("(") and text.endswith(")"):
        text = text[1:-1]

    return text.strip()


# --------------------------------------------------
# 4. IDENTIFY FAQ QUESTIONS
# --------------------------------------------------

def is_question(paragraph):
    """
    Uses paragraph formatting and punctuation to
    identify likely FAQ questions.

    This is a heuristic, so the extracted records
    must be checked against the original document.
    """

    text = paragraph.text.strip()

    if not text:
        return False

    if get_category(text):
        return False

    # The initial general FAQs and some later entries
    # contain a question followed by an answer in the
    # same paragraph, separated by a newline.
    first_line = text.splitlines()[0].strip()

    first_run_is_bold = (
        bool(paragraph.runs)
        and paragraph.runs[0].bold is True
    )

    if (
        "\n" in text
        and first_run_is_bold
        and first_line
    ):
        return True

    # Many category-specific questions use Heading 4.
    if (
        paragraph.style.name.startswith("Heading")
        and text.endswith("?")
    ):
        return True

    # Some questions are bold but use Normal style.
    if first_run_is_bold and text.endswith("?"):
        return True

    return False


# --------------------------------------------------
# 5. EXTRACT QUESTIONS AND ANSWERS
# --------------------------------------------------

def extract_faqs():

    if not DOCX_PATH.exists():
        raise FileNotFoundError(
            f"\nDocument not found:\n{DOCX_PATH}\n"
            "Check the filename and folder location."
        )

    document = Document(DOCX_PATH)

    faqs = []

    current_category = "General PGR FAQs"
    current_faq = None
    faq_section_started = False

    def save_current_faq():
        """
        Saves the current FAQ only when it has
        a question and a non-empty answer.
        """

        nonlocal current_faq

        if current_faq is None:
            return

        question = current_faq["question"].strip()

        answer = "\n".join(
            current_faq["answer_parts"]
        ).strip()

        if question and answer:

            faqs.append({
                "faq_id": f"FAQ_{len(faqs) + 1:03d}",
                "category": current_faq["category"],
                "subcategory": current_faq["subcategory"],
                "question": question,
                "answer": answer,
                "source_document": SOURCE_DOCUMENT,
                "source_type": "FAQ",
                "source_page": None
            })

        else:
            print(
                "REVIEW: Incomplete FAQ:",
                repr(question)
            )

        current_faq = None

    for paragraph in document.paragraphs:

        text = paragraph.text.strip()

        if not text:
            continue

        # Ignore the introductory material until the
        # FAQ section begins.
        if not faq_section_started:

            if text.lower() == "faqs for pgr":
                faq_section_started = True

            continue

        # Detect category headings.
        category = get_category(text)

        if category:

            save_current_faq()
            current_category = category
            continue

        # Detect a new FAQ question.
        if is_question(paragraph):

            save_current_faq()

            # Split a combined question-and-answer
            # paragraph at its first newline.
            parts = text.split("\n", 1)

            question = parts[0].strip()

            inline_answer = (
                parts[1].strip()
                if len(parts) > 1
                else ""
            )

            current_faq = {
                "category": current_category,
                "subcategory": None,
                "question": question,
                "answer_parts": []
            }

            if inline_answer:
                current_faq["answer_parts"].append(
                    inline_answer
                )

                save_current_faq()

            continue

        # A standalone subcategory may appear between
        # the question and its answer.
        if current_faq and is_subcategory(text):

            current_faq["subcategory"] = (
                clean_subcategory(text)
            )

            continue

        # Treat other paragraphs as answer content
        # belonging to the current question.
        if current_faq:

            current_faq["answer_parts"].append(text)

    # Save the final record.
    save_current_faq()

    return faqs


# --------------------------------------------------
# 6. SAVE STRUCTURED FAQ DATA AS JSON
# --------------------------------------------------

def main():

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    faqs = extract_faqs()

    with open(
        OUTPUT_PATH,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            faqs,
            file,
            indent=2,
            ensure_ascii=False
        )

    print("\nExtraction completed.")
    print(f"Records extracted: {len(faqs)}")
    print(f"Output file: {OUTPUT_PATH}")

    print("\nFirst three records:\n")

    print(
        json.dumps(
            faqs[:3],
            indent=2,
            ensure_ascii=False
        )
    )


if __name__ == "__main__":
    main()