from datetime import datetime, timedelta, timezone
import os
import re
import secrets
import time
from typing import Any
from uuid import uuid4

import requests

from config import (
    AUTH_DEV_OTP_ENABLED,
    OTP_EXPIRE_MINUTES,
    OTP_MAX_ATTEMPTS,
)
from repositories.complaint_access_repository import (
    consume_verified_challenge,
    create_challenge,
    get_challenge_for_session_user,
    increment_challenge_attempts,
    mark_otp_sent,
)
from repositories.complaint_repository import get_complaint_by_id_for_user
from services.auth_service import hash_otp, verify_otp_hash
from services.privacy_filter import mask_mobile_number, sanitize_complaint_record


COMPLAINT_OTP_EXPIRE_MINUTES = min(OTP_EXPIRE_MINUTES, 5) if OTP_EXPIRE_MINUTES > 0 else 5
COMPLAINT_OTP_RESEND_COOLDOWN_SECONDS = 30
COMPLAINT_OTP_MAX_RESENDS = 3


class ComplaintAccessError(Exception):
    """Safe user-facing error for cross-user OTP authorization."""

    def __init__(self, code: str, message: str, status_code: int = 400):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


def _deliver_sms_otp(
    mobile_number: str,
    otp: str,
    complaint_number: str,
    is_test_account: bool = False,
) -> tuple[bool, str]:
    """
    Submit an OTP to the configured SMS gateway, or fall back to development
    terminal delivery strictly when AUTH_DEV_OTP_ENABLED=true.
    Never claims delivery unless submission succeeds.
    """
    sms_webhook_url = os.getenv("SMS_PROVIDER_URL", "").strip()
    sms_api_key = os.getenv("SMS_PROVIDER_API_KEY", "").strip()

    if sms_webhook_url:
        try:
            headers = {"Content-Type": "application/json"}
            if sms_api_key:
                headers["Authorization"] = f"Bearer {sms_api_key}"

            response = requests.post(
                sms_webhook_url,
                json={
                    "to": mobile_number,
                    "message": (
                        f"GCC Assist OTP for complaint {complaint_number}: {otp}. "
                        f"Valid for {COMPLAINT_OTP_EXPIRE_MINUTES} minutes."
                    ),
                },
                headers=headers,
                timeout=10,
            )
            if 200 <= response.status_code < 300:
                return True, "sms_provider"
            return False, "Unable to deliver OTP via SMS right now. Please try again later."
        except Exception:
            return False, "Unable to deliver OTP via SMS right now. Please try again later."

    if AUTH_DEV_OTP_ENABLED:
        masked = mask_mobile_number(mobile_number)
        print("\n" + "=" * 52)
        print("GCC ASSIST - COMPLAINT ACCESS DEVELOPMENT OTP")
        print(f"Complaint: {complaint_number}")
        print(f"Registered Mobile: {masked} ({'test' if is_test_account else 'dev'})")
        print(f"OTP: {otp}")
        print(f"Expires in: {COMPLAINT_OTP_EXPIRE_MINUTES} minutes")
        print("=" * 52 + "\n")
        return True, "development_terminal"

    return False, "SMS delivery service is unavailable. Unable to send OTP right now."


class ComplaintAccessService:
    """Manages narrowly scoped cross-user OTP authorization challenges."""

    @staticmethod
    def _utc_now_naive() -> datetime:
        return datetime.now(timezone.utc).replace(tzinfo=None)

    def initiate_challenge(
        self,
        session_id: str,
        requesting_user_id: int,
        ownership_info: dict[str, Any],
    ) -> dict[str, Any] | None:
        """
        Create a pending_confirmation challenge for a specific complaint owned by
        another registered user. Does NOT generate or send an OTP yet.
        """
        target_mobile = ownership_info.get("owner_mobile_number")
        if not target_mobile or ownership_info.get("owner_mobile_verified") != 1:
            return None

        challenge_id = str(uuid4())
        expires_at = self._utc_now_naive() + timedelta(
            minutes=COMPLAINT_OTP_EXPIRE_MINUTES
        )

        create_challenge(
            challenge_id=challenge_id,
            session_id=session_id,
            requesting_user_id=requesting_user_id,
            target_user_id=ownership_info["owner_user_id"],
            complaint_id=ownership_info["complaint_id"],
            complaint_number=ownership_info["complaint_number"],
            target_mobile_number=target_mobile,
            expires_at=expires_at,
            max_attempts=OTP_MAX_ATTEMPTS,
            max_resends=COMPLAINT_OTP_MAX_RESENDS,
        )

        return {
            "challenge_id": challenge_id,
            "complaint_number": ownership_info["complaint_number"],
            "masked_mobile": mask_mobile_number(target_mobile),
            "requires_confirmation": True,
            "expires_in_minutes": COMPLAINT_OTP_EXPIRE_MINUTES,
            "resend_cooldown_seconds": COMPLAINT_OTP_RESEND_COOLDOWN_SECONDS,
        }

    def send_challenge_otp(
        self,
        challenge_id: str,
        session_id: str,
        requesting_user_id: int,
    ) -> dict[str, Any]:
        """
        Send (or resend) an OTP to the complaint's registered mobile number after
        explicit user confirmation. Enforces expiry, session/user binding, and resend limits.
        """
        t0 = time.perf_counter()
        challenge = get_challenge_for_session_user(
            challenge_id, session_id, requesting_user_id
        )
        if not challenge:
            raise ComplaintAccessError(
                "CHALLENGE_NOT_FOUND",
                "This complaint verification request was not found for your active session.",
                status_code=404,
            )

        now = self._utc_now_naive()
        status_value = challenge["status"]

        if status_value in {"consumed", "verified"}:
            raise ComplaintAccessError(
                "CHALLENGE_ALREADY_USED",
                "This verification challenge has already been used. Please request the complaint again.",
                status_code=400,
            )

        if status_value in {"cancelled", "locked", "expired"}:
            raise ComplaintAccessError(
                "CHALLENGE_INVALID",
                "This verification challenge is no longer active. Please request the complaint again.",
                status_code=400,
            )

        if challenge["expires_at"] <= now:
            raise ComplaintAccessError(
                "CHALLENGE_EXPIRED",
                "This verification request has expired. Please ask for the complaint again.",
                status_code=400,
            )

        is_resend = status_value == "otp_sent"
        if is_resend:
            if challenge["resend_count"] >= challenge["max_resends"]:
                raise ComplaintAccessError(
                    "RESEND_LIMIT_REACHED",
                    "Maximum OTP resend limit reached for this request. Please start a new complaint check later.",
                    status_code=429,
                )

            last_sent = challenge.get("last_sent_at")
            if last_sent:
                elapsed = (now - last_sent).total_seconds()
                if elapsed < COMPLAINT_OTP_RESEND_COOLDOWN_SECONDS:
                    wait_seconds = int(COMPLAINT_OTP_RESEND_COOLDOWN_SECONDS - elapsed) + 1
                    raise ComplaintAccessError(
                        "RESEND_COOLDOWN",
                        f"Please wait {wait_seconds} seconds before requesting another OTP.",
                        status_code=429,
                    )

        otp = f"{secrets.randbelow(1000000):06d}"
        otp_hash = hash_otp(otp)

        delivered, channel = _deliver_sms_otp(
            mobile_number=challenge["target_mobile_number"],
            otp=otp,
            complaint_number=challenge["complaint_number"],
        )
        if not delivered:
            raise ComplaintAccessError(
                "OTP_DELIVERY_FAILED",
                channel,
                status_code=503,
            )

        expires_at = now + timedelta(minutes=COMPLAINT_OTP_EXPIRE_MINUTES)
        updated = mark_otp_sent(
            challenge_id=challenge_id,
            session_id=session_id,
            requesting_user_id=requesting_user_id,
            otp_hash=otp_hash,
            sent_at=now,
            expires_at=expires_at,
            is_resend=is_resend,
        )
        if not updated:
            raise ComplaintAccessError(
                "CHALLENGE_UPDATE_FAILED",
                "Unable to send OTP for this verification request. Please start again.",
                status_code=400,
            )

        new_resend_count = challenge["resend_count"] + (1 if is_resend else 0)
        return {
            "status": "otp_sent",
            "challenge_id": challenge_id,
            "complaint_number": challenge["complaint_number"],
            "masked_mobile": mask_mobile_number(challenge["target_mobile_number"]),
            "expires_in_minutes": COMPLAINT_OTP_EXPIRE_MINUTES,
            "resend_cooldown_seconds": COMPLAINT_OTP_RESEND_COOLDOWN_SECONDS,
            "resends_remaining": max(0, challenge["max_resends"] - new_resend_count),
            "delivery_channel": channel,
            "latency_ms": round((time.perf_counter() - t0) * 1000, 2),
        }

    def verify_challenge_otp(
        self,
        challenge_id: str,
        session_id: str,
        requesting_user_id: int,
        otp: str,
    ) -> dict[str, Any]:
        """
        Verify a 6-digit OTP against a single-complaint challenge, consume it
        atomically (single-use), and return privacy-filtered details for that
        complaint only.
        """
        t0 = time.perf_counter()
        submitted_otp = (otp or "").strip()
        if not re.fullmatch(r"\d{6}", submitted_otp):
            raise ComplaintAccessError(
                "INVALID_OTP_FORMAT",
                "Please enter a valid 6-digit OTP.",
                status_code=400,
            )

        challenge = get_challenge_for_session_user(
            challenge_id, session_id, requesting_user_id
        )
        if not challenge:
            raise ComplaintAccessError(
                "CHALLENGE_NOT_FOUND",
                "Verification request not found for your current session.",
                status_code=404,
            )

        if challenge["status"] in {"consumed", "verified"}:
            raise ComplaintAccessError(
                "OTP_ALREADY_USED",
                "This OTP has already been used. Please request a new verification if needed.",
                status_code=400,
            )

        if challenge["status"] == "pending_confirmation":
            raise ComplaintAccessError(
                "OTP_NOT_REQUESTED",
                "Please confirm 'Verify using OTP' before entering a code.",
                status_code=400,
            )

        if challenge["status"] in {"cancelled", "locked"}:
            raise ComplaintAccessError(
                "CHALLENGE_LOCKED",
                "This verification request is locked or cancelled. Please start again.",
                status_code=400,
            )

        now = self._utc_now_naive()
        if challenge["expires_at"] <= now:
            raise ComplaintAccessError(
                "OTP_EXPIRED",
                "The OTP has expired. Please request a new verification.",
                status_code=400,
            )

        if challenge["attempts"] >= challenge["max_attempts"]:
            raise ComplaintAccessError(
                "MAX_ATTEMPTS_EXCEEDED",
                "Maximum OTP verification attempts exceeded. Please request a new verification.",
                status_code=400,
            )

        if not challenge.get("otp_hash") or not verify_otp_hash(
            submitted_otp, challenge["otp_hash"]
        ):
            increment_challenge_attempts(
                challenge_id, session_id, requesting_user_id
            )
            remaining = max(0, challenge["max_attempts"] - (challenge["attempts"] + 1))
            if remaining == 0:
                raise ComplaintAccessError(
                    "MAX_ATTEMPTS_EXCEEDED",
                    "Incorrect OTP. Maximum verification attempts exceeded.",
                    status_code=400,
                )
            raise ComplaintAccessError(
                "INCORRECT_OTP",
                f"Incorrect OTP. You have {remaining} attempt(s) remaining.",
                status_code=400,
            )

        consumed = consume_verified_challenge(
            challenge_id, session_id, requesting_user_id
        )
        if not consumed:
            raise ComplaintAccessError(
                "OTP_INVALID_OR_USED",
                "OTP has expired or was already used.",
                status_code=400,
            )

        raw_complaint = get_complaint_by_id_for_user(
            challenge["complaint_id"],
            challenge["target_user_id"],
        )
        if not raw_complaint:
            raise ComplaintAccessError(
                "COMPLAINT_UNAVAILABLE",
                "Unable to retrieve complaint details at the moment.",
                status_code=404,
            )

        sanitized = sanitize_complaint_record(raw_complaint)
        grant_expires_at = (
            now + timedelta(minutes=COMPLAINT_OTP_EXPIRE_MINUTES)
        )

        return {
            "status": "verified",
            "challenge_id": challenge_id,
            "complaint_number": sanitized["complaint_number"],
            "complaint": sanitized,
            "target_user_id": challenge["target_user_id"],
            "complaint_id": challenge["complaint_id"],
            "grant_expires_at": grant_expires_at.isoformat(),
            "latency_ms": round((time.perf_counter() - t0) * 1000, 2),
        }
