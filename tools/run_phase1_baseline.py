import json
import statistics
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.retrieval import VectorStore

DATASET_PATH = ROOT / "docs" / "data" / "evaluation_dataset.json"
OUTPUT_DIR = ROOT / "docs" / "data" / "evidence"


def dcg(relevances):
    import math

    return sum((2 ** grade - 1) / math.log2(rank + 2) for rank, grade in enumerate(relevances))


def ndcg_at_k(relevances, k):
    retrieved = relevances[:k]
    ideal = sorted(relevances, reverse=True)[:k]
    if not ideal or dcg(ideal) == 0:
        return 0.0
    return dcg(retrieved) / dcg(ideal)


def precision_at_k(relevant_ids, retrieved_ids, k):
    top = retrieved_ids[:k]
    if not top:
        return 0.0
    return sum(chunk_id in relevant_ids for chunk_id in top) / k


def recall_at_k(relevant_ids, retrieved_ids, k):
    if not relevant_ids:
        return 0.0
    top = set(retrieved_ids[:k])
    return len(top & set(relevant_ids)) / len(relevant_ids)


def reciprocal_rank(relevant_ids, retrieved_ids):
    for rank, chunk_id in enumerate(retrieved_ids, start=1):
        if chunk_id in relevant_ids:
            return 1.0 / rank
    return 0.0


def chunk_identity(result):
    metadata = result.get("metadata", {})
    return (metadata.get("source"), metadata.get("chunk_id"))


def main():
    dataset = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    corpus = dataset["corpus"]

    metadata_by_text = {
        item["text"]: {
            "source": item["source"],
            "chunk_id": item["chunk_id"],
            "document_type": "evaluation_corpus",
        }
        for item in corpus
    }

    store = VectorStore(index_name="phase1_evaluation_index")
    for text in corpus:
        store.add_document(text["text"], metadata_by_text[text["text"]])

    runs = []
    run_count = 5
    for run_number in range(1, run_count + 1):
        query_results = []
        for query_item in dataset["queries"]:
            started = time.perf_counter()
            results = store.search(query_item["query"], top_k=3, min_score=0.0)
            latency_ms = (time.perf_counter() - started) * 1000.0

            retrieved_ids = [chunk_identity(item) for item in results]
            relevant_map = {
                (item["source"], item["chunk_id"]): item["grade"]
                for item in query_item["relevant_chunks"]
            }
            relevant_ids = set(relevant_map)

            grades = [relevant_map.get(identity, 0) for identity in retrieved_ids]

            query_results.append({
                "id": query_item["id"],
                "category": query_item["category"],
                "query": query_item["query"],
                "latency_ms": round(latency_ms, 3),
                "retrieved": [
                    {
                        "source": identity[0],
                        "chunk_id": identity[1],
                        "score": round(item["score"], 6),
                        "grade": relevant_map.get(identity, 0),
                    }
                    for identity, item in zip(retrieved_ids, results)
                ],
                "precision_at_3": round(precision_at_k(relevant_ids, retrieved_ids, 3), 6),
                "recall_at_3": round(recall_at_k(relevant_ids, retrieved_ids, 3), 6),
                "mrr": round(reciprocal_rank(relevant_ids, retrieved_ids), 6),
                "ndcg_at_3": round(ndcg_at_k(grades, 3), 6),
            })

        latencies = [item["latency_ms"] for item in query_results]
        runs.append({
            "run": run_number,
            "latency_ms_mean": round(statistics.fmean(latencies), 3),
            "latency_ms_median": round(statistics.median(latencies), 3),
            "latency_ms_p95": round(sorted(latencies)[max(0, int(0.95 * len(latencies)) - 1)], 3),
            "queries": query_results,
        })

    per_metric = {
        metric: [
            item[metric]
            for run in runs
            for item in run["queries"]
        ]
        for metric in ("precision_at_3", "recall_at_3", "mrr", "ndcg_at_3")
    }

    summary = {
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "dataset": str(DATASET_PATH.relative_to(ROOT)),
        "run_count": run_count,
        "backend": store.backend,
        "backend_info": store.backend_info(),
        "metrics": {
            metric: {
                "mean": round(statistics.fmean(values), 6),
                "median": round(statistics.median(values), 6),
                "p95": round(sorted(values)[max(0, int(0.95 * len(values)) - 1)], 6),
            }
            for metric, values in per_metric.items()
        },
        "latency_ms": {
            "mean": round(statistics.fmean([run["latency_ms_mean"] for run in runs]), 3),
            "median": round(statistics.median([run["latency_ms_median"] for run in runs]), 3),
            "p95": round(sorted([run["latency_ms_p95"] for run in runs])[max(0, int(0.95 * run_count) - 1)], 3),
        },
    }

    payload = {"summary": summary, "runs": runs}
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    json_path = OUTPUT_DIR / "phase1_baseline.json"
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    csv_path = OUTPUT_DIR / "phase1_baseline.csv"
    header = ["run", "id", "category", "query", "latency_ms", "precision_at_3", "recall_at_3", "mrr", "ndcg_at_3"]
    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        import csv

        writer = csv.DictWriter(handle, fieldnames=header, extrasaction="ignore")
        writer.writeheader()
        for run in runs:
            for item in run["queries"]:
                writer.writerow({"run": run["run"], **item})

    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
