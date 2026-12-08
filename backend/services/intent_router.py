from dataclasses import dataclass, field
from enum import Enum
import re
from typing import Any

from services.complaint_normalizer import extract_complaint_number
from services.context_resolver import ContextResolver


class IntentType(str, Enum):
    COMPLAINT_TRACKING = "COMPLAINT_TRACKING"
    FAQ = "FAQ"
    GENERAL_CLARIFICATION = "GENERAL_CLARIFICATION"
    UNKNOWN = "UNKNOWN"

# Explicit personal complaint tracking phrases.
EXPLICIT_TRACKING_PATTERNS = [
    re.compile(r"\bwhat\s+happened\s+to\s+my\s+(?:recent\s+|latest\s+|last\s+|current\s+)?(?:complaint|grievance|ticket)\b", re.I),
    re.compile(r"\bwhat\s+is\s+happening\s+(?:to|with)\s+my\s+(?:recent\s+|latest\s+|last\s+|current\s+)?(?:complaint|grievance|ticket)\b", re.I),
    re.compile(r"\b(?:check|track|show|get|view|fetch|find|see|give\s+me)\s+(?:the\s+)?(?:status\s+of\s+)?my\s+(?:recent\s+|latest\s+|last\s+|current\s+)?(?:complaint|grievance|ticket)(?:\s+status)?\b", re.I),
    re.compile(r"\b(?:status|update|progress|details)\s+(?:of|on|for)\s+my\s+(?:recent\s+|latest\s+|last\s+|current\s+)?(?:complaint|grievance|ticket)\b", re.I),
    re.compile(r"\bmy\s+(?:recent|latest|last|current)\s+(?:complaint|grievance|ticket)\b", re.I),
    re.compile(r"\b(?:when\s+was|which\s+department\s+is\s+handling|who\s+is\s+assigned\s+to)\s+my\s+(?:recent\s+|latest\s+|last\s+)?(?:complaint|grievance|ticket)\b", re.I),
    re.compile(r"\b(?:track|check)\s+(?:complaint|grievance)\s+status\b", re.I),
    re.compile(r"\bmy\s+(?:complaint|grievance)\s+(?:status|update|progress|history|number)\b", re.I),
    re.compile(r"\b(?:any\s+update\s+on|where\s+is)\s+my\s+(?:recent\s+|latest\s+|last\s+)?(?:complaint|grievance|ticket)\b", re.I),
]

# Explicit procedural / general FAQ forms that should go to RAG even if they
# mention "complaint", "grievance", "status", or "my complaint".
EXPLICIT_FAQ_PATTERNS = [
    re.compile(r"\bhow\s+(?:can|do|to|should)\s+(?:i|we|someone|citizens?)\s+(?:register|file|lodge|submit|raise|report|track|reopen|escalate)\b", re.I),
    re.compile(r"\bhow\s+(?:do|can)\s+i\s+know\s+who\s+is\s+handling\b", re.I),
    re.compile(r"\bhow\s+to\s+(?:register|file|lodge|submit|raise|report|apply|pay|renew|track|reopen|escalate)\b", re.I),
    re.compile(r"\bwhat\s+(?:is|are)\s+the\s+(?:procedure|process|steps|rules|eligibility|documents|fees?|helpline|time\s+limit)\b", re.I),
    re.compile(r"\bhow\s+long\s+does\s+(?:complaint|grievance|it|this|resolution|repair|processing)\b", re.I),
    re.compile(r"\bcan\s+(?:i|we)\s+(?:raise|lodge|file|register|submit|report|change|apply)\b", re.I),
    re.compile(r"\bis\s+there\s+any\s+(?:helpline|fee|charge|option|way)\b", re.I),
    re.compile(r"\bwhat\s+if\s+(?:a\s+|the\s+|my\s+)?(?:complaint|grievance)\s+is\s+not\s+resolved\b", re.I),
    re.compile(r"\b(?:whom|who)\s+should\s+(?:i|we)\s+(?:contact|inform|approach|report)\b", re.I),
    re.compile(r"\bwhere\s+(?:can|do)\s+(?:i|we)\s+(?:report|complain|apply|pay)\b", re.I),
]

# Civic domain terms from GCC PGR knowledge base that indicate general FAQ topics
# rather than personal complaint DB lookup when no ticket number/personal status cue exists.
CIVIC_FAQ_TOPICS = {
    "pothole", "potholes", "road", "roads", "footpath", "footpaths",
    "streetlight", "streetlights", "light", "lights", "lamp", "electric",
    "garbage", "waste", "dumping", "bin", "bins", "sweeping", "sweeper",
    "drain", "drains", "drainage", "sewage", "storm", "stagnation",
    "water", "pipeline", "leakage", "mosquito", "mosquitoes", "fogging",
    "dog", "dogs", "cattle", "animal", "park", "parks", "playground",
    "toilet", "toilets", "property tax", "professional tax", "tax",
    "trade license", "building plan", "birth certificate", "death certificate",
    "marriage assistance", "voter id", "polling", "ration", "hospital",
    "helpline", "1913", "slaughterhouse", "plastic", "tree", "fallen",
    "encroachment", "vendor", "vendors", "median", "traffic island",
}

# Patterns indicating a mixed / ambiguous complaint situation where user could mean
# checking an existing ticket OR asking general escalation advice.
AMBIGUOUS_UNRESOLVED_PATTERNS = [
    re.compile(r"\bmy\s+(?:complaint|grievance|issue)\s+(?:is|was)\s+(?:still\s+)?(?:unresolved|not\s+resolved|pending|open)\b.*\bwhat\s+(?:should|can)\s+i\s+do\b", re.I),
    re.compile(r"\b(?:complaint|grievance)\s+(?:is\s+)?(?:still\s+)?(?:unresolved|pending)\b.*\bwhat\s+(?:next|should|can)\b", re.I),
]

# Specific fields on a personal complaint record for targeted follow-ups.
COMPLAINT_FIELD_PATTERNS: list[tuple[str, re.Pattern]] = [
    ("submitted_at", re.compile(r"\bwhen\s+was\s+(?:it|that|this|the\s+complaint|my\s+complaint)\s+(?:submitted|filed|raised|registered|created|lodged)\b|\bsubmission\s+date\b|\bsubmitted\s+date\b", re.I)),
    ("last_updated_at", re.compile(r"\bwhen\s+was\s+(?:it|that|this)\s+(?:last\s+)?updated\b|\blast\s+update\b", re.I)),
    ("resolved_at", re.compile(r"\bwhen\s+was\s+(?:it|that|this)\s+resolved\b|\bresolution\s+date\b", re.I)),
    ("department", re.compile(r"\b(?:which|what)\s+(?:department|sector)\b|\bwho\s+is\s+handling\s+(?:it|that|this)\b", re.I)),
    ("location", re.compile(r"\b(?:where|which\s+(?:zone|ward|location|area))\b", re.I)),
    ("history", re.compile(r"\b(?:history|timeline|log|previous\s+status|all\s+updates)\b", re.I)),
    ("status", re.compile(r"\b(?:status|progress|update|happened|resolved|pending)\b", re.I)),
]

# Follow-up cues that depend on prior FAQ context (not complaint record fields).
FAQ_ONLY_FOLLOWUP_PATTERNS = [
    re.compile(r"\bdocuments?\s+(?:are\s+)?(?:required|needed)\b", re.I),
    re.compile(r"\brequired\s+documents?\b", re.I),
    re.compile(r"\bfees?\b|\bcharges?\b|\bhow\s+much\b", re.I),
    re.compile(r"\beligibility\b|\bwho\s+can\s+apply\b", re.I),
    re.compile(r"\bhow\s+long\s+(?:will|does)\s+(?:it|that|this)\s+take\b", re.I),
    re.compile(r"\bwhere\s+can\s+i\s+(?:find|apply|submit)\s+(?:it|that|this)\b", re.I),
    re.compile(r"^\s*what\s+if\s+(?:it|that|this|not|so)\b", re.I),
]

GENERIC_FOLLOWUP_PATTERNS = [
    re.compile(r"\bwhat\s+about\s+(?:its|the|that|this)\b", re.I),
    re.compile(r"\bwhen\s+was\s+it\b", re.I),
    re.compile(r"\bwhen\s+will\s+it\b", re.I),
    re.compile(r"\bis\s+it\b|\bwill\s+it\b|\bdoes\s+it\b|\bhow\s+about\b", re.I),
    re.compile(r"\bmore\s+details\b|\btell\s+me\s+more\b", re.I),
]

DUMMY_IT_RE = re.compile(
    r"\bis\s+it\s+(?:possible|legal|illegal|allowed|mandatory|safe|required|necessary|free|true|easy|hard)\b",
    re.I,
)

VAGUE_SINGLE_TOPIC_TERMS = {
    "complaint", "complaints", "grievance", "grievances", "status",
    "help", "issue", "problem", "update", "details", "track",
}


@dataclass
class IntentResult:
    """Structured output returned by IntentRouter."""

    intent: IntentType
    confidence: float
    requires_auth: bool
    requires_clarification: bool
    resolved_question: str
    complaint_number: str | None = None
    invalid_complaint_number: str | None = None
    followup_field: str | None = None
    clarification_options: list[str] = field(default_factory=list)
    reason: str = ""


class IntentRouter:
    """
    Central hybrid intent router for GCC Assist.

    Combines deterministic rules for unambiguous complaint lookups and FAQs,
    intent-isolated follow-up resolution, and lightweight local scoring for
    ambiguous inputs without invoking the large LLM.
    """

    def __init__(self, context_resolver: ContextResolver | None = None):
        self.context_resolver = context_resolver or ContextResolver()

    @staticmethod
    def _detect_followup_field(text: str) -> str | None:
        for field_name, pattern in COMPLAINT_FIELD_PATTERNS:
            if pattern.search(text):
                return field_name
        return None

    @staticmethod
    def _has_civic_faq_topic(text_lower: str) -> bool:
        for topic in CIVIC_FAQ_TOPICS:
            if " " in topic:
                if topic in text_lower:
                    return True
            elif re.search(rf"\b{re.escape(topic)}\b", text_lower):
                return True
        return False

    @staticmethod
    def _has_personal_complaint_cue(text: str) -> bool:
        return any(pattern.search(text) for pattern in EXPLICIT_TRACKING_PATTERNS)

    @staticmethod
    def _has_explicit_faq_cue(text: str) -> bool:
        return any(pattern.search(text) for pattern in EXPLICIT_FAQ_PATTERNS)

    def _resolve_pending_clarification(
        self,
        question: str,
        text_lower: str,
        pending: dict[str, Any],
        active_complaint_number: str | None,
    ) -> IntentResult | None:
        original_question = pending.get("original_question", "")
        kind = pending.get("kind", "unresolved_or_general")

        wants_tracking = bool(
            re.search(
                r"\b(check|track|status|existing|latest|recent|my complaint|option 1|first)\b",
                text_lower,
            )
            or text_lower.strip() in {"1", "yes", "check status", "complaint status"}
        )
        wants_faq = bool(
            re.search(
                r"\b(general|guidance|procedure|escalat|reopen|faq|how to|option 2|second|service|document)\b",
                text_lower,
            )
            or text_lower.strip() in {"2", "guidance", "general guidance"}
        )

        if wants_tracking and not wants_faq:
            return IntentResult(
                intent=IntentType.COMPLAINT_TRACKING,
                confidence=0.92,
                requires_auth=True,
                requires_clarification=False,
                resolved_question=original_question or question,
                complaint_number=active_complaint_number,
                followup_field="status",
                reason="clarification_resolved_to_tracking",
            )

        if wants_faq and not wants_tracking:
            if kind == "unresolved_or_general":
                resolved = "What if my complaint is not resolved?"
            else:
                resolved = question if len(question.split()) > 2 else (original_question or question)
            return IntentResult(
                intent=IntentType.FAQ,
                confidence=0.92,
                requires_auth=False,
                requires_clarification=False,
                resolved_question=resolved,
                reason="clarification_resolved_to_faq",
            )

        return None

    def _infer_state_from_history(self, history: list[dict] | None) -> dict[str, Any]:
        """Fallback state inference when caller provides raw message history only."""
        state: dict[str, Any] = {
            "last_intent": None,
            "active_complaint_number": None,
            "active_faq_question": None,
            "pending_clarification": None,
        }
        if not history:
            return state

        for msg in history:
            role = msg.get("role")
            content = (msg.get("content") or "").strip()
            if not content:
                continue

            extracted = extract_complaint_number(content)
            if extracted.normalized:
                state["active_complaint_number"] = extracted.normalized
                state["last_intent"] = IntentType.COMPLAINT_TRACKING.value
            elif role == "user":
                if self._has_personal_complaint_cue(content):
                    state["last_intent"] = IntentType.COMPLAINT_TRACKING.value
                elif self._has_explicit_faq_cue(content) or self._has_civic_faq_topic(content.lower()):
                    state["last_intent"] = IntentType.FAQ.value
                    state["active_faq_question"] = content

        return state

    def _compute_lightweight_scores(self, text: str, text_lower: str) -> tuple[float, float]:
        """
        Lightweight local scoring classifier for ambiguous inputs.
        Returns (tracking_score, faq_score).
        """
        tracking_score = 0.0
        faq_score = 0.0

        has_ticket_noun = bool(re.search(r"\b(complaint|grievance|ticket)\b", text_lower))

        # Personal ownership / existing ticket indicators (require a grievance/ticket noun
        # so queries like "current traffic situation on my route" never become tracking).
        if has_ticket_noun:
            tracking_score += 0.20
            faq_score += 0.10
            if re.search(r"\b(my|mine|i\s+(?:filed|submitted|raised|lodged))\b", text_lower):
                tracking_score += 0.30
            if re.search(r"\b(recent|latest|last|current|submitted|filed|assigned|progress|happened)\b", text_lower):
                tracking_score += 0.30
            if re.search(r"\b(check|track|show|status|update)\b", text_lower):
                tracking_score += 0.25
            if re.search(r"\b(unresolved|pending|delayed)\b", text_lower):
                tracking_score += 0.15

        # Procedural / general civic FAQ indicators
        if re.search(r"^\s*(how|what|where|when|why|can|is|are|who|whom|which)\b", text_lower):
            faq_score += 0.25
        if re.search(r"\b(how\s+(?:can|do|to|long)|procedure|process|steps|rules|documents?|fees?|helpline)\b", text_lower):
            faq_score += 0.40
        if re.search(r"\b(register|file|lodge|submit|raise|report|apply|pay|renew|escalate|reopen)\b", text_lower):
            faq_score += 0.30
        if re.search(r"\b(what\s+should\s+i\s+do|what\s+can\s+be\s+done|what\s+if)\b", text_lower):
            faq_score += 0.25
        if self._has_civic_faq_topic(text_lower):
            faq_score += 0.35

        return min(tracking_score, 1.0), min(faq_score, 1.0)

    def route(
        self,
        question: str,
        session_state: dict[str, Any] | None = None,
        history: list[dict] | None = None,
    ) -> IntentResult:
        """Classify a user turn into a single structured intent decision."""
        cleaned = (question or "").strip()
        if not cleaned:
            return IntentResult(
                intent=IntentType.UNKNOWN,
                confidence=1.0,
                requires_auth=False,
                requires_clarification=False,
                resolved_question="",
                reason="empty_input",
            )

        state = session_state if session_state is not None else self._infer_state_from_history(history)
        last_intent = state.get("last_intent")
        active_complaint_number = state.get("active_complaint_number")
        active_faq_question = state.get("active_faq_question")
        pending_clarification = state.get("pending_clarification")

        text_lower = cleaned.lower()

        # 0. Resolve reply to an active clarification question, if applicable.
        if pending_clarification:
            clarified = self._resolve_pending_clarification(
                cleaned,
                text_lower,
                pending_clarification,
                active_complaint_number,
            )
            if clarified is not None:
                return clarified

        # 1. Deterministic Rule: Normalized complaint number (handles case, whitespace, separators).
        extracted = extract_complaint_number(cleaned)
        if extracted.normalized:
            return IntentResult(
                intent=IntentType.COMPLAINT_TRACKING,
                confidence=1.0,
                requires_auth=True,
                requires_clarification=False,
                resolved_question=cleaned,
                complaint_number=extracted.normalized,
                followup_field=self._detect_followup_field(cleaned),
                reason="explicit_valid_complaint_number",
            )

        # 2. Deterministic Rule: Incomplete or ambiguous complaint number -> clarify.
        if extracted.incomplete_or_ambiguous:
            options = (
                [num.strip() for num in extracted.incomplete_or_ambiguous.split(",")]
                if extracted.reason == "multiple_complaint_numbers"
                else []
            )
            return IntentResult(
                intent=IntentType.GENERAL_CLARIFICATION,
                confidence=0.90,
                requires_auth=False,
                requires_clarification=True,
                resolved_question=cleaned,
                invalid_complaint_number=extracted.incomplete_or_ambiguous,
                clarification_options=options,
                reason=extracted.reason,
            )

        # 3. Deterministic Rule: Mixed unresolved-complaint phrasing -> ask clarification.
        if any(pattern.search(cleaned) for pattern in AMBIGUOUS_UNRESOLVED_PATTERNS):
            return IntentResult(
                intent=IntentType.GENERAL_CLARIFICATION,
                confidence=0.60,
                requires_auth=False,
                requires_clarification=True,
                resolved_question=cleaned,
                clarification_options=[
                    "Check my existing complaint status",
                    "General escalation guidance",
                ],
                reason="ambiguous_unresolved_complaint",
            )

        # 4. Deterministic Rule: Explicit personal complaint tracking queries.
        # Note: Check explicit FAQ patterns first if the query asks "how can I / what if"
        # about general processes, EXCEPT when explicitly targeting a personal recent/latest complaint.
        has_personal_tracking = self._has_personal_complaint_cue(cleaned)
        has_explicit_faq = self._has_explicit_faq_cue(cleaned)

        # Civic-application FAQs (voter ID, marriage assistance, building plan, trade license, etc.)
        # may say "my voter ID application" or "status of my voter ID application"; keep them in FAQ.
        is_non_pgr_application_faq = bool(
            re.search(
                r"\b(voter\s*id|marriage\s+assistance|trade\s+license|building\s+plan|property\s+tax|professional\s+tax|birth\s+certificate|death\s+certificate)\b",
                text_lower,
            )
        )

        if is_non_pgr_application_faq and not has_personal_tracking:
            return IntentResult(
                intent=IntentType.FAQ,
                confidence=0.95,
                requires_auth=False,
                requires_clarification=False,
                resolved_question=cleaned,
                reason="civic_application_faq",
            )

        if has_explicit_faq and not re.search(
            r"\bmy\s+(?:recent|latest|last|current)\s+(?:complaint|grievance|ticket)\b",
            text_lower,
        ):
            return IntentResult(
                intent=IntentType.FAQ,
                confidence=0.95,
                requires_auth=False,
                requires_clarification=False,
                resolved_question=cleaned,
                reason="explicit_procedural_faq",
            )

        if has_personal_tracking:
            return IntentResult(
                intent=IntentType.COMPLAINT_TRACKING,
                confidence=0.96,
                requires_auth=True,
                requires_clarification=False,
                resolved_question=cleaned,
                followup_field=self._detect_followup_field(cleaned),
                reason="explicit_personal_complaint_tracking",
            )

        # 5. Context-dependent follow-up resolution (strictly intent-isolated).
        words = re.findall(r"[a-zA-Z0-9]+", text_lower)
        has_self_contained_clause = len(re.split(r"[.?!]\s+", cleaned.strip())) > 1 and len(words) > 7
        is_dummy_it = bool(DUMMY_IT_RE.search(text_lower))

        is_faq_only_followup = (
            not has_self_contained_clause
            and len(words) <= 8
            and any(p.search(cleaned) for p in FAQ_ONLY_FOLLOWUP_PATTERNS)
        )
        is_generic_followup = (
            not is_dummy_it
            and not has_self_contained_clause
            and len(words) <= 7
            and any(p.search(cleaned) for p in GENERIC_FOLLOWUP_PATTERNS)
        )
        complaint_field = self._detect_followup_field(cleaned)

        if is_faq_only_followup:
            if last_intent == IntentType.FAQ.value and active_faq_question:
                resolved = self.context_resolver.resolve_for_faq(
                    cleaned,
                    active_faq_question=active_faq_question,
                )
                return IntentResult(
                    intent=IntentType.FAQ,
                    confidence=0.90,
                    requires_auth=False,
                    requires_clarification=False,
                    resolved_question=resolved,
                    reason="faq_followup_context",
                )

            return IntentResult(
                intent=IntentType.GENERAL_CLARIFICATION,
                confidence=0.55,
                requires_auth=False,
                requires_clarification=True,
                resolved_question=cleaned,
                clarification_options=[
                    "Documents for a GCC service or application",
                    "Check my existing complaint status",
                ],
                reason="missing_faq_context_for_followup",
            )

        if is_generic_followup or (
            not is_dummy_it
            and not has_self_contained_clause
            and len(words) <= 7
            and complaint_field is not None
            and re.search(r"\b(it|its|that|this|submitted|department|history)\b", text_lower)
            and not self._has_civic_faq_topic(text_lower)
        ):
            if last_intent == IntentType.COMPLAINT_TRACKING.value:
                return IntentResult(
                    intent=IntentType.COMPLAINT_TRACKING,
                    confidence=0.92,
                    requires_auth=True,
                    requires_clarification=False,
                    resolved_question=cleaned,
                    complaint_number=active_complaint_number,
                    followup_field=complaint_field or "status",
                    reason="complaint_followup_context",
                )

            if last_intent == IntentType.FAQ.value and active_faq_question:
                resolved = self.context_resolver.resolve_for_faq(
                    cleaned,
                    active_faq_question=active_faq_question,
                )
                return IntentResult(
                    intent=IntentType.FAQ,
                    confidence=0.88,
                    requires_auth=False,
                    requires_clarification=False,
                    resolved_question=resolved,
                    reason="faq_followup_context",
                )

            return IntentResult(
                intent=IntentType.GENERAL_CLARIFICATION,
                confidence=0.50,
                requires_auth=False,
                requires_clarification=True,
                resolved_question=cleaned,
                clarification_options=[
                    "Check my existing complaint status",
                    "Ask a general GCC FAQ",
                ],
                reason="missing_context_for_followup",
            )

        # 6. Check vague single-word or greeting/gibberish inputs before scoring.
        words = re.findall(r"[a-zA-Z0-9]+", text_lower)
        if not words:
            return IntentResult(
                intent=IntentType.UNKNOWN,
                confidence=0.95,
                requires_auth=False,
                requires_clarification=False,
                resolved_question=cleaned,
                reason="non_alphanumeric_input",
            )

        if len(words) <= 2 and all(w in VAGUE_SINGLE_TOPIC_TERMS for w in words):
            return IntentResult(
                intent=IntentType.GENERAL_CLARIFICATION,
                confidence=0.50,
                requires_auth=False,
                requires_clarification=True,
                resolved_question=cleaned,
                clarification_options=[
                    "Check my existing complaint status",
                    "Learn how to register or escalate a complaint",
                ],
                reason="vague_complaint_or_status_term",
            )

        if len(words) == 1 and words[0] in {"hi", "hello", "hey", "ok", "thanks", "thank"}:
            return IntentResult(
                intent=IntentType.GENERAL_CLARIFICATION,
                confidence=0.85,
                requires_auth=False,
                requires_clarification=True,
                resolved_question=cleaned,
                clarification_options=[
                    "Check my existing complaint status",
                    "How can I register a complaint?",
                ],
                reason="greeting_prompt",
            )

        # 7. Lightweight deterministic scoring for remaining inputs.
        tracking_score, faq_score = self._compute_lightweight_scores(cleaned, text_lower)

        # Mixed strong signals without clear winner -> clarify instead of guessing.
        if tracking_score >= 0.45 and faq_score >= 0.45 and abs(tracking_score - faq_score) < 0.25:
            return IntentResult(
                intent=IntentType.GENERAL_CLARIFICATION,
                confidence=0.55,
                requires_auth=False,
                requires_clarification=True,
                resolved_question=cleaned,
                clarification_options=[
                    "Check my existing complaint status",
                    "General GCC complaint guidance",
                ],
                reason="ambiguous_hybrid_scores",
            )

        if tracking_score >= 0.55 and tracking_score > faq_score + 0.15:
            return IntentResult(
                intent=IntentType.COMPLAINT_TRACKING,
                confidence=round(tracking_score, 2),
                requires_auth=True,
                requires_clarification=False,
                resolved_question=cleaned,
                followup_field=complaint_field,
                reason="scored_complaint_tracking",
            )

        if faq_score >= 0.25 or len(words) >= 3:
            # General/procedural questions (including out-of-scope questions like
            # "How do I build a nuclear reactor?") route to FAQ so RAG sufficiency
            # validation provides the verified fallback behavior.
            return IntentResult(
                intent=IntentType.FAQ,
                confidence=round(max(faq_score, 0.70), 2),
                requires_auth=False,
                requires_clarification=False,
                resolved_question=cleaned,
                reason="scored_or_general_faq",
            )

        return IntentResult(
            intent=IntentType.UNKNOWN,
            confidence=0.40,
            requires_auth=False,
            requires_clarification=False,
            resolved_question=cleaned,
            reason="low_signal_unknown",
        )
