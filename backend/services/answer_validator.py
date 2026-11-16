
import re
from dataclasses import dataclass

from config import RETRIEVAL_THRESHOLD


@dataclass
class ValidationResult:
    is_valid: bool
    reason: str
    semantic_score: float = 0.0
    keyword_score: float = 0.0


def _get_faq(hit):
    if isinstance(hit, dict):
        return hit.get("faq", hit)
    return getattr(hit, "faq", {})


def _get_score(hit, key, default=0.0):
    if isinstance(hit, dict):
        return float(hit.get(key, default) or default)
    return float(getattr(hit, key, default) or default)


def _text_from_hits(hits):
    parts = []

    for hit in hits:
        faq = _get_faq(hit)
        if not isinstance(faq, dict):
            continue

        parts.extend([
            str(faq.get("question", "")),
            str(faq.get("answer", "")),
            " ".join(map(str, faq.get("keywords", [])))
            ])

    return " ".join(parts).lower()


def _tokens(text):
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def _normalized_tokens(text):
    """Normalize simple plural forms for topic matching."""
    normalized = set()

    for token in _tokens(text):
        if token.endswith("ies") and len(token) > 4:
            token = token[:-3] + "y"
        elif token.endswith("s") and not token.endswith("ss") and len(token) > 3:
            token = token[:-1]

        normalized.add(token)

    return normalized



class AnswerValidator:

    def validate_retrieval(self, results, query=""):
        if not results:
            return {
                "sufficient": False,
                "reason": "no_results",
                "semantic_score": 0.0,
                "keyword_score": 0.0
            }

        best = results[0]
        semantic_score = _get_score(best, "semantic_score")
        keyword_score = _get_score(best, "keyword_score")

        query_tokens = _tokens(query)
        evidence_tokens = _tokens(_text_from_hits(results))

        meaningful = query_tokens - {
            "how", "what", "where", "when", "can",
            "do", "does", "the", "a", "an", "is",
            "i", "me", "my", "to", "for", "of",
            "in", "on", "and", "it", "will"
        }

        overlap = (
            len(meaningful & evidence_tokens) /
            max(1, len(meaningful))
        )

        sufficient = (
            semantic_score >= RETRIEVAL_THRESHOLD
            or overlap >= 0.35
            or keyword_score > 0
        )

        return {
            "sufficient": sufficient,
            "reason": "relevant_results" if sufficient else "low_relevance",
            "semantic_score": semantic_score,
            "keyword_score": keyword_score
        }

    def validate_answer(self, answer, results):
        return validate_answer_grounding("", answer, results).is_valid


def validate_retrieval_sufficiency(query, hits):
    validator = AnswerValidator()
    result = validator.validate_retrieval(hits, query)

    return ValidationResult(
        is_valid=result["sufficient"],
        reason=result["reason"],
        semantic_score=result["semantic_score"],
        keyword_score=result["keyword_score"]
    )


def validate_answer_grounding(topic, answer, hits):
    if not answer or not answer.strip():
        return ValidationResult(False, "empty_answer")

    if not hits:
        return ValidationResult(False, "no_evidence")

    answer_lower = answer.lower()
    evidence = _text_from_hits(hits)

    # Never claim that the chatbot submitted a grievance.
    false_action_patterns = [
        r"\b(your|the)\s+grievance\s+(has been|was)\s+(lodged|registered|submitted|filed)\b",
        r"\b(ticket|complaint)\s+id\s*[:#]?\s*\d+\b",
        r"\bwe have (lodged|registered|submitted|filed)\b",
        r"\b(successfully registered|successfully submitted)\b",
    ]

    for pattern in false_action_patterns:
        if re.search(pattern, answer_lower):
            return ValidationResult(False, "unsupported_action_claim")

    # Any phone number in the response must exist in retrieved evidence.
    phone_numbers = re.findall(
        r"(?<!\w)(?:\+91[\s-]?)?\d[\d\s-]{8,}\d(?!\w)",
        answer
    )

    for number in phone_numbers:
        digits = re.sub(r"\D", "", number)
        evidence_digits = re.sub(r"\D", "", evidence)

        if digits not in evidence_digits:
            return ValidationResult(False, "unsupported_phone_number")
    
    
    # Check that the requested topic is represented in both
    # the answer and retrieved evidence.
    
    topic_tokens = _normalized_tokens(topic)
    answer_tokens = _normalized_tokens(answer)
    evidence_tokens = _normalized_tokens(evidence)

    if topic_tokens:
        if not (topic_tokens & _normalized_tokens(answer)):
            return ValidationResult(
                False, "topic_missing_from_answer"
            )

        if not (topic_tokens & _normalized_tokens(evidence)):
            return ValidationResult(
                False, "topic_missing_from_evidence"
            )


    # Require at least two meaningful answer terms to be
    # supported by the retrieved evidence.
    meaningful_answer_tokens = answer_tokens - {
        "you", "your", "can", "use", "the", "a",
        "an", "to", "for", "of", "in", "on",
        "is", "are", "and", "or", "with", "by",
        "please", "contact", "call", "using"
    }

    supported_tokens = (
        meaningful_answer_tokens & evidence_tokens
    )

    if len(supported_tokens) < 2:
        return ValidationResult(
            False,
            "insufficient_evidence_overlap"
        )
        

    overlap = (
    len(supported_tokens) / len(meaningful_answer_tokens)
    if meaningful_answer_tokens
    else 0.0
    )

    if overlap < 0.25:
        return ValidationResult(
            False,
            "insufficient_evidence_overlap",
            semantic_score=overlap,
            keyword_score=0.0,
        )

    return ValidationResult(True, "grounded")
