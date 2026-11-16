
import re

FOLLOWUP_PATTERNS = [
    r"\bit\b",
    r"\bthat\b",
    r"\bthis\b",
    r"\bthose\b",
    r"\bthem\b",
    r"\bthere\b",
    r"\bwhat about\b",
    r"\bhow about\b",
    r"\bmore details\b",
    r"\bexplain more\b",
    r"\bhow to apply\b",
    r"\bhow to track\b",
]


def is_followup(message):
    message = message.lower().strip()

    return any(
        re.search(pattern, message)
        for pattern in FOLLOWUP_PATTERNS
    )


def resolve_context(message, session):
    if not session or not session["messages"]:
        return message

    if not is_followup(message):
        return message

    recent_messages = session["messages"][-6:]

    history = "\n".join(
        f'{item["role"]}: {item["content"]}'
        for item in recent_messages
    )

    return f"""
Previous conversation:
{history}

Current user question:
{message}

Understand the current question using the previous
conversation. Preserve the original meaning.
Return only the standalone question.
"""
