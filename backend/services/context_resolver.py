
import re


class ContextResolver:

    
    FOLLOWUP_PATTERNS = [
        r"\bhow long\b",
        r"\bhow much\b",
        r"\bhow many\b",
        r"\bwhat about\b",
        r"\bwhat if\b",
        r"\bwhen will it\b",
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


    def resolve(self, question, history):
        question = question.strip()

        if not history:
            return question

        is_followup = any(
            re.search(pattern, question.lower())
            for pattern in self.FOLLOWUP_PATTERNS
        )

        # Standalone questions remain untouched.
        if not is_followup:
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
