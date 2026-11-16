
import uuid
import time
from threading import Lock

SESSION_TTL = 30 * 60
MAX_MESSAGES = 10

sessions = {}
session_lock = Lock()


def create_session():
    session_id = str(uuid.uuid4())

    session = {
        "messages": [],
        "previous_faq_ids": [],
        "active_topic": None,
        "last_activity": time.time()
    }

    with session_lock:
        sessions[session_id] = session

    return session_id


def get_session(session_id):
    with session_lock:
        session = sessions.get(session_id)

        if session is None:
            return None

        if time.time() - session["last_activity"] > SESSION_TTL:
            del sessions[session_id]
            return None

        session["last_activity"] = time.time()
        return session


def add_message(session_id, role, content):
    session = get_session(session_id)

    if session is None:
        return False

    session["messages"].append({
        "role": role,
        "content": content
    })

    session["messages"] = session["messages"][-MAX_MESSAGES:]

    return True


def clear_session(session_id):
    with session_lock:
        sessions.pop(session_id, None)
