import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.agente import DaikokuAgent


def main() -> None:
    os.environ["DAIKOKU_LLM_PROVIDER"] = "local"

    agent = DaikokuAgent()
    agent.add_documents([
        "Las redes neuronales son modelos computacionales inspirados en el cerebro humano.",
        "Aprenden patrones ajustando pesos entre conexiones a partir de datos de entrenamiento.",
        "LangGraph separa el flujo del agente en nodos como router, retrieval, memoria y finalizer.",
    ])

    session_id = "demo_ep3"
    agent.delete_session(session_id)

    question = "¿Qué son las redes neuronales y cómo aprende un modelo?"
    answer = agent.answer(question, top_k=3, session_id=session_id)

    history = agent.get_session_history(session_id)
    trace_events = agent.get_persistent_session_events(session_id)
    trace_id = next((event.get("trace_id") for event in reversed(trace_events) if event.get("trace_id")), "")
    trace = agent.get_trace(trace_id) if trace_id else []

    benchmark = agent.benchmark_retrieval([
        "¿Qué son las redes neuronales?",
        "¿Cómo aprende un modelo automático?",
        "¿Qué hace LangGraph?",
        "¿Qué es RAG?",
    ], top_k=3)

    payload = {
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "mode": "local_without_external_llm",
        "provider": "local",
        "session_id": session_id,
        "question": question,
        "answer": answer,
        "history_length": len(history),
        "trace_id": trace_id,
        "trace_event_count": len(trace),
        "trace_events": [event.get("event") for event in trace],
        "benchmark": benchmark,
        "safety": "No se incluyen claves ni datos personales.",
    }

    output_dir = ROOT / "docs" / "data" / "evidence"
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / "demo_ep3.json"
    output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    print(json.dumps({
        "session_id": session_id,
        "trace_id": trace_id,
        "trace_event_count": len(trace),
        "trace_events": payload["trace_events"],
        "evidence": str(output_path.relative_to(ROOT)),
        "answer_preview": answer[:180],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
