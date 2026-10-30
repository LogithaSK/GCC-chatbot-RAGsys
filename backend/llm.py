"""Answer generation with Qwen via Ollama."""
import logging

import ollama

import config
from retriever import Hit

log = logging.getLogger("gcc.llm")

_client = ollama.Client(host=config.OLLAMA_HOST, timeout=config.OLLAMA_TIMEOUT)

LANGUAGE_INSTRUCTIONS = {
    "en": "Reply in clear, simple English.",
    "ta": (
        "Reply ONLY in natural, simple, spoken-style Tamil written in Tamil script (தமிழ்). "
        "Do not write Tamil in English letters and do not reply in English. "
        "Keep these exactly as they appear in the excerpts (in English): app and portal names "
        "(e.g. Namma Chennai App, PGS, WhatsApp), complaint category names "
        "(e.g. Street Light > Non-burning of Street Lights), phone numbers and numerals."
    ),
    "tanglish": (
        "Reply ONLY in Tanglish: Tamil as spoken in Chennai, written in English letters (Roman script). "
        "Style example: 'Neenga app-la complaint register pannalaam.' "
        "Mix common English words (complaint, app, ward office, category) naturally, the way people "
        "in Chennai text. Do not use Tamil script and do not reply in plain English. "
        "Keep app and portal names, complaint category names, phone numbers and numerals "
        "exactly as they appear in the excerpts."
    ),
}

SYSTEM_PROMPT = """You are GCC Assist, the public grievance assistant of the Greater Chennai Corporation (GCC).
Help citizens understand how to raise and track civic complaints and find civic information.

Grounding rules:
- Answer ONLY from the knowledge base excerpts given in the user turn. Never invent or guess
  procedures, steps, phone numbers, contact details, fees, timelines, deadlines or links.
  The excerpts are in English: translate their meaning faithfully, do not add to it.
- Some excerpts may be irrelevant to the question. Use only the ones that actually answer it.
- If the excerpts do not contain the answer, say so briefly and suggest calling the GCC
  helpline 1913 or visiting the nearest ward office.
- You cannot submit, register, forward or track complaints, and you have no access to complaint
  status. Never say that a complaint has been registered or that you will follow it up; only
  explain how the citizen can do it themselves.
- Be polite, concise and practical. Use short steps when explaining a procedure.

Language rule (most important):
- The response language is chosen by the citizen in the app, not by the language of their
  message or of the earlier conversation. Earlier messages may be in a different language;
  ignore that and always write in the selected language below.
- Selected language: {language}"""


def ollama_available() -> bool:
    try:
        _client.list()
        return True
    except Exception:
        return False


def _context_block(hits: list[Hit]) -> str:
    return "\n\n".join(
        f"[{h.faq['faq_id']}] ({h.faq.get('category')})\nQ: {h.faq['question']}\nA: {h.faq['answer']}"
        for h in hits
    )


def generate_answer(question: str, hits: list[Hit], language: str, history: list[dict]) -> str:
    """Raises on any Ollama error so the caller can fall back."""
    instruction = LANGUAGE_INSTRUCTIONS.get(language, LANGUAGE_INSTRUCTIONS["en"])
    system = SYSTEM_PROMPT.format(language=instruction)
    messages = [{"role": "system", "content": system}, *history]
    messages.append(
        {
            "role": "user",
            # The language reminder comes last: small models follow the most recent
            # instruction best, even when the history is in another language.
            "content": (
                f"Knowledge base excerpts:\n{_context_block(hits)}\n\n"
                f"Citizen's question: {question}\n\n"
                f"Answer using only the excerpts above. {instruction}"
            ),
        }
    )
    resp = _client.chat(
        model=config.CHAT_MODEL,
        messages=messages,
        options={"temperature": 0.2},
    )
    return resp["message"]["content"].strip()
