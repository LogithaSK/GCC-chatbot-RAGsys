
# backend/tests/test_context.py

from services.context_resolver import (
    ContextResolver
)


def test_context_without_history():
    resolver = ContextResolver()

    question = "How to report garbage?"

    result = resolver.resolve(
        question,
        []
    )

    assert result == question
