import json
import re
import threading
from datetime import UTC, datetime
from pathlib import Path
from typing import Iterable


_SECRET_PATTERNS = (
    re.compile(r"(?i)(google_api_key|api[_ -]?key|token|secret|password)\s*[:=]\s*[^\s,}]+"),
)


def redact_sensitive(value):
    if isinstance(value, dict):
        redacted = {}
        for key, item in value.items():
            key_text = str(key).lower()
            if any(marker in key_text for marker in ("api_key", "apikey", "token", "secret", "password")):
                redacted[str(key)] = "[REDACTED]"
            else:
                redacted[str(key)] = redact_sensitive(item)
        return redacted
    if isinstance(value, list):
        return [redact_sensitive(item) for item in value]
    if isinstance(value, str):
        text = value
        for pattern in _SECRET_PATTERNS:
            text = pattern.sub("[REDACTED]", text)
        return text
    return value


class TraceStore:
    def __init__(self, root: str | Path):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.jsonl_path = self.root / "traces.jsonl"
        self.lock = threading.Lock()

    def append(self, event: str, domain: str, case_study: str, **details):
        payload = {
            "timestamp_utc": datetime.now(UTC).isoformat(),
            "event": str(event),
            "domain": str(domain),
            "case_study": str(case_study),
            "application_version": "daikoku-phase5",
        }
        payload.update(redact_sensitive(details))

        with self.lock:
            with self.jsonl_path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(payload, ensure_ascii=False) + "\n")
        return payload

    def read_all(self) -> list[dict]:
        if not self.jsonl_path.exists():
            return []
        records = []
        with self.jsonl_path.open("r", encoding="utf-8") as handle:
            for line in handle:
                if not line.strip():
                    continue
                try:
                    records.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
        return records

    def get_trace(self, trace_id: str) -> list[dict]:
        return [record for record in self.read_all() if record.get("trace_id") == trace_id]

    def get_session(self, session_id: str) -> list[dict]:
        return [record for record in self.read_all() if record.get("session_id") == session_id]

    def summary(self) -> dict:
        records = self.read_all()
        event_counts = {}
        session_ids = set()
        trace_ids = set()
        for record in records:
            event_name = str(record.get("event", "unknown"))
            event_counts[event_name] = event_counts.get(event_name, 0) + 1
            if record.get("session_id"):
                session_ids.add(str(record["session_id"]))
            if record.get("trace_id"):
                trace_ids.add(str(record["trace_id"]))
        return {
            "record_count": len(records),
            "event_counts": event_counts,
            "session_count": len(session_ids),
            "trace_count": len(trace_ids),
            "jsonl_path": str(self.jsonl_path),
        }

    def operational_status(self) -> dict:
        modules_by_trace = {}
        latest_task = None
        latest_task_trace_id = ""
        if not self.jsonl_path.exists():
            return {"modules": {}, "last_task": latest_task}

        with self.jsonl_path.open("rb") as handle:
            handle.seek(0, 2)
            file_size = handle.tell()
            handle.seek(max(0, file_size - 512 * 1024))
            recent_lines = handle.read().decode("utf-8", errors="replace").splitlines()[-500:]

        for line in recent_lines:
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            event = record.get("event")
            if event == "module_status":
                module = str(record.get("module", "") or "")
                trace_id = str(record.get("trace_id", "") or "")
                if module and trace_id:
                    modules = modules_by_trace.setdefault(trace_id, {})
                    modules[module] = {
                        "status": str(record.get("status", "unknown")),
                        "updated_at": record.get("timestamp_utc", ""),
                        "error_type": record.get("error_type"),
                        "error_hint": record.get("error_hint"),
                    }
            elif event in {"task_progress", "task_completed", "task_failed"}:
                latest_task_trace_id = str(record.get("trace_id", "") or "")
                status = {
                    "task_progress": "in_progress",
                    "task_completed": "completed",
                    "task_failed": "failed",
                }[event]
                latest_task = {
                    "task": str(record.get("task", "") or ""),
                    "status": status,
                    "updated_at": record.get("timestamp_utc", ""),
                }
        return {
            "modules": modules_by_trace.get(latest_task_trace_id, {}),
            "last_task": latest_task,
        }
