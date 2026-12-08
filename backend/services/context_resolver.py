import re


class ContextResolver:
    """Resolve conversational follow-up questions without crossing intent boundaries."""

    FOLLOWUP_PATTERNS = [
        r"\bhow long\b",
        r"\bhow much\b",
        r"\bhow many\b",
        r"\bwhat about\b",
        r"\bwhat if\b",
        r"\bwhat documents\b",
        r"\bdocuments?\s+(?:are\s+)?(?:required|needed)\b",
        r"\bwhen will it\b",
        r"\bwhen was it\b",
        r"\bwhere is it\b",
        r"\bwhere can i find it\b",
        r"\bwho is responsible for it\b",
        r"\bis it\b",
        r"\bwill it\b",
        r"\bdoes it\b",
        r"\bcan i do that\b",
        r"\bthat\b",
        r"\bthis\b",
        r"\bthere\b",
        r"\bit\b",
    ]

    def is_followup(self, question: str) -> bool:
        text = (question or "").strip().lower()
        if not text:
            return False
        return any(re.search(pattern, text) for pattern in self.FOLLOWUP_PATTERNS)

    def resolve_for_faq(
        self,
        question: str,
        active_faq_question: str | None = None,
    ) -> str:
        """Resolve an FAQ follow-up against the active FAQ topic only."""
        cleaned = (question or "").strip()
        if not cleaned or not active_faq_question:
            return cleaned

        if not self.is_followup(cleaned):
            return cleaned

        return f"{cleaned} (regarding: {active_faq_question})"

    def resolve(self, question, history):
        question = question.strip()

        if not history:
            return question

        if not self.is_followup(question):
            return question

        previous_user_questions = [
            message["content"]
            for message in history
            if message.get("role") == "user"
        ]

        if not previous_user_questions:
            return question

        previous_question = previous_user_questions[-1]

        # Attach the prior topic instead of relying on an LLM rewrite.
        return (
            f"{question} "
            f"(regarding: {previous_question})"
        )


def resolve_context(question, history):
    return ContextResolver().resolve(question, history)
