import csv
import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.generacion import generate_answer_detailed, get_llm_provider_status
from src.quality import coverage, evaluate_claim_support, is_evasive_answer

DATASET_PATH = ROOT / "docs" / "data" / "evaluation_dataset.json"
OUTPUT_DIR = ROOT / "docs" / "data" / "evidence"


def main() -> None:
    dataset = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    rows = []

    original_provider = os.getenv("DAIKOKU_LLM_PROVIDER")
    original_gemini = os.getenv("GOOGLE_API_KEY")

    for provider in ("local", "gemini"):
        os.environ["DAIKOKU_LLM_PROVIDER"] = provider

        for item in dataset["queries"]:
            context_items = []
            for chunk in item["relevant_chunks"]:
                corpus_item = next(
                    (
                        entry for entry in dataset["corpus"]
                        if entry["source"] == chunk["source"] and entry["chunk_id"] == chunk["chunk_id"]
                    ),
                    None,
                )
                if corpus_item:
                    context_items.append(corpus_item["text"])

            detail = generate_answer_detailed(item["query"], context_items)
            support = evaluate_claim_support(detail["answer"], context_items)
            row = {
                "provider_requested": provider,
                "provider_status": detail["provider_status"],
                "id": item["id"],
                "category": item["category"],
                "query": item["query"],
                "latency_ms": detail["latency_ms"],
                "prompt_chars": detail["prompt_chars"],
                "response_chars": detail["response_chars"],
                "estimated_cost_usd": detail["estimated_cost_usd"],
                "cost_configured": detail["cost_configured"],
                "coverage": coverage(detail["answer"], item["expected_response_terms"]),
                "supported_ratio": support["supported_ratio"],
                "classification": support["classification"],
                "evasive": is_evasive_answer(detail["answer"]),
                "answer_preview": detail["answer"][:240],
            }
            rows.append(row)

    if original_provider is None:
        os.environ.pop("DAIKOKU_LLM_PROVIDER", None)
    else:
        os.environ["DAIKOKU_LLM_PROVIDER"] = original_provider

    if original_gemini is not None:
        os.environ["GOOGLE_API_KEY"] = original_gemini

    provider_status = get_llm_provider_status()
    gemini_configured = bool(provider_status["gemini_configured"] and provider_status["gemini_sdk_available"])
    gemini_successes = sum(
        row["provider_requested"] == "gemini"
        and "Según la evidencia" not in row["answer_preview"]
        and "No tengo evidencia suficiente" not in row["answer_preview"]
        for row in rows
    )
    gemini_real_result = "available" if gemini_successes > 0 else "pending_quota_or_access"

    summary = {
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "gemini_configured": gemini_configured,
        "gemini_successful_comparisons": gemini_successes,
        "gemini_available": gemini_real_result == "available",
        "gemini_real_result": gemini_real_result,
        "limitation": "403/429 o facturación no habilitada impiden declarar calidad real de Gemini.",
        "row_count": len(rows),
    }

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    payload = {"summary": summary, "comparisons": rows}
    (OUTPUT_DIR / "phase3_provider_comparison.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    fieldnames = [
        "provider_requested", "provider_status", "id", "category", "query", "latency_ms",
        "prompt_chars", "response_chars", "estimated_cost_usd", "cost_configured",
        "coverage", "supported_ratio", "classification", "evasive", "answer_preview",
    ]
    with (OUTPUT_DIR / "phase3_provider_comparison.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
