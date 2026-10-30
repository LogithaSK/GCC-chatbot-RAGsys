from pathlib import Path
from docx import Document

BASE_DIR = Path(__file__).resolve().parent.parent

DOCX_PATH = (
    BASE_DIR
    / "knowledge_base"
    / "PGR KBD_v0.3.docx"
)


def extract_document():
    if not DOCX_PATH.exists():
        raise FileNotFoundError(
            f"Knowledge document not found: {DOCX_PATH}"
        )

    document = Document(DOCX_PATH)

    print("DOCUMENT EXTRACTION TEST")
    print("=" * 50)

    print("\nPARAGRAPHS\n")

    for paragraph in document.paragraphs:
        text = paragraph.text.strip()

        if text:
            print(text)

    print("\nTABLES\n")

    for table_index, table in enumerate(document.tables, start=1):
        print(f"\nTable {table_index}")

        for row in table.rows:
            values = [
                cell.text.strip().replace("\n", " ")
                for cell in row.cells
            ]

            print(" | ".join(values))


if __name__ == "__main__":
    extract_document()