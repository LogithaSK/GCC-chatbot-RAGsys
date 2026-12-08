from collections import deque
from uuid import uuid4

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from config import MAX_HISTORY_MESSAGES
from dependencies.auth import (
    get_current_user,
    get_optional_current_user,
)
from repositories.complaint_access_repository import (
    invalidate_challenges_for_session,
)
from repositories.conversation_repository import save_conversation
from repositories.unanswered_repository import save_unanswered_query
from routers.auth_router import router as auth_router
from services.chatbot_service import ChatbotService
from services.complaint_access_service import ComplaintAccessError


app = FastAPI(title="GCC Public Grievance Chatbot")
app.include_router(auth_router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

chatbot = ChatbotService()

sessions: dict[str, dict] = {}


def _get_owner_key(current_user: dict | None) -> str:
    if current_user and current_user.get("user_id") is not None:
        return f"user:{current_user['user_id']}"
    return "guest"


def _create_session_state(owner_key: str) -> dict:
    return {
        "owner": owner_key,
        "messages": deque(maxlen=MAX_HISTORY_MESSAGES),
        "last_intent": None,
        "active_complaint_number": None,
        "active_faq_question": None,
        "pending_clarification": None,
        "authorized_complaints": {},
    }


def _resolve_response_mode(result: dict) -> str:
    status_value = result.get("status")
    intent_value = result.get("intent")

    if status_value == "auth_required":
        return "auth_required"
    if status_value == "clarification_required":
        return "clarification"
    if status_value == "cross_user_otp_required":
        return "cross_user_otp_required"
    if status_value == "answered" and intent_value == "COMPLAINT_TRACKING":
        return "complaint"
    if status_value == "answered":
        return "rag"
    return "no_match"


class ChatRequest(BaseModel):
    message: str | None = None
    question: str | None = None
    session_id: str | None = None


class ComplaintChallengeSendRequest(BaseModel):
    challenge_id: str = Field(min_length=1, max_length=64)
    session_id: str = Field(min_length=1, max_length=100)


class ComplaintChallengeVerifyRequest(BaseModel):
    challenge_id: str = Field(min_length=1, max_length=64)
    session_id: str = Field(min_length=1, max_length=100)
    otp: str = Field(min_length=1, max_length=12)


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "service": "GCC PGR Chatbot",
        "faqs_loaded": len(chatbot.retriever.faqs),
    }


@app.post("/api/chat")
def chat(
    request: ChatRequest,
    current_user: dict | None = Depends(get_optional_current_user),
):
    question = (request.message or request.question or "").strip()

    if not question:
        return {
            "answer": "Please enter a question.",
            "status": "unanswered",
            "answer_status": "unanswered",
            "mode": "no_match",
            "intent": "UNKNOWN",
            "requires_auth": False,
            "requires_clarification": False,
            "clarification_options": [],
            "challenge": None,
            "sources": [],
            "timings": {
                "intent_routing_ms": 0.0,
                "complaint_db_ms": 0.0,
                "faq_retrieval_ms": 0.0,
                "llm_generation_ms": 0.0,
                "total_ms": 0.0,
            },
            "session_id": request.session_id or str(uuid4()),
        }

    owner_key = _get_owner_key(current_user)
    session_id = request.session_id or str(uuid4())
    existing_session = sessions.get(session_id)

    if existing_session and existing_session["owner"] != owner_key:
        # Prevent cross-user or guest-to-user conversation context reuse.
        session_id = str(uuid4())
        existing_session = None

    if existing_session is None:
        existing_session = _create_session_state(owner_key)
        sessions[session_id] = existing_session

    history = list(existing_session["messages"])

    result = chatbot.process_message(
        question,
        history,
        user=current_user,
        session_state=existing_session,
        session_id=session_id,
    )
    hits = result["results"]
    timings = result.get("timings", {})

    print(
        f"[CHAT TIMING] intent={result.get('intent')} status={result['status']} "
        f"route={timings.get('intent_routing_ms', 0)}ms "
        f"db={timings.get('complaint_db_ms', 0)}ms "
        f"rag={timings.get('faq_retrieval_ms', 0)}ms "
        f"llm={timings.get('llm_generation_ms', 0)}ms "
        f"total={timings.get('total_ms', 0)}ms"
    )

    # Log every question and generated answer for future training.
    top_result = hits[0] if hits else {}
    top_faq = top_result.get("faq", {})

    try:
        save_conversation(
            session_id=session_id,
            user_question=question,
            resolved_question=result.get("resolved_question"),
            chatbot_answer=result["answer"],
            faq_id=top_faq.get("faq_id"),
            retrieval_score=top_result.get("semantic_score"),
            answer_status=result["status"],
        )
    except Exception as error:
        print("Conversation logging failed:", error)

    sources = []

    if result["status"] == "answered" and result.get("intent") == "FAQ":
        for hit in hits:
            faq = hit["faq"]

            sources.append({
                "faq_id": faq.get("faq_id"),
                "question": faq.get("question"),
                "source": faq.get("source_document"),
            })

    # Log only genuine FAQ misses as unanswered queries.
    if result.get("intent") == "FAQ" and result["status"] == "unanswered":
        top_result = hits[0] if hits else {}
        faq = top_result.get("faq", {})

        try:
            save_unanswered_query(
                session_id=session_id,
                original_question=question,
                resolved_question=result["resolved_question"],
                faq_id=faq.get("faq_id"),
                score=top_result.get("semantic_score"),
                reason=result["reason"],
            )
        except Exception as error:
            print("MySQL logging failed:", error)

    existing_session["messages"].append({
        "role": "user",
        "content": question,
    })

    existing_session["messages"].append({
        "role": "assistant",
        "content": result["answer"],
    })

    mode = _resolve_response_mode(result)

    return {
        "session_id": session_id,
        "question": question,
        "answer": result["answer"],
        "status": result["status"],
        "answer_status": result["status"],
        "mode": mode,
        "intent": result.get("intent"),
        "requires_auth": result.get("requires_auth", False),
        "requires_clarification": result.get("requires_clarification", False),
        "clarification_options": result.get("clarification_options", []),
        "challenge": result.get("challenge"),
        "sources": sources,
        "timings": timings,
    }


@app.post("/api/complaints/access-challenge/send-otp")
def send_complaint_access_otp(
    request: ComplaintChallengeSendRequest,
    current_user: dict = Depends(get_current_user),
):
    owner_key = _get_owner_key(current_user)
    existing_session = sessions.get(request.session_id)

    if existing_session and existing_session["owner"] != owner_key:
        raise HTTPException(
            status_code=403,
            detail="You are not authorized to use this verification session.",
        )

    try:
        return chatbot.complaint_service.access_service.send_challenge_otp(
            challenge_id=request.challenge_id,
            session_id=request.session_id,
            requesting_user_id=current_user["user_id"],
        )
    except ComplaintAccessError as error:
        raise HTTPException(status_code=error.status_code, detail=error.message)
    except Exception as error:
        print("Complaint OTP send failed:", error)
        raise HTTPException(
            status_code=500,
            detail="Unable to send verification OTP right now. Please try again later.",
        )


@app.post("/api/complaints/access-challenge/verify")
def verify_complaint_access_otp(
    request: ComplaintChallengeVerifyRequest,
    current_user: dict = Depends(get_current_user),
):
    owner_key = _get_owner_key(current_user)
    existing_session = sessions.get(request.session_id)

    if existing_session and existing_session["owner"] != owner_key:
        raise HTTPException(
            status_code=403,
            detail="You are not authorized to use this verification session.",
        )

    try:
        verified = chatbot.complaint_service.access_service.verify_challenge_otp(
            challenge_id=request.challenge_id,
            session_id=request.session_id,
            requesting_user_id=current_user["user_id"],
            otp=request.otp,
        )

        complaint = verified["complaint"]
        answer = chatbot.complaint_service.format_complaint_answer(complaint)

        if existing_session is not None:
            existing_session["authorized_complaints"][
                verified["complaint_number"]
            ] = {
                "complaint_id": verified["complaint_id"],
                "target_user_id": verified["target_user_id"],
                "requesting_user_id": current_user["user_id"],
                "expires_at": verified["grant_expires_at"],
            }
            existing_session["last_intent"] = "COMPLAINT_TRACKING"
            existing_session["active_complaint_number"] = verified["complaint_number"]
            existing_session["messages"].append({
                "role": "assistant",
                "content": answer,
            })

        return {
            "status": "verified",
            "challenge_id": verified["challenge_id"],
            "complaint_number": verified["complaint_number"],
            "complaint": complaint,
            "answer": answer,
            "latency_ms": verified["latency_ms"],
        }

    except ComplaintAccessError as error:
        raise HTTPException(status_code=error.status_code, detail=error.message)
    except Exception as error:
        print("Complaint OTP verification failed:", error)
        raise HTTPException(
            status_code=500,
            detail="Unable to verify OTP right now. Please try again later.",
        )


@app.delete("/api/session/{session_id}")
def delete_session(
    session_id: str,
    current_user: dict | None = Depends(get_optional_current_user),
):
    owner_key = _get_owner_key(current_user)
    existing_session = sessions.get(session_id)

    if not existing_session or existing_session["owner"] != owner_key:
        return {
            "session_id": session_id,
            "cleared": False,
        }

    try:
        invalidate_challenges_for_session(
            session_id,
            current_user["user_id"] if current_user else None,
        )
    except Exception as error:
        print("Failed to invalidate session challenges:", error)

    sessions.pop(session_id, None)

    return {
        "session_id": session_id,
        "cleared": True,
    }


@app.get("/api/complaints/{complaint_number}")
def get_complaint(
    complaint_number: str,
    current_user: dict = Depends(get_current_user),
):
    normalized = chatbot.complaint_service.validate_complaint_number(
        complaint_number
    )
    if not normalized:
        return {
            "status": "invalid_format",
            "message": (
                "Invalid complaint number format. Expected format: "
                "GCC-YYYY-NNNNNN."
            ),
        }

    try:
        complaint = chatbot.complaint_service.get_complaint_by_number(
            normalized,
            current_user["user_id"],
        )

        if not complaint:
            return {
                "status": "not_found",
                "message": (
                    "No complaint was found under your account "
                    "with the provided complaint number."
                ),
            }

        return {
            "status": "success",
            "message": "Complaint details retrieved successfully.",
            "complaint": complaint,
        }

    except Exception as error:
        print("Complaint lookup failed:", error)

        return {
            "status": "error",
            "message": (
                "Unable to retrieve complaint details at the moment."
            ),
        }
