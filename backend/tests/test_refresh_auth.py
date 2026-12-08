"""Tests for 7-day HttpOnly refresh-token persistence, rotation, reuse detection, and logout."""

from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from fastapi.testclient import TestClient

import main
from config import AUTH_REFRESH_COOKIE_NAME, AUTH_REFRESH_TOKEN_EXPIRE_DAYS


class InMemoryRefreshTokenStore:
    """In-memory mirror of user_refresh_tokens SQL behavior."""

    def __init__(self):
        self.rows: dict[str, dict] = {}
        self.seq = 0

    def create(self, user_id: int, token_hash: str, expires_at: datetime):
        self.seq += 1
        self.rows[token_hash] = {
            "token_id": self.seq,
            "user_id": user_id,
            "token_hash": token_hash,
            "expires_at": expires_at,
            "revoked_at": None,
            "replaced_by_hash": None,
        }
        return self.seq

    def get_by_hash(self, token_hash: str):
        row = self.rows.get(token_hash)
        return dict(row) if row else None

    def rotate(
        self,
        old_token_hash: str,
        new_token_hash: str,
        user_id: int,
        new_expires_at: datetime,
    ) -> bool:
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        old = self.rows.get(old_token_hash)
        if (
            not old
            or old["user_id"] != user_id
            or old["revoked_at"] is not None
            or old["expires_at"] <= now
        ):
            return False
        old["revoked_at"] = now
        old["replaced_by_hash"] = new_token_hash
        self.create(user_id, new_token_hash, new_expires_at)
        return True

    def revoke_by_hash(self, token_hash: str) -> bool:
        row = self.rows.get(token_hash)
        if not row or row["revoked_at"] is not None:
            return False
        row["revoked_at"] = datetime.now(timezone.utc).replace(tzinfo=None)
        return True

    def revoke_all_for_user(self, user_id: int) -> None:
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        for row in self.rows.values():
            if row["user_id"] == user_id and row["revoked_at"] is None:
                row["revoked_at"] = now


def test_refresh_token_issue_rotation_reuse_detection_and_logout():
    store = InMemoryRefreshTokenStore()
    user_6 = {
        "user_id": 6,
        "user_ref": "USR_6",
        "display_name": "User Six",
        "mobile_number": "+919876543210",
        "mobile_verified": 1,
        "mobile_is_test": 1,
    }

    verify_payload = {
        "message": "OTP verified successfully.",
        "user": {
            "user_id": 6,
            "user_ref": "USR_6",
            "display_name": "User Six",
            "mobile_number": "+919876543210",
        },
        "access_token": "initial-access-jwt",
        "token_type": "bearer",
        "expires_in_minutes": 60,
    }

    client = TestClient(main.app)

    with patch("routers.auth_router.AUTH_DEV_OTP_ENABLED", True), patch(
        "services.auth_service.is_refresh_token_table_available",
        return_value=True,
    ), patch(
        "routers.auth_router.verify_dev_otp",
        return_value=verify_payload,
    ), patch(
        "services.auth_service.get_user_by_id",
        return_value=user_6,
    ), patch(
        "services.auth_service.create_refresh_token_record",
        side_effect=store.create,
    ), patch(
        "services.auth_service.get_refresh_token_by_hash",
        side_effect=store.get_by_hash,
    ), patch(
        "services.auth_service.rotate_refresh_token_record",
        side_effect=store.rotate,
    ), patch(
        "services.auth_service.revoke_refresh_token_by_hash",
        side_effect=store.revoke_by_hash,
    ), patch(
        "services.auth_service.revoke_all_user_refresh_tokens",
        side_effect=store.revoke_all_for_user,
    ):
        assert AUTH_REFRESH_TOKEN_EXPIRE_DAYS == 7

        # 1. Verify OTP sets 7-day HttpOnly refresh cookie.
        res = client.post(
            "/api/auth/verify-otp",
            json={"mobile_number": "9876543210", "otp": "123456"},
        )
        assert res.status_code == 200
        set_cookie = res.headers.get("set-cookie", "")
        assert AUTH_REFRESH_COOKIE_NAME in set_cookie
        assert "HttpOnly" in set_cookie
        assert f"Max-Age={7 * 86400}" in set_cookie

        initial_cookie = res.cookies.get(AUTH_REFRESH_COOKIE_NAME)
        assert initial_cookie

        # 2. Refresh exchanges cookie for fresh access JWT and rotates cookie.
        ref_res = client.post("/api/auth/refresh")
        assert ref_res.status_code == 200
        ref_body = ref_res.json()
        assert ref_body["access_token"]
        assert ref_body["user"]["masked_mobile"] == "******3210"
        rotated_cookie = ref_res.cookies.get(AUTH_REFRESH_COOKIE_NAME)
        assert rotated_cookie and rotated_cookie != initial_cookie

        # 3. Reusing old rotated refresh token fails with 401 and revokes user's active tokens.
        replay_res = client.post(
            "/api/auth/refresh",
            cookies={AUTH_REFRESH_COOKIE_NAME: initial_cookie},
        )
        assert replay_res.status_code == 401

        # Active rotated token was also revoked on reuse detection.
        revoked_check = client.post(
            "/api/auth/refresh",
            cookies={AUTH_REFRESH_COOKIE_NAME: rotated_cookie},
        )
        assert revoked_check.status_code == 401

        # 4. Re-authenticate, then logout revokes cookie and blocks subsequent refresh.
        res2 = client.post(
            "/api/auth/verify-otp",
            json={"mobile_number": "9876543210", "otp": "123456"},
        )
        assert res2.status_code == 200
        cookie2 = res2.cookies.get(AUTH_REFRESH_COOKIE_NAME)

        logout_res = client.post("/api/auth/logout")
        assert logout_res.status_code == 200
        assert logout_res.json()["logged_out"] is True

        after_logout = client.post(
            "/api/auth/refresh",
            cookies={AUTH_REFRESH_COOKIE_NAME: cookie2},
        )
        assert after_logout.status_code == 401


def test_expired_refresh_token_rejected():
    store = InMemoryRefreshTokenStore()
    user_6 = {
        "user_id": 6,
        "user_ref": "USR_6",
        "display_name": "User Six",
        "mobile_number": "+919876543210",
        "mobile_verified": 1,
        "mobile_is_test": 1,
    }
    client = TestClient(main.app)

    from services.auth_service import hash_refresh_token

    raw = "expired-raw-token"
    store.create(
        user_id=6,
        token_hash=hash_refresh_token(raw),
        expires_at=datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(minutes=1),
    )

    with patch("services.auth_service.get_user_by_id", return_value=user_6), patch(
        "services.auth_service.get_refresh_token_by_hash",
        side_effect=store.get_by_hash,
    ):
        res = client.post(
            "/api/auth/refresh",
            cookies={AUTH_REFRESH_COOKIE_NAME: raw},
        )
        assert res.status_code == 401


def test_verify_otp_returns_503_without_burning_otp_when_refresh_table_missing():
    client = TestClient(main.app)

    with patch("routers.auth_router.AUTH_DEV_OTP_ENABLED", True), patch(
        "services.auth_service.is_refresh_token_table_available",
        return_value=False,
    ), patch("routers.auth_router.verify_dev_otp") as mock_verify:
        res = client.post(
            "/api/auth/verify-otp",
            json={"mobile_number": "9876543210", "otp": "123456"},
        )
        assert res.status_code == 503
        assert "user_refresh_tokens" in res.json()["detail"]
        mock_verify.assert_not_called()
