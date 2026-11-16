
import json
import re

from config import SYNONYMS_PATH


class QueryPreprocessor:
    def __init__(self):
        try:
            with open(SYNONYMS_PATH, encoding="utf-8") as file:
                self.synonyms = json.load(file)
        except (FileNotFoundError, json.JSONDecodeError):
            self.synonyms = {}

    def normalize(self, question):
        question = question.lower().strip()
        question = re.sub(r"\s+", " ", question)

        # Correct common GCC grievance spelling variations
        question = re.sub(r"\bpot\s+hole(s?)\b", r"pothole\1", question)
        question = re.sub(r"\broad\s+side\b", "roadside", question)

        question = re.sub(r"[^\w\s]", " ", question)
        return re.sub(r"\s+", " ", question).strip()

    def expand(self, question):
        normalized = self.normalize(question)
        additions = []

        for term, alternatives in self.synonyms.items():
            if term.lower() in normalized:
                if isinstance(alternatives, list):
                    additions.extend(alternatives)
                else:
                    additions.append(str(alternatives))

        # GCC terminology helps retrieval without changing user intent.
        additions.extend([
            "Greater Chennai Corporation",
            "Public Grievance Redressal",
            "GCC PGR"
        ])

        return " ".join([normalized, *additions])

    def process(self, question):
        normalized = self.normalize(question)
        return {
            "original": question,
            "normalized": normalized,
            "expanded": self.expand(normalized)
        }


def preprocess_query(question):
    """Return expanded query text."""
    return QueryPreprocessor().expand(question)

