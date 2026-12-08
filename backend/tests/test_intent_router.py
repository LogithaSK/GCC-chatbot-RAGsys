"""Comprehensive test suite for IntentRouter, ComplaintService, Auth boundaries, and Chat orchestration."""

from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

import jwt
import pytest
from fastapi.testclient import TestClient

from config import AUTH_JWT_ALGORITHM, AUTH_JWT_SECRET
from services.chatbot_service import ChatbotService
from services.complaint_service import ComplaintService
from services.intent_router import IntentRouter, IntentType


# ---------------------------------------------------------------------------
# 1. IntentRouter classification & context tests
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "query,expected_intent",
    [
        ("What happened to my recent complaint?", IntentType.COMPLAINT_TRACKING),
        ("Check my complaint status", IntentType.COMPLAINT_TRACKING),
        ("GCC-2026-000123", IntentType.COMPLAINT_TRACKING),
        ("Show my latest grievance", IntentType.COMPLAINT_TRACKING),
        ("How can I register a complaint?", IntentType.FAQ),
        ("What is the procedure for streetlight repair?", IntentType.FAQ),
        ("How do I report garbage dumping?", IntentType.FAQ),
        ("How long does complaint resolution take?", IntentType.FAQ),
        ("How can I track my complaint?", IntentType.FAQ),
        ("How do I know who is handling my complaint?", IntentType.FAQ),
        ("What if my complaint is not resolved?", IntentType.FAQ),
        ("Can I raise a complaint without a photo?", IntentType.FAQ),
        ("How can I track the status of my voter ID application?", IntentType.FAQ),
    ],
)
def test_standalone_intent_classification(query, expected_intent):
    router = IntentRouter()
    result = router.route(query)
    assert result.intent == expected_intent
    assert 0.0 <= result.confidence <= 1.0
    if expected_intent == IntentType.COMPLAINT_TRACKING:
        assert result.requires_auth is True
    else:
        assert result.requires_auth is False


def test_ambiguous_unresolved_complaint_triggers_clarification():
    router = IntentRouter()
    result = router.route("My complaint is still unresolved. What should I do?")
    assert result.intent == IntentType.GENERAL_CLARIFICATION
    assert result.requires_clarification is True
    assert len(result.clarification_options) >= 2


def test_clarification_reply_resolves_to_tracking_or_faq():
    router = IntentRouter()
    state = {
        "last_intent": None,
        "active_complaint_number": None,
        "active_faq_question": None,
        "pending_clarification": {
            "original_question": "My complaint is still unresolved. What should I do?",
            "kind": "unresolved_or_general",
            "options": [
                "Check my existing complaint status",
                "General escalation guidance",
            ],
        },
    }

    r1 = router.route("Check my existing complaint status", session_state=state)
    assert r1.intent == IntentType.COMPLAINT_TRACKING
    assert r1.requires_auth is True

    r2 = router.route("General escalation guidance", session_state=state)
    assert r2.intent == IntentType.FAQ
    assert r2.requires_auth is False
    assert "not resolved" in r2.resolved_question.lower()


def test_complaint_followup_context_conversation_1():
    router = IntentRouter()
    state = {
        "last_intent": IntentType.COMPLAINT_TRACKING.value,
        "active_complaint_number": "GCC-2026-000123",
        "active_faq_question": None,
        "pending_clarification": None,
    }

    r_sub = router.route("When was it submitted?", session_state=state)
    assert r_sub.intent == IntentType.COMPLAINT_TRACKING
    assert r_sub.complaint_number == "GCC-2026-000123"
    assert r_sub.followup_field == "submitted_at"

    r_status = router.route("What about its status?", session_state=state)
    assert r_status.intent == IntentType.COMPLAINT_TRACKING
    assert r_status.complaint_number == "GCC-2026-000123"
    assert r_status.followup_field == "status"


def test_faq_followup_context_conversation_2():
    router = IntentRouter()
    state = {
        "last_intent": IntentType.FAQ.value,
        "active_complaint_number": None,
        "active_faq_question": "How do I register a complaint?",
        "pending_clarification": None,
    }

    r_docs = router.route("What documents are required?", session_state=state)
    assert r_docs.intent == IntentType.FAQ
    assert r_docs.requires_auth is False
    assert "register a complaint" in r_docs.resolved_question.lower()

    r_status = router.route("What about its status?", session_state=state)
    assert r_status.intent == IntentType.FAQ
    assert "register a complaint" in r_status.resolved_question.lower()


def test_cold_start_context_dependent_queries_clarify():
    router = IntentRouter()

    r_status = router.route("What about its status?")
    assert r_status.intent == IntentType.GENERAL_CLARIFICATION
    assert r_status.requires_clarification is True

    r_docs = router.route("What documents are required?")
    assert r_docs.intent == IntentType.GENERAL_CLARIFICATION
    assert r_docs.requires_clarification is True


def test_no_cross_intent_contamination_when_switching_topics():
    router = IntentRouter()
    complaint_state = {
        "last_intent": IntentType.COMPLAINT_TRACKING.value,
        "active_complaint_number": "GCC-2026-000123",
        "active_faq_question": None,
        "pending_clarification": None,
    }

    # Switching from complaint tracking to an FAQ must not attach complaint context.
    r_faq = router.route(
        "What is the procedure for streetlight repair?",
        session_state=complaint_state,
    )
    assert r_faq.intent == IntentType.FAQ
    assert "GCC-2026-000123" not in r_faq.resolved_question

    # "What documents are required?" after a complaint must not pull the complaint ID into RAG.
    r_docs = router.route("What documents are required?", session_state=complaint_state)
    assert r_docs.intent == IntentType.GENERAL_CLARIFICATION
    assert r_docs.requires_clarification is True


def test_invalid_complaint_number_format_detected():
    router = IntentRouter()
    result = router.route("Check GCC-2026-123")
    assert result.intent == IntentType.GENERAL_CLARIFICATION
    assert result.requires_clarification is True
    assert result.invalid_complaint_number == "GCC-2026-123"
    assert result.complaint_number is None


# ---------------------------------------------------------------------------
# 2. ComplaintService unit tests (ownership, sanitization, bypasses LLM)
# ---------------------------------------------------------------------------


def test_complaint_service_sanitizes_internal_fields_and_formats_followups():
    service = ComplaintService()
    sample = {
        "complaint_id": 999,
        "user_id": 42,
        "priority": "Critical",
        "complaint_number": "GCC-2026-000123",
        "title": "Broken streetlight on Anna Salai",
        "status": "In Progress",
        "department_name": "Electrical",
        "sector_name": "Street Lights",
        "submitted_at": "2026-11-10 09:30:00",
        "last_updated_at": "2026-11-12 14:15:00",
        "resolved_at": None,
        "status_history": [
            {
                "history_id": 501,
                "old_status": None,
                "new_status": "Submitted",
                "changed_at": "2026-11-10 09:30:00",
            },
            {
                "history_id": 502,
                "old_status": "Submitted",
                "new_status": "In Progress",
                "changed_at": "2026-11-12 14:15:00",
            },
        ],
    }

    ownership = {
        "complaint_id": 999,
        "complaint_number": "GCC-2026-000123",
        "owner_user_id": 42,
        "owner_mobile_number": "+919876543210",
        "owner_mobile_verified": 1,
        "owner_mobile_is_test": 1,
    }

    with patch(
        "services.complaint_service.get_complaint_ownership_info",
        return_value=ownership,
    ) as mock_owner, patch(
        "services.complaint_service.get_complaint_by_id_for_user",
        return_value=sample,
    ) as mock_repo:
        res = service.handle_complaint_query(
            user={"user_id": 42},
            complaint_number="gcc-2026-000123",
            followup_field="submitted_at",
        )
        mock_owner.assert_called_once_with("GCC-2026-000123")
        mock_repo.assert_called_once_with(999, 42)

    assert res["status"] == "answered"
    assert "2026-11-10 09:30:00" in res["answer"]
    assert "GCC-2026-000123" in res["answer"]
    assert "Critical" not in res["answer"]
    assert "999" not in res["answer"]

    sanitized = service.sanitize_complaint(sample)
    assert "complaint_id" not in sanitized
    assert "user_id" not in sanitized
    assert "priority" not in sanitized
    assert all("history_id" not in h for h in sanitized["status_history"])


# ---------------------------------------------------------------------------
# 3. ChatbotService orchestration & bypass guarantees
# ---------------------------------------------------------------------------


def _build_mocked_chatbot_service() -> ChatbotService:
    with patch("services.chatbot_service.Retriever") as mock_ret_cls, patch(
        "services.chatbot_service.LLM"
    ) as mock_llm_cls:
        mock_ret = MagicMock()
        mock_ret.faqs = [
            {
                "faq_id": "FAQ_003",
                "question": "What if my complaint is not resolved?",
                "answer": "You can escalate by re-opening the complaint through the same channel.",
                "source_document": "PGR KBD v0.3",
                "keywords": ["reopen complaint", "escalate complaint"],
            }
        ]
        mock_ret.search.return_value = [
            {
                "faq": mock_ret.faqs[0],
                "semantic_score": 0.90,
                "keyword_score": 5.0,
                "rrf_score": 0.03,
            }
        ]
        mock_llm = MagicMock()
        mock_llm.generate_answer.return_value = (
            "You can escalate by re-opening the complaint through the same channel."
        )
        mock_ret_cls.return_value = mock_ret
        mock_llm_cls.return_value = mock_llm
        return ChatbotService()


def test_complaint_tracking_bypasses_llm_and_retriever():
    bot = _build_mocked_chatbot_service()
    session_state = {
        "last_intent": None,
        "active_complaint_number": None,
        "active_faq_question": None,
        "pending_clarification": None,
    }
    sample = {
        "complaint_id": 10,
        "user_id": 6,
        "priority": "High",
        "complaint_number": "GCC-2026-000001",
        "title": "Garbage not collected",
        "status": "In Progress",
        "department_name": "Solid Waste Management",
        "sector_name": "Garbage",
        "submitted_at": "2026-11-01 10:00:00",
        "last_updated_at": "2026-11-02 12:00:00",
        "resolved_at": None,
        "status_history": [],
    }

    with patch(
        "services.complaint_service.get_latest_complaint_by_user_id",
        return_value=sample,
    ):
        res = bot.process_message(
            "What happened to my recent complaint?",
            history=[],
            user={"user_id": 6},
            session_state=session_state,
        )

    assert res["status"] == "answered"
    assert res["intent"] == "COMPLAINT_TRACKING"
    assert "GCC-2026-000001" in res["answer"]
    assert res["timings"]["faq_retrieval_ms"] == 0.0
    assert res["timings"]["llm_generation_ms"] == 0.0
    assert res["timings"]["intent_routing_ms"] < 50.0
    bot.retriever.search.assert_not_called()
    bot.llm.generate_answer.assert_not_called()

    # Follow-up in the same session answers submission date directly from DB.
    ownership_6 = {
        "complaint_id": 10,
        "complaint_number": "GCC-2026-000001",
        "owner_user_id": 6,
        "owner_mobile_number": "+919876543210",
        "owner_mobile_verified": 1,
        "owner_mobile_is_test": 1,
    }
    with patch(
        "services.complaint_service.get_complaint_ownership_info",
        return_value=ownership_6,
    ), patch(
        "services.complaint_service.get_complaint_by_id_for_user",
        return_value=sample,
    ) as mock_by_id:
        followup = bot.process_message(
            "When was it submitted?",
            history=[],
            user={"user_id": 6},
            session_state=session_state,
        )
        mock_by_id.assert_called_once_with(10, 6)

    assert followup["status"] == "answered"
    assert "2026-11-01 10:00:00" in followup["answer"]
    bot.retriever.search.assert_not_called()
    bot.llm.generate_answer.assert_not_called()


# ---------------------------------------------------------------------------
# 4. FastAPI integration tests: Auth, JWT, Cross-user, Session isolation
# ---------------------------------------------------------------------------


def _make_jwt(user_id: int, expired: bool = False) -> str:
    now = datetime.now(timezone.utc)
    exp = now - timedelta(minutes=5) if expired else now + timedelta(minutes=30)
    payload = {
        "sub": str(user_id),
        "user_ref": f"USR_{user_id}",
        "token_type": "access",
        "iat": now,
        "exp": exp,
    }
    return jwt.encode(payload, AUTH_JWT_SECRET, algorithm=AUTH_JWT_ALGORITHM)


def test_api_guest_auth_jwt_and_cross_user_boundaries():
    import main

    client = TestClient(main.app)
    main.sessions.clear()

    user_6 = {
        "user_id": 6,
        "user_ref": "USR_6",
        "display_name": "User Six",
        "mobile_number": "+919876543210",
        "mobile_verified": 1,
        "mobile_is_test": 1,
    }
    user_2 = {
        "user_id": 2,
        "user_ref": "USR_2",
        "display_name": "User Two",
        "mobile_number": "+919876543211",
        "mobile_verified": 1,
        "mobile_is_test": 1,
    }
    sample_complaint_user_6 = {
        "complaint_id": 1,
        "user_id": 6,
        "priority": "High",
        "complaint_number": "GCC-2026-000001",
        "title": "Pothole on main road",
        "status": "In Progress",
        "department_name": "Roads",
        "sector_name": "Road & Footpath",
        "submitted_at": "2026-11-05 08:00:00",
        "last_updated_at": "2026-11-06 09:00:00",
        "resolved_at": None,
        "status_history": [],
    }

    with patch("main.save_conversation"), patch("main.save_unanswered_query") as mock_unanswered:
        # 1. Guest personal complaint query -> graceful auth_required (not logged to unanswered_queries).
        guest_res = client.post(
            "/api/chat",
            json={"message": "What happened to my recent complaint?"},
        )
        assert guest_res.status_code == 200
        guest_data = guest_res.json()
        assert guest_data["status"] == "auth_required"
        assert guest_data["requires_auth"] is True
        assert guest_data["mode"] == "auth_required"
        assert guest_data["intent"] == "COMPLAINT_TRACKING"
        mock_unanswered.assert_not_called()

        # 2. Invalid JWT -> 401 (never silently treated as guest).
        bad_jwt_res = client.post(
            "/api/chat",
            headers={"Authorization": "Bearer invalid.token.value"},
            json={"message": "How can I register a complaint?"},
        )
        assert bad_jwt_res.status_code == 401

        # 3. Expired JWT -> 401 (never silently treated as guest).
        expired_token = _make_jwt(6, expired=True)
        expired_res = client.post(
            "/api/chat",
            headers={"Authorization": f"Bearer {expired_token}"},
            json={"message": "How can I register a complaint?"},
        )
        assert expired_res.status_code == 401

        # 4. Authenticated user 6 accesses own complaint.
        token_6 = _make_jwt(6)
        ownership_user_6 = {
            "complaint_id": 1,
            "complaint_number": "GCC-2026-000001",
            "owner_user_id": 6,
            "owner_mobile_number": "+919876543210",
            "owner_mobile_verified": 1,
            "owner_mobile_is_test": 1,
        }
        with patch("dependencies.auth.get_user_by_id", return_value=user_6), patch(
            "services.complaint_service.get_complaint_ownership_info",
            return_value=ownership_user_6,
        ), patch(
            "services.complaint_service.get_complaint_by_id_for_user",
            return_value=sample_complaint_user_6,
        ):
            ok_res = client.post(
                "/api/chat",
                headers={"Authorization": f"Bearer {token_6}"},
                json={"message": "Check GCC-2026-000001"},
            )
            assert ok_res.status_code == 200
            ok_data = ok_res.json()
            assert ok_data["status"] == "answered"
            assert ok_data["mode"] == "complaint"
            assert "GCC-2026-000001" in ok_data["answer"]
            assert "High" not in ok_data["answer"]
            user_6_session = ok_data["session_id"]

        # 5. Cross-user access: user 2 tries user 6's complaint AND tries reusing user 6's session_id.
        token_2 = _make_jwt(2)
        with patch("dependencies.auth.get_user_by_id", return_value=user_2), patch(
            "services.complaint_service.get_complaint_ownership_info",
            return_value=ownership_user_6,
        ), patch(
            "services.complaint_access_service.create_challenge",
            return_value="ch-1",
        ):
            cross_res = client.post(
                "/api/chat",
                headers={"Authorization": f"Bearer {token_2}"},
                json={
                    "session_id": user_6_session,
                    "message": "GCC-2026-000001",
                },
            )
            assert cross_res.status_code == 200
            cross_data = cross_res.json()
            assert cross_data["session_id"] != user_6_session  # Session rotated for isolation.
            assert cross_data["status"] == "cross_user_otp_required"
            assert cross_data["mode"] == "cross_user_otp_required"
            assert cross_data["challenge"]["masked_mobile"] == "******3210"
            assert "+919876543210" not in cross_data["answer"]
            assert "Pothole on main road" not in cross_data["answer"]
            mock_unanswered.assert_not_called()

        # 6. Protected /api/complaints/{complaint_number} endpoint boundaries.
        unauth_endpoint = client.get("/api/complaints/GCC-2026-000001")
        assert unauth_endpoint.status_code == 401

        with patch("dependencies.auth.get_user_by_id", return_value=user_6):
            invalid_fmt = client.get(
                "/api/complaints/GCC-2026-123",
                headers={"Authorization": f"Bearer {token_6}"},
            )
            assert invalid_fmt.status_code == 200
            assert invalid_fmt.json()["status"] == "invalid_format"

            with patch(
                "services.complaint_service.get_complaint_by_number_for_user",
                return_value=sample_complaint_user_6,
            ):
                valid_ep = client.get(
                    "/api/complaints/GCC-2026-000001",
                    headers={"Authorization": f"Bearer {token_6}"},
                )
                assert valid_ep.status_code == 200
                body = valid_ep.json()
                assert body["status"] == "success"
                assert "complaint_id" not in body["complaint"]
                assert "user_id" not in body["complaint"]
                assert "priority" not in body["complaint"]
