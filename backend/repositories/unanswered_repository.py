
# backend/repositories/unanswered_repository.py

from database.mysql_connection import (
    get_connection
)


def save_unanswered_query(
    session_id,
    original_question,
    resolved_question,
    faq_id,
    score,
    reason
):
    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            """
            INSERT INTO unanswered_queries
            (
                session_id,
                original_question,
                resolved_question,
                retrieved_faq_id,
                retrieval_score,
                fallback_reason
            )
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (
                session_id,
                original_question,
                resolved_question,
                faq_id,
                score,
                reason
            )
        )

        connection.commit()

    finally:
        connection.close()
