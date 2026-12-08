import time
from typing import Any

from llm import LLM
from retriever import Retriever
from services.answer_validator import (
    AnswerValidator,
    validate_answer_grounding,
    validate_retrieval_sufficiency,
)
from services.complaint_service import ComplaintService
from services.context_resolver import ContextResolver
from services.intent_router import IntentResult, IntentRouter, IntentType
from services.query_preprocessor import QueryPreprocessor


FALLBACK_MESSAGE = (
    "I'm sorry, but I couldn't find verified information "
    "regarding your query in the available GCC knowledge base. "
    "For GCC grievance assistance, you may call 1913."
)

UNKNOWN_MESSAGE = (
    "I'm not sure what you're asking about. You can ask a general question "
    "about Greater Chennai Corporation services and grievance procedures, or "
    "check your complaint status (for example, by sharing a complaint number "
    "like GCC-2026-000123)."
)


def _clarification_message(route: IntentResult) -> str:
    if route.reason == "incomplete_complaint_number":
        return (
            f"'{route.invalid_complaint_number}' looks like an incomplete complaint "
            f"number. Please enter the complete GCC complaint number (for example, "
            f"GCC-2026-000010)."
        )
    if route.reason == "multiple_complaint_numbers":
        return (
            "You mentioned multiple complaint numbers. Which single complaint "
            "number would you like me to check?"
        )
    if route.reason == "ambiguous_unresolved_complaint":
        return (
            "Could you clarify how you'd like me to help? "
            "I can check the status of your existing complaint, or share "
            "general GCC guidance on escalating an unresolved complaint."
        )
    if route.reason == "missing_faq_context_for_followup":
        return (
            "Could you clarify which GCC service or application you are asking "
            "about (for example, a complaint procedure, trade license, building "
            "plan, or marriage assistance)?"
        )
    if route.reason == "missing_context_for_followup":
        return (
            "Could you clarify what you are referring to? You can ask to check "
            "your complaint status or ask a general question about GCC services."
        )
    if route.reason == "greeting_prompt":
        return (
            "Hello! I can help you with Greater Chennai Corporation grievance "
            "procedures or check your registered complaint status. What would "
            "you like to do?"
        )
    return (
        "Could you clarify whether you want to check an existing personal "
        "complaint status or get general information about GCC procedures?"
    )


class ChatbotService:
    """Central chatbot coordinator connecting IntentRouter, ComplaintService, and FAQ RAG."""

    def __init__(self):
        self.retriever = Retriever()
        self.llm = LLM()
        self.context_resolver = ContextResolver()
        self.preprocessor = QueryPreprocessor()
        self.validator = AnswerValidator()
        self.intent_router = IntentRouter(self.context_resolver)
        self.complaint_service = ComplaintService()

    def _build_timings(
        self,
        t_total_start: float,
        intent_routing_ms: float = 0.0,
        complaint_db_ms: float = 0.0,
        faq_retrieval_ms: float = 0.0,
        llm_generation_ms: float = 0.0,
    ) -> dict[str, float]:
        return {
            "intent_routing_ms": round(intent_routing_ms, 2),
            "complaint_db_ms": round(complaint_db_ms, 2),
            "faq_retrieval_ms": round(faq_retrieval_ms, 2),
            "llm_generation_ms": round(llm_generation_ms, 2),
            "total_ms": round((time.perf_counter() - t_total_start) * 1000, 2),
        }

    def _handle_faq(
        self,
        original_question: str,
        resolved_question: str,
        session_state: dict[str, Any] | None,
        t_total_start: float,
        intent_routing_ms: float,
    ) -> dict[str, Any]:
        """Run the preserved FAQ RAG pipeline without modifying retrieval behavior."""
        processed = self.preprocessor.process(resolved_question)

        t_retrieval = time.perf_counter()
        results = self.retriever.search(processed["expanded"])
        faq_retrieval_ms = (time.perf_counter() - t_retrieval) * 1000

        retrieval_validation = validate_retrieval_sufficiency(
            resolved_question, results
        )

        if not retrieval_validation.is_valid:
            if session_state is not None:
                session_state["last_intent"] = IntentType.FAQ.value
                session_state["pending_clarification"] = None

            return {
                "answer": FALLBACK_MESSAGE,
                "status": "unanswered",
                "intent": IntentType.FAQ.value,
                "requires_auth": False,
                "requires_clarification": False,
                "clarification_options": [],
                "resolved_question": resolved_question,
                "results": results,
                "reason": retrieval_validation.reason,
                "timings": self._build_timings(
                    t_total_start,
                    intent_routing_ms=intent_routing_ms,
                    faq_retrieval_ms=faq_retrieval_ms,
                ),
            }

        t_llm = time.perf_counter()
        answer = self.llm.generate_answer(resolved_question, results)
        llm_generation_ms = (time.perf_counter() - t_llm) * 1000

        grounding = validate_answer_grounding(resolved_question, answer, results)

        if session_state is not None:
            session_state["last_intent"] = IntentType.FAQ.value
            session_state["pending_clarification"] = None
            if not self.context_resolver.is_followup(original_question):
                session_state["active_faq_question"] = original_question.strip()

        if not grounding.is_valid:
            return {
                "answer": FALLBACK_MESSAGE,
                "status": "unanswered",
                "intent": IntentType.FAQ.value,
                "requires_auth": False,
                "requires_clarification": False,
                "clarification_options": [],
                "resolved_question": resolved_question,
                "results": results,
                "reason": grounding.reason,
                "timings": self._build_timings(
                    t_total_start,
                    intent_routing_ms=intent_routing_ms,
                    faq_retrieval_ms=faq_retrieval_ms,
                    llm_generation_ms=llm_generation_ms,
                ),
            }

        return {
            "answer": answer,
            "status": "answered",
            "intent": IntentType.FAQ.value,
            "requires_auth": False,
            "requires_clarification": False,
            "clarification_options": [],
            "resolved_question": resolved_question,
            "results": results,
            "reason": "verified_retrieval",
            "timings": self._build_timings(
                t_total_start,
                intent_routing_ms=intent_routing_ms,
                faq_retrieval_ms=faq_retrieval_ms,
                llm_generation_ms=llm_generation_ms,
            ),
        }

    def process_message(
        self,
        question: str,
        history: list[dict] | None,
        user: dict | None = None,
        session_state: dict[str, Any] | None = None,
        session_id: str | None = None,
    ) -> dict[str, Any]:
        t_total_start = time.perf_counter()

        t_route = time.perf_counter()
        route = self.intent_router.route(
            question,
            session_state=session_state,
            history=history,
        )
        intent_routing_ms = (time.perf_counter() - t_route) * 1000

        # 1. Enforce authentication before accessing personal complaint data.
        if route.requires_auth and not user:
            if session_state is not None:
                session_state["pending_clarification"] = None
            return {
                "answer": (
                    "Please sign in with your registered mobile number to "
                    "securely check your complaint status and details."
                ),
                "status": "auth_required",
                "intent": route.intent.value,
                "requires_auth": True,
                "requires_clarification": False,
                "clarification_options": [],
                "resolved_question": route.resolved_question,
                "results": [],
                "reason": "authentication_required",
                "timings": self._build_timings(
                    t_total_start,
                    intent_routing_ms=intent_routing_ms,
                ),
            }

        # 2. Ask a concise clarification question when intent is ambiguous.
        if route.requires_clarification:
            if session_state is not None:
                session_state["pending_clarification"] = {
                    "original_question": question.strip(),
                    "kind": (
                        "unresolved_or_general"
                        if route.reason == "ambiguous_unresolved_complaint"
                        else "general"
                    ),
                    "options": route.clarification_options,
                }
            return {
                "answer": _clarification_message(route),
                "status": "clarification_required",
                "intent": route.intent.value,
                "requires_auth": False,
                "requires_clarification": True,
                "clarification_options": route.clarification_options,
                "resolved_question": route.resolved_question,
                "results": [],
                "reason": route.reason,
                "timings": self._build_timings(
                    t_total_start,
                    intent_routing_ms=intent_routing_ms,
                ),
            }

        # 3. Direct MySQL complaint engine (never uses LLM or FAQ retriever).
        if route.intent == IntentType.COMPLAINT_TRACKING:
            authorized_complaints = (
                session_state.get("authorized_complaints")
                if session_state is not None
                else None
            )
            complaint_res = self.complaint_service.handle_complaint_query(
                user=user,
                complaint_number=route.complaint_number,
                invalid_complaint_number=route.invalid_complaint_number,
                followup_field=route.followup_field,
                session_id=session_id,
                authorized_complaints=authorized_complaints,
            )

            if session_state is not None:
                session_state["last_intent"] = IntentType.COMPLAINT_TRACKING.value
                session_state["pending_clarification"] = None
                if complaint_res.get("active_complaint_number"):
                    session_state["active_complaint_number"] = complaint_res[
                        "active_complaint_number"
                    ]

            return {
                "answer": complaint_res["answer"],
                "status": complaint_res["status"],
                "intent": IntentType.COMPLAINT_TRACKING.value,
                "requires_auth": False,
                "requires_clarification": False,
                "clarification_options": [],
                "challenge": complaint_res.get("challenge"),
                "resolved_question": route.resolved_question,
                "results": [],
                "reason": complaint_res["reason"],
                "timings": self._build_timings(
                    t_total_start,
                    intent_routing_ms=intent_routing_ms,
                    complaint_db_ms=complaint_res.get("db_duration_ms", 0.0),
                ),
            }

        # 4. Preserved FAQ RAG engine.
        if route.intent == IntentType.FAQ:
            return self._handle_faq(
                original_question=question,
                resolved_question=route.resolved_question,
                session_state=session_state,
                t_total_start=t_total_start,
                intent_routing_ms=intent_routing_ms,
            )

        # 5. Unknown / non-actionable input.
        if session_state is not None:
            session_state["pending_clarification"] = None

        return {
            "answer": UNKNOWN_MESSAGE,
            "status": "unanswered",
            "intent": IntentType.UNKNOWN.value,
            "requires_auth": False,
            "requires_clarification": False,
            "clarification_options": [],
            "resolved_question": route.resolved_question,
            "results": [],
            "reason": route.reason,
            "timings": self._build_timings(
                t_total_start,
                intent_routing_ms=intent_routing_ms,
            ),
        }
