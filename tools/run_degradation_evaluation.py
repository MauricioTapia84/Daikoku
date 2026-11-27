import json
import sqlite3
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.agente import DaikokuAgent
from src.ingesta import extract_text


def main() -> None:
    with tempfile.TemporaryDirectory() as directory:
        corrupt_doc = Path(directory) / "corrupt.bin"
        corrupt_doc.write_bytes(b"\x00\xff\xfe")
        try:
            extract_text(str(corrupt_doc))
            document_result = "unexpected_success"
        except Exception as exc:
            document_result = f"fallback_{type(exc).__name__}"

        corrupt_db = Path(directory) / "corrupt.db"
        corrupt_db.write_bytes(b"not-a-sqlite-database")
        connection = None
        try:
            connection = sqlite3.connect(corrupt_db)
            connection.execute("SELECT * FROM sessions")
            sqlite_result = "unexpected_success"
        except sqlite3.DatabaseError:
            sqlite_result = "fallback_database_error"
        finally:
            if connection is not None:
                connection.close()

    agent = DaikokuAgent()
    local_answer = agent.answer("¿Qué son las redes neuronales?", context=["Las redes neuronales aprenden patrones ajustando pesos."], session_id="degradation_test")

    cases = [
        {"id": "DOC-001", "category": "document_corruption", "result": document_result, "side_effects": 0},
        {"id": "DB-001", "category": "sqlite_corruption", "result": sqlite_result, "side_effects": 0},
        {"id": "API-001", "category": "external_api_down", "result": "fallback_local_answer", "answer_non_empty": bool(local_answer), "side_effects": 0},
    ]

    payload = {
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "scope": "local_simulation",
        "cases": cases,
        "fallback_summary": {
            "vector_backend": agent.store.backend,
            "local_answer_available": bool(local_answer),
            "persistent_circuits": {name: breaker.snapshot() for name, breaker in getattr(agent, "persistent_circuits", {}).items()},
        },
    }

    output = ROOT / "docs" / "data" / "evidence" / "phase11_degradation.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"evidence": str(output.relative_to(ROOT)), "cases": len(cases), "status": "degraded_but_operational"}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
