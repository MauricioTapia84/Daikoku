import json
import os
from datetime import UTC, datetime
from pathlib import Path


class LocalSpanExporter:
    """Alternativa local ligera a OpenTelemetry sin dependencia externa ni red obligatoria."""

    def __init__(self, root: str | Path):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.path = self.root / "spans.jsonl"

    def export(self, trace_id: str, span_id: str, parent_span_id: str, name: str, duration_ms: float, session_id: str) -> dict:
        payload = {
            "timestamp_utc": datetime.now(UTC).isoformat(),
            "schema": "local_opentelemetry_like_v1",
            "trace_id": str(trace_id or ""),
            "span_id": str(span_id or ""),
            "parent_span_id": str(parent_span_id or ""),
            "name": str(name or ""),
            "duration_ms": round(float(duration_ms), 6),
            "session_id": str(session_id or "default"),
            "attributes": {
                "service.name": "daikoku",
                "exporter": "jsonl_local",
                "enabled": os.getenv("DAIKOKU_LOCAL_OTEL", "false").lower() in {"1", "true", "yes"},
            },
        }
        if payload["attributes"]["enabled"]:
            with self.path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(payload, ensure_ascii=False) + "\n")
        return payload
