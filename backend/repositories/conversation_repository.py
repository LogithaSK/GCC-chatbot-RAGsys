
from database.mysql_connection import get_connection


def save_conversation(
    session_id,
    user_question,
    resolved_question,
    chatbot_answer,
    faq_id,
    retrieval_score,
    answer_status
):
    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            """
            INSERT INTO chat_conversations
            (
                session_id,
                user_question,
                resolved_question,
                chatbot_answer,
                faq_id,
                retrieval_score,
                answer_status
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            (
                session_id,
                user_question,
                resolved_question,
                chatbot_answer,
                faq_id,
                retrieval_score,
                answer_status
            )
        )

        connection.commit()

        return cursor.lastrowid

    finally:
        connection.close()
