
import csv
import json
import sys
from pathlib import Path
from collections import defaultdict

BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_DIR = BACKEND_DIR.parent

sys.path.insert(0, str(BACKEND_DIR))

from retriever import Retriever

BENCHMARK_FILE = (
    BACKEND_DIR / "evaluation" / "retrieval_benchmark.json"
)

RESULTS_FILE = BACKEND_DIR / "evaluation" / "retrieval_results.csv"
SUMMARY_FILE = BACKEND_DIR / "evaluation" / "benchmark_summary.csv"

TOP_K = 5


def normalize_id(value):
    if isinstance(value, dict):
        faq = value.get("faq", value)
        return faq.get("faq_id")
    return value


def get_result_ids(results):
    ids = []

    for item in results:
        faq_id = normalize_id(item)

        if faq_id:
            ids.append(str(faq_id))

    return ids


def reciprocal_rank(expected_ids, retrieved_ids):
    for rank, faq_id in enumerate(retrieved_ids, start=1):
        if faq_id in expected_ids:
            return 1.0 / rank

    return 0.0


def load_benchmark():
    with open(BENCHMARK_FILE, "r", encoding="utf-8") as file:
        return json.load(file)


def retrieve(retriever, query):
    results = retriever.search(query, top_k=TOP_K)
    return results or []


def evaluate():
    benchmark = load_benchmark()

    retriever = Retriever()
    retriever.load_faqs()
    retriever.load_bm25()

    cases = []

    for case in benchmark.get("answerable_cases", []):
        cases.append(("answerable", case))

    for case in benchmark.get("unanswerable_cases", []):
        cases.append(("unanswerable", case))

    for case in benchmark.get("ambiguous_cases", []):
        cases.append(("ambiguous", case))

    rows = []
    category_stats = defaultdict(
        lambda: {
            "total": 0,
            "correct_at_1": 0,
            "correct_at_3": 0,
            "correct_at_5": 0,
            "mrr_sum": 0.0,
        }
    )

    answerable_total = 0
    answerable_correct_1 = 0
    answerable_correct_3 = 0
    answerable_correct_5 = 0
    mrr_sum = 0.0

    unanswerable_total = 0
    unanswerable_rejected = 0

    ambiguous_total = 0
    ambiguous_retrieved_multiple = 0

    print(f"Total test cases: {len(cases)}")
    print("Running retrieval benchmark...")

    for index, (case_type, case) in enumerate(cases, start=1):
        query = case.get("query", "")
        expected_ids = set(
            str(value)
            for value in case.get("expected_faq_ids", [])
        )

        retrieved = retrieve(retriever, query)
        retrieved_ids = get_result_ids(retrieved)

        hit1 = bool(expected_ids & set(retrieved_ids[:1]))
        hit3 = bool(expected_ids & set(retrieved_ids[:3]))
        hit5 = bool(expected_ids & set(retrieved_ids[:5]))

        rr = reciprocal_rank(expected_ids, retrieved_ids)

        category = case.get("category", "Unknown")

        stats = category_stats[category]
        stats["total"] += 1

        if case_type == "answerable":
            answerable_total += 1
            mrr_sum += rr

            if hit1:
                answerable_correct_1 += 1
            if hit3:
                answerable_correct_3 += 1
            if hit5:
                answerable_correct_5 += 1

            stats["mrr_sum"] += rr
            stats["correct_at_1"] += int(hit1)
            stats["correct_at_3"] += int(hit3)
            stats["correct_at_5"] += int(hit5)

        elif case_type == "unanswerable":
            unanswerable_total += 1

            # Retrieval-only indicator:
            # empty results are treated as rejection.
            if not retrieved_ids:
                unanswerable_rejected += 1

        elif case_type == "ambiguous":
            ambiguous_total += 1

            if len(set(retrieved_ids)) >= 2:
                ambiguous_retrieved_multiple += 1

        rows.append({
            "test_id": case.get("test_id", ""),
            "case_type": case_type,
            "query": query,
            "expected_faq_ids": "|".join(sorted(expected_ids)),
            "retrieved_faq_ids": "|".join(retrieved_ids),
            "hit_at_1": int(hit1),
            "hit_at_3": int(hit3),
            "hit_at_5": int(hit5),
            "reciprocal_rank": round(rr, 4),
            "category": category,
            "query_type": case.get("query_type", ""),
        })

        if index % 50 == 0:
            print(f"Processed {index}/{len(cases)}")

    RESULTS_FILE.parent.mkdir(parents=True, exist_ok=True)

    with open(RESULTS_FILE, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)

    summary = [
        {
            "metric": "Answerable Recall@1",
            "value": answerable_correct_1 / answerable_total
            if answerable_total else 0,
        },
        {
            "metric": "Answerable Recall@3",
            "value": answerable_correct_3 / answerable_total
            if answerable_total else 0,
        },
        {
            "metric": "Answerable Recall@5",
            "value": answerable_correct_5 / answerable_total
            if answerable_total else 0,
        },
        {
            "metric": "Answerable MRR",
            "value": mrr_sum / answerable_total
            if answerable_total else 0,
        },
        {
            "metric": "Unanswerable empty-retrieval rate",
            "value": unanswerable_rejected / unanswerable_total
            if unanswerable_total else 0,
        },
        {
            "metric": "Ambiguous multiple-result rate",
            "value": ambiguous_retrieved_multiple / ambiguous_total
            if ambiguous_total else 0,
        },
    ]

    with open(SUMMARY_FILE, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=["metric", "value"])
        writer.writeheader()
        writer.writerows(summary)

    print("\n========== BENCHMARK SUMMARY ==========")

    for item in summary:
        print(
            f"{item['metric']}: "
            f"{item['value']:.4f} "
            f"({item['value'] * 100:.2f}%)"
        )

    print("\nCategory-wise results:")

    for category, stats in sorted(category_stats.items()):
        total = stats["total"]

        print(
            f"{category}: "
            f"R@1={stats['correct_at_1'] / total:.3f}, "
            f"R@3={stats['correct_at_3'] / total:.3f}, "
            f"R@5={stats['correct_at_5'] / total:.3f}"
        )

    print(f"\nDetailed results: {RESULTS_FILE}")
    print(f"Summary: {SUMMARY_FILE}")


if __name__ == "__main__":
    evaluate()

