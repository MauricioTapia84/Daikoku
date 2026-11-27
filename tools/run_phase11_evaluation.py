import csv
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.agente import DaikokuAgent
from src.resilience import CircuitBreaker, ExecutionGuard, retry_with_backoff

OUTPUT_DIR = ROOT / "docs" / "data" / "evidence"


def main():
    agent = DaikokuAgent()
    health = agent.health()

    transient_attempts = {"count": 0}
    def temporary_failure():
        transient_attempts["count"] += 1
        if transient_attempts["count"] < 3:
            raise TimeoutError("temporary timeout")
        return "success"

    retry_result = retry_with_backoff(temporary_failure, max_attempts=3, base_delay_seconds=0.001)

    breaker = CircuitBreaker(failure_threshold=1, recovery_seconds=30.0)
    breaker_result = breaker.call(lambda: (_ for _ in ()).throw(TimeoutError("timeout")))
    breaker_snapshot = breaker.snapshot()

    guard = ExecutionGuard(max_nodes=12, max_retries=3)
    rows = [
        {"control": "retry_with_backoff", "ok": retry_result["ok"], "attempts": retry_result["attempts"], "detail": retry_result["error_category"]},
        {"control": "circuit_breaker", "ok": breaker_result["ok"], "attempts": breaker_result["attempts"], "detail": breaker_result["error_category"]},
        {"control": "max_nodes", "ok": guard.allow_node(11), "attempts": 11, "detail": str(guard.max_nodes)},
        {"control": "max_retries", "ok": guard.allow_retry(2), "attempts": 2, "detail": str(guard.max_retries)},
    ]

    evidence = {
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "health": health,
        "retry_result": retry_result,
        "circuit_breaker": breaker_snapshot,
        "execution_guard": {"max_nodes": 12, "max_retries": 3},
        "controls": rows,
    }

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUTPUT_DIR / "phase11_resilience.json").write_text(
        json.dumps(evidence, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    fieldnames = ["control", "ok", "attempts", "detail"]
    with (OUTPUT_DIR / "phase11_resilience.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(json.dumps(evidence, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
