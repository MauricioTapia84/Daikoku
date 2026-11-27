import csv
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.anomaly import (
    detect_consistency_anomalies,
    detect_consistency_repetition_anomalies,
    detect_context_anomalies,
    detect_external_tool_anomalies,
    detect_latency_anomalies,
    detect_retrieval_anomalies,
    detect_trace_anomalies,
    rank_anomalies,
)

EVIDENCE_DIR = ROOT / "docs" / "data" / "evidence"


def read_json(name):
    path = EVIDENCE_DIR / name
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}


def main():
    phase1 = read_json("phase1_baseline.json")
    phase2 = read_json("phase2_metrics.json")
    phase4 = read_json("phase4_performance.json")
    phase5 = read_json("phase5_telemetry.json")

    quality_summary = phase2.get("summary", {})
    performance_summary = phase4.get("summary", {})

    findings = []
    findings += detect_retrieval_anomalies(quality_summary.get("error_counts", {}))
    findings += detect_latency_anomalies(performance_summary)
    findings += detect_consistency_anomalies(quality_summary.get("consistency_by_query", []))
    findings += detect_trace_anomalies(phase5.get("telemetry_summary", {}))
    findings += detect_context_anomalies([
        {"context_chars": row.get("context_length", row.get("answer_length", 0))}
        for row in phase4.get("executions", [])
    ])
    findings += detect_consistency_repetition_anomalies([
        {"answer": row.get("answer", "")}
        for row in phase4.get("executions", [])
    ])
    findings += detect_external_tool_anomalies([
        {"external_context_count": row.get("external_context_count", 0), "external_relevance_score": row.get("external_relevance_score", 1.0), "tool_error": row.get("tool_error", False), "tool_name": row.get("tool_name", "")}
        for row in phase4.get("executions", [])
    ])

    ranked = rank_anomalies(findings)

    before_metrics = phase1.get("summary", {}).get("metrics", {})
    after_metrics = quality_summary.get("metrics", {})
    before_after = {
        "precision_at_3": {
            "before": before_metrics.get("precision_at_3", {}).get("mean", 0),
            "after": after_metrics.get("precision_at_3", {}).get("mean", 0),
        },
        "recall_at_3": {
            "before": before_metrics.get("recall_at_3", {}).get("mean", 0),
            "after": after_metrics.get("recall_at_3", {}).get("mean", 0),
        },
        "mrr": {
            "before": before_metrics.get("mrr", {}).get("mean", 0),
            "after": after_metrics.get("mrr", {}).get("mean", 0),
        },
        "ndcg_at_3": {
            "before": before_metrics.get("ndcg_at_3", {}).get("mean", 0),
            "after": after_metrics.get("ndcg_at_3", {}).get("mean", 0),
        },
    }

    summary = {
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "finding_count": len(ranked),
        "critical_count": sum(item["severity"] == "critical" for item in ranked),
        "high_count": sum(item["severity"] == "high" for item in ranked),
        "medium_count": sum(item["severity"] == "medium" for item in ranked),
        "low_count": sum(item["severity"] == "low" for item in ranked),
        "source_evidence": [
            "docs/data/evidence/phase2_metrics.json",
            "docs/data/evidence/phase4_performance.json",
            "docs/data/evidence/phase5_telemetry.json",
        ],
        "before_after_metrics": before_after,
        "before_after": before_after,
    }

    payload = {"summary": summary, "findings": ranked}
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    (EVIDENCE_DIR / "phase7_anomalies.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    fieldnames = ["severity", "category", "anomaly", "count", "value_ms", "node", "affected_queries", "recommendation"]
    with (EVIDENCE_DIR / "phase7_anomalies.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(ranked)

    print(json.dumps(payload, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
