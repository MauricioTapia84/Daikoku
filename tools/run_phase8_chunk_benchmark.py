import csv
import json
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.ingesta import chunk_text_with_metadata
from src.retrieval import VectorStore

DATASET_PATH = ROOT / "docs" / "data" / "evaluation_dataset.json"
OUTPUT_DIR = ROOT / "docs" / "data" / "evidence"


def main():
    dataset = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    variants = [(180, 20), (300, 40), (500, 80)]
    rows = []

    for chunk_size, overlap in variants:
        chunks = []
        for corpus_item in dataset["corpus"]:
            source_chunks = chunk_text_with_metadata(
                corpus_item["text"],
                source=corpus_item["source"],
                chunk_size=chunk_size,
                overlap=overlap,
            )
            chunks.extend(source_chunks)

        store = VectorStore(index_name=f"chunk_{chunk_size}_overlap_{overlap}")
        for chunk in chunks:
            store.add_document(chunk["text"], metadata=chunk["metadata"])

        latencies = []
        recalls = []
        precisions = []

        for query_item in dataset["queries"]:
            relevant = {
                (item["source"], item["chunk_id"])
                for item in query_item["relevant_chunks"]
            }
            started = time.perf_counter()
            results = store.hybrid_search(query_item["query"], top_k=3, min_score=0.0)
            latencies.append((time.perf_counter() - started) * 1000.0)

            retrieved = {
                (str(result.get("metadata", {}).get("source", "")), result.get("metadata", {}).get("chunk_id"))
                for result in results
            }
            precision = len(relevant & retrieved) / 3 if results else 0.0
            recall = len(relevant & retrieved) / len(relevant) if relevant else 0.0
            precisions.append(precision)
            recalls.append(recall)

            rows.append({
                "chunk_size": chunk_size,
                "overlap": overlap,
                "query_id": query_item["id"],
                "chunk_count": len(chunks),
                "latency_ms": round(latencies[-1], 6),
                "precision_at_3": round(precision, 6),
                "recall_at_3": round(recall, 6),
            })

    summary = {
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "variants": [],
    }

    for chunk_size, overlap in variants:
        variant_rows = [row for row in rows if row["chunk_size"] == chunk_size and row["overlap"] == overlap]
        summary["variants"].append({
            "chunk_size": chunk_size,
            "overlap": overlap,
            "chunk_count": variant_rows[0]["chunk_count"] if variant_rows else 0,
            "mean_latency_ms": round(sum(row["latency_ms"] for row in variant_rows) / len(variant_rows), 6),
            "precision_at_3": round(sum(row["precision_at_3"] for row in variant_rows) / len(variant_rows), 6),
            "recall_at_3": round(sum(row["recall_at_3"] for row in variant_rows) / len(variant_rows), 6),
        })

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUTPUT_DIR / "phase8_chunk_benchmark.json").write_text(
        json.dumps({"summary": summary, "runs": rows}, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    fieldnames = ["chunk_size", "overlap", "query_id", "chunk_count", "latency_ms", "precision_at_3", "recall_at_3"]
    with (OUTPUT_DIR / "phase8_chunk_benchmark.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
