"""Security, normalization, privacy, and cross-user OTP test suite (Section 9 A-F)."""

from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import jwt
import pytest
from fastapi.testclient import TestClient

from config import AUTH_JWT_ALGORITHM, AUTH_JWT_SECRET
from services.complaint_normalizer import (
    extract_complaint_number,
    normalize_complaint_number,
)
from services.intent_router import IntentRouter, IntentType
from services.privacy_filter import (
    mask_mobile_number,
    redact_pii_text,
    sanitize_complaint_record,
)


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


class InMemoryChallengeStore:
    """In-memory state machine mirroring complaint_access_challenges SQL semantics."""

    def __init__(self):
        self.rows: dict[str, dict] = {}
        self.now_offset = timedelta(0)

    def _now(self) -> datetime:
        return datetime.now(timezone.utc).replace(tzinfo=None) + self.now_offset

    def create_challenge(
        self,
        challenge_id: str,
        session_id: str,
        requesting_user_id: int,
        target_user_id: int,
        complaint_id: int,
        complaint_number: str,
        target_mobile_number: str,
        expires_at: datetime,
        max_attempts: int = 5,
        max_resends: int = 3,
    ):
        for row in self.rows.values():
            if (
                row["session_id"] == session_id
                and row["requesting_user_id"] == requesting_user_id
                and row["complaint_id"] == complaint_id
                and row["status"] in {"pending_confirmation", "otp_sent"}
            ):
                row["status"] = "cancelled"

        self.rows[challenge_id] = {
            "challenge_id": challenge_id,
            "session_id": session_id,
            "requesting_user_id": requesting_user_id,
            "target_user_id": target_user_id,
            "complaint_id": complaint_id,
            "complaint_number": complaint_number,
            "target_mobile_number": target_mobile_number,
            "otp_hash": None,
            "status": "pending_confirmation",
            "attempts": 0,
            "max_attempts": max_attempts,
            "resend_count": 0,
            "max_resends": max_resends,
            "last_sent_at": None,
            "expires_at": expires_at,
            "verified_at": None,
            "consumed_at": None,
        }
        return challenge_id

    def get_challenge(self, challenge_id: str, session_id: str, requesting_user_id: int):
        row = self.rows.get(challenge_id)
        if not row:
            return None
        if row["session_id"] != session_id or row["requesting_user_id"] != requesting_user_id:
            return None
        return dict(row)

    def mark_otp_sent(
        self,
        challenge_id: str,
        session_id: str,
        requesting_user_id: int,
        otp_hash: str,
        sent_at: datetime,
        expires_at: datetime,
        is_resend: bool,
    ) -> bool:
        row = self.rows.get(challenge_id)
        if not row or row["session_id"] != session_id or row["requesting_user_id"] != requesting_user_id:
            return False
        if row["expires_at"] <= self._now():
            return False
        if is_resend:
            if row["status"] != "otp_sent" or row["resend_count"] >= row["max_resends"]:
                return False
            row["resend_count"] += 1
        else:
            if row["status"] != "pending_confirmation":
                return False
        row["otp_hash"] = otp_hash
        row["status"] = "otp_sent"
        row["attempts"] = 0
        row["last_sent_at"] = sent_at
        row["expires_at"] = expires_at
        return True

    def increment_attempts(self, challenge_id: str, session_id: str, requesting_user_id: int) -> bool:
        row = self.rows.get(challenge_id)
        if not row or row["session_id"] != session_id or row["requesting_user_id"] != requesting_user_id:
            return False
        if row["status"] != "otp_sent" or row["attempts"] >= row["max_attempts"]:
            return False
        row["attempts"] += 1
        if row["attempts"] >= row["max_attempts"]:
            row["status"] = "locked"
        return True

    def consume_verified(self, challenge_id: str, session_id: str, requesting_user_id: int) -> bool:
        row = self.rows.get(challenge_id)
        if not row or row["session_id"] != session_id or row["requesting_user_id"] != requesting_user_id:
            return False
        if row["status"] != "otp_sent" or row["attempts"] >= row["max_attempts"] or row["expires_at"] <= self._now():
            return False
        row["status"] = "consumed"
        row["otp_hash"] = None
        row["verified_at"] = self._now()
        row["consumed_at"] = self._now()
        return True

    def invalidate_session(self, session_id: str, requesting_user_id: int | None = None):
        for row in self.rows.values():
            if row["session_id"] == session_id and (
                requesting_user_id is None or row["requesting_user_id"] == requesting_user_id
            ):
                if row["status"] in {"pending_confirmation", "otp_sent"}:
                    row["status"] = "cancelled"
                    row["otp_hash"] = None


# ---------------------------------------------------------------------------
# A. Complaint-number variations & normalization
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "raw_input,expected",
    [
        ("GCC-2026-000010", "GCC-2026-000010"),
        ("gcc-2026-000010", "GCC-2026-000010"),
        ("GCC 2026 000010", "GCC-2026-000010"),
        ("GCC2026000010", "GCC-2026-000010"),
        ("GCC-2026 -000010", "GCC-2026-000010"),
        ("GCC / 2026 / 000010", "GCC-2026-000010"),
        ("GCC 2026-000010", "GCC-2026-000010"),
        ("What happened to GCC-2026 -000010?", "GCC-2026-000010"),
        ("Check gcc / 2026 / 000010 please", "GCC-2026-000010"),
    ],
)
def test_complaint_number_variations_normalize_canonically(raw_input, expected):
    extracted = extract_complaint_number(raw_input)
    assert extracted.normalized == expected
    assert extracted.incomplete_or_ambiguous is None

    router = IntentRouter()
    route = router.route(raw_input)
    assert route.intent == IntentType.COMPLAINT_TRACKING
    assert route.complaint_number == expected


@pytest.mark.parametrize(
    "bad_input",
    [
        "GCC-2026-10",
        "GCC-2026",
        "GCC12345",
        "GCC 2026 12",
        "Check GCC-2026-000010 and GCC-2026-000011",
    ],
)
def test_incomplete_or_ambiguous_numbers_clarify(bad_input):
    extracted = extract_complaint_number(bad_input)
    assert extracted.normalized is None
    assert extracted.incomplete_or_ambiguous is not None

    router = IntentRouter()
    route = router.route(bad_input)
    assert route.intent == IntentType.GENERAL_CLARIFICATION
    assert route.requires_clarification is True


def test_helpline_gcc_1913_not_treated_as_incomplete_ticket():
    extracted = extract_complaint_number("Can I call GCC 1913 for help?")
    assert extracted.normalized is None
    assert extracted.incomplete_or_ambiguous is None
    assert normalize_complaint_number("GCC-2026-000010") == "GCC-2026-000010"
    assert normalize_complaint_number("GCC-2026-10") is None


# ---------------------------------------------------------------------------
# E. Privacy protection & PII scrubbing
# ---------------------------------------------------------------------------


def test_privacy_filter_strips_ids_addresses_and_pii():
    assert mask_mobile_number("+919876543210") == "******3210"
    assert mask_mobile_number("123") == "******"

    raw = {
        "complaint_id": 10,
        "user_id": 2,
        "priority": "Critical",
        "complaint_number": "GCC-2026-000010",
        "title": "Water pipe leakage",
        "description": (
            "Water leak at House No. 14, Demo Street 24, Demo Area 10, 600001. "
            "Contact +91 98765 43210 or citizen@example.com, Aadhaar 1234 5678 9012."
        ),
        "location_text": "No 14, Demo Street 24",
        "zone": "Demo Zone 1",
        "ward": "Demo Ward 2",
        "source_channel": "Web",
        "status": "In Progress",
        "department_name": "Water Supply",
        "sector_name": "Water / Electricity",
        "submitted_at": "2026-11-01 09:00:00",
        "last_updated_at": "2026-11-02 10:00:00",
        "resolved_at": None,
        "status_history": [
            {
                "history_id": 77,
                "old_status": "Submitted",
                "new_status": "In Progress",
                "changed_by_role": "Department",
                "remarks": "Inspector called 9876543210 at Door No. 14, Gandhi Road.",
                "changed_at": "2026-11-02 10:00:00",
            }
        ],
    }

    clean = sanitize_complaint_record(raw)
    for forbidden in ("complaint_id", "user_id", "priority", "location_text", "zone", "ward", "source_channel"):
        assert forbidden not in clean
    for forbidden_hist in ("history_id", "changed_by_role"):
        assert forbidden_hist not in clean["status_history"][0]

    assert "98765" not in clean["description"]
    assert "citizen@example.com" not in clean["description"]
    assert "1234 5678 9012" not in clean["description"]
    assert "House No. 14" not in clean["description"]
    assert "Demo Street 24" not in clean["description"]
    assert "600001" not in clean["description"]
    assert "9876543210" not in clean["status_history"][0]["remarks"]
    assert "Gandhi Road" not in clean["status_history"][0]["remarks"]

    assert redact_pii_text("Ticket GCC-2026-000010 near Anna Street") == "Ticket GCC-2026-000010 [redacted location]"


# ---------------------------------------------------------------------------
# B, C, D, F. Same-user, Cross-user OTP lifecycle, Security & Regressions
# ---------------------------------------------------------------------------


def _sample_users_and_complaints():
    user_a = {
        "user_id": 1,
        "user_ref": "USR_A",
        "display_name": "User A",
        "mobile_number": "+919800000001",
        "mobile_verified": 1,
        "mobile_is_test": 1,
    }
    user_b = {
        "user_id": 2,
        "user_ref": "USR_B",
        "display_name": "User B",
        "mobile_number": "+919876541234",
        "mobile_verified": 1,
        "mobile_is_test": 1,
    }
    complaint_10 = {
        "complaint_id": 10,
        "user_id": 2,
        "priority": "High",
        "complaint_number": "GCC-2026-000010",
        "title": "Garbage overflow",
        "description": "Overflowing bin near Demo Street 16, Demo Area 1. Call 9876541234.",
        "location_text": "Demo Street 16, Demo Area 1",
        "zone": "Zone 1",
        "ward": "Ward 8",
        "status": "In Progress",
        "department_name": "Solid Waste Management",
        "sector_name": "Garbage",
        "submitted_at": "2026-11-10 08:00:00",
        "last_updated_at": "2026-11-11 11:00:00",
        "resolved_at": None,
        "status_history": [
            {
                "history_id": 101,
                "old_status": "Submitted",
                "new_status": "In Progress",
                "changed_by_role": "Department",
                "remarks": "Assigned to sanitation crew.",
                "changed_at": "2026-11-11 11:00:00",
            }
        ],
    }
    complaint_11 = {
        "complaint_id": 11,
        "user_id": 2,
        "priority": "Low",
        "complaint_number": "GCC-2026-000011",
        "title": "Drainage clog",
        "description": "Clogged storm drain.",
        "location_text": "Demo Street 99",
        "zone": "Zone 2",
        "ward": "Ward 3",
        "status": "Submitted",
        "department_name": "Storm Water Drain",
        "sector_name": "Drainage",
        "submitted_at": "2026-11-12 08:00:00",
        "last_updated_at": "2026-11-12 08:00:00",
        "resolved_at": None,
        "status_history": [],
    }
    ownership_10 = {
        "complaint_id": 10,
        "complaint_number": "GCC-2026-000010",
        "owner_user_id": 2,
        "owner_mobile_number": "+919876541234",
        "owner_mobile_verified": 1,
        "owner_mobile_is_test": 1,
    }
    ownership_11 = {
        "complaint_id": 11,
        "complaint_number": "GCC-2026-000011",
        "owner_user_id": 2,
        "owner_mobile_number": "+919876541234",
        "owner_mobile_verified": 1,
        "owner_mobile_is_test": 1,
    }
    return user_a, user_b, complaint_10, complaint_11, ownership_10, ownership_11


def test_cross_user_otp_end_to_end_security_and_single_complaint_scope():
    import main

    store = InMemoryChallengeStore()
    user_a, user_b, complaint_10, complaint_11, ownership_10, ownership_11 = (
        _sample_users_and_complaints()
    )
    sent_otps: list[str] = []

    def fake_deliver(mobile_number, otp, complaint_number, is_test_account=False):
        sent_otps.append(otp)
        return True, "test_gateway"

    def fake_ownership(num):
        if num == "GCC-2026-000010":
            return ownership_10
        if num == "GCC-2026-000011":
            return ownership_11
        return None

    def fake_by_id(cid, uid):
        if cid == 10 and uid == 2:
            return complaint_10
        if cid == 11 and uid == 2:
            return complaint_11
        return None

    client = TestClient(main.app)
    main.sessions.clear()
    token_a = _make_jwt(1)
    token_b = _make_jwt(2)

    with patch("main.save_conversation"), patch("main.save_unanswered_query"), patch(
        "dependencies.auth.get_user_by_id",
        side_effect=lambda uid: user_a if uid == 1 else user_b,
    ), patch(
        "services.complaint_service.get_complaint_ownership_info",
        side_effect=fake_ownership,
    ), patch(
        "services.complaint_service.get_complaint_by_id_for_user",
        side_effect=fake_by_id,
    ), patch(
        "services.complaint_access_service.get_complaint_by_id_for_user",
        side_effect=fake_by_id,
    ), patch(
        "services.complaint_access_service.create_challenge",
        side_effect=store.create_challenge,
    ), patch(
        "services.complaint_access_service.get_challenge_for_session_user",
        side_effect=store.get_challenge,
    ), patch(
        "services.complaint_access_service.mark_otp_sent",
        side_effect=store.mark_otp_sent,
    ), patch(
        "services.complaint_access_service.increment_challenge_attempts",
        side_effect=store.increment_attempts,
    ), patch(
        "services.complaint_access_service.consume_verified_challenge",
        side_effect=store.consume_verified,
    ), patch(
        "repositories.complaint_access_repository.invalidate_challenges_for_session",
        side_effect=store.invalidate_session,
    ), patch(
        "services.complaint_access_service._deliver_sms_otp",
        side_effect=fake_deliver,
    ):
        # Step 1: User A asks for User B's complaint using flexible format.
        chat_res = client.post(
            "/api/chat",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"message": "What happened to GCC 2026-000010?"},
        )
        assert chat_res.status_code == 200
        chat_data = chat_res.json()
        assert chat_data["status"] == "cross_user_otp_required"
        assert chat_data["mode"] == "cross_user_otp_required"
        assert "Garbage overflow" not in chat_data["answer"]
        assert "+919876541234" not in chat_data["answer"]
        assert "******1234" in chat_data["answer"]
        # OTP must NOT have been sent before explicit user confirmation.
        assert len(sent_otps) == 0

        challenge_id = chat_data["challenge"]["challenge_id"]
        session_id = chat_data["session_id"]

        # Verification before explicit confirmation must fail.
        premature = client.post(
            "/api/complaints/access-challenge/verify",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"challenge_id": challenge_id, "session_id": session_id, "otp": "123456"},
        )
        assert premature.status_code == 400

        # Step 2: Explicit confirmation -> sends OTP.
        send_res = client.post(
            "/api/complaints/access-challenge/send-otp",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"challenge_id": challenge_id, "session_id": session_id},
        )
        assert send_res.status_code == 200
        assert send_res.json()["masked_mobile"] == "******1234"
        assert len(sent_otps) == 1
        correct_otp = sent_otps[0]

        # Resend within 30s cooldown must be blocked.
        resend_early = client.post(
            "/api/complaints/access-challenge/send-otp",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"challenge_id": challenge_id, "session_id": session_id},
        )
        assert resend_early.status_code == 429

        # Wrong OTP must be rejected and NOT grant access.
        wrong_otp = "000000" if correct_otp != "000000" else "111111"
        wrong_res = client.post(
            "/api/complaints/access-challenge/verify",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"challenge_id": challenge_id, "session_id": session_id, "otp": wrong_otp},
        )
        assert wrong_res.status_code == 400
        assert "attempt" in wrong_res.json()["detail"].lower()

        # Different user (User B) cannot hijack User A's challenge.
        hijack_res = client.post(
            "/api/complaints/access-challenge/verify",
            headers={"Authorization": f"Bearer {token_b}"},
            json={"challenge_id": challenge_id, "session_id": session_id, "otp": correct_otp},
        )
        assert hijack_res.status_code == 403

        # Step 3: Correct OTP verifies and releases privacy-filtered GCC-2026-000010.
        ok_res = client.post(
            "/api/complaints/access-challenge/verify",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"challenge_id": challenge_id, "session_id": session_id, "otp": correct_otp},
        )
        assert ok_res.status_code == 200
        ok_body = ok_res.json()
        assert ok_body["status"] == "verified"
        assert ok_body["complaint_number"] == "GCC-2026-000010"
        assert "9876541234" not in ok_body["answer"]
        assert "Demo Street 16" not in ok_body["answer"]
        assert "High" not in ok_body["answer"]
        assert "complaint_id" not in ok_body["complaint"]
        assert "user_id" not in ok_body["complaint"]
        assert "priority" not in ok_body["complaint"]
        assert "location_text" not in ok_body["complaint"]

        # Reusing the same OTP must fail (single-use).
        reuse_res = client.post(
            "/api/complaints/access-challenge/verify",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"challenge_id": challenge_id, "session_id": session_id, "otp": correct_otp},
        )
        assert reuse_res.status_code == 400

        # Logged-in identity of User A must remain unchanged, and User B's OTHER
        # complaint (GCC-2026-000011) must STILL require its own separate OTP!
        other_res = client.post(
            "/api/chat",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"session_id": session_id, "message": "Check GCC2026000011"},
        )
        assert other_res.status_code == 200
        other_data = other_res.json()
        assert other_data["status"] == "cross_user_otp_required"
        assert "Drainage clog" not in other_data["answer"]

        # Same-user access for User B on GCC-2026-000011 works directly without OTP.
        own_b_res = client.post(
            "/api/chat",
            headers={"Authorization": f"Bearer {token_b}"},
            json={"message": "Check GCC2026000011"},
        )
        assert own_b_res.status_code == 200
        assert own_b_res.json()["status"] == "answered"
        assert "Drainage clog" in own_b_res.json()["answer"]


def test_expired_otp_and_sms_failure_and_resend_limit():
    import main

    store = InMemoryChallengeStore()
    user_a, user_b, complaint_10, _, ownership_10, _ = _sample_users_and_complaints()
    client = TestClient(main.app)
    main.sessions.clear()
    token_a = _make_jwt(1)

    with patch("main.save_conversation"), patch("main.save_unanswered_query"), patch(
        "dependencies.auth.get_user_by_id",
        return_value=user_a,
    ), patch(
        "services.complaint_service.get_complaint_ownership_info",
        return_value=ownership_10,
    ), patch(
        "services.complaint_access_service.create_challenge",
        side_effect=store.create_challenge,
    ), patch(
        "services.complaint_access_service.get_challenge_for_session_user",
        side_effect=store.get_challenge,
    ), patch(
        "services.complaint_access_service.mark_otp_sent",
        side_effect=store.mark_otp_sent,
    ), patch(
        "services.complaint_access_service.consume_verified_challenge",
        side_effect=store.consume_verified,
    ):
        chat_res = client.post(
            "/api/chat",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"message": "GCC / 2026 / 000010"},
        )
        challenge_id = chat_res.json()["challenge"]["challenge_id"]
        session_id = chat_res.json()["session_id"]

        # SMS failure returns honest error and does NOT mark OTP as sent.
        with patch(
            "services.complaint_access_service._deliver_sms_otp",
            return_value=(False, "SMS delivery failed."),
        ):
            fail_send = client.post(
                "/api/complaints/access-challenge/send-otp",
                headers={"Authorization": f"Bearer {token_a}"},
                json={"challenge_id": challenge_id, "session_id": session_id},
            )
            assert fail_send.status_code == 503
            assert store.rows[challenge_id]["status"] == "pending_confirmation"

        # Successful send, then expire the OTP -> verify must fail.
        sent = []
        with patch(
            "services.complaint_access_service._deliver_sms_otp",
            side_effect=lambda mobile_number, otp, complaint_number, **kw: (
                sent.append(otp) or True,
                "test",
            ),
        ):
            ok_send = client.post(
                "/api/complaints/access-challenge/send-otp",
                headers={"Authorization": f"Bearer {token_a}"},
                json={"challenge_id": challenge_id, "session_id": session_id},
            )
            assert ok_send.status_code == 200

            # Simulate passing cooldown 3 times to hit max_resends=3, then 4th fails with 429.
            for _ in range(3):
                store.rows[challenge_id]["last_sent_at"] = (
                    datetime.now(timezone.utc).replace(tzinfo=None)
                    - timedelta(seconds=35)
                )
                resend_ok = client.post(
                    "/api/complaints/access-challenge/send-otp",
                    headers={"Authorization": f"Bearer {token_a}"},
                    json={"challenge_id": challenge_id, "session_id": session_id},
                )
                assert resend_ok.status_code == 200

            store.rows[challenge_id]["last_sent_at"] = (
                datetime.now(timezone.utc).replace(tzinfo=None)
                - timedelta(seconds=35)
            )
            resend_limit = client.post(
                "/api/complaints/access-challenge/send-otp",
                headers={"Authorization": f"Bearer {token_a}"},
                json={"challenge_id": challenge_id, "session_id": session_id},
            )
            assert resend_limit.status_code == 429

        # Simulate 6 minutes elapsed -> expired.
        store.rows[challenge_id]["expires_at"] = datetime.now(timezone.utc).replace(
            tzinfo=None
        ) - timedelta(minutes=1)
        expired_verify = client.post(
            "/api/complaints/access-challenge/verify",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"challenge_id": challenge_id, "session_id": session_id, "otp": sent[-1]},
        )
        assert expired_verify.status_code == 400
        assert "expired" in expired_verify.json()["detail"].lower()


def test_session_deletion_invalidates_cross_user_grants_and_login_otp_preserved():
    import main
    from services.auth_service import hash_otp, verify_otp_hash

    # Existing login OTP hashing helper remains independent and intact.
    login_hash = hash_otp("654321")
    assert verify_otp_hash("654321", login_hash) is True
    assert verify_otp_hash("000000", login_hash) is False

    store = InMemoryChallengeStore()
    user_a, user_b, complaint_10, _, ownership_10, _ = _sample_users_and_complaints()
    client = TestClient(main.app)
    main.sessions.clear()
    token_a = _make_jwt(1)
    sent = []

    with patch("main.save_conversation"), patch("main.save_unanswered_query"), patch(
        "dependencies.auth.get_user_by_id",
        return_value=user_a,
    ), patch(
        "services.complaint_service.get_complaint_ownership_info",
        return_value=ownership_10,
    ), patch(
        "services.complaint_access_service.get_complaint_by_id_for_user",
        return_value=complaint_10,
    ), patch(
        "services.complaint_access_service.create_challenge",
        side_effect=store.create_challenge,
    ), patch(
        "services.complaint_access_service.get_challenge_for_session_user",
        side_effect=store.get_challenge,
    ), patch(
        "services.complaint_access_service.mark_otp_sent",
        side_effect=store.mark_otp_sent,
    ), patch(
        "services.complaint_access_service.consume_verified_challenge",
        side_effect=store.consume_verified,
    ), patch(
        "main.invalidate_challenges_for_session",
        side_effect=store.invalidate_session,
    ), patch(
        "services.complaint_access_service._deliver_sms_otp",
        side_effect=lambda mobile_number, otp, complaint_number, **kw: (
            sent.append(otp) or True,
            "test",
        ),
    ):
        chat_res = client.post(
            "/api/chat",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"message": "GCC2026000010"},
        )
        challenge_id = chat_res.json()["challenge"]["challenge_id"]
        session_id = chat_res.json()["session_id"]

        client.post(
            "/api/complaints/access-challenge/send-otp",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"challenge_id": challenge_id, "session_id": session_id},
        )
        verify_res = client.post(
            "/api/complaints/access-challenge/verify",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"challenge_id": challenge_id, "session_id": session_id, "otp": sent[0]},
        )
        assert verify_res.status_code == 200

        # Deleting/logging out session revokes the temporary grant so re-query requires OTP again.
        del_res = client.delete(
            f"/api/session/{session_id}",
            headers={"Authorization": f"Bearer {token_a}"},
        )
        assert del_res.status_code == 200
        assert del_res.json()["cleared"] is True

        after_logout = client.post(
            "/api/chat",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"session_id": session_id, "message": "GCC-2026-000010"},
        )
        assert after_logout.status_code == 200
        assert after_logout.json()["status"] == "cross_user_otp_required"
