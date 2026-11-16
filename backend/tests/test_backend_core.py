"""Comprehensive backend core integration tests for GCC Public Grievance Chatbot."""
import sys
import time
from pathlib import Path

# Add backend directory to path
BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient
import config
from main import app
from retriever import Retriever
from services.query_preprocessor import preprocess_query
from services.context_resolver import resolve_context
from services.answer_validator import (
    validate_retrieval_sufficiency,
    validate_answer_grounding,
)


def test_query_preprocessor():
    print("\n--- Running Test: Query Preprocessor ---")
    query = "  how to report   pot   hole via gcc pgr ??? "
    processed = preprocess_query(query)
    print(f"Original: {query!r} -> Processed: {processed!r}")
    assert "pothole" in processed
    assert "Greater Chennai Corporation" in processed
    assert "Public Grievance Redressal" in processed


def test_context_resolver_followup():
    print("\n--- Running Test: Context Resolver Followup ---")
    history = [
        {"role": "user", "content": "How do I report a pothole?"},
        {"role": "assistant", "content": "You can report potholes on Namma Chennai App or call 1913."},
    ]
    followup = "How long will it take?"
    resolved = resolve_context(followup, history)
    print(f"Followup: {followup!r} -> Resolved: {resolved!r}")
    assert "pothole" in resolved.lower()


def test_context_resolver_standalone():
    print("\n--- Running Test: Context Resolver Standalone Preservation ---")
    history = [
        {"role": "user", "content": "How do I report a pothole?"},
        {"role": "assistant", "content": "You can report potholes on Namma Chennai App or call 1913."},
    ]
    standalone = "How to apply for a birth certificate?"
    resolved = resolve_context(standalone, history)
    print(f"Standalone: {standalone!r} -> Resolved: {resolved!r}")
    assert resolved == standalone


def test_retriever():
    print("\n--- Running Test: Retriever ---")
    retriever = Retriever()
    assert len(retriever.faqs) == 167
    hits = retriever.search("how can I report a pothole", k=4)
    print(f"Retrieved {len(hits)} hits:")
    for h in hits:
        print(f"  [{h.faq_id}] (score: {h.score:.4f}, source: {h.source}) Q: {h.question}")
    assert len(hits) > 0
    top = hits[0]
    assert "pothole" in top.question.lower() or "road" in top.question.lower()


def test_retrieval_sufficiency_validator():
    print("\n--- Running Test: Retrieval Sufficiency Validator ---")
    retriever = Retriever()
    hits = retriever.search("how can I report a pothole", k=4)
    valid_result = validate_retrieval_sufficiency("how can I report a pothole", hits)
    print(f"Valid result: is_valid={valid_result.is_valid}, reason={valid_result.reason}")
    assert valid_result.is_valid

    invalid_result = validate_retrieval_sufficiency("quantum teleportation warp speed", [])
    print(f"Invalid result: is_valid={invalid_result.is_valid}, reason={invalid_result.reason}")
    assert not invalid_result.is_valid


def test_answer_grounding_validator():
    print("\n--- Running Test: Answer Grounding Validator ---")
    retriever = Retriever()
    hits = retriever.search("how can I report a pothole", k=4)

    # Valid grounded answer 
    valid_ans = "For pothole complaints, you can register your complaint on the GCC PGR system or via WhatsApp at +91 94999 33644."
    res1 = validate_answer_grounding("pothole", valid_ans, hits)
    print(f"Grounded answer check: is_valid={res1.is_valid}")
    assert res1.is_valid

    # False promise / hallucinated action
    bad_ans1 = "Your grievance has been lodged with ticket ID 998811."
    res2 = validate_answer_grounding("pothole", bad_ans1, hits)
    print(f"False promise check: is_valid={res2.is_valid}, reason={res2.reason}")
    assert not res2.is_valid

    # Hallucinated phone number
    bad_ans2 = "Please call 9876543210 for immediate pothole repair."
    res3 = validate_answer_grounding("pothole", bad_ans2, hits)
    print(f"Fake number check: is_valid={res3.is_valid}, reason={res3.reason}")
    assert not res3.is_valid


def test_fastapi_endpoints():
    print("\n--- Running Test: FastAPI Endpoints (/health, /api/chat, session management) ---")
    with TestClient(app) as client:
        # Health check
        h = client.get("/health")
        print("Health status code:", h.status_code)
        h_data = h.json()
        print("Health payload:", h_data)
        assert h.status_code == 200
        assert h_data["status"] == "healthy"
        assert h_data["faqs_loaded"] == 167

        # Chat valid question
        t0 = time.time()
        c1 = client.post("/api/chat", json={"message": "How can I report a pothole?"})
        elapsed = time.time() - t0
        print(f"Chat request took {elapsed:.2f}s, status: {c1.status_code}")
        c1_data = c1.json()
        print("Answer excerpt:", c1_data["answer"][:100], "...")
        print("Mode:", c1_data["mode"])
        print("Answer status:", c1_data["answer_status"])
        print("Sources count:", len(c1_data["sources"]))
        assert c1.status_code == 200
        assert c1_data["answer_status"] == "answered"
        assert len(c1_data["sources"]) > 0
        session_id = c1_data["session_id"]

        # Conversational follow-up
        t1 = time.time()
        c2 = client.post("/api/chat", json={"session_id": session_id, "message": "How long will it take?"})
        elapsed2 = time.time() - t1
        print(f"Followup request took {elapsed2:.2f}s, status: {c2.status_code}")
        c2_data = c2.json()
        print("Followup answer excerpt:", c2_data["answer"][:100], "...")
        assert c2.status_code == 200
        assert len(c2_data["sources"]) > 0

        # Out-of-scope question -> Safe Fallback
        c3 = client.post("/api/chat", json={"message": "How do I build a nuclear reactor?"})
        c3_data = c3.json()
        print("Out-of-scope mode:", c3_data["mode"])
        print("Out-of-scope status:", c3_data["answer_status"])
        print("Out-of-scope answer:", c3_data["answer"])
        assert c3_data["mode"] == "no_match"
        assert c3_data["answer_status"] == "unanswered"
        assert "1913" in c3_data["answer"]

        # Session delete
        d = client.delete(f"/api/session/{session_id}")
        assert d.status_code == 200
        assert d.json().get("cleared") is True
        print("Session successfully cleared.")


if __name__ == "__main__":
    test_query_preprocessor()
    test_context_resolver_followup()
    test_context_resolver_standalone()
    test_retriever()
    test_retrieval_sufficiency_validator()
    test_answer_grounding_validator()
    test_fastapi_endpoints()
    print("\n==========================================")
    print("  ALL BACKEND INTEGRATION TESTS PASSED!   ")
    print("==========================================")
