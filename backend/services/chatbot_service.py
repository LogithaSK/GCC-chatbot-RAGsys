
from retriever import Retriever
from llm import LLM

from services.context_resolver import ContextResolver
from services.query_preprocessor import QueryPreprocessor
from services.answer_validator import (
    AnswerValidator,
    validate_retrieval_sufficiency,
    validate_answer_grounding,
)


FALLBACK_MESSAGE = (
    "I'm sorry, but I couldn't find verified information "
    "regarding your query in the available GCC knowledge base. "
    "For GCC grievance assistance, you may call 1913."
)


class ChatbotService:

    def __init__(self):
        self.retriever = Retriever()
        self.llm = LLM()
        self.context_resolver = ContextResolver()
        self.preprocessor = QueryPreprocessor()
        self.validator = AnswerValidator()

    def process_message(self, question, history):
        resolved_question = self.context_resolver.resolve(
            question, history
        )

        processed = self.preprocessor.process(resolved_question)

        results = self.retriever.search(
            processed["expanded"]
        )

        retrieval_validation = validate_retrieval_sufficiency(
            resolved_question, results
        )

        if not retrieval_validation.is_valid:
            return {
                "answer": FALLBACK_MESSAGE,
                "status": "unanswered",
                "resolved_question": resolved_question,
                "results": results,
                "reason": retrieval_validation.reason
            }

        answer = self.llm.generate_answer(
            resolved_question, results
        )

        grounding = validate_answer_grounding(
            resolved_question, answer, results
        )

        if not grounding.is_valid:
            return {
                "answer": FALLBACK_MESSAGE,
                "status": "unanswered",
                "resolved_question": resolved_question,
                "results": results,
                "reason": grounding.reason
            }

        return {
            "answer": answer,
            "status": "answered",
            "resolved_question": resolved_question,
            "results": results,
            "reason": "verified_retrieval"
        }
