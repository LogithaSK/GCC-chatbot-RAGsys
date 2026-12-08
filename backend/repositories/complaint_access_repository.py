from datetime import datetime
from database.mysql_connection import get_connection


def create_challenge(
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
    """
    Create a scoped cross-user complaint authorization challenge in
    'pending_confirmation' state (no OTP generated or sent yet).
    Cancels any prior active challenges for the same session/user/complaint.
    """
    connection = None
    cursor = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        cursor.execute(
            """
            UPDATE complaint_access_challenges
            SET status = 'cancelled'
            WHERE session_id = %s
              AND requesting_user_id = %s
              AND complaint_id = %s
              AND status IN ('pending_confirmation', 'otp_sent')
            """,
            (session_id, requesting_user_id, complaint_id),
        )

        cursor.execute(
            """
            INSERT INTO complaint_access_challenges
            (
                challenge_id,
                session_id,
                requesting_user_id,
                target_user_id,
                complaint_id,
                complaint_number,
                target_mobile_number,
                otp_hash,
                status,
                attempts,
                max_attempts,
                resend_count,
                max_resends,
                expires_at
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, NULL, 'pending_confirmation', 0, %s, 0, %s, %s)
            """,
            (
                challenge_id,
                session_id,
                requesting_user_id,
                target_user_id,
                complaint_id,
                complaint_number,
                target_mobile_number,
                max_attempts,
                max_resends,
                expires_at,
            ),
        )

        connection.commit()
        return challenge_id

    except Exception:
        if connection:
            connection.rollback()
        raise

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


def get_challenge_for_session_user(
    challenge_id: str,
    session_id: str,
    requesting_user_id: int,
):
    """Fetch a challenge strictly bound to challenge_id, session_id, and requesting_user_id."""
    connection = None
    cursor = None

    try:
        connection = get_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT *
            FROM complaint_access_challenges
            WHERE challenge_id = %s
              AND session_id = %s
              AND requesting_user_id = %s
            LIMIT 1
            """,
            (challenge_id, session_id, requesting_user_id),
        )

        return cursor.fetchone()

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


def mark_otp_sent(
    challenge_id: str,
    session_id: str,
    requesting_user_id: int,
    otp_hash: str,
    sent_at: datetime,
    expires_at: datetime,
    is_resend: bool,
) -> bool:
    """Persist OTP hash after delivery confirmation and update resend state atomically."""
    connection = None
    cursor = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        if is_resend:
            cursor.execute(
                """
                UPDATE complaint_access_challenges
                SET otp_hash = %s,
                    status = 'otp_sent',
                    attempts = 0,
                    resend_count = resend_count + 1,
                    last_sent_at = %s,
                    expires_at = %s
                WHERE challenge_id = %s
                  AND session_id = %s
                  AND requesting_user_id = %s
                  AND status = 'otp_sent'
                  AND resend_count < max_resends
                  AND expires_at > UTC_TIMESTAMP()
                """,
                (
                    otp_hash,
                    sent_at,
                    expires_at,
                    challenge_id,
                    session_id,
                    requesting_user_id,
                ),
            )
        else:
            cursor.execute(
                """
                UPDATE complaint_access_challenges
                SET otp_hash = %s,
                    status = 'otp_sent',
                    attempts = 0,
                    last_sent_at = %s,
                    expires_at = %s
                WHERE challenge_id = %s
                  AND session_id = %s
                  AND requesting_user_id = %s
                  AND status = 'pending_confirmation'
                  AND expires_at > UTC_TIMESTAMP()
                """,
                (
                    otp_hash,
                    sent_at,
                    expires_at,
                    challenge_id,
                    session_id,
                    requesting_user_id,
                ),
            )

        connection.commit()
        return cursor.rowcount == 1

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


def increment_challenge_attempts(
    challenge_id: str,
    session_id: str,
    requesting_user_id: int,
) -> bool:
    """Increment failed attempts and lock the challenge if max_attempts is reached."""
    connection = None
    cursor = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        cursor.execute(
            """
            UPDATE complaint_access_challenges
            SET attempts = attempts + 1,
                status = CASE
                    WHEN attempts + 1 >= max_attempts THEN 'locked'
                    ELSE status
                END
            WHERE challenge_id = %s
              AND session_id = %s
              AND requesting_user_id = %s
              AND status = 'otp_sent'
              AND attempts < max_attempts
              AND expires_at > UTC_TIMESTAMP()
            """,
            (challenge_id, session_id, requesting_user_id),
        )

        connection.commit()
        return cursor.rowcount == 1

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


def consume_verified_challenge(
    challenge_id: str,
    session_id: str,
    requesting_user_id: int,
) -> bool:
    """
    Atomically verify and consume a single-use complaint-access challenge.
    Clears otp_hash so the OTP can never be reused.
    """
    connection = None
    cursor = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        cursor.execute(
            """
            UPDATE complaint_access_challenges
            SET status = 'consumed',
                otp_hash = NULL,
                verified_at = UTC_TIMESTAMP(),
                consumed_at = UTC_TIMESTAMP()
            WHERE challenge_id = %s
              AND session_id = %s
              AND requesting_user_id = %s
              AND status = 'otp_sent'
              AND attempts < max_attempts
              AND expires_at > UTC_TIMESTAMP()
            """,
            (challenge_id, session_id, requesting_user_id),
        )

        connection.commit()
        return cursor.rowcount == 1

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


def invalidate_challenges_for_session(
    session_id: str,
    requesting_user_id: int | None = None,
):
    """Cancel open challenges when a session is cleared or user logs out."""
    connection = None
    cursor = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        if requesting_user_id is not None:
            cursor.execute(
                """
                UPDATE complaint_access_challenges
                SET status = 'cancelled',
                    otp_hash = NULL
                WHERE session_id = %s
                  AND requesting_user_id = %s
                  AND status IN ('pending_confirmation', 'otp_sent')
                """,
                (session_id, requesting_user_id),
            )
        else:
            cursor.execute(
                """
                UPDATE complaint_access_challenges
                SET status = 'cancelled',
                    otp_hash = NULL
                WHERE session_id = %s
                  AND status IN ('pending_confirmation', 'otp_sent')
                """,
                (session_id,),
            )

        connection.commit()

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()
