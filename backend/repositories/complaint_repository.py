from database.mysql_connection import get_connection


def _fetch_status_history(cursor, complaint_id: int) -> list[dict]:
    cursor.execute(
        """
        SELECT
            history_id,
            old_status,
            new_status,
            changed_by_role,
            remarks,
            changed_at
        FROM complaint_status_history
        WHERE complaint_id = %s
        ORDER BY changed_at ASC, history_id ASC
        """,
        (complaint_id,),
    )
    return cursor.fetchall()


def get_complaint_by_number(complaint_number: str):
    """
    Retrieve a complaint using its complaint number.
    Also retrieves its status history.
    Returns None if the complaint does not exist.
    """

    connection = None
    cursor = None

    try:
        connection = get_connection()
        cursor = connection.cursor(dictionary=True)

        query = """
            SELECT
                c.complaint_id,
                c.complaint_number,
                c.title,
                c.description,
                c.location_text,
                c.zone,
                c.ward,
                c.priority,
                c.status,
                c.source_channel,
                c.submitted_at,
                c.last_updated_at,
                c.resolved_at,
                s.sector_name,
                d.department_name

            FROM complaints c

            LEFT JOIN sectors s
                ON c.sector_id = s.sector_id

            LEFT JOIN departments d
                ON c.department_id = d.department_id

            WHERE c.complaint_number = %s

            LIMIT 1
        """

        cursor.execute(query, (complaint_number,))
        complaint = cursor.fetchone()

        if not complaint:
            return None

        complaint["status_history"] = _fetch_status_history(
            cursor, complaint["complaint_id"]
        )

        return complaint

    finally:
        if cursor:
            cursor.close()

        if connection and connection.is_connected():
            connection.close()


def get_latest_complaint_by_user_id(user_id: int):
    """
    Retrieve the latest complaint belonging to a specific user.
    Also retrieves its status history.
    """

    connection = None
    cursor = None

    try:
        connection = get_connection()
        cursor = connection.cursor(dictionary=True)

        query = """
            SELECT
                c.complaint_id,
                c.complaint_number,
                c.user_id,
                c.title,
                c.description,
                c.location_text,
                c.zone,
                c.ward,
                c.priority,
                c.status,
                c.source_channel,
                c.submitted_at,
                c.last_updated_at,
                c.resolved_at,
                s.sector_name,
                d.department_name
            FROM complaints c
            LEFT JOIN sectors s
                ON c.sector_id = s.sector_id
            LEFT JOIN departments d
                ON c.department_id = d.department_id
            WHERE c.user_id = %s
            ORDER BY c.submitted_at DESC, c.complaint_id DESC
            LIMIT 1
        """

        cursor.execute(query, (user_id,))
        complaint = cursor.fetchone()

        if not complaint:
            return None

        complaint["status_history"] = _fetch_status_history(
            cursor, complaint["complaint_id"]
        )

        return complaint

    finally:
        if cursor:
            cursor.close()

        if connection and connection.is_connected():
            connection.close()


def get_complaint_by_number_for_user(
    complaint_number: str,
    user_id: int
):
    """
    Retrieve a complaint by number only if it belongs to this user.
    """

    connection = None
    cursor = None

    try:
        connection = get_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT
                c.complaint_id,
                c.complaint_number,
                c.user_id,
                c.title,
                c.description,
                c.location_text,
                c.zone,
                c.ward,
                c.priority,
                c.status,
                c.source_channel,
                c.submitted_at,
                c.last_updated_at,
                c.resolved_at,
                s.sector_name,
                d.department_name
            FROM complaints c
            LEFT JOIN sectors s
                ON c.sector_id = s.sector_id
            LEFT JOIN departments d
                ON c.department_id = d.department_id
            WHERE c.complaint_number = %s
              AND c.user_id = %s
            LIMIT 1
            """,
            (complaint_number, user_id),
        )

        complaint = cursor.fetchone()

        if not complaint:
            return None

        complaint["status_history"] = _fetch_status_history(
            cursor, complaint["complaint_id"]
        )

        return complaint

    finally:
        if cursor:
            cursor.close()

        if connection and connection.is_connected():
            connection.close()


def get_complaint_ownership_info(complaint_number: str):
    """
    Check whether a canonical complaint number exists and identify its registered owner
    without returning any complaint details or PII.
    """

    connection = None
    cursor = None

    try:
        connection = get_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT
                c.complaint_id,
                c.complaint_number,
                c.user_id AS owner_user_id,
                u.mobile_number AS owner_mobile_number,
                u.mobile_verified AS owner_mobile_verified,
                u.mobile_is_test AS owner_mobile_is_test
            FROM complaints c
            INNER JOIN users u
                ON c.user_id = u.user_id
            WHERE c.complaint_number = %s
            LIMIT 1
            """,
            (complaint_number,),
        )

        return cursor.fetchone()

    finally:
        if cursor:
            cursor.close()

        if connection and connection.is_connected():
            connection.close()


def get_complaint_by_id_for_user(
    complaint_id: int,
    user_id: int,
):
    """
    Retrieve a specific complaint by primary key only if owned by user_id
    (used after verifying a complaint-scoped cross-user OTP challenge).
    """

    connection = None
    cursor = None

    try:
        connection = get_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT
                c.complaint_id,
                c.complaint_number,
                c.user_id,
                c.title,
                c.description,
                c.location_text,
                c.zone,
                c.ward,
                c.priority,
                c.status,
                c.source_channel,
                c.submitted_at,
                c.last_updated_at,
                c.resolved_at,
                s.sector_name,
                d.department_name
            FROM complaints c
            LEFT JOIN sectors s
                ON c.sector_id = s.sector_id
            LEFT JOIN departments d
                ON c.department_id = d.department_id
            WHERE c.complaint_id = %s
              AND c.user_id = %s
            LIMIT 1
            """,
            (complaint_id, user_id),
        )

        complaint = cursor.fetchone()

        if not complaint:
            return None

        complaint["status_history"] = _fetch_status_history(
            cursor, complaint["complaint_id"]
        )

        return complaint

    finally:
        if cursor:
            cursor.close()

        if connection and connection.is_connected():
            connection.close()
