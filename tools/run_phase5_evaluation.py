import csv
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.agente import DaikokuAgent

OUTPUT_DIR = ROOT / "docs" / "data" / "evidence"


def main():
    agent = DaikokuAgent()
    agent.add_documents([
        "Las redes neuronales aprenden patrones ajustando pesos.",
        "El RAG recupera evidencia antes de generar una respuesta.",
        "La observabilidad registra trazas, latencias y errores.",
    ])

    session_id = "phase5_evidence_session"
    answer = agent.answer("¿Qué son las redes neuronales?", session_id=session_id)

    trace_events = agent.get_persistent_session_events(session_id)
    summary = agent.get_persistent_telemetry_summary()

    trace_ids = sorted({str(event.get("trace_id")) for event in trace_events if event.get("trace_id")})
    trace_complete = {}
    for trace_id in trace_ids:
        events = agent.get_trace(trace_id)
        event_names = [event.get("event") for event in events]
        trace_complete[trace_id] = {
            "record_count": len(events),
            "has_node_latency": "node_latency" in event_names,
            "has_finalizer": "finalizer_output" in event_names,
            "event_names": event_names,
        }

    redacted_count = sum(
        "[REDACTED]" in json.dumps(event, ensure_ascii=False)
        for event in trace_events
    )

    evidence = {
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "session_id": session_id,
        "answer_length": len(answer),
        "session_event_count": len(trace_events),
        "trace_count": len(trace_ids),
        "trace_complete": trace_complete,
        "telemetry_summary": summary,
        "redacted_count": redacted_count,
    }

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUTPUT_DIR / "phase5_telemetry.json").write_text(
        json.dumps(evidence, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    rows = []
    for trace_id, trace in trace_complete.items():
        rows.append({
            "trace_id": trace_id,
            "record_count": trace["record_count"],
            "has_node_latency": trace["has_node_latency"],
            "has_finalizer": trace["has_finalizer"],
            "event_names": " | ".join(trace["event_names"]),
        })

    fieldnames = ["trace_id", "record_count", "has_node_latency", "has_finalizer", "event_names"]
    with (OUTPUT_DIR / "phase5_telemetry.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(json.dumps(evidence, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
