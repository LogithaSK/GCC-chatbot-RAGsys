
# backend/tests/test_retrieval.py

from retriever import tokenize


def test_tokenize():
    result = tokenize(
        "How can I report garbage?"
    )

    assert "garbage" in result
    assert "report" in result


def test_tokenize_empty():
    assert tokenize("") == []
