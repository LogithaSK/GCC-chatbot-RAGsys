from dataclasses import dataclass
import re

# Matches unambiguous GCC complaint numbers across permitted case and separator variations:
# e.g. GCC-2026-000010, gcc-2026-000010, GCC 2026 000010, GCC2026000010,
#      GCC-2026 -000010, GCC / 2026 / 000010, GCC 2026-000010
CANONICAL_EXTRACT_RE = re.compile(
    r"\bGCC(?:\s*[-/_ ]\s*|\s*)(\d{4})(?:\s*[-/_ ]\s*|\s*)(\d{6})\b",
    re.IGNORECASE,
)

# Matches likely incomplete or malformed GCC ticket attempts (e.g. GCC-2026-10,
# GCC-2026, GCC1234, GCC 2026 12, GCC20260000100) while avoiding "GCC 1913" helpline.
INCOMPLETE_TICKET_RE = re.compile(
    r"\bGCC(?:"
    r"\s*[-/_]\s*\d+(?:\s*[-/_ ]\s*\d+)*"
    r"|\s+\d{4}\s+\d+"
    r"|\d{5,}"
    r"|\s+\d{5,}"
    r")\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class ComplaintNumberExtraction:
    """Result of normalizing complaint numbers from a message or parameter."""

    normalized: str | None = None
    raw_match: str | None = None
    incomplete_or_ambiguous: str | None = None
    reason: str = ""


def normalize_complaint_number(raw_value: str | None) -> str | None:
    """
    Normalize a standalone complaint-number string into canonical GCC-YYYY-NNNNNN.
    Returns None if the value is incomplete, ambiguous, or invalid.
    """
    if not raw_value or not isinstance(raw_value, str):
        return None

    cleaned = raw_value.strip()
    if not cleaned:
        return None

    match = CANONICAL_EXTRACT_RE.fullmatch(cleaned)
    if not match:
        return None

    year, sequence = match.group(1), match.group(2)
    return f"GCC-{year}-{sequence}"


def extract_complaint_number(text: str | None) -> ComplaintNumberExtraction:
    """
    Extract and normalize an unambiguous GCC complaint number from free text.
    Never uses loose fuzzy matching; flags incomplete or multi-number inputs
    for explicit clarification.
    """
    if not text or not isinstance(text, str):
        return ComplaintNumberExtraction()

    matches = list(CANONICAL_EXTRACT_RE.finditer(text))
    if matches:
        canonical_numbers = [f"GCC-{m.group(1)}-{m.group(2)}" for m in matches]
        unique_numbers = list(dict.fromkeys(canonical_numbers))

        if len(unique_numbers) > 1:
            return ComplaintNumberExtraction(
                incomplete_or_ambiguous=", ".join(unique_numbers),
                reason="multiple_complaint_numbers",
            )

        return ComplaintNumberExtraction(
            normalized=unique_numbers[0],
            raw_match=matches[0].group(0),
            reason="valid_normalized_complaint_number",
        )

    incomplete_match = INCOMPLETE_TICKET_RE.search(text)
    if incomplete_match:
        candidate = re.sub(r"\s+", " ", incomplete_match.group(0)).strip().upper()
        # Ignore helpline "GCC 1913" if somehow captured.
        if candidate not in {"GCC 1913", "GCC1913"}:
            return ComplaintNumberExtraction(
                incomplete_or_ambiguous=candidate,
                reason="incomplete_complaint_number",
            )

    return ComplaintNumberExtraction()
