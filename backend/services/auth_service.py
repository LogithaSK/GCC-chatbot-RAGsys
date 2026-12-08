
import re
import hmac
import hashlib
import secrets
import jwt

from datetime import datetime, timedelta, timezone

from config import (
    AUTH_JWT_SECRET,
    AUTH_JWT_ALGORITHM,
    AUTH_TOKEN_EXPIRE_MINUTES,
    AUTH_REFRESH_TOKEN_EXPIRE_DAYS,
    AUTH_DEV_OTP_ENABLED,
    OTP_EXPIRE_MINUTES,
    OTP_MAX_ATTEMPTS
)

from repositories.auth_repository import (
    get_user_by_id,
    get_user_by_mobile,
    create_otp_record,
    get_latest_otp_record,
    increment_otp_attempts,
    mark_otp_verified,
    mark_mobile_verified,
    create_refresh_token_record,
    get_refresh_token_by_hash,
    rotate_refresh_token_record,
    revoke_refresh_token_by_hash,
    revoke_all_user_refresh_tokens,
    is_refresh_token_table_available,
)
from services.privacy_filter import mask_mobile_number


def normalize_indian_mobile(mobile_number: str) -> str:
    """Normalize an Indian mobile number to +91XXXXXXXXXX."""

    if not isinstance(mobile_number, str):
        raise ValueError("Enter a valid Indian mobile number.")

    digits = re.sub(r"\D", "", mobile_number)

    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]

    if (
        len(digits) != 10
        or digits[0] not in "6789"
    ):
        raise ValueError("Enter a valid 10-digit Indian mobile number.")

    return "+91" + digits


# --------------------------------------------------
# OTP HASHING
# --------------------------------------------------

def hash_otp(otp: str) -> str:
    """Hash OTP using PBKDF2 with a random salt."""

    salt = secrets.token_bytes(16)

    digest = hashlib.pbkdf2_hmac(
        "sha256",
        otp.encode("utf-8"),
        salt,
        200000
    )

    return (
        f"pbkdf2_sha256$200000$"
        f"{salt.hex()}${digest.hex()}"
    )


def verify_otp_hash(otp: str, stored_hash: str) -> bool:
    """Compare submitted OTP against its stored hash."""

    try:
        algorithm, iterations, salt_hex, digest_hex = (
            stored_hash.split("$")
        )

        if algorithm != "pbkdf2_sha256":
            return False

        salt = bytes.fromhex(salt_hex)

        expected_digest = bytes.fromhex(digest_hex)

        actual_digest = hashlib.pbkdf2_hmac(
            "sha256",
            otp.encode("utf-8"),
            salt,
            int(iterations)
        )

        return hmac.compare_digest(
            actual_digest,
            expected_digest
        )

    except (ValueError, TypeError):
        return False


# --------------------------------------------------
# DEVELOPMENT OTP REQUEST
# --------------------------------------------------



def request_dev_otp(mobile_number: str):

    if not AUTH_DEV_OTP_ENABLED:
        raise ValueError(
            "Development OTP authentication is disabled."
        )

    mobile_number = normalize_indian_mobile(mobile_number)

    user = get_user_by_mobile(mobile_number)

    if not user or user["mobile_is_test"] != 1:
        raise ValueError(
            "Development OTP is available only for test accounts."
        )

    # Generate a fresh, cryptographically secure six-digit OTP.
    otp = f"{secrets.randbelow(1000000):06d}"

    # Store only the hashed OTP.
    otp_hash = hash_otp(otp)

    expires_at = (
        datetime.now(timezone.utc).replace(tzinfo=None)
        + timedelta(minutes=OTP_EXPIRE_MINUTES)
    )

    otp_id = create_otp_record(
        mobile_number=mobile_number,
        otp_hash=otp_hash,
        purpose="registration",
        expires_at=expires_at
    )

    # Development-only delivery: print OTP in backend terminal.
    print("\n" + "=" * 45)
    print("GCC ASSIST - DEVELOPMENT OTP")
    print(f"Account: {mobile_number}")
    print(f"OTP: {otp}")
    print(f"Expires in: {OTP_EXPIRE_MINUTES} minutes")
    print("=" * 45 + "\n")

    return {
        "message": "Development OTP generated successfully.",
        "otp_id": otp_id,
        "expires_in_minutes": OTP_EXPIRE_MINUTES
    }


# --------------------------------------------------
# JWT GENERATION
# --------------------------------------------------

def create_access_token(user: dict) -> str:

    if not AUTH_JWT_SECRET:
        raise RuntimeError(
            "JWT secret is not configured."
        )

    now = datetime.now(timezone.utc)

    expires_at = now + timedelta(
        minutes=AUTH_TOKEN_EXPIRE_MINUTES
    )

    payload = {
        "sub": str(user["user_id"]),
        "user_ref": user["user_ref"],
        "token_type": "access",
        "iat": now,
        "exp": expires_at
    }

    return jwt.encode(
        payload,
        AUTH_JWT_SECRET,
        algorithm=AUTH_JWT_ALGORITHM
    )


# --------------------------------------------------
# OTP VERIFICATION
# --------------------------------------------------

def verify_dev_otp(mobile_number: str, submitted_otp: str):

    if not AUTH_DEV_OTP_ENABLED:
        raise ValueError(
            "Development OTP authentication is disabled."
        )

    mobile_number = normalize_indian_mobile(mobile_number)

    if not re.fullmatch(r"\d{6}", submitted_otp):
        raise ValueError("Enter a valid six-digit OTP.")

    user = get_user_by_mobile(mobile_number)

    if not user or user["mobile_is_test"] != 1:
        raise ValueError("Invalid development account.")

    otp_record = get_latest_otp_record(
        mobile_number=mobile_number,
        purpose="registration"
    )

    if not otp_record:
        raise ValueError(
            "No active OTP found. Request a new OTP."
        )

    if otp_record["attempts"] >= otp_record["max_attempts"]:
        raise ValueError(
            "Maximum OTP attempts exceeded. Request a new OTP."
        )

    now = datetime.now(timezone.utc).replace(tzinfo=None)

    if otp_record["expires_at"] <= now:
        raise ValueError(
            "OTP has expired. Request a new OTP."
        )

    if not verify_otp_hash(
        submitted_otp,
        otp_record["otp_hash"]
    ):
        increment_otp_attempts(otp_record["otp_id"])

        raise ValueError("Incorrect OTP.")

    # Atomically consume the OTP.
    verified = mark_otp_verified(
        otp_record["otp_id"]
    )

    if not verified:
        raise ValueError(
            "OTP is expired or has already been used."
        )

    # Only synthetic test accounts can be activated here.
    if not mark_mobile_verified(user["user_id"]):
        raise RuntimeError(
            "Unable to verify the test account."
        )

    token = create_access_token(user)

    return {
        "message": "OTP verified successfully.",
        "user": {
            "user_id": user["user_id"],
            "user_ref": user["user_ref"],
            "display_name": user["display_name"],
            "mobile_number": user["mobile_number"]
        },
        "access_token": token,
        "token_type": "bearer",
        "expires_in_minutes": AUTH_TOKEN_EXPIRE_MINUTES
    }


# --------------------------------------------------
# REFRESH TOKENS (7-DAY PERSISTENT SESSION)
# --------------------------------------------------

def ensure_refresh_storage_ready() -> None:
    """Ensure the refresh-token table exists before consuming a user's OTP."""
    if not is_refresh_token_table_available():
        raise RuntimeError(
            "Authentication session storage is not initialized. Please run the user_refresh_tokens migration."
        )


def hash_refresh_token(raw_token: str) -> str:
    """Hash a raw refresh token using SHA-256 before storing or querying."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def issue_refresh_token_for_user(user_id: int) -> str:
    """Create a cryptographically random 7-day refresh token and store its hash."""
    raw_token = secrets.token_urlsafe(32)
    token_hash = hash_refresh_token(raw_token)
    expires_at = (
        datetime.now(timezone.utc).replace(tzinfo=None)
        + timedelta(days=AUTH_REFRESH_TOKEN_EXPIRE_DAYS)
    )
    create_refresh_token_record(
        user_id=user_id,
        token_hash=token_hash,
        expires_at=expires_at,
    )
    return raw_token


def refresh_user_session(raw_token: str) -> dict:
    """
    Validate and rotate a 7-day refresh token, returning a fresh short-lived
    access JWT and the rotated raw refresh token.
    """
    if not raw_token or not isinstance(raw_token, str):
        raise ValueError("Missing refresh token.")

    token_hash = hash_refresh_token(raw_token)
    record = get_refresh_token_by_hash(token_hash)

    if not record:
        raise ValueError("Invalid refresh token.")

    if record.get("revoked_at") is not None:
        # Reuse of a revoked token invalidates all active sessions for safety.
        revoke_all_user_refresh_tokens(record["user_id"])
        raise ValueError("Refresh token has been revoked.")

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    if record["expires_at"] <= now:
        raise ValueError("Refresh token has expired.")

    user = get_user_by_id(record["user_id"])
    if not user or user.get("mobile_verified") != 1:
        raise ValueError("User account is not verified.")

    new_raw_token = secrets.token_urlsafe(32)
    new_hash = hash_refresh_token(new_raw_token)
    new_expires_at = now + timedelta(days=AUTH_REFRESH_TOKEN_EXPIRE_DAYS)

    rotated = rotate_refresh_token_record(
        old_token_hash=token_hash,
        new_token_hash=new_hash,
        user_id=user["user_id"],
        new_expires_at=new_expires_at,
    )
    if not rotated:
        raise ValueError("Refresh token could not be rotated.")

    access_token = create_access_token(user)

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "expires_in_minutes": AUTH_TOKEN_EXPIRE_MINUTES,
        "refresh_token": new_raw_token,
        "user": {
            "user_ref": user["user_ref"],
            "display_name": user["display_name"],
            "masked_mobile": mask_mobile_number(user.get("mobile_number")),
        },
    }


def revoke_refresh_token(raw_token: str | None) -> bool:
    """Revoke a refresh token when the user signs out."""
    if not raw_token or not isinstance(raw_token, str):
        return False
    return revoke_refresh_token_by_hash(hash_refresh_token(raw_token))
