import json
import time
from datetime import UTC, datetime
from pathlib import Path


class PersistentCircuitBreaker:
    def __init__(self, root: str | Path, service: str, failure_threshold: int = 3, recovery_seconds: float = 30.0):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.path = self.root / f"circuit_{service}.json"
        self.service = str(service)
        self.failure_threshold = max(1, int(failure_threshold))
        self.recovery_seconds = max(1.0, float(recovery_seconds))
        self.failure_count = 0
        self.open_until = 0.0
        self._load()

    def _load(self) -> None:
        if not self.path.exists():
            return
        try:
            payload = json.loads(self.path.read_text(encoding="utf-8"))
            self.failure_count = int(payload.get("failure_count", 0))
            self.open_until = float(payload.get("open_until", 0.0))
        except (json.JSONDecodeError, OSError, ValueError, TypeError):
            self.failure_count = 0
            self.open_until = 0.0

    def _save(self) -> None:
        payload = {
            "service": self.service,
            "updated_at_utc": datetime.now(UTC).isoformat(),
            "failure_count": self.failure_count,
            "open_until": self.open_until,
            "open": time.monotonic() < self.open_until,
        }
        self.path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    def call(self, operation):
        now = time.monotonic()
        if now < self.open_until:
            return {"ok": False, "value": None, "error_category": "circuit_open", "attempts": 0}
        try:
            value = operation()
            self.failure_count = 0
            self.open_until = 0.0
            self._save()
            return {"ok": True, "value": value, "attempts": 1, "error_category": "none"}
        except Exception as exc:
            self.failure_count += 1
            if self.failure_count >= self.failure_threshold:
                self.open_until = time.monotonic() + self.recovery_seconds
            self._save()
            return {"ok": False, "value": None, "attempts": 1, "error_category": "unknown", "error_type": type(exc).__name__}

    def snapshot(self) -> dict:
        return {
            "service": self.service,
            "failure_count": self.failure_count,
            "open": time.monotonic() < self.open_until,
            "recovery_remaining_seconds": max(0.0, round(self.open_until - time.monotonic(), 3)),
        }
