import csv
import json
import os
import sys
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.agente import DaikokuAgent
from src.ingesta import extract_text
from src.performance import snapshot_gpu_resources, snapshot_process_resources, summarize_latency, throughput_per_second
from src.retrieval import VectorStore

DATASET_PATH = ROOT / "docs" / "data" / "evaluation_dataset.json"
OUTPUT_DIR = ROOT / "docs" / "data" / "evidence"


def main():
    dataset = json.loads(DATASET_PATH.read_text(encoding="utf-8"))

    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as handle:
        handle.write(" ".join(item["text"] for item in dataset["corpus"][:3]))
        ingestion_path = handle.name

    ingestion_latencies = []
    try:
        for _ in range(5):
            started = time.perf_counter()
            extract_text(ingestion_path)
            ingestion_latencies.append((time.perf_counter() - started) * 1000.0)
    finally:
        os.unlink(ingestion_path)

    store = VectorStore(index_name="phase4_evaluation_index")
    for item in dataset["corpus"]:
        store.add_document(item["text"], {
            "source": item["source"],
            "chunk_id": item["chunk_id"],
            "document_type": "evaluation_corpus",
        })

    index_latencies = []
    retrieval_latencies = []
    end_to_end_latencies = []
    rows = []

    agent = DaikokuAgent()
    agent.store = store
    session_prefix = f"phase4_{uuid4().hex[:8]}"

    started_suite = time.perf_counter()
    for run_number in range(1, 6):
        for item in dataset["queries"][:8]:
            retrieval_started = time.perf_counter()
            results = store.search(item["query"], top_k=3, min_score=0.0)
            retrieval_ms = (time.perf_counter() - retrieval_started) * 1000.0
            retrieval_latencies.append(retrieval_ms)

            end_started = time.perf_counter()
            answer = agent.answer(
                item["query"],
                context=[result["text"] for result in results],
                session_id=f"{session_prefix}_{run_number}",
            )
            end_ms = (time.perf_counter() - end_started) * 1000.0
            end_to_end_latencies.append(end_ms)

            rows.append({
                "run": run_number,
                "id": item["id"],
                "retrieval_latency_ms": round(retrieval_ms, 6),
                "end_to_end_latency_ms": round(end_ms, 6),
                "retrieved_count": len(results),
                "answer_length": len(answer),
            })

    elapsed_suite = time.perf_counter() - started_suite

    index_started = time.perf_counter()
    temporary_store = VectorStore(index_name="phase4_index_timing")
    for item in dataset["corpus"]:
        temporary_store.add_document(item["text"], {"source": item["source"], "chunk_id": item["chunk_id"]})
    index_latencies.append((time.perf_counter() - index_started) * 1000.0)

    node_samples = {}
    for event in agent.observability.get("events", []):
        if event.get("event") == "node_latency":
            node = event["node"]
            node_samples.setdefault(node, []).append(float(event.get("duration_ms", 0.0)))

    for node in list(node_samples):
        if not node_samples[node]:
            node_samples[node] = [0.0]

    resource_start = snapshot_process_resources()
    resource_end = snapshot_process_resources()

    gpu_resource_start = snapshot_gpu_resources()
    gpu_resource_end = snapshot_gpu_resources()

    node_summary = {
        node: summarize_latency(samples)
        for node, samples in node_samples.items()
        if samples
    }

    summary = {
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "backend": store.backend,
        "query_count": len(dataset["queries"][:8]),
        "execution_count": len(rows),
        "throughput_queries_per_second": throughput_per_second(len(rows), elapsed_suite),
        "elapsed_suite_seconds": round(elapsed_suite, 6),
        "ingestion_latency": summarize_latency(ingestion_latencies),
        "index_latency": summarize_latency(index_latencies),
        "retrieval_latency": summarize_latency(retrieval_latencies),
        "end_to_end_latency": summarize_latency(end_to_end_latencies),
        "node_latency_available": bool(node_summary),
        "node_latency": node_summary,
        "process_resources_start": resource_start,
        "process_resources_end": resource_end,
        "gpu_resources": snapshot_gpu_resources(),
    }

    payload = {"summary": summary, "executions": rows}
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUTPUT_DIR / "phase4_performance.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    fieldnames = [
        "run", "id", "retrieval_latency_ms", "end_to_end_latency_ms",
        "retrieved_count", "answer_length",
    ]
    with (OUTPUT_DIR / "phase4_performance.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
