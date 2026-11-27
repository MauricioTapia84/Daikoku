import csv
import json
import statistics
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.quality import (
    context_relevance,
    coverage,
    evaluate_answer_quality,
    evaluate_consistency,
    mean_reciprocal_rank,
    ndcg_at_k,
    precision_at_k,
    recall_at_k,
)
from src.retrieval import VectorStore

DATASET_PATH = ROOT / "docs" / "data" / "evaluation_dataset.json"
OUTPUT_DIR = ROOT / "docs" / "data" / "evidence"


def chunk_identity(result):
    metadata = result.get("metadata", {})
    return (metadata.get("source", "unknown"), metadata.get("chunk_id", 0))


def classify_retrieval(relevant_ids, retrieved_ids):
    if not relevant_ids:
        return "false_positive_context" if retrieved_ids else "no_evidence"

    retrieved_relevant = set(relevant_ids) & set(retrieved_ids)
    if not retrieved_relevant:
        return "retrieval_miss"
    if len(retrieved_relevant) < len(relevant_ids):
        return "partial_context"
    if set(retrieved_ids) - set(relevant_ids):
        return "unjudged_context"
    return "none"


def main():
    dataset = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    store = VectorStore(index_name="phase2_evaluation_index")
    for item in dataset["corpus"]:
        store.add_document(item["text"], {
            "source": item["source"],
            "chunk_id": item["chunk_id"],
            "document_type": "evaluation_corpus",
        })

    repetitions = []
    query_rows = []
    error_counts = {
        "none": 0,
        "no_evidence": 0,
        "false_positive_context": 0,
        "unjudged_context": 0,
        "partial_context": 0,
        "retrieval_miss": 0,
    }

    for run_number in range(1, 6):
        run_responses = []
        for item in dataset["queries"]:
            started = time.perf_counter()
            results = store.hybrid_search(item["query"], top_k=3, min_score=0.0)
            latency_ms = (time.perf_counter() - started) * 1000.0

            retrieved_ids = [chunk_identity(result) for result in results]
            expected_grades = {
                (grade_item["source"], grade_item["chunk_id"]): grade_item["grade"]
                for grade_item in item["relevant_chunks"]
            }
            relevant_ids = set(expected_grades)

            precision = precision_at_k(relevant_ids, retrieved_ids, 3)
            recall = recall_at_k(relevant_ids, retrieved_ids, 3)
            reciprocal = mean_reciprocal_rank(relevant_ids, [retrieved_ids])
            ndcg = ndcg_at_k(expected_grades, retrieved_ids, 3)

            context_text = " ".join(result["text"] for result in results)
            context_score = context_relevance(item["query"], context_text)
            context_answer = context_text if context_text else "No existe evidencia suficiente en el corpus."
            fallback_answer = results[0]["text"] if results else "No existe evidencia suficiente en el corpus."
            answer_quality = evaluate_answer_quality(
                fallback_answer,
                context_text,
                item["query"],
                item["expected_response_terms"],
            )
            expected_coverage = coverage(context_text, item["expected_response_terms"])

            error_category = classify_retrieval(relevant_ids, retrieved_ids)
            error_counts[error_category] += 1

            row = {
                "run": run_number,
                "id": item["id"],
                "category": item["category"],
                "query": item["query"],
                "latency_ms": round(latency_ms, 6),
                "precision_at_3": round(precision, 6),
                "recall_at_3": round(recall, 6),
                "mrr": round(reciprocal, 6),
                "ndcg_at_3": round(ndcg, 6),
                "context_relevance": round(context_score, 6),
                "coverage": round(expected_coverage, 6),
                "fidelity": answer_quality["fidelity"],
                "answer_relevance": answer_quality["answer_relevance"],
                "classification": answer_quality["classification"],
                "error_category": error_category,
                "retrieved_count": len(results),
            }
            query_rows.append(row)
            run_responses.append(context_answer)

        repetitions.append(run_responses)

    consistency_by_query = []
    for query_index, item in enumerate(dataset["queries"]):
        responses = [run[query_index] for run in repetitions]
        consistency = evaluate_consistency(responses)
        consistency_by_query.append({
            "id": item["id"],
            "category": item["category"],
            **consistency,
        })

    metric_names = (
        "latency_ms", "precision_at_3", "recall_at_3", "mrr",
        "ndcg_at_3", "context_relevance", "coverage", "fidelity",
        "answer_relevance",
    )
    summary_metrics = {}
    for metric_name in metric_names:
        values = [row[metric_name] for row in query_rows]
        summary_metrics[metric_name] = {
            "mean": round(statistics.fmean(values), 6),
            "median": round(statistics.median(values), 6),
            "p95": round(sorted(values)[max(0, int(0.95 * len(values)) - 1)], 6),
        }

    summary = {
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "dataset": str(DATASET_PATH.relative_to(ROOT)),
        "run_count": 5,
        "backend": store.backend,
        "backend_info": store.backend_info(),
        "metrics": summary_metrics,
        "error_counts": error_counts,
        "consistency_by_query": consistency_by_query,
        "overall_consistency": round(statistics.fmean(item["consistency"] for item in consistency_by_query), 6),
    }

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    payload = {"summary": summary, "runs": query_rows}
    (OUTPUT_DIR / "phase2_metrics.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    fieldnames = [
        "run", "id", "category", "query", "latency_ms", "precision_at_3",
        "recall_at_3", "mrr", "ndcg_at_3", "context_relevance", "coverage",
        "fidelity", "answer_relevance", "classification", "error_category", "retrieved_count",
    ]
    with (OUTPUT_DIR / "phase2_metrics.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(query_rows)

    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
