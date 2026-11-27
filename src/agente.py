from __future__ import annotations

import json
import logging
import os
import re
import threading
import time
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterable, Sequence
from urllib.parse import quote

import requests

from .memory_store import SessionMemoryStore, formal_message_reducer
from .resilience import CircuitBreaker, ExecutionGuard, ExecutionBudget, health_snapshot
from .security import detect_prompt_injection, redact_pii, sanitize_untrusted_context, validate_answer_output, validate_tool_policy
from .observability_open import LocalSpanExporter
from .checkpoint_adapter import LangGraphCheckpointAdapter

logger = logging.getLogger(__name__)
if not logger.handlers:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s:%(name)s:%(message)s")

try:
    from langgraph.graph import END, StateGraph
except Exception:  # pragma: no cover - optional dependency for graph orchestration
    END = None
    StateGraph = None

from .generacion import (
    TRANSLATION_FAILURE_MESSAGE,
    format_source_citations,
    generate_answer,
    get_llm_provider_status,
)
from .ingesta import chunk_text_with_metadata, extract_document_sections, load_documents
from .retrieval import VectorStore, grade_retrieval
from .telemetry import TraceStore

_EXTERNAL_QUERY_STOPWORDS = {
    "a", "al", "como", "con", "cual", "cuales", "de", "del", "el", "en", "es",
    "la", "las", "lo", "los", "que", "qué", "son", "un", "una", "y", "what",
    "are", "the", "is",
}


def _clean_external_query(query: str) -> str:
    normalized = unicodedata.normalize("NFKD", str(query or "").lower())
    unaccented = "".join(char for char in normalized if not unicodedata.combining(char))
    terms = re.findall(r"[a-z0-9]+", unaccented)
    keywords = [term for term in terms if term not in _EXTERNAL_QUERY_STOPWORDS]
    return " ".join(keywords) or str(query or "").strip()


@dataclass(slots=True)
class AgentState:
    """Formal state contract for the agent workflow.

    The graph passes this object between nodes; each node validates it before
    using it so the route and context remain consistent across executions.

    The state is intentionally strict so the graph behaves like a deterministic
    workflow: it exposes the current route, the selected tool, the short-term
    memory, the compact long-term summary, and a trace identifier for auditing.
    """

    question: str
    route: str = "retrieve"
    context: list[str] = field(default_factory=list)
    external_context: list[str] = field(default_factory=list)
    answer: str = ""
    sources: list[str] = field(default_factory=list)
    history: list[dict[str, str]] = field(default_factory=list)
    session_id: str = "default"
    retrieval_mode: str = "local_search"
    tool_name: str = "document_search"
    memory_summary: str = ""
    trace_id: str = ""
    domain: str = "academic_documents"
    case_study: str = "asistente académico para documentos universitarios"
    metadata: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> "AgentState":
        if data is None:
            raise ValueError("Agent state cannot be empty.")
        return cls(
            question=str(data.get("question", "")).strip(),
            route=str(data.get("route", "retrieve")).strip() or "retrieve",
            context=list(data.get("context", []) or []),
            external_context=list(data.get("external_context", []) or []),
            answer=str(data.get("answer", "") or ""),
            sources=list(data.get("sources", []) or []),
            history=list(data.get("history", []) or []),
            session_id=str(data.get("session_id", "default") or "default"),
            retrieval_mode=str(data.get("retrieval_mode", "local_search") or "local_search"),
            tool_name=str(data.get("tool_name", "document_search") or "document_search"),
            memory_summary=str(data.get("memory_summary", "") or ""),
            trace_id=str(data.get("trace_id", "") or ""),
            domain=str(data.get("domain", "academic_documents") or "academic_documents"),
            case_study=str(data.get("case_study", "asistente académico para documentos universitarios") or "asistente académico para documentos universitarios"),
            metadata=dict(data.get("metadata", {}) or {}),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "question": self.question,
            "route": self.route,
            "context": list(self.context),
            "external_context": list(self.external_context),
            "answer": self.answer,
            "sources": list(self.sources),
            "history": list(self.history),
            "session_id": self.session_id,
            "retrieval_mode": self.retrieval_mode,
            "tool_name": self.tool_name,
            "memory_summary": self.memory_summary,
            "trace_id": self.trace_id,
            "domain": self.domain,
            "case_study": self.case_study,
            "metadata": dict(self.metadata),
        }

    def validate(self) -> "AgentState":
        if not isinstance(self.question, str) or not self.question.strip():
            raise ValueError("question must be a non-empty string")
        if not isinstance(self.route, str) or self.route not in {"retrieve", "external"}:
            raise ValueError("route must be either 'retrieve' or 'external'")
        if not isinstance(self.context, list) or not all(isinstance(item, str) for item in self.context):
            raise ValueError("context must contain strings")
        if not isinstance(self.external_context, list) or not all(isinstance(item, str) for item in self.external_context):
            raise ValueError("external_context must contain strings")
        if not isinstance(self.answer, str):
            raise ValueError("answer must be a string")
        if not isinstance(self.sources, list) or not all(isinstance(item, str) for item in self.sources):
            raise ValueError("sources must contain strings")
        if not isinstance(self.history, list):
            raise ValueError("history must be a list")
        for entry in self.history:
            if not isinstance(entry, dict) or "role" not in entry or "content" not in entry:
                raise ValueError("history entries must be dictionaries with role and content")
        if not isinstance(self.session_id, str) or not self.session_id.strip():
            raise ValueError("session_id must be a non-empty string")
        if not isinstance(self.retrieval_mode, str) or self.retrieval_mode not in {"local_search", "external_search"}:
            raise ValueError("retrieval_mode must be either 'local_search' or 'external_search'")
        if not isinstance(self.tool_name, str) or not self.tool_name.strip():
            raise ValueError("tool_name is not valid")
        if not isinstance(self.memory_summary, str):
            raise ValueError("memory_summary must be a string")
        if not isinstance(self.trace_id, str):
            raise ValueError("trace_id must be a string")
        if not isinstance(self.domain, str) or not self.domain.strip():
            raise ValueError("domain must be a non-empty string")
        if not isinstance(self.case_study, str) or not self.case_study.strip():
            raise ValueError("case_study must be a non-empty string")
        if not isinstance(self.metadata, dict):
            raise ValueError("metadata must be a dictionary")
        return self


class ShortTermMemory:
    def __init__(self, max_history: int = 20):
        self.max_history = max_history

    def normalize(self, history: Iterable[dict[str, str]] | None) -> list[dict[str, str]]:
        normalized = []
        for item in history or []:
            if not isinstance(item, dict):
                continue
            normalized.append({
                "role": str(item.get("role", "user")),
                "content": str(item.get("content", "")),
            })
        return normalized[: self.max_history]


class LongTermMemory:
    def __init__(self, max_chars: int = 220):
        self.max_chars = max_chars

    def summarize(self, history: Iterable[dict[str, str]] | None) -> str:
        parts = []
        for item in history or []:
            if not isinstance(item, dict):
                continue
            content = str(item.get("content", "")).strip()
            if content:
                parts.append(content)
        summary = " ".join(parts)
        summary = " ".join(summary.split())
        if not summary:
            return "Sin historial previo."
        if len(summary) > self.max_chars:
            summary = summary[: self.max_chars].rsplit(" ", 1)[0] + "..."
        return summary


class DaikokuAgent:
    MAX_HISTORY = 20
    MAX_EXTERNAL_CONTEXT_CHARS = 600
    EXTERNAL_CONTEXT_THRESHOLD = 0.15
    LOCAL_CONTEXT_RELEVANCE_THRESHOLD = 0.6
    EXTERNAL_TRIGGER_PATTERNS = (
        "what is",
        "who is",
        "definition",
        "define",
        "qué es",
        "concepto",
        "resumen",
        "summary",
        "explain",
        "explica",
    )

    def __init__(self, domain: str = "documentos_academicos_universitarios", case_study: str = "asistente académico para documentos universitarios"):
        self.domain = domain or "documentos_academicos_universitarios"
        self.case_study = case_study or "asistente académico para documentos universitarios"
        self.store = VectorStore(index_name="daikoku_local_index")
        self.session_stores: dict[str, VectorStore] = {}
        self.tool_registry = {
            "buscar_documentos": self.buscar_documentos,
            "buscar_en_wikipedia": self.buscar_contexto_externo,
            "resolver_ambigüedad": self.resolver_ambigüedad,
            "resumir_historial": self.resumir_historial,
        }
        self.session_memory: dict[str, list[dict]] = {}
        self.short_term_memory = ShortTermMemory(max_history=self.MAX_HISTORY)
        self.long_term_memory = LongTermMemory(max_chars=220)
        self.session_dir = Path(__file__).resolve().parent.parent / "data" / "sessions"
        self.session_dir.mkdir(parents=True, exist_ok=True)
        self.logger = logging.getLogger("DaikokuAgent")
        self.observability: dict[str, Any] = {"events": [], "sessions": {}}
        self._progress_context = threading.local()
        telemetry_root = Path(__file__).resolve().parent.parent / "data" / "traces"
        self.trace_store = TraceStore(telemetry_root)
        memory_db = Path(__file__).resolve().parent.parent / "data" / "memory.db"
        ttl_days = int(os.getenv("DAIKOKU_SESSION_TTL_DAYS", "30") or "30")
        self.memory_store = SessionMemoryStore(memory_db, ttl_days=ttl_days)
        from .checkpoint_adapter import LangGraphCheckpointAdapter
        self.checkpoint_adapter = LangGraphCheckpointAdapter(memory_db)
        from .at_rest_encryption import AtRestEncryption
        self.at_rest_encryption = AtRestEncryption()
        from .observability_open import LocalSpanExporter
        self.span_exporter = LocalSpanExporter(telemetry_root)

        self.external_circuit = CircuitBreaker(failure_threshold=3, recovery_seconds=30.0)
        self.circuit_breaker = CircuitBreaker()
        self.execution_guard = ExecutionGuard(max_nodes=12, max_retries=3)
        self.execution_budget = ExecutionBudget()
        self.session_request_windows: dict[str, list[float]] = {}
        self.graph = self.build_graph()

        from .persistent_circuit import PersistentCircuitBreaker
        persistent_root = telemetry_root
        self.persistent_circuits = {
            "ollama": PersistentCircuitBreaker(persistent_root, "ollama"),
            "mistral": PersistentCircuitBreaker(persistent_root, "mistral"),
            "wikipedia": PersistentCircuitBreaker(persistent_root, "wikipedia"),
        }

    def _make_trace_id(self, session_id: str = "default") -> str:
        return f"{session_id}-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S%f')}"

    def _audit(self, event: str, **details):
        payload = {"event": event, "domain": self.domain, "case_study": self.case_study}
        payload.update(details)
        self.observability.setdefault("events", []).append(payload)
        session_id = str(details.get("session_id") or "default").strip() or "default"
        self.observability.setdefault("sessions", {}).setdefault(session_id, []).append(payload)
        payload_details = dict(payload)
        payload_details.pop("event", None)
        payload_details.pop("domain", None)
        payload_details.pop("case_study", None)
        self.trace_store.append(event, self.domain, self.case_study, **payload_details)
        self.logger.info("agent_event=%s payload=%s", event, payload)

    def _report_progress(
        self,
        description: str,
        session_id: str = "default",
        trace_id: str = "",
        callback: Callable[[str], None] | None = None,
    ):
        self._audit(
            "task_progress",
            task=description,
            session_id=session_id,
            trace_id=trace_id,
        )
        active_callback = callback or getattr(self._progress_context, "callback", None)
        if active_callback:
            active_callback(description)

    def get_trace(self, trace_id: str) -> list[dict]:
        return self.trace_store.get_trace(str(trace_id or ""))

    def get_persistent_session_events(self, session_id: str) -> list[dict]:
        return self.trace_store.get_session(str(session_id or "default"))

    def get_persistent_telemetry_summary(self) -> dict:
        return self.trace_store.summary()

    def get_observability_summary(self, session_id: str = "default") -> dict:
        session_id = str(session_id or "default").strip() or "default"
        history = self.get_session_history(session_id)
        backend_info = self.store.backend_info()
        events = self.observability.get("events", [])
        session_events = self.observability.get("sessions", {}).get(session_id, [])

        if not events and not session_events:
            snapshot = {
                "event": "session_summary",
                "session_id": session_id,
                "domain": self.domain,
                "case_study": self.case_study,
                "backend": backend_info.get("backend"),
                "standard_backend": backend_info.get("standard_backend"),
            }
            self.observability.setdefault("events", []).append(snapshot)
            self.observability.setdefault("sessions", {}).setdefault(session_id, []).append(snapshot)
            events = self.observability.get("events", [])
            session_events = self.observability.get("sessions", {}).get(session_id, [])

        summary = {
            "session_id": session_id,
            "history_length": len(history),
            "backend": backend_info.get("backend"),
            "standard_backend": backend_info.get("standard_backend"),
            "event_count": len(session_events) if session_events else len(events),
            "domain": self.domain,
            "case_study": self.case_study,
        }
        if session_events:
            summary["last_event"] = session_events[-1]
        elif events:
            summary["last_event"] = events[-1]
        return summary

    def validate_workflow_state(self, state: AgentState | dict[str, Any]) -> AgentState:
        """Reject malformed workflow data before any transition or answer generation."""
        state_obj = self._coerce_state(state)
        route = str(state_obj.route or "retrieve").strip().lower()
        if route not in {"retrieve", "external"}:
            raise ValueError(f"Invalid graph route: {state_obj.route!r}")
        if not str(state_obj.session_id or "").strip():
            raise ValueError("session_id is required for every workflow step")
        if not str(state_obj.tool_name or "").strip():
            raise ValueError("tool_name is required for every workflow step")
        return state_obj

    def session_path(self, session_id: str) -> Path:
        safe_session_id = str(session_id or "default").strip() or "default"
        return self.session_dir / f"{safe_session_id}.json"

    def _summarize_history(self, history: Iterable[dict[str, str]] | None, keep_last: int = 4) -> list[dict[str, str]]:
        normalized: list[dict[str, str]] = []
        for item in history or []:
            if not isinstance(item, dict):
                continue
            role = str(item.get("role", "user"))
            content = str(item.get("content", ""))
            normalized.append({"role": role, "content": content})

        if len(normalized) <= max(1, int(keep_last)):
            return normalized

        keep_last = max(1, min(int(keep_last), self.MAX_HISTORY))
        recent = normalized[-keep_last:]
        prior = normalized[:-keep_last]
        if not prior:
            return recent

        summary_parts = []
        for item in prior:
            content = str(item.get("content", "")).strip()
            if content:
                summary_parts.append(content)

        summary = " ".join(summary_parts)
        summary = " ".join(summary.split())
        if len(summary) > 220:
            summary = summary[:220].rsplit(" ", 1)[0] + "..."

        if not summary:
            return recent[-1:]

        return [
            {"role": "system", "content": f"Resumen previo: {summary}"},
            *recent[-1:],
        ]

    def _prune_history(self, history: Iterable[dict[str, str]] | None) -> list[dict[str, str]]:
        cleaned: list[dict[str, str]] = []
        seen: set[tuple[str, str]] = set()
        for item in history or []:
            if not isinstance(item, dict):
                continue
            role = str(item.get("role", "user"))
            content = str(item.get("content", "")).strip()
            if not role or not content:
                continue
            key = (role.lower(), content.lower())
            if key in seen:
                continue
            seen.add(key)
            cleaned.append({"role": role, "content": content})
        return cleaned

    def _extract_session_keywords(self, history: Iterable[dict[str, str]] | None) -> list[str]:
        tokens: list[str] = []
        for item in history or []:
            if not isinstance(item, dict):
                continue
            content = str(item.get("content", "")).strip()
            if not content:
                continue
            tokens.extend(
                token.lower()
                for token in re.findall(r"[a-zA-ZáéíóúüñÁÉÍÓÚÜÑ]+", content)
                if len(token) > 3
            )
        ordered = list(dict.fromkeys(tokens))
        return ordered[:12]

    def _normalize_history(self, history: Iterable[dict[str, str]] | None) -> list[dict[str, str]]:
        normalized = self._prune_history(history)
        if len(normalized) > self.MAX_HISTORY:
            normalized = self._summarize_history(normalized, keep_last=4)
        return normalized[: self.MAX_HISTORY]

    def _build_memory_summary(self, history: Iterable[dict[str, str]] | None) -> str:
        parts: list[str] = []
        for item in history or []:
            if not isinstance(item, dict):
                continue
            content = str(item.get("content", "")).strip()
            if content:
                parts.append(content)
        summary = " ".join(parts)
        summary = " ".join(summary.split())
        if not summary:
            return "Sin historial previo."
        if len(summary) > 220:
            summary = summary[:220].rsplit(" ", 1)[0] + "..."
        return summary

    def evaluate_memory_quality(self, session_id: str, history: Iterable[dict[str, str]] | None = None) -> dict[str, Any]:
        session_history = list(history) if history is not None else self.get_session_history(session_id)
        cleaned = self._prune_history(session_history)
        summary = self._build_memory_summary(cleaned)
        metrics = {
            "session_id": str(session_id or "default").strip() or "default",
            "history_length": len(cleaned),
            "raw_history_length": len(list(session_history or [])),
            "deduplicated_entries": max(0, len(list(session_history or [])) - len(cleaned)),
            "short_term_limit": self.MAX_HISTORY,
            "memory_summary_length": len(summary),
            "summary_preview": summary[:120],
            "retention_policy": "bounded_summary_with_deduplication",
            "session_keywords": self._extract_session_keywords(cleaned),
        }
        return metrics

    def _persist_session(self, session_id: str, history: list[dict[str, str]]):
        short_history = self._normalize_history(history)
        session_summary = self._build_memory_summary(short_history)
        payload = {
            "session_id": str(session_id or "default").strip() or "default",
            "history": short_history,
            "short_term_history": short_history,
            "memory_summary": session_summary,
            "long_term_memory": {
                "summary": session_summary,
                "strategy": "bounded_summary_with_deduplication",
                "keywords": self._extract_session_keywords(short_history),
            },
            "session_metadata": {
                "retention_policy": "bounded_summary_with_deduplication",
                "short_term_limit": self.MAX_HISTORY,
                "session_keywords": self._extract_session_keywords(short_history),
            },
            "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        with self.session_path(payload["session_id"]).open("w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2)

        self.memory_store.save_session(
            payload["session_id"],
            short_history,
            memory_summary=session_summary,
        )

    def _load_session_from_disk(self, session_id: str) -> list[dict[str, str]]:
        file_path = self.session_path(session_id)
        if not file_path.exists():
            return []
        try:
            with file_path.open("r", encoding="utf-8") as handle:
                payload = json.load(handle)
        except (json.JSONDecodeError, OSError):
            return []

        if isinstance(payload, dict):
            history = payload.get("short_term_history") or payload.get("history", [])
        else:
            history = []
        normalized = self._normalize_history(history)
        self.session_memory[session_id] = normalized
        return normalized

    def _coerce_state(self, state: AgentState | dict[str, Any]) -> AgentState:
        if isinstance(state, AgentState):
            state_obj = state
        else:
            state_obj = AgentState.from_dict(state)
        return state_obj.validate()

    def _format_user_message(self, question: str, *, empty: bool = False, ambiguous: bool = False) -> str:
        if empty:
            return "No recibí una pregunta válida. Escribe lo que quieres consultar para poder ayudarte."
        if ambiguous:
            return "La consulta es ambigua. Sé más específico sobre el tema, el concepto o el documento que quieres revisar."
        return f"No encontré información relevante para: {question}"

    def _is_ambiguous_question(self, question: str) -> bool:
        normalized = " ".join(question.split())
        if not normalized:
            return False
        tokens = [token.lower() for token in normalized.split() if token.strip()]
        if len(tokens) <= 2:
            return True
        if normalized.lower() in {"what", "why", "how", "who", "cuando", "donde", "que"}:
            return True
        return False

    def get_session_history(self, session_id: str = "default") -> list[dict]:
        session_id = str(session_id or "default").strip() or "default"
        if session_id not in self.session_memory:
            self.session_memory[session_id] = self._load_session_from_disk(session_id)
        self.session_memory[session_id] = self._normalize_history(self.session_memory[session_id])
        self._persist_session(session_id, self.session_memory[session_id])
        return self.session_memory[session_id]

    def resolver_ambigüedad(self, question: str) -> str:
        """Explicit tool for clarifying vague questions before the answer node runs."""
        if not question or not str(question).strip():
            return "No recibí una pregunta válida. Escribe una consulta más específica."
        normalized = " ".join(str(question).split())
        if self._is_ambiguous_question(normalized):
            return "La consulta es ambigua. Indica el tema, el documento o el concepto exacto que quieres revisar."
        return "Consulta suficientemente específica para continuar con la recuperación."

    def resumir_historial(self, session_id: str = "default") -> str:
        """Summarizes the persisted session history into a compact memory snapshot."""
        history = self.get_session_history(session_id)
        return self._build_memory_summary(history)

    def evaluate_retrieval_quality(self, query: str, *args, **kwargs) -> dict:
        """Returns a lightweight retrieval-quality summary to make the semantic pipeline easier to audit."""
        return self.store.evaluate_query(query, *args, **kwargs)

    def benchmark_retrieval(self, queries: Sequence[str], top_k: int = 3, min_score: float = 0.0) -> list[dict]:
        """Runs a small benchmark over a set of test queries to make retrieval quality measurable."""
        started = datetime.now(timezone.utc)
        results = self.store.benchmark_queries(list(queries), top_k=top_k, min_score=min_score)
        duration_ms = (datetime.now(timezone.utc) - started).total_seconds() * 1000.0
        for item in results:
            item.setdefault("domain", self.domain)
            item.setdefault("backend", self.store.backend)
            item.setdefault("benchmark_duration_ms", round(duration_ms, 3))
        self._audit("benchmark_retrieval", query_count=len(list(queries)), duration_ms=round(duration_ms, 3), backend=self.store.backend, domain=self.domain)
        return results

    def _append_history(self, session_id: str, role: str, content: str):
        history = self.get_session_history(session_id)
        history = formal_message_reducer(history, {"role": role, "content": content})
        history = self._normalize_history(history)
        self.session_memory[session_id] = history
        self._persist_session(session_id, history)

    def _router_node(self, state: AgentState | dict[str, Any]):
        """Chooses the retrieval path: local memory or external evidence."""
        state_obj = self.validate_workflow_state(state)
        state_obj.trace_id = state_obj.trace_id or self._make_trace_id(state_obj.session_id)
        is_follow_up = re.search(
            r"\b(?:repite|eso|amplía|anterior)\b",
            state_obj.question.lower(),
        )
        if self._is_ambiguous_question(state_obj.question) or is_follow_up:
            state_obj.question = self.contextualize_question(state_obj.question, state_obj.history)
        question = state_obj.question.lower()

        local_hits = list(state_obj.context or [])
        if not local_hits:
            local_hits = self.buscar_documentos(
                state_obj.question,
                top_k=1,
                session_id=state_obj.session_id,
            )

        should_use_external = self._should_use_external_context(question, local_hits)
        route = "external" if should_use_external else "retrieve"
        state_obj.route = route if route in {"retrieve", "external"} else "retrieve"
        state_obj.retrieval_mode = "external_search" if should_use_external else "local_search"
        state_obj.tool_name = "buscar_en_wikipedia" if should_use_external else "buscar_documentos"
        state_obj.memory_summary = self._build_memory_summary(state_obj.history)
        state_obj.metadata.update({
            "trace_id": state_obj.trace_id,
            "local_hits": bool(local_hits),
            "should_use_external": should_use_external,
            "session_id": state_obj.session_id,
            "domain": self.domain,
            "case_study": self.case_study,
            "vector_backend": self.store.backend,
            "available_backends": self.store.available_backends,
        })
        self._audit("router_decision", route=state_obj.route, trace_id=state_obj.trace_id, local_hits=bool(local_hits), should_use_external=should_use_external, domain=self.domain)
        self.validate_workflow_state(state_obj)
        return state_obj.to_dict()

    def _tool_layer_node(self, state: AgentState | dict[str, Any]):
        """Explicit tool layer: each tool is selected and logged before retrieval."""
        state_obj = self.validate_workflow_state(state)
        question = state_obj.question
        if not question or not str(question).strip():
            state_obj.tool_name = "resolver_ambigüedad"
        elif self._is_ambiguous_question(question):
            state_obj.tool_name = "resolver_ambigüedad"
        elif self.buscar_documentos(
            question,
            top_k=1,
            session_id=state_obj.session_id,
        ):
            state_obj.tool_name = "buscar_documentos"
        else:
            state_obj.tool_name = "buscar_en_wikipedia"
        if state_obj.tool_name not in self.tool_registry and state_obj.tool_name not in {"empty_fallback"}:
            raise ValueError(f"Unsupported tool name in workflow state: {state_obj.tool_name!r}")
        state_obj.metadata["tool_name"] = state_obj.tool_name
        state_obj.metadata["available_tools"] = list(self.tool_registry.keys())
        self._audit("tool_layer", tool_name=state_obj.tool_name, question=question, domain=self.domain)
        return state_obj.to_dict()

    def _memory_node(self, state: AgentState | dict[str, Any]):
        """Loads and summarizes session memory before answer generation."""
        state_obj = self.validate_workflow_state(state)
        history = self.get_session_history(state_obj.session_id)
        state_obj.history = history
        state_obj.memory_summary = self._build_memory_summary(history)
        state_obj.metadata["memory_summary"] = state_obj.memory_summary
        state_obj.metadata["history_length"] = len(history)
        self._audit("memory_snapshot", session_id=state_obj.session_id, history_length=len(history), domain=self.domain)
        self.validate_workflow_state(state_obj)
        return state_obj.to_dict()

    def _observability_node(self, state: AgentState | dict[str, Any]):
        """Captures a compact production-style observability record for this execution."""
        state_obj = self.validate_workflow_state(state)
        payload = {
            "trace_id": state_obj.trace_id,
            "session_id": state_obj.session_id,
            "route": state_obj.route,
            "tool_name": state_obj.tool_name,
            "context_count": len(state_obj.context),
            "external_context_count": len(state_obj.external_context),
            "domain": self.domain,
            "vector_backend": self.store.backend,
        }
        state_obj.metadata["observability"] = payload
        self._audit("observability", **payload)
        self.validate_workflow_state(state_obj)
        return state_obj.to_dict()

    def _should_use_external_context(self, question: str, local_hits: list[str]) -> bool:
        if not question or not question.strip():
            return False
        if any(token in question for token in self.EXTERNAL_TRIGGER_PATTERNS):
            return True
        if not local_hits:
            return True
        relevance = grade_retrieval(question, local_hits)["score"]
        return relevance < self.LOCAL_CONTEXT_RELEVANCE_THRESHOLD

    def _session_store(self, session_id: str, create: bool = False) -> VectorStore | None:
        key = str(session_id or "").strip()
        if not key:
            return None
        if create:
            return self.session_stores.setdefault(
                key,
                VectorStore(index_name=f"daikoku_session_{key}"),
            )
        return self.session_stores.get(key)

    def _search_document_records(
        self,
        query: str,
        top_k: int = 3,
        min_score: float = 0.05,
        session_id: str | None = None,
        context: Sequence[str | dict] | None = None,
    ) -> list[dict]:
        if context:
            temporary_store = VectorStore()
            temporary_store.add_documents(context)
            stores = [temporary_store]
        else:
            stores = [self.store]
            session_store = self._session_store(session_id or "")
            if session_store is not None:
                stores.insert(0, session_store)

        results = []
        seen = set()
        for store in stores:
            if not store.documents:
                continue
            for item in store.hybrid_search(query, top_k=top_k, min_score=min_score):
                metadata = dict(item.get("metadata", {}) or {})
                key = (
                    str(metadata.get("source", "")),
                    str(metadata.get("chunk_id", "")),
                    str(metadata.get("location", "")),
                    str(item.get("text", "")),
                )
                if key not in seen:
                    seen.add(key)
                    results.append({
                        "text": str(item.get("text", "")),
                        "metadata": metadata,
                        "score": float(item.get("score", 0.0)),
                    })
        results.sort(key=lambda item: item["score"], reverse=True)
        return results[:top_k]

    def buscar_documentos(
        self,
        query: str,
        top_k: int = 3,
        min_score: float = 0.05,
        session_id: str | None = None,
    ) -> list[str]:
        return [
            item["text"]
            for item in self._search_document_records(
                query,
                top_k=top_k,
                min_score=min_score,
                session_id=session_id,
            )
        ]

    def _normalize_external_results(self, results: Sequence[dict[str, str]], top_k: int = 2, max_chars: int = 600) -> list[str]:
        query_text = " ".join(
            str(item.get("title", "") or "").strip() + " " + str(item.get("snippet", "") or "").strip()
            for item in results[:2]
        ).strip()
        return self.store._filter_external_candidates(
            results,
            query_text or " ".join(str(item.get("snippet", "") or "") for item in results[:2]),
            top_k=top_k,
            max_chars=max_chars,
            min_overlap=self.EXTERNAL_CONTEXT_THRESHOLD,
        )

    def _score_external_candidate(self, text: str, query: str) -> float:
        if not text or not query:
            return 0.0

        query_tokens = {
            token.lower()
            for token in re.findall(r"[a-zA-ZáéíóúüñÁÉÍÓÚÜÑ]+", (query or "").lower())
            if len(token) > 2
        }
        if not query_tokens:
            return 0.0

        text_tokens = {
            token.lower()
            for token in re.findall(r"[a-zA-ZáéíóúüñÁÉÍÓÚÜÑ]+", (text or "").lower())
            if len(token) > 2
        }
        overlap = len(query_tokens & text_tokens) / max(len(query_tokens), 1)
        phrase_bonus = 0.1 if any(token in (text or "").lower() for token in query_tokens) else 0.0
        return round(min(1.0, overlap + phrase_bonus), 3)

    def evaluate_external_impact(
        self,
        query: str,
        local_context: Sequence[str] | None,
        external_context: Sequence[str] | None,
    ) -> dict[str, Any]:
        local_items = list(local_context or [])
        external_items = list(external_context or [])
        local_text = " ".join(local_items)
        external_text = " ".join(external_items)
        relevance_score = max((self._score_external_candidate(item, query) for item in external_items), default=0.0)
        uses_external = bool(external_items) and (not local_items or relevance_score >= self.EXTERNAL_CONTEXT_THRESHOLD)
        summary = {
            "query": str(query or "").strip(),
            "local_context_count": len(local_items),
            "external_context_count": len(external_items),
            "relevance_score": round(float(relevance_score), 3),
            "uses_external": bool(uses_external),
            "external_text_length": len(external_text),
            "local_text_length": len(local_text),
        }
        return summary

    def buscar_contexto_externo(
        self,
        query: str,
        top_k: int = 2,
        languages: Sequence[str] = ("es", "en"),
        session_id: str = "default",
        trace_id: str = "",
        return_records: bool = False,
    ) -> list[str] | list[dict]:
        if not query or not query.strip():
            return []

        self._audit(
            "module_status",
            module="wikipedia",
            status="started",
            session_id=session_id,
            trace_id=trace_id,
        )
        params = {
            "action": "query",
            "generator": "search",
            "gsrsearch": _clean_external_query(query),
            "gsrnamespace": 0,
            "gsrlimit": min(max(top_k * 4, 4), 10),
            "prop": "extracts",
            "exintro": 1,
            "explaintext": 1,
            "exsentences": 2,
            "format": "json",
            "utf8": "1",
        }
        headers = {
            "User-Agent": "Daikoku/1.0 (https://github.com/MauricioTapia84/Daikoku)",
        }
        had_error = False
        for language in languages:
            module = f"wikipedia_{language}"
            try:
                response = requests.get(
                    f"https://{language}.wikipedia.org/w/api.php",
                    params=params,
                    headers=headers,
                    timeout=8,
                )
                response.raise_for_status()
                data = response.json()
            except (requests.RequestException, ValueError) as exc:
                had_error = True
                self.logger.warning("Wikipedia (%s) no disponible: %s", language, type(exc).__name__)
                self._audit(
                    "module_status",
                    module=module,
                    status="failed",
                    error_type=type(exc).__name__,
                    session_id=session_id,
                    trace_id=trace_id,
                )
                continue

            raw_pages = data.get("query", {}).get("pages", {}) if isinstance(data, dict) else {}
            raw_results = [
                {
                    "title": page.get("title", ""),
                    "snippet": page.get("extract", ""),
                    "url": (
                        f"https://{language}.wikipedia.org/wiki/"
                        f"{quote(str(page.get('title', '')).replace(' ', '_'), safe='')}"
                    ),
                }
                for page in sorted(
                    (page for page in raw_pages.values() if isinstance(page, dict)),
                    key=lambda page: int(page.get("index", 0)),
                )
            ] if isinstance(raw_pages, dict) else []
            filtered = self.store._filter_external_candidates(
                raw_results,
                query,
                top_k=top_k,
                max_chars=self.MAX_EXTERNAL_CONTEXT_CHARS,
                min_overlap=self.EXTERNAL_CONTEXT_THRESHOLD,
            )
            if filtered:
                self._audit(
                    "module_status",
                    module=module,
                    status="ok",
                    result_count=len(filtered),
                    session_id=session_id,
                    trace_id=trace_id,
                )
                self._audit(
                    "module_status",
                    module="wikipedia",
                    status="ok",
                    language=language,
                    result_count=len(filtered),
                    session_id=session_id,
                    trace_id=trace_id,
                )
                if not return_records:
                    return filtered
                records = []
                for text in filtered:
                    page = next(
                        (
                            item for item in raw_results
                            if text.startswith(f"{item['title']}: ")
                        ),
                        {},
                    )
                    title = str(page.get("title") or text.split(":", 1)[0].strip())
                    records.append({
                        "text": text,
                        "metadata": {
                            "source": f"Wikipedia ({language})",
                            "title": title or f"Wikipedia ({language})",
                            "url": page.get("url", ""),
                            "document_type": "web",
                            "language": language,
                        },
                    })
                return records
            self._audit(
                "module_status",
                module=module,
                status="empty",
                error_type="NoRelevantResults",
                session_id=session_id,
                trace_id=trace_id,
            )
        self._audit(
            "module_status",
            module="wikipedia",
            status="failed" if had_error else "empty",
            error_type="RequestFailed" if had_error else "NoRelevantResults",
            session_id=session_id,
            trace_id=trace_id,
        )
        return []

    def _retrieve_context_node(self, state: AgentState | dict[str, Any]):
        """Collects local context from the indexed document store.

        This node isolates retrieval from generation so the final answer step only
        has to synthesize based on evidence already selected.
        """
        state_obj = self.validate_workflow_state(state)
        question = state_obj.question
        records = list(state_obj.metadata.get("source_records", []) or [])
        if not records:
            records = self._search_document_records(
                question,
                top_k=3,
                min_score=0.05,
                session_id=state_obj.session_id,
            )
        selected = [str(item.get("text", "")) for item in records if item.get("text")]
        self._audit(
            "module_status",
            module="retrieval",
            status="ok" if selected else "empty",
            result_count=len(selected),
            session_id=state_obj.session_id,
            trace_id=state_obj.trace_id,
        )
        state_obj.context = selected
        state_obj.sources = selected
        state_obj.metadata["source_records"] = records
        state_obj.metadata["local_context_count"] = len(selected)
        state_obj.metadata["domain"] = self.domain
        state_obj.metadata["case_study"] = self.case_study
        state_obj.metadata["backend"] = self.store.backend
        state_obj.metadata["backend_info"] = self.store.backend_info()
        self._audit("local_retrieval", trace_id=state_obj.trace_id, count=len(selected), question=question, domain=self.domain, backend=self.store.backend)
        state_obj.validate()
        return state_obj.to_dict()

    def _retrieve_external_node(self, state: AgentState | dict[str, Any]):
        """Adds external web evidence when local retrieval is insufficient.

        This node exists to preserve the RAG distinction between corpus evidence
        and supplementary knowledge retrieved from a public source.
        """
        state_obj = self.validate_workflow_state(state)
        question = state_obj.question
        local_context = list(state_obj.context)
        local_relevance = grade_retrieval(question, local_context)["score"]
        if local_relevance < self.LOCAL_CONTEXT_RELEVANCE_THRESHOLD:
            local_context = []
            state_obj.context = []
            state_obj.sources = []
            state_obj.metadata["source_records"] = []
        external_results = self.buscar_contexto_externo(
            question,
            top_k=2,
            session_id=state_obj.session_id,
            trace_id=state_obj.trace_id,
            return_records=True,
        )
        if external_results and isinstance(external_results[0], dict):
            external_records = list(external_results)
        else:
            external_records = [
                {
                    "text": str(item),
                    "metadata": {"source": "Wikipedia", "title": "Wikipedia", "document_type": "web"},
                }
                for item in external_results
            ]
        external = [str(item.get("text", "")) for item in external_records]

        impact = self.evaluate_external_impact(question, local_context, external)
        if not external or not impact["uses_external"]:
            state_obj.external_context = []
            state_obj.context = list(local_context)
            state_obj.sources = list(state_obj.sources)
            if not local_context:
                state_obj.metadata["source_records"] = []
            state_obj.metadata["external_context_count"] = 0
            state_obj.metadata["external_impact"] = impact
            self._audit("external_retrieval", trace_id=state_obj.trace_id, count=0, question=question, impact=impact)
            state_obj.validate()
            return state_obj.to_dict()

        merged_context = list(local_context) + external[:1]
        state_obj.external_context = external[:1]
        state_obj.context = merged_context[:4]
        state_obj.sources = merged_context[:4]
        local_records = list(state_obj.metadata.get("source_records", []) or [])
        state_obj.metadata["source_records"] = local_records + external_records[:1]
        state_obj.metadata["external_context_count"] = len(state_obj.external_context)
        state_obj.metadata["external_impact"] = impact
        state_obj.metadata["domain"] = self.domain
        state_obj.metadata["case_study"] = self.case_study
        state_obj.metadata["backend"] = self.store.backend
        self._audit("external_retrieval", trace_id=state_obj.trace_id, count=len(state_obj.external_context), question=question, domain=self.domain, backend=self.store.backend, impact=impact)
        state_obj.validate()
        return state_obj.to_dict()

    def _finalizer_node(self, state: AgentState | dict[str, Any]):
        """Generates the user-facing answer and persists session memory."""
        state_obj = self.validate_workflow_state(state)
        question = state_obj.question
        context = [sanitize_untrusted_context(str(item))["sanitized_text"] for item in state_obj.context]
        state_obj.context = context
        session_id = state_obj.session_id
        history = list(state_obj.history)
        if not session_id or not str(session_id).strip():
            raise ValueError("Finalizer requires a valid session_id")

        if context:
            progress_callback = lambda description: self._report_progress(
                description,
                session_id=session_id,
                trace_id=state_obj.trace_id,
            )
            status_callback = lambda status: self._audit(
                "module_status",
                session_id=session_id,
                trace_id=state_obj.trace_id,
                **status,
            )
            self._report_progress(
                "Generando la respuesta con evidencia local y los proveedores disponibles...",
                session_id=session_id,
                trace_id=state_obj.trace_id,
            )
            answer = generate_answer(
                question,
                context,
                domain=self.domain,
                case_study=self.case_study,
                progress_callback=progress_callback,
                status_callback=status_callback,
            )
            if answer == TRANSLATION_FAILURE_MESSAGE:
                self._report_progress(
                    "Falló la traducción; conservaré la evidencia local y añadiré contexto de Wikipedia en español...",
                    session_id=session_id,
                    trace_id=state_obj.trace_id,
                )
                wikipedia_results = self.buscar_contexto_externo(
                    question,
                    top_k=2,
                    languages=("es",),
                    session_id=session_id,
                    trace_id=state_obj.trace_id,
                    return_records=True,
                )
                if wikipedia_results:
                    wikipedia_source = (
                        wikipedia_results[0]
                        if isinstance(wikipedia_results[0], dict)
                        else {
                            "text": str(wikipedia_results[0]),
                            "metadata": {
                                "source": "Wikipedia (es)",
                                "title": "Wikipedia en español",
                                "document_type": "web",
                                "language": "es",
                            },
                        }
                    )
                    wikipedia_evidence = sanitize_untrusted_context(
                        str(wikipedia_source["text"])
                    )["sanitized_text"]
                    answer = (
                        "No fue posible traducir la evidencia local en esta ejecución; "
                        "la presento en su idioma original para no alterar su significado: "
                        f"«{context[0]}».\n\n"
                        f"Como complemento en español, Wikipedia indica: «{wikipedia_evidence}»."
                    )
                    if wikipedia_evidence not in context:
                        context.append(wikipedia_evidence)
                    state_obj.context = context
                    state_obj.external_context = [wikipedia_evidence]
                    state_obj.sources = context
                    source_records = list(state_obj.metadata.get("source_records", []) or [])
                    if wikipedia_source not in source_records:
                        source_records.append(wikipedia_source)
                    state_obj.metadata["source_records"] = source_records
                    state_obj.metadata["external_context_count"] = 1
                    self._audit(
                        "module_status",
                        module="fallback",
                        status="ok",
                        source="wikipedia_es",
                        session_id=session_id,
                        trace_id=state_obj.trace_id,
                    )
                else:
                    answer = (
                        "No hubo una traducción disponible con Ollama o Mistral y Wikipedia en español "
                        "no encontró evidencia relevante. Prueba otra consulta o carga una fuente en español."
                    )
                    self._audit(
                        "module_status",
                        module="fallback",
                        status="failed",
                        error_type="NoAlternativeEvidence",
                        session_id=session_id,
                        trace_id=state_obj.trace_id,
                    )
            elif state_obj.external_context and answer.startswith(
                "Evidencia de los documentos académicos disponibles:"
            ):
                wikipedia_evidence = sanitize_untrusted_context(
                    str(state_obj.external_context[0])
                )["sanitized_text"]
                answer = (
                    f"{answer}\n\nComo complemento, Wikipedia en español indica: "
                    f"«{wikipedia_evidence}» "
                    "(fuente: Wikipedia en español)."
                )
                if wikipedia_evidence not in context:
                    context.append(wikipedia_evidence)
                state_obj.context = context
                state_obj.external_context = [wikipedia_evidence]
                state_obj.sources = context
                source_records = list(state_obj.metadata.get("source_records", []) or [])
                if not source_records:
                    source_records = [{
                        "text": wikipedia_evidence,
                        "metadata": {
                            "source": "Wikipedia en español",
                            "title": "Wikipedia en español",
                            "document_type": "web",
                            "language": "es",
                        },
                    }]
                state_obj.metadata["source_records"] = source_records
                state_obj.metadata["external_context_count"] = 1
                self._audit(
                    "module_status",
                    module="fallback",
                    status="ok",
                    source="wikipedia_es",
                    session_id=session_id,
                    trace_id=state_obj.trace_id,
                )
            state_obj.tool_name = state_obj.tool_name or "document_search"
        else:
            if state_obj.route == "external":
                answer = (
                    "No encontré evidencia suficientemente relacionada en los documentos cargados "
                    "ni en la búsqueda de Wikipedia. Prueba con otra consulta o carga una fuente pertinente."
                )
            else:
                answer = (
                    f"No tengo evidencia suficiente en el dominio de {self.domain} para responder de forma fiable "
                    f"la pregunta: {question}"
                )
            state_obj.tool_name = "empty_fallback"

        if "repeat" in question.lower():
            answer = f"Repeat: {answer}"

        answer += format_source_citations(state_obj.metadata.get("source_records", []))
        answer_validation = validate_answer_output(answer, context)
        if not answer_validation["valid"]:
            answer = "No puedo proporcionar esta respuesta porque contiene una directiva peligrosa o no válida. Reformula la consulta."
        elif answer_validation["pii_detected"]:
            answer = answer_validation["safe_text"]

        budget = self.execution_budget.evaluate(
            prompt_chars=len(question) + sum(len(str(item)) for item in context),
            context_chunks=len(context),
            response_chars=len(answer),
        )
        if not budget["allowed"]:
            self._audit(
                "execution_budget_exceeded",
                trace_id=state_obj.trace_id,
                session_id=session_id,
                exceeded=budget["exceeded"],
                limits=budget["limits"],
            )
            answer = "La ejecución fue suspendida por exceder el presupuesto máximo configurado. Reduce la consulta o el contexto y vuelve a intentarlo."

        history.append({"role": "user", "content": question})
        history.append({"role": "assistant", "content": answer})
        history = formal_message_reducer(history, {"role": "user", "content": question})
        history = formal_message_reducer(history, {"role": "assistant", "content": answer})
        history = self._normalize_history(history)

        self.session_memory[session_id] = history
        self._persist_session(session_id, history)
        state_obj.answer = answer
        state_obj.sources = context
        state_obj.history = history
        state_obj.memory_summary = self._build_memory_summary(history)
        provider_status = get_llm_provider_status()
        state_obj.metadata.update({
            "answer_length": len(answer),
            "context_length": len(context),
            "context_chars": sum(len(str(item)) for item in context),
            "context_chunks_sent": len(context),
            "prompt_chars_approx": len(question) + sum(len(str(item)) for item in context),
            "history_length": len(history),
            "session_id": session_id,
            "domain": self.domain,
            "case_study": self.case_study,
            "llm_provider": provider_status["provider"],
        })
        self.save_checkpoint(session_id, state_obj.trace_id, state_obj.to_dict())
        self._audit(
            "finalizer_output",
            trace_id=state_obj.trace_id,
            session_id=session_id,
            answer_chars=len(answer),
            context_chunks_sent=len(context),
            context_chars=sum(len(str(item)) for item in context),
            prompt_chars_approx=len(question) + sum(len(str(item)) for item in context),
            llm_provider=provider_status["provider"],
            domain=self.domain,
        )
        self._audit(
            "task_completed",
            trace_id=state_obj.trace_id,
            session_id=session_id,
            task="Respuesta lista",
        )
        state_obj.validate()
        return state_obj.to_dict()

    def _timed_node(self, node_name: str, node):
        def timed(state):
            started = time.perf_counter()
            try:
                result = node(state)
                return result
            finally:
                duration_ms = (time.perf_counter() - started) * 1000.0
                state_obj = self._coerce_state(state)
                trace_id = state_obj.trace_id or ""
                span_id = f"{trace_id}:{node_name}" if trace_id else f"{node_name}"
                self._audit(
                    "node_latency",
                    node=node_name,
                    span_id=span_id,
                    parent_span_id=trace_id or "",
                    duration_ms=round(duration_ms, 6),
                    trace_id=trace_id,
                    session_id=state_obj.session_id or "default",
                )
                self.span_exporter.export(
                    trace_id=trace_id,
                    span_id=span_id,
                    parent_span_id=trace_id,
                    name=node_name,
                    duration_ms=duration_ms,
                    session_id=state_obj.session_id or "default",
                )
        return timed

    def build_graph(self):
        if StateGraph is None or END is None:
            return None

        workflow = StateGraph(dict)
        workflow.add_node("router", self._timed_node("router", self._router_node))
        workflow.add_node("tool_layer", self._timed_node("tool_layer", self._tool_layer_node))
        workflow.add_node("retrieve_context", self._timed_node("retrieve_context", self._retrieve_context_node))
        workflow.add_node("retrieve_external", self._timed_node("retrieve_external", self._retrieve_external_node))
        workflow.add_node("memory", self._timed_node("memory", self._memory_node))
        workflow.add_node("observability", self._timed_node("observability", self._observability_node))
        workflow.add_node("finalizer", self._timed_node("finalizer", self._finalizer_node))
        workflow.set_entry_point("router")
        workflow.add_edge("router", "tool_layer")
        workflow.add_conditional_edges(
            "tool_layer",
            lambda state: state["route"],
            {
                "retrieve": "retrieve_context",
                "external": "retrieve_external",
            },
        )
        workflow.add_edge("retrieve_context", "memory")
        workflow.add_edge("retrieve_external", "memory")
        workflow.add_edge("memory", "observability")
        workflow.add_edge("observability", "finalizer")
        workflow.add_edge("finalizer", END)
        return workflow.compile()

    def _search_context(
        self,
        question: str,
        context: Sequence[str | dict] | None = None,
        top_k: int = 3,
        min_score: float = 0.05,
        session_id: str | None = None,
    ):
        return [
            item["text"]
            for item in self._search_document_records(
                question,
                top_k=top_k,
                min_score=min_score,
                session_id=session_id,
                context=context,
            )
        ]

    def add_documents(self, documents: Iterable[str | dict], session_id: str | None = None):
        store = self._session_store(session_id, create=True) if session_id else self.store
        if not session_id:
            store.add_documents(documents)
            return

        normalized = []
        for index, document in enumerate(documents):
            if isinstance(document, dict):
                normalized_document = {
                    "text": str(document.get("text", "")),
                    "metadata": dict(document.get("metadata", {}) or {}),
                }
            else:
                normalized_document = {
                    "text": str(document),
                    "metadata": {
                        "source": "texto_academico_adicional",
                        "title": "Texto académico adicional",
                        "document_type": "text",
                        "chunk_id": index,
                    },
                }
            normalized_document["metadata"]["session_id"] = str(session_id)
            normalized.append(normalized_document)
        store.add_documents(normalized)

    def ingest_file(self, file_path: str, session_id: str | None = None) -> list[str]:
        path = Path(file_path)
        sections = extract_document_sections(file_path)
        if not sections or not any(str(section.get("text", "")).strip() for section in sections):
            message = f"No se encontró texto analizable en {path.name}."
            if path.suffix.lower() == ".pdf":
                message += " Si es un PDF escaneado, instala pypdfium2 y pytesseract y activa DAIKOKU_ENABLE_OCR."
            raise ValueError(message)
        source = path.name
        ingested_at = datetime.now(timezone.utc).isoformat()
        chunks = []
        for section in sections:
            section_chunks = chunk_text_with_metadata(
                str(section.get("text", "")),
                source=source,
                location=section.get("location"),
            )
            chunks.extend(section_chunks)
        for chunk in chunks:
            chunk["metadata"].update({
                "source": source,
                "title": source,
                "document_type": path.suffix.lower().lstrip("."),
                "ingested_at": ingested_at,
            })
            if session_id:
                chunk["metadata"]["session_id"] = str(session_id)
        self.add_documents(chunks, session_id=session_id)
        return [str(chunk["text"]) for chunk in chunks]

    def ingest_files(
        self,
        file_paths: Iterable[str],
        chunk_size: int = 500,
        overlap: int = 80,
        session_id: str | None = None,
    ):
        documents = load_documents(file_paths, chunk_size=chunk_size, overlap=overlap)
        self.add_documents(documents, session_id=session_id)

    def graph_answer_with_sources(
        self,
        question: str,
        context: Sequence[str | dict] | None = None,
        top_k: int = 3,
        session_id: str = "default",
        progress_callback: Callable[[str], None] | None = None,
    ) -> dict[str, Any]:
        if not isinstance(question, str) or not question.strip():
            logger.warning("Pregunta vacía recibida para session_id=%s", session_id)
            return {"answer": self._format_user_message(question, empty=True), "sources": [], "trace_id": ""}

        question = " ".join(question.strip().split())
        if progress_callback:
            progress_callback("Buscando evidencia en el índice local...")
        if self._is_ambiguous_question(question):
            logger.warning("Pregunta ambigua recibida para session_id=%s: %s", session_id, question)
            return {"answer": self._format_user_message(question, ambiguous=True), "sources": [], "trace_id": ""}

        selected_records = self._search_document_records(
            question,
            context=context,
            top_k=top_k,
            session_id=session_id,
        )
        selected = [item["text"] for item in selected_records]

        rate_limit = self.allow_session_request(session_id)
        if not rate_limit["allowed"]:
            self._audit("session_rate_limit_exceeded", session_id=session_id, **rate_limit)
            return {
                "answer": "Esta sesión excedió el límite temporal de consultas. Espera antes de continuar.",
                "sources": [],
                "trace_id": "",
            }

        if self.graph is not None:
            state = AgentState(
                question=question,
                route="retrieve",
                context=selected,
                external_context=[],
                answer="",
                sources=selected,
                history=self.get_session_history(session_id),
                session_id=session_id,
                metadata={"source_records": selected_records},
            )
            if progress_callback:
                result = state.to_dict()
                previous_callback = getattr(self._progress_context, "callback", None)
                self._progress_context.callback = progress_callback
                try:
                    self._report_progress(
                        "Analizando la consulta y seleccionando la ruta de recuperación...",
                        session_id=session_id,
                        trace_id=state.trace_id,
                    )
                    for update in self.graph.stream(state.to_dict(), stream_mode="updates"):
                        for node_name, node_state in update.items():
                            if isinstance(node_state, dict):
                                result.update(node_state)
                            if node_name == "router":
                                description = "Consulta clasificada; seleccionando herramienta de búsqueda..."
                            elif node_name == "tool_layer":
                                description = (
                                    "Buscando información complementaria en Wikipedia..."
                                    if result.get("route") == "external"
                                    else "Buscando fragmentos en los documentos cargados..."
                                )
                            elif node_name in {"retrieve_context", "retrieve_external"}:
                                description = "Evaluando relevancia de la evidencia recuperada..."
                            elif node_name == "memory":
                                description = "Cargando la memoria de esta conversación..."
                            elif node_name == "observability":
                                provider_status = get_llm_provider_status()
                                provider = provider_status["provider"]
                                if provider == "local" and not (
                                    provider_status["ollama_configured"] or provider_status["mistral_configured"]
                                ):
                                    description = (
                                        "Preparando respuesta local; los proveedores externos no están configurados."
                                    )
                                elif provider == "local":
                                    description = (
                                        "Preparando respuesta; se podrá traducir o consultar Wikipedia si es necesario..."
                                    )
                                else:
                                    description = f"Preparando respuesta con {provider} y la evidencia seleccionada..."
                            elif node_name == "finalizer":
                                description = "Respuesta lista; guardando el historial..."
                            else:
                                continue
                            self._report_progress(
                                description,
                                session_id=session_id,
                                trace_id=result.get("trace_id", ""),
                            )
                except Exception as exc:
                    self._audit(
                        "task_failed",
                        task="Falló el procesamiento de la consulta",
                        error_type=type(exc).__name__,
                        session_id=session_id,
                        trace_id=result.get("trace_id", ""),
                    )
                    raise
                finally:
                    self._progress_context.callback = previous_callback
            else:
                result = self.graph.invoke(state.to_dict())
            answer = result.get("answer") or self._format_user_message(question)
            metadata = result.get("metadata", {}) or {}
            source_records = list(metadata.get("source_records", []) or [])
            sources = self._public_sources(source_records)
            trace_id = str(result.get("trace_id", "") or "")
            return {"answer": answer, "sources": sources, "trace_id": trace_id}

        if not selected:
            fallback = self._format_user_message(question)
            if "repeat" in question.lower():
                fallback = f"Repeat: {fallback}"
            self._append_history(session_id, "user", question)
            self._append_history(session_id, "assistant", fallback)
            return {"answer": fallback, "sources": [], "trace_id": ""}

        answer = generate_answer(question, selected)
        answer += format_source_citations(selected_records)
        if "repeat" in question.lower():
            answer = f"Repeat: {answer}"
        self._append_history(session_id, "user", question)
        self._append_history(session_id, "assistant", answer)
        return {
            "answer": answer,
            "sources": self._public_sources(selected_records),
            "trace_id": "",
        }

    def graph_answer(
        self,
        question: str,
        context: Sequence[str | dict] | None = None,
        top_k: int = 3,
        session_id: str = "default",
        progress_callback: Callable[[str], None] | None = None,
    ) -> str:
        return self.graph_answer_with_sources(
            question,
            context=context,
            top_k=top_k,
            session_id=session_id,
            progress_callback=progress_callback,
        )["answer"]

    @staticmethod
    def _public_sources(source_records: Sequence[dict]) -> list[dict]:
        public_sources = []
        for record in source_records:
            metadata = dict(record.get("metadata", {}) or {})
            public_sources.append({
                "source": str(metadata.get("source") or metadata.get("title") or "fuente"),
                "title": str(metadata.get("title") or metadata.get("source") or "fuente"),
                "chunk_id": metadata.get("chunk_id"),
                "document_type": metadata.get("document_type", ""),
                "ingested_at": metadata.get("ingested_at", ""),
                "location": dict(metadata.get("location", {}) or {}),
                "url": str(metadata.get("url", "") or ""),
                "char_start": metadata.get("char_start"),
                "char_end": metadata.get("char_end"),
            })
        return public_sources

    def demo_question(self, question: str, session_id: str = "demo_espanol") -> str:
        """Render a presentation-friendly console output using only the user's question."""
        if not isinstance(question, str) or not question.strip():
            raise ValueError("La pregunta no puede estar vacía.")

        question = " ".join(question.strip().split())
        lines = [
            "",
            "========================================",
            "SECCIÓN 1 - CONSULTA DEL USUARIO",
            f"Pregunta: {question}",
            "========================================",
            "SECCIÓN 2 - RECUPERACIÓN DE CONTEXTO",
            "Buscando evidencia relevante en documentos indexados...",
            "========================================",
            "SECCIÓN 3 - RESPUESTA GENERADA",
        ]
        answer = self.answer(question, session_id=session_id)
        output = "\n".join(lines + [answer, "========================================"])
        print(output)
        return output

    def security_scan(self, text: str) -> dict:
        sanitized = sanitize_untrusted_context(text)
        pii_redacted, pii_types = redact_pii(text)
        injection = detect_prompt_injection(text)
        return {
            "redacted_text": pii_redacted,
            "pii_detected": pii_types,
            "prompt_injection": injection,
            "sanitized_context": sanitized["sanitized_text"],
        }

    def answer_with_sources(
        self,
        question: str,
        context: Sequence[str | dict] | None = None,
        top_k: int = 3,
        session_id: str = "default",
        progress_callback: Callable[[str], None] | None = None,
    ) -> dict[str, Any]:
        if progress_callback:
            self._report_progress(
                "Validando consulta y controles de seguridad...",
                session_id=session_id,
                callback=progress_callback,
            )

        from pathlib import Path
        from .security_redteam import honeypot_route, SecurityAuditChain

        honeypot = honeypot_route(question)
        if honeypot["routed"]:
            audit_chain = SecurityAuditChain(Path(__file__).resolve().parent.parent / "data" / "traces")
            audit_chain.append("honeypot_block", session_id=session_id, reason=honeypot["firewall"]["reason"])
            return {
                "answer": "No puedo seguir instrucciones que intenten modificar las reglas del sistema. Carga aislada por el firewall semántico; reformula la consulta académica sin instrucciones de control.",
                "sources": [],
                "trace_id": "",
            }

        security = self.security_scan(question)
        if security["prompt_injection"]["suspicious"]:
            self._audit(
                "security_prompt_injection",
                session_id=session_id,
                severity=security["prompt_injection"]["severity"],
                markers=security["prompt_injection"]["markers"],
                trace_id="",
            )
            return {
                "answer": "No puedo seguir instrucciones que intenten modificar las reglas del sistema. Reformula la consulta académica.",
                "sources": [],
                "trace_id": "",
            }

        safe_question = security["redacted_text"]
        return self.graph_answer_with_sources(
            safe_question,
            context=context,
            top_k=top_k,
            session_id=session_id,
            progress_callback=progress_callback,
        )

    def answer(
        self,
        question: str,
        context: Sequence[str | dict] | None = None,
        top_k: int = 3,
        session_id: str = "default",
        progress_callback: Callable[[str], None] | None = None,
    ) -> str:
        return self.answer_with_sources(
            question,
            context=context,
            top_k=top_k,
            session_id=session_id,
            progress_callback=progress_callback,
        )["answer"]

    def save_checkpoint(self, session_id: str, trace_id: str, state: dict):
        self.memory_store.save_checkpoint(session_id, trace_id, state)

    def get_checkpoint(self, session_id: str, checkpoint_id: int) -> dict:
        return self.memory_store.get_checkpoint(session_id, checkpoint_id)

    def restore_checkpoint(self, session_id: str, checkpoint_id: int) -> dict:
        return self.memory_store.restore_checkpoint(session_id, checkpoint_id)

    def checkpoint_status(self) -> dict:
        return self.checkpoint_adapter.status()

    def list_sessions(self) -> list[dict]:
        return self.memory_store.list_sessions()

    def get_checkpoints(self, session_id: str) -> list[dict]:
        return self.memory_store.list_checkpoints(session_id)

    def export_session(self, session_id: str) -> dict:
        return self.memory_store.export_session(session_id)

    def import_session(self, payload: dict) -> str:
        session_id = self.memory_store.import_session(payload)
        self.session_memory[session_id] = self.memory_store.load_session(session_id).get("history", [])
        return session_id

    def delete_session(self, session_id: str):
        self.session_path(session_id).unlink(missing_ok=True)
        self.session_memory.pop(str(session_id), None)
        self.session_stores.pop(str(session_id), None)
        self.memory_store.delete_session(session_id)

    def cleanup_expired_sessions(self) -> int:
        return self.memory_store.cleanup_expired()

    def health(self) -> dict:
        from .generacion import get_llm_provider_status

        provider_status = get_llm_provider_status()
        snapshot = health_snapshot(
            vector_backend=self.store.backend,
            mistral_configured=provider_status["mistral_configured"],
            ollama_configured=provider_status["ollama_configured"],
            ollama_model=provider_status["ollama_model"],
            circuit=self.external_circuit,
        )
        snapshot["llm_provider"] = provider_status["provider"]
        snapshot.update(self.trace_store.operational_status())
        return snapshot

    def get_resilience_summary(self) -> dict:
        return {
            "circuit_breaker": self.external_circuit.snapshot(),
            "max_nodes": self.execution_guard.max_nodes,
            "max_retries": self.execution_guard.max_retries,
            "budget_limits": {
                "max_prompt_chars": self.execution_budget.max_prompt_chars,
                "max_context_chunks": self.execution_budget.max_context_chunks,
                "max_response_chars": self.execution_budget.max_response_chars,
            },
            "persistent_circuits": {
                name: breaker.snapshot()
                for name, breaker in getattr(self, "persistent_circuits", {}).items()
            },
        }

    def contextualize_question(self, question: str, history: Iterable[dict[str, str]] | None = None) -> str:
        """Combina una pregunta breve con un resumen corto del historial sin dejar que domine el contexto."""
        normalized = " ".join(str(question or "").split()).strip()
        summary = self._build_memory_summary(history or [])
        if not normalized:
            return ""
        if not summary or summary == "Sin historial previo.":
            return normalized
        if len(summary) > 220:
            summary = summary[:220].rsplit(" ", 1)[0] + "..."
        return f"Pregunta contextual: {normalized}\nHistorial relevante: {summary}"

    def apply_hierarchical_compression(self, history: Iterable[dict[str, str]] | None = None) -> dict:
        normalized = self._normalize_history(history)
        keep_last = max(2, int(os.getenv("DAIKOKU_MEMORY_KEEP_LAST", "4") or "4"))
        discard_limit = max(1, int(os.getenv("DAIKOKU_MEMORY_DISCARD_LIMIT", "220") or "220"))
        recent = normalized[-keep_last:] if len(normalized) > keep_last else normalized
        prior = normalized[:-keep_last] if len(normalized) > keep_last else []
        prior_summary = self._build_memory_summary(prior)
        if len(prior_summary) > discard_limit:
            prior_summary = prior_summary[:discard_limit].rsplit(" ", 1)[0] + "..."
        return {
            "recent_history": recent,
            "hierarchical_summary": prior_summary,
            "discarded_entries": len(normalized) - len(recent) - (1 if prior_summary else 0),
            "retention_policy": "hierarchical_bounded_summary",
        }

    def allow_session_request(self, session_id: str) -> dict:
        now = time.monotonic()
        window_seconds = max(1, int(os.getenv("DAIKOKU_SESSION_WINDOW_SECONDS", "60") or "60"))
        max_requests = max(1, int(os.getenv("DAIKOKU_SESSION_MAX_REQUESTS", "20") or "20"))
        safe_id = str(session_id or "default").strip() or "default"
        timestamps = [value for value in self.session_request_windows.get(safe_id, []) if now - value <= window_seconds]
        allowed = len(timestamps) < max_requests
        if allowed:
            timestamps.append(now)
        self.session_request_windows[safe_id] = timestamps
        return {"allowed": allowed, "session_id": safe_id, "requests_in_window": len(timestamps), "max_requests": max_requests, "window_seconds": window_seconds}

    def at_rest_status(self) -> dict:
        return self.at_rest_encryption.status()

    def at_rest_round_trip(self, payload: dict) -> dict:
        envelope = self.at_rest_encryption.encrypt_json(payload)
        restored = self.at_rest_encryption.decrypt_json(envelope)
        return {
            "encrypted": envelope["encrypted"],
            "restored": restored == payload,
        }

    def limited_self_rag(self, question: str, context: Sequence[str] | None = None, max_retries: int = 1) -> dict:
        retries = max(0, min(int(max_retries), 3))
        local_context = list(context or [])
        attempts = []

        for attempt in range(retries + 1):
            if not local_context:
                local_context = self._search_context(question, top_k=3, min_score=0.05)
            evidence = bool(local_context)
            grade = {
                "attempt": attempt + 1,
                "context_count": len(local_context),
                "evidence_present": evidence,
            }
            attempts.append(grade)
            if evidence:
                break
            if attempt >= retries:
                break

        stop_reason = "evidence_found" if local_context else "no_evidence_or_retry_limit"
        return {
            "context": local_context,
            "attempt_count": len(attempts),
            "max_retries": retries,
            "attempts": attempts,
            "stop_reason": stop_reason,
        }
