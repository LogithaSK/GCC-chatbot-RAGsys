
import os
import random
from datetime import datetime, timedelta

import mysql.connector
from dotenv import load_dotenv

# -------------------------------------------------
# CONFIGURATION
# -------------------------------------------------

load_dotenv()

random.seed(42)

TOTAL_USERS = 50
TOTAL_COMPLAINTS = 200

DB_CONFIG = {
    "host": os.getenv("DB_HOST", os.getenv("MYSQL_HOST", "localhost")),
    "port": int(os.getenv("DB_PORT", os.getenv("MYSQL_PORT", "3306"))),
    "user": os.getenv("DB_USER", os.getenv("MYSQL_USER", "root")),
    "password": os.getenv("DB_PASSWORD", os.getenv("MYSQL_PASSWORD", "")),
    "database": os.getenv(
        "DB_NAME",
        os.getenv("MYSQL_DATABASE", "gcc_chatbot")
    )
}

# -------------------------------------------------
# SAMPLE USER DATA
# -------------------------------------------------

FIRST_NAMES = [
    "Arun", "Priya", "Karthik", "Divya", "Rahul",
    "Meena", "Vijay", "Anitha", "Suresh", "Kavitha",
    "Ravi", "Nisha", "Santhosh", "Deepa", "Manoj",
    "Lakshmi", "Ajay", "Swathi", "Prakash", "Revathi"
]

LAST_NAMES = [
    "Kumar", "Sharma", "Raj", "Krishnan", "Reddy",
    "Iyer", "Nair", "Menon", "Balan", "Das"
]

# -------------------------------------------------
# COMPLAINT TEMPLATES
# -------------------------------------------------

COMPLAINT_TEMPLATES = {
    "GARBAGE": [
        (
            "Garbage not collected",
            "Garbage has not been collected for several days near {location}."
        ),
        (
            "Overflowing garbage bin",
            "The public garbage bin near {location} is overflowing."
        ),
        (
            "Illegal waste dumping",
            "Waste is being dumped on the roadside near {location}."
        ),
        (
            "Unclean public area",
            "The area near {location} requires immediate cleaning."
        )
    ],

    "ROAD": [
        (
            "Damaged road",
            "The road surface is damaged and difficult to use near {location}."
        ),
        (
            "Large pothole",
            "A large pothole has developed near {location}."
        ),
        (
            "Damaged footpath",
            "The footpath is damaged and creates difficulties for pedestrians near {location}."
        ),
        (
            "Roadside obstruction",
            "An obstruction is affecting road movement near {location}."
        )
    ],

    "STREETLIGHT": [
        (
            "Street light not working",
            "The street light is not functioning near {location}."
        ),
        (
            "Damaged street light",
            "A street light fixture appears damaged near {location}."
        ),
        (
            "Dark residential street",
            "The residential street remains poorly illuminated near {location}."
        )
    ],

    "WATER": [
        (
            "Water supply interruption",
            "Water supply has been interrupted near {location}."
        ),
        (
            "Water leakage",
            "Water is leaking from a supply pipe near {location}."
        ),
        (
            "Low water pressure",
            "Residents are experiencing low water pressure near {location}."
        )
    ],

    "HEALTH": [
        (
            "Mosquito breeding",
            "Stagnant water may be contributing to mosquito breeding near {location}."
        ),
        (
            "Unhygienic public area",
            "The public area near {location} requires sanitation attention."
        ),
        (
            "Drainage sanitation issue",
            "An unhygienic drainage condition has been reported near {location}."
        )
    ],

    "PARK": [
        (
            "Park maintenance required",
            "The public park near {location} requires maintenance."
        ),
        (
            "Damaged park equipment",
            "Playground equipment appears damaged near {location}."
        ),
        (
            "Unclean park",
            "The park area near {location} requires cleaning."
        )
    ],

    "STORMWATER": [
        (
            "Blocked storm water drain",
            "The storm water drain appears blocked near {location}."
        ),
        (
            "Waterlogging",
            "Waterlogging has been reported near {location}."
        ),
        (
            "Damaged drainage cover",
            "A drainage cover appears damaged near {location}."
        )
    ],

    "TOILET": [
        (
            "Public toilet unclean",
            "The public toilet near {location} requires cleaning."
        ),
        (
            "Water unavailable in toilet",
            "Water is unavailable in the public toilet near {location}."
        ),
        (
            "Damaged toilet facility",
            "The public toilet facility near {location} requires maintenance."
        )
    ]
}

# -------------------------------------------------
# STATUS WORKFLOW
# -------------------------------------------------

STATUS_WORKFLOWS = [
    ["Submitted"],
    ["Submitted", "Acknowledged"],
    ["Submitted", "Acknowledged", "Assigned"],
    ["Submitted", "Acknowledged", "Assigned", "In Progress"],
    ["Submitted", "Acknowledged", "Assigned", "In Progress", "Resolved"],
    ["Submitted", "Acknowledged", "Assigned", "In Progress", "Resolved", "Closed"],
    ["Submitted", "Rejected"]
]

STATUS_REMARKS = {
    "Submitted": "Complaint registered in the demo system.",
    "Acknowledged": "Complaint acknowledged for review.",
    "Assigned": "Complaint assigned to the sample department.",
    "In Progress": "The reported issue is marked as being addressed.",
    "Resolved": "The sample complaint has been marked as resolved.",
    "Closed": "The sample complaint has been closed.",
    "Rejected": "The sample complaint was rejected in the demonstration dataset."
}

# -------------------------------------------------
# HELPER FUNCTIONS
# -------------------------------------------------

def random_datetime(start, end):
    difference = end - start

    return start + timedelta(
        seconds=random.randint(0, int(difference.total_seconds()))
    )


def generate_users(cursor):
    user_ids = []

    for i in range(1, TOTAL_USERS + 1):
        first = random.choice(FIRST_NAMES)
        last = random.choice(LAST_NAMES)

        user_ref = f"GCC-U{i:03d}"
        display_name = f"{first} {last}"

        cursor.execute(
            """
            INSERT INTO users (user_ref, display_name)
            VALUES (%s, %s)
            ON DUPLICATE KEY UPDATE
                display_name = VALUES(display_name)
            """,
            (user_ref, display_name)
        )

        cursor.execute(
            "SELECT user_id FROM users WHERE user_ref = %s",
            (user_ref,)
        )

        user_ids.append(cursor.fetchone()[0])

    return user_ids


def load_reference_data(cursor):
    cursor.execute(
        "SELECT sector_id, sector_code FROM sectors"
    )

    sectors = {
        code: sector_id
        for sector_id, code in cursor.fetchall()
    }

    cursor.execute(
        """
        SELECT department_id, sector_id
        FROM departments
        """
    )

    departments = {}

    for department_id, sector_id in cursor.fetchall():
        departments.setdefault(sector_id, []).append(department_id)

    required_codes = set(COMPLAINT_TEMPLATES.keys())

    if set(sectors.keys()) != required_codes:
        raise ValueError(
            "Sector reference data is missing or incorrect."
        )

    for sector_id in sectors.values():
        if not departments.get(sector_id):
            raise ValueError(
                f"No department found for sector ID {sector_id}"
            )

    return sectors, departments


def generate_complaint(cursor, index, user_ids, sectors, departments):

    sector_code = random.choice(list(COMPLAINT_TEMPLATES.keys()))

    sector_id = sectors[sector_code]

    department_id = random.choice(departments[sector_id])

    location = (
        f"Demo Street {random.randint(1, 30)}, "
        f"Demo Area {random.randint(1, 10)}"
    )

    title, description = random.choice(
        COMPLAINT_TEMPLATES[sector_code]
    )

    description = description.format(location=location)

    priority = random.choices(
        ["Low", "Medium", "High", "Critical"],
        weights=[15, 45, 30, 10]
    )[0]

    workflow = random.choice(STATUS_WORKFLOWS)

    complaint_number = f"GCC-DEMO-2026-{index:06d}"

    submitted_at = random_datetime(
        datetime(2026, 1, 1),
        datetime(2026, 11, 19, 23, 59, 59)
    )

    # Generate chronological status timestamps.
    status_times = []
    current_time = submitted_at

    for position in range(len(workflow)):
        if position > 0:
            current_time += timedelta(
                hours=random.randint(4, 72)
            )

        status_times.append(current_time)

    current_status = workflow[-1]

    resolved_at = None

    if "Resolved" in workflow:
        resolved_index = workflow.index("Resolved")
        resolved_at = status_times[resolved_index]

    last_updated_at = status_times[-1]

    cursor.execute(
        """
        INSERT INTO complaints (
            complaint_number,
            user_id,
            sector_id,
            department_id,
            title,
            description,
            location_text,
            zone,
            ward,
            priority,
            status,
            source_channel,
            submitted_at,
            last_updated_at,
            resolved_at
        )
        VALUES (
            %s, %s, %s, %s, %s,
            %s, %s, %s, %s, %s,
            %s, %s, %s, %s, %s
        )
        """,
        (
            complaint_number,
            random.choice(user_ids),
            sector_id,
            department_id,
            title,
            description,
            location,
            f"Demo Zone {random.randint(1, 5)}",
            f"Demo Ward {random.randint(1, 20)}",
            priority,
            current_status,
            "Demo",
            submitted_at,
            last_updated_at,
            resolved_at
        )
    )

    complaint_id = cursor.lastrowid

    # Insert complete status history.
    previous_status = None

    for status, changed_at in zip(workflow, status_times):

        cursor.execute(
            """
            INSERT INTO complaint_status_history (
                complaint_id,
                old_status,
                new_status,
                changed_by_role,
                remarks,
                changed_at
            )
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (
                complaint_id,
                previous_status,
                status,
                "System" if status == "Submitted" else "Department",
                STATUS_REMARKS[status],
                changed_at
            )
        )

        previous_status = status


# -------------------------------------------------
# MAIN EXECUTION
# -------------------------------------------------

def main():

    connection = None
    cursor = None

    try:
        print("Connecting to MySQL...")

        connection = mysql.connector.connect(**DB_CONFIG)

        cursor = connection.cursor()

        print("Connected successfully.")

        # Load sectors and departments.
        sectors, departments = load_reference_data(cursor)

        # Remove only records generated by this demo script.
        print("Cleaning previous synthetic complaint records...")

        cursor.execute(
            """
            SELECT complaint_id
            FROM complaints
            WHERE complaint_number LIKE 'GCC-DEMO-2026-%'
            """
        )

        old_ids = [row[0] for row in cursor.fetchall()]

        if old_ids:
            cursor.execute(
                """
                DELETE FROM complaint_status_history
                WHERE complaint_id IN (
                    SELECT complaint_id
                    FROM complaints
                    WHERE complaint_number LIKE 'GCC-DEMO-2026-%'
                )
                """
            )

            cursor.execute(
                """
                DELETE FROM complaints
                WHERE complaint_number LIKE 'GCC-DEMO-2026-%'
                """
            )

        # Generate 50 synthetic users.
        print("Generating synthetic users...")

        user_ids = generate_users(cursor)

        # Generate 200 complaints and their histories.
        print("Generating 200 synthetic complaints...")

        for i in range(1, TOTAL_COMPLAINTS + 1):
            generate_complaint(
                cursor,
                i,
                user_ids,
                sectors,
                departments
            )

        connection.commit()

        print("\nDATA GENERATION COMPLETED")
        print("--------------------------------")
        print(f"Synthetic users: {len(user_ids)}")
        print(f"Synthetic complaints: {TOTAL_COMPLAINTS}")

        cursor.execute(
            """
            SELECT COUNT(*)
            FROM complaint_status_history h
            JOIN complaints c
              ON h.complaint_id = c.complaint_id
            WHERE c.complaint_number LIKE 'GCC-DEMO-2026-%'
            """
        )

        print(f"Status history records: {cursor.fetchone()[0]}")

        print("--------------------------------")

    except Exception as error:

        if connection:
            connection.rollback()

        print("\nERROR:", error)
        print("Database transaction rolled back.")

    finally:

        if cursor:
            cursor.close()

        if connection and connection.is_connected():
            connection.close()

        print("MySQL connection closed.")


if __name__ == "__main__":
    main()
