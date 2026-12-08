import re
from typing import Any

# Fields never exposed to API callers or chatbot outputs.
FORBIDDEN_COMPLAINT_FIELDS = (
    "complaint_id",
    "user_id",
    "priority",
    "location_text",
    "zone",
    "ward",
    "source_channel",
    "target_mobile_number",
    "mobile_number",
    "email",
)

FORBIDDEN_HISTORY_FIELDS = (
    "history_id",
    "changed_by_role",
)

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_RE = re.compile(r"(?<!\w)(?:\+?91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}(?!\w)|\b\d{10,12}\b")
_AADHAAR_RE = re.compile(r"\b\d{4}[\s-]\d{4}[\s-]\d{4}\b")
_PAN_RE = re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b")
_DOOR_ADDRESS_RE = re.compile(
    r"\b(?:house|door|flat|plot|apt|apartment|h\.?\s*no|d\.?\s*no)\s*(?:no\.?|number|#|:)?\s*[A-Z0-9][A-Z0-9/-]*\b",
    re.IGNORECASE,
)
_STREET_LOCATION_RE = re.compile(
    r"(?:\bnear\s+)?(?:no\.?\s*\d+[A-Z]?\s*,?\s*)?"
    r"[A-Za-z0-9][A-Za-z0-9\s.-]{1,35}\b"
    r"(?:street|st\.?|road|rd\.?|lane|ln\.?|avenue|ave\.?|nagar|colony|cross|main)\b"
    r"(?:\s*\d+)?"
    r"(?:\s*,\s*[A-Za-z0-9\s.-]{1,30}\b(?:area|nagar|colony|zone|ward)\b(?:\s*\d+)?)?",
    re.IGNORECASE,
)
_PINCODE_RE = re.compile(r"(?<!GCC-\d{4}-)\b[1-9]\d{5}\b")


def mask_mobile_number(mobile_number: str | None) -> str:
    """Mask mobile number so at most the last 4 digits are visible (e.g. ******1234)."""
    if not mobile_number or not isinstance(mobile_number, str):
        return "******"

    digits = re.sub(r"\D", "", mobile_number)
    if len(digits) < 4:
        return "******"

    return f"******{digits[-4:]}"


def redact_pii_text(text: str | None) -> str:
    """Redact personal identifiers, phone numbers, emails, and residential addresses."""
    if not text or not isinstance(text, str):
        return ""

    # Preserve canonical complaint numbers if present in free text.
    placeholders: dict[str, str] = {}

    def _hold_ticket(match: re.Match) -> str:
        token = f"__TICKET_{len(placeholders)}__"
        placeholders[token] = match.group(0)
        return token

    scrubbed = re.sub(r"\bGCC-\d{4}-\d{6}\b", _hold_ticket, text)
    scrubbed = _EMAIL_RE.sub("[redacted email]", scrubbed)
    scrubbed = _AADHAAR_RE.sub("[redacted id]", scrubbed)
    scrubbed = _PAN_RE.sub("[redacted id]", scrubbed)
    scrubbed = _PHONE_RE.sub("[redacted phone]", scrubbed)
    scrubbed = _DOOR_ADDRESS_RE.sub("[redacted address]", scrubbed)
    scrubbed = _STREET_LOCATION_RE.sub("[redacted location]", scrubbed)
    scrubbed = _PINCODE_RE.sub("[redacted pincode]", scrubbed)

    for token, original in placeholders.items():
        scrubbed = scrubbed.replace(token, original)

    return re.sub(r"\s{2,}", " ", scrubbed).strip()


def sanitize_complaint_record(complaint: dict[str, Any]) -> dict[str, Any]:
    """
    Filter a raw MySQL complaint row down to privacy-safe fields only.
    Never exposes internal DB IDs, priority, residential location, or raw PII.
    """
    history_items = []
    for entry in complaint.get("status_history") or []:
        if not isinstance(entry, dict):
            continue
        clean_entry = {
            "old_status": entry.get("old_status"),
            "new_status": entry.get("new_status"),
            "changed_at": entry.get("changed_at"),
        }
        if entry.get("remarks"):
            clean_entry["remarks"] = redact_pii_text(str(entry["remarks"]))
        history_items.append(clean_entry)

    sanitized = {
        "complaint_number": complaint["complaint_number"],
        "title": redact_pii_text(str(complaint.get("title") or "")),
        "description": redact_pii_text(str(complaint.get("description") or "")),
        "status": complaint.get("status"),
        "department_name": complaint.get("department_name"),
        "sector_name": complaint.get("sector_name"),
        "submitted_at": complaint.get("submitted_at"),
        "last_updated_at": complaint.get("last_updated_at"),
        "resolved_at": complaint.get("resolved_at"),
        "status_history": history_items,
    }

    for forbidden in FORBIDDEN_COMPLAINT_FIELDS:
        sanitized.pop(forbidden, None)

    return sanitized
