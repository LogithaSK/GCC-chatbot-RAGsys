from database.mysql_connection import get_connection
from config import OTP_MAX_ATTEMPTS


def get_user_by_mobile(mobile_number: str):
    """Find a user by their registered mobile identifier."""

    connection = get_connection()

    try:
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT
                user_id,
                user_ref,
                display_name,
                mobile_number,
                mobile_verified,
                mobile_verified_at,
                mobile_is_test
            FROM users
            WHERE mobile_number = %s
            LIMIT 1
            """,
            (mobile_number,)
        )

        return cursor.fetchone()

    finally:
        cursor.close()
        connection.close()


def create_otp_record(
    mobile_number: str,
    otp_hash: str,
    purpose: str,
    expires_at,
    session_id=None,
    requested_by_user_id=None
):
    """Store an OTP hash, never the original OTP."""

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            """
            INSERT INTO otp_verifications
            (
                mobile_number,
                otp_hash,
                purpose,
                session_id,
                requested_by_user_id,
                attempts,
                max_attempts,
                expires_at
            )
            VALUES (%s, %s, %s, %s, %s, 0, %s, %s)
            """,
            (
                mobile_number,
                otp_hash,
                purpose,
                session_id,
                requested_by_user_id,
                OTP_MAX_ATTEMPTS,
                expires_at
            )
        )

        connection.commit()

        return cursor.lastrowid

    finally:
        cursor.close()
        connection.close()


def get_latest_otp_record(
    mobile_number: str,
    purpose: str,
    session_id=None
):
    """Retrieve the latest OTP record for verification."""

    connection = get_connection()

    try:
        cursor = connection.cursor(dictionary=True)

        if session_id is None:
            cursor.execute(
                """
                SELECT *
                FROM otp_verifications
                WHERE mobile_number = %s
                  AND purpose = %s
                  AND session_id IS NULL
                  AND verified_at IS NULL
                ORDER BY created_at DESC, otp_id DESC
                LIMIT 1
                """,
                (mobile_number, purpose)
            )
        else:
            cursor.execute(
                """
                SELECT *
                FROM otp_verifications
                WHERE mobile_number = %s
                  AND purpose = %s
                  AND session_id = %s
                  AND verified_at IS NULL
                ORDER BY created_at DESC, otp_id DESC
                LIMIT 1
                """,
                (mobile_number, purpose, session_id)
            )

        return cursor.fetchone()

    finally:
        cursor.close()
        connection.close()


def increment_otp_attempts(otp_id: int):
    """Increment attempts only while OTP is active."""

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            """
            UPDATE otp_verifications
            SET attempts = attempts + 1
            WHERE otp_id = %s
              AND attempts < max_attempts
              AND verified_at IS NULL
              AND expires_at > UTC_TIMESTAMP()
            """,
            (otp_id,)
        )

        connection.commit()
        return cursor.rowcount == 1

    finally:
        cursor.close()
        connection.close()


def mark_otp_verified(otp_id: int):
    """Atomically mark an active OTP as verified."""

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            """
            UPDATE otp_verifications
            SET verified_at = UTC_TIMESTAMP()
            WHERE otp_id = %s
              AND verified_at IS NULL
              AND attempts < max_attempts
              AND expires_at > UTC_TIMESTAMP()
            """,
            (otp_id,)
        )

        connection.commit()
        return cursor.rowcount == 1

    finally:
        cursor.close()
        connection.close()


def mark_mobile_verified(user_id: int):
    """Mark the user's mobile identifier as verified."""

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            """
            UPDATE users
            SET mobile_verified = 1,
                mobile_verified_at = NOW()
            WHERE user_id = %s
              AND mobile_is_test = 1
            """,
            (user_id,)
        )

        connection.commit()

        return cursor.rowcount == 1

    finally:
        cursor.close()
        connection.close()


def record_user_consents(
    user_id: int,
    privacy_version: str,
    terms_version: str
):
    """Record explicit acceptance of both documents."""

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            """
            INSERT INTO user_consents
            (
                user_id,
                consent_type,
                document_version,
                accepted_at
            )
            VALUES
            (%s, 'privacy_notice', %s, UTC_TIMESTAMP()),
            (%s, 'terms_conditions', %s, UTC_TIMESTAMP())
            """,
            (
                user_id,
                privacy_version,
                user_id,
                terms_version
            )
        )

        connection.commit()

        return True

    except Exception:
        connection.rollback()
        raise

    finally:
        cursor.close()
        connection.close()


def get_user_by_id(user_id: int):
    connection = get_connection()

    try:
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT
                user_id,
                user_ref,
                display_name,
                mobile_number,
                mobile_verified,
                mobile_verified_at,
                mobile_is_test
            FROM users
            WHERE user_id = %s
            LIMIT 1
            """,
            (user_id,)
        )

        return cursor.fetchone()

    finally:
        cursor.close()
        connection.close()


def create_refresh_token_record(
    user_id: int,
    token_hash: str,
    expires_at,
):
    """Store a hashed 7-day refresh token for a verified user."""
    connection = get_connection()

    try:
        cursor = connection.cursor()
        cursor.execute(
            """
            INSERT INTO user_refresh_tokens
            (
                user_id,
                token_hash,
                expires_at
            )
            VALUES (%s, %s, %s)
            """,
            (user_id, token_hash, expires_at),
        )
        connection.commit()
        return cursor.lastrowid

    finally:
        cursor.close()
        connection.close()


def get_refresh_token_by_hash(token_hash: str):
    """Retrieve a refresh token record by its SHA-256 hash."""
    connection = get_connection()

    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute(
            """
            SELECT
                token_id,
                user_id,
                token_hash,
                expires_at,
                revoked_at,
                replaced_by_hash,
                created_at
            FROM user_refresh_tokens
            WHERE token_hash = %s
            LIMIT 1
            """,
            (token_hash,),
        )
        return cursor.fetchone()

    finally:
        cursor.close()
        connection.close()


def rotate_refresh_token_record(
    old_token_hash: str,
    new_token_hash: str,
    user_id: int,
    new_expires_at,
) -> bool:
    """Atomically revoke the presented refresh token and store its replacement."""
    connection = get_connection()

    try:
        cursor = connection.cursor()
        cursor.execute(
            """
            UPDATE user_refresh_tokens
            SET revoked_at = UTC_TIMESTAMP(),
                replaced_by_hash = %s
            WHERE token_hash = %s
              AND user_id = %s
              AND revoked_at IS NULL
              AND expires_at > UTC_TIMESTAMP()
            """,
            (new_token_hash, old_token_hash, user_id),
        )
        if cursor.rowcount != 1:
            connection.rollback()
            return False

        cursor.execute(
            """
            INSERT INTO user_refresh_tokens
            (
                user_id,
                token_hash,
                expires_at
            )
            VALUES (%s, %s, %s)
            """,
            (user_id, new_token_hash, new_expires_at),
        )
        connection.commit()
        return True

    except Exception:
        connection.rollback()
        raise

    finally:
        cursor.close()
        connection.close()


def revoke_refresh_token_by_hash(token_hash: str) -> bool:
    """Revoke a specific refresh token on logout."""
    connection = get_connection()

    try:
        cursor = connection.cursor()
        cursor.execute(
            """
            UPDATE user_refresh_tokens
            SET revoked_at = UTC_TIMESTAMP()
            WHERE token_hash = %s
              AND revoked_at IS NULL
            """,
            (token_hash,),
        )
        connection.commit()
        return cursor.rowcount >= 1

    finally:
        cursor.close()
        connection.close()


def is_refresh_token_table_available() -> bool:
    """Return True if user_refresh_tokens exists and is queryable."""
    connection = get_connection()

    try:
        cursor = connection.cursor()
        cursor.execute("SELECT 1 FROM user_refresh_tokens LIMIT 1")
        cursor.fetchone()
        return True

    except Exception as error:
        if getattr(error, "errno", None) == 1146:
            return False
        raise

    finally:
        cursor.close()
        connection.close()


def revoke_all_user_refresh_tokens(user_id: int) -> None:
    """Revoke all active refresh tokens for a user (used on token reuse detection)."""
    connection = get_connection()

    try:
        cursor = connection.cursor()
        cursor.execute(
            """
            UPDATE user_refresh_tokens
            SET revoked_at = UTC_TIMESTAMP()
            WHERE user_id = %s
              AND revoked_at IS NULL
            """,
            (user_id,),
        )
        connection.commit()

    finally:
        cursor.close()
        connection.close()
