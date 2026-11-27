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
    session_id = "phase9_evidence_session"
    agent.delete_session(session_id)
    agent.add_documents(["Las redes neuronales aprenden patrones ajustando pesos."])
    agent.answer("¿Qué son las redes neuronales?", session_id=session_id)

    sessions = agent.list_sessions()
    checkpoints = agent.get_checkpoints(session_id)
    exported = agent.export_session(session_id)

    evidence = {
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "session_id": session_id,
        "session_count": len(sessions),
        "checkpoint_count": len(checkpoints),
        "exported_history_count": len(exported.get("history", [])),
        "has_memory_summary": bool(exported.get("memory_summary")),
        "expires_at": exported.get("expires_at", ""),
        "created_at": exported.get("created_at", ""),
        "updated_at": exported.get("updated_at", ""),
    }

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUTPUT_DIR / "phase9_memory.json").write_text(
        json.dumps(evidence, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    fieldnames = [
        "session_id", "session_count", "checkpoint_count", "exported_history_count",
        "has_memory_summary", "expires_at", "created_at", "updated_at",
    ]
    with (OUTPUT_DIR / "phase9_memory.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerow(evidence)

    print(json.dumps(evidence, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
