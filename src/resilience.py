from datetime import UTC, datetime
import time


TRANSIENT_STATUS_CODES = {408, 429, 500, 502, 503, 504}


def classify_error(error) -> str:
    if isinstance(error, (TimeoutError, ConnectionError)):
        return "transient"

    status = getattr(error, "status_code", None)
    if status is None:
        response = getattr(error, "response", None)
        status = getattr(response, "status_code", None)
    text = str(error or "").lower()

    if status in TRANSIENT_STATUS_CODES or "429" in text or "timeout" in text or "connection" in text:
        return "transient"
    if "permission" in text or "401" in text or "403" in text:
        return "permanent"
    return "unknown"


def retry_with_backoff(operation, max_attempts: int = 3, base_delay_seconds: float = 0.25):
    attempts = max(1, int(max_attempts))
    last_error = None
    for attempt in range(1, attempts + 1):
        try:
            return {
                "ok": True,
                "value": operation(),
                "attempts": attempt,
                "error_category": "none",
            }
        except Exception as exc:
            last_error = exc
            category = classify_error(exc)
            if category == "permanent" or attempt >= attempts:
                break
            delay = base_delay_seconds * (2 ** (attempt - 1))
            time.sleep(delay)

    return {
        "ok": False,
        "value": None,
        "attempts": attempts,
        "error_category": classify_error(last_error),
        "error_type": type(last_error).__name__ if last_error else "UnknownError",
    }


class CircuitBreaker:
    def __init__(self, failure_threshold: int = 3, recovery_seconds: float = 30.0):
        self.failure_threshold = max(1, int(failure_threshold))
        self.recovery_seconds = max(1.0, float(recovery_seconds))
        self.failure_count = 0
        self.open_until = 0.0

    def call(self, operation):
        now = time.monotonic()
        if now < self.open_until:
            return {
                "ok": False,
                "value": None,
                "attempts": 0,
                "error_category": "circuit_open",
                "error_type": "CircuitBreakerOpen",
            }

        if now >= self.open_until:
            self.open_until = 0.0

        result = retry_with_backoff(operation)
        if result["ok"]:
            self.failure_count = 0
            return result

        if result["error_category"] != "permanent":
            self.failure_count += 1
            if self.failure_count >= self.failure_threshold:
                self.open_until = time.monotonic() + self.recovery_seconds
        return result

    def snapshot(self) -> dict:
        return {
            "failure_count": self.failure_count,
            "open": time.monotonic() < self.open_until,
            "recovery_remaining_seconds": max(0.0, round(self.open_until - time.monotonic(), 3)),
        }


class ExecutionGuard:
    def __init__(self, max_nodes: int = 12, max_retries: int = 3):
        self.max_nodes = max(1, int(max_nodes))
        self.max_retries = max(0, int(max_retries))

    def allow_node(self, current_nodes: int) -> bool:
        return current_nodes < self.max_nodes

    def allow_retry(self, current_retries: int) -> bool:
        return current_retries < self.max_retries


class ExecutionBudget:
    def __init__(self, max_prompt_chars: int = 12000, max_context_chunks: int = 20, max_response_chars: int = 4000):
        self.max_prompt_chars = max(256, int(max_prompt_chars))
        self.max_context_chunks = max(1, int(max_context_chunks))
        self.max_response_chars = max(128, int(max_response_chars))

    def evaluate(self, prompt_chars: int = 0, context_chunks: int = 0, response_chars: int = 0) -> dict:
        exceeded = {
            "prompt": int(prompt_chars) > self.max_prompt_chars,
            "context": int(context_chunks) > self.max_context_chunks,
            "response": int(response_chars) > self.max_response_chars,
        }
        return {
            "allowed": not any(exceeded.values()),
            "exceeded": exceeded,
            "limits": {
                "prompt_chars": self.max_prompt_chars,
                "context_chunks": self.max_context_chunks,
                "response_chars": self.max_response_chars,
            },
        }


def health_snapshot(
    vector_backend: str,
    mistral_configured: bool,
    ollama_configured: bool,
    ollama_model: str,
    circuit: CircuitBreaker,
) -> dict:
    return {
        "timestamp_utc": datetime.now(UTC).isoformat(),
        "status": "ok" if vector_backend else "degraded",
        "vector_backend": vector_backend,
        "mistral_configured": bool(mistral_configured),
        "ollama_configured": bool(ollama_configured),
        "ollama_model": str(ollama_model),
        "circuit_breaker": circuit.snapshot(),
    }
