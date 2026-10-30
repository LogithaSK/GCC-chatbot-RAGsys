"""GCC Public Grievance Chatbot - FastAPI backend.

Wires together:  frontend (React)  ->  /api/chat  ->  retriever (Chroma / keyword)  ->  llm (Qwen via Ollama)
If Ollama is down the API still answers, straight from the best-matching FAQ.
"""
import logging
import threading
from collections import OrderedDict
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

import config
import llm
from retriever import Hit, Retriever

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
log = logging.getLogger("gcc.main")

retriever = Retriever()

# session_id -> list of {"role", "content"} messages (in-process, bounded)
_sessions: "OrderedDict[str, list[dict]]" = OrderedDict()
_lock = threading.Lock()


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Build / load the vector index in the background so the server starts instantly.
    # Until it is ready (or if Ollama is unavailable) keyword search is used.
    threading.Thread(target=retriever.build_index, daemon=True).start()
    yield


app = FastAPI(title="GCC Public Grievance Chatbot API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatRequest(BaseModel):
    session_id: str = "gcc-web-session"
    message: str
    language: str = "en"


class Source(BaseModel):
    faq_id: str
    category: str | None = None
    question: str
    source_document: str | None = None
    score: float


class ChatResponse(BaseModel):
    answer: str
    sources: list[Source] = []
    mode: str  # "llm" | "faq" | "no_match"


def _normalize_language(value: str) -> str:
    v = (value or "").strip().lower()
    if v in ("ta", "tamil", "தமிழ்"):
        return "ta"
    if v == "tanglish":
        return "tanglish"
    return "en"


# Fixed fallback texts (no AI call is needed to produce them).
HELPLINE_NOTES = {
    "en": config.HELPLINE_NOTE,
    "ta": "மேலும் உதவிக்கு GCC உதவி எண் 1913-ஐ அழைக்கலாம் அல்லது உங்கள் அருகிலுள்ள வார்டு அலுவலகத்தை அணுகலாம்.",
    "tanglish": "Innum help venumna GCC helpline 1913-ku call pannunga, illana pakkathula irukkura ward office-ku poi paarunga.",
}

NO_MATCH_MESSAGES = {
    "en": "I could not find this in the GCC knowledge base.",
    "ta": "இந்தக் கேள்விக்கான தகவல் GCC அறிவுத் தளத்தில் எனக்குக் கிடைக்கவில்லை.",
    "tanglish": "Indha question-ku GCC knowledge base-la enakku information kidaikkala.",
}

# Used when the language model is down. The FAQ text is English, so for Tamil and
# Tanglish it is clearly labelled as English instead of passing as a translation.
MODEL_DOWN_INTROS = {
    "ta": "மன்னிக்கவும், தமிழில் பதிலளிக்கும் AI சேவை இப்போது கிடைக்கவில்லை. GCC அறிவுத் தளத்தில் உள்ள தொடர்புடைய தகவல் (ஆங்கிலத்தில்) கீழே உள்ளது:",
    "tanglish": "Sorry, Tanglish-la answer panra AI service ippo available illa. Knowledge base-la irukkura related information (English-la) keezha irukku:",
}


def _no_match_answer(language: str) -> str:
    return f"{NO_MATCH_MESSAGES[language]} {HELPLINE_NOTES[language]}"


def _model_down_answer(language: str, faq_answer: str) -> str:
    note = HELPLINE_NOTES[language]
    if language == "en":
        return f"{faq_answer}\n\n{note}"
    return f"{MODEL_DOWN_INTROS[language]}\n\n{faq_answer}\n\n{note}"


def _history(session_id: str) -> list[dict]:
    with _lock:
        return list(_sessions.get(session_id, []))


def _remember(session_id: str, question: str, answer: str) -> None:
    with _lock:
        turns = _sessions.setdefault(session_id, [])
        turns.extend(
            [
                {"role": "user", "content": question},
                {"role": "assistant", "content": answer},
            ]
        )
        del turns[: -2 * config.MAX_HISTORY_TURNS]
        _sessions.move_to_end(session_id)
        while len(_sessions) > config.MAX_SESSIONS:
            _sessions.popitem(last=False)


def _sources(hits: list[Hit]) -> list[Source]:
    return [
        Source(
            faq_id=h.faq["faq_id"],
            category=h.faq.get("category"),
            question=h.faq["question"],
            source_document=h.faq.get("source_document"),
            score=round(h.score, 3),
        )
        for h in hits
    ]


@app.get("/")
def home():
    return {"status": "GCC chatbot backend is running"}


@app.get("/health")
@app.get("/api/health")
def health():
    return {
        "status": "healthy",
        "faqs_loaded": len(retriever.faqs),
        "vector_search": retriever.vector_ready,
        "ollama": llm.ollama_available(),
    }


@app.post("/api/chat", response_model=ChatResponse)
def chat(request: ChatRequest):  # sync def -> FastAPI runs it in a worker thread
    question = request.message.strip()
    language = _normalize_language(request.language)

    hits = retriever.search(question)
    if not hits:
        return ChatResponse(answer=_no_match_answer(language), sources=[], mode="no_match")

    try:
        answer = llm.generate_answer(question, hits, language, _history(request.session_id))
        mode = "llm"
    except Exception as exc:
        log.warning("LLM unavailable (%s); answering directly from the FAQ.", exc)
        answer = _model_down_answer(language, hits[0].faq["answer"])
        mode = "faq"

    # Only real model answers go into the memory; fixed fallback notices would
    # just confuse the model on later turns.
    if mode == "llm":
        _remember(request.session_id, question, answer)
    return ChatResponse(answer=answer, sources=_sources(hits), mode=mode)


@app.delete("/api/session/{session_id}")
def clear_session(session_id: str):
    with _lock:
        _sessions.pop(session_id, None)
    return {"cleared": True}
