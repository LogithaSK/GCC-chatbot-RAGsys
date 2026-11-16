
from collections import defaultdict, deque
from uuid import uuid4

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from config import MAX_HISTORY_MESSAGES
from services.chatbot_service import ChatbotService
from repositories.unanswered_repository import save_unanswered_query
from repositories.conversation_repository import save_conversation


app = FastAPI(title="GCC Public Grievance Chatbot")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)

chatbot = ChatbotService()

sessions = defaultdict(
    lambda: deque(maxlen=MAX_HISTORY_MESSAGES)
)


class ChatRequest(BaseModel):
    message: str | None = None
    question: str | None = None
    session_id: str | None = None


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "service": "GCC PGR Chatbot",
        "faqs_loaded": len(chatbot.retriever.faqs)
    }


@app.post("/api/chat")
def chat(request: ChatRequest):
    question = (request.message or request.question or "").strip()

    if not question:
        return {
            "answer": "Please enter a question.",
            "status": "unanswered",
            "answer_status": "unanswered",
            "mode": "no_match",
            "sources": [],
            "session_id": request.session_id or str(uuid4())
        }

    session_id = request.session_id or str(uuid4())
    history = list(sessions[session_id])

    result = chatbot.process_message(question, history)
    hits = result["results"]
    
    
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
            answer_status=result["status"]
        )
    except Exception as error:
        print("Conversation logging failed:", error)


    sources = []

    if result["status"] == "answered":
        for hit in hits:
            faq = hit["faq"]

            sources.append({
                "faq_id": faq.get("faq_id"),
                "question": faq.get("question"),
                "source": faq.get("source_document"),
            })

    if result["status"] == "unanswered":
        top_result = hits[0] if hits else {}
        faq = top_result.get("faq", {})

        try:
            save_unanswered_query(
                session_id=session_id,
                original_question=question,
                resolved_question=result["resolved_question"],
                faq_id=faq.get("faq_id"),
                score=top_result.get("semantic_score"),
                reason=result["reason"]
            )
        except Exception as error:
            print("MySQL logging failed:", error)

    sessions[session_id].append({
        "role": "user",
        "content": question
    })

    sessions[session_id].append({
        "role": "assistant",
        "content": result["answer"]
    })

    answered = result["status"] == "answered"

    return {
        "session_id": session_id,
        "question": question,
        "answer": result["answer"],
        "status": result["status"],
        "answer_status": result["status"],
        "mode": "rag" if answered else "no_match",
        "sources": sources
    }


@app.delete("/api/session/{session_id}")
def delete_session(session_id: str):
    sessions.pop(session_id, None)

    return {
        "session_id": session_id,
        "cleared": True
    }
