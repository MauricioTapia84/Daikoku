import csv
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.generacion import generate_answer_with_citations
from src.quality import coverage, evaluate_claim_support, is_evasive_answer

DATASET_PATH = ROOT / "docs" / "data" / "evaluation_dataset.json"
OUTPUT_DIR = ROOT / "docs" / "data" / "evidence"


def main():
    dataset = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    rows = []

    for item in dataset["queries"]:
        relevant_sources = item["relevant_chunks"]
        context_items = []
        source_items = []

        for chunk in relevant_sources:
            corpus_item = next(
                (entry for entry in dataset["corpus"] if entry["source"] == chunk["source"] and entry["chunk_id"] == chunk["chunk_id"]),
                None,
            )
            if corpus_item:
                context_items.append(corpus_item["text"])
                source_items.append({"source": corpus_item["source"], "chunk_id": corpus_item["chunk_id"]})

        fallback_answer = generate_answer_with_citations(
            item["query"],
            context_items,
            sources=source_items,
        )
        claim_support = evaluate_claim_support(fallback_answer, context_items)

        row = {
            "id": item["id"],
            "category": item["category"],
            "query": item["query"],
            "classification": claim_support["classification"],
            "supported_ratio": claim_support["supported_ratio"],
            "coverage": coverage(fallback_answer, item["expected_response_terms"]),
            "evasive": is_evasive_answer(fallback_answer),
            "citations_count": fallback_answer.count("[Fuente "),
            "answer_length": len(fallback_answer),
        }
        rows.append(row)

    summary = {
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "query_count": len(rows),
        "coverage_mean": round(sum(row["coverage"] for row in rows) / len(rows), 6) if rows else 0.0,
        "supported_ratio_mean": round(sum(row["supported_ratio"] for row in rows) / len(rows), 6) if rows else 0.0,
        "evasive_count": sum(row["evasive"] for row in rows),
        "citations_total": sum(row["citations_count"] for row in rows),
        "classification_counts": {
            label: sum(row["classification"] == label for row in rows)
            for label in sorted(set(row["classification"] for row in rows))
        },
    }

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    payload = {"summary": summary, "queries": rows}
    (OUTPUT_DIR / "phase3_generation.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    fieldnames = [
        "id", "category", "query", "classification", "supported_ratio",
        "coverage", "evasive", "citations_count", "answer_length",
    ]
    with (OUTPUT_DIR / "phase3_generation.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
