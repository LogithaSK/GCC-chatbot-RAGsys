"""Services package for GCC Chatbot:
- query_preprocessor: normalizes and enriches user queries.
- context_resolver: resolves conversational follow-ups into standalone retrieval queries.
- answer_validator: validates retrieval sufficiency and answer grounding.
"""

from .query_preprocessor import preprocess_query
from .context_resolver import resolve_context
from .answer_validator import (
    validate_retrieval_sufficiency,
    validate_answer_grounding,
    ValidationResult,
)

__all__ = [
    "preprocess_query",
    "resolve_context",
    "validate_retrieval_sufficiency",
    "validate_answer_grounding",
    "ValidationResult",
]
