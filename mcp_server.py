import os
import time
from datetime import UTC, datetime

from mcp.server.fastmcp import FastMCP
from pydantic import BaseModel, Field, ValidationError

from src.agente import DaikokuAgent, AgentState
from src.security import detect_prompt_injection, sanitize_untrusted_context


agent = DaikokuAgent()
mcp = FastMCP("Daikoku Academic MCP", instructions="Herramientas locales de lectura para búsqueda académica, memoria y observabilidad. No ejecutar mutaciones.")


class SearchInput(BaseModel):
    query: str = Field(min_length=1, max_length=4000)
    top_k: int = Field(default=3, ge=1, le=10)


class SessionInput(BaseModel):
    session_id: str = Field(default="default", min_length=1, max_length=120)


class ObservabilityInput(SessionInput):
    authorization_token: str | None = Field(default=None, max_length=512)


class BenchmarkInput(BaseModel):
    query_count: int = Field(default=5, ge=1, le=20)
    top_k: int = Field(default=3, ge=1, le=10)
    authorization_token: str | None = Field(default=None, max_length=512)


class ExternalInput(BaseModel):
    query: str = Field(min_length=1, max_length=4000)
    top_k: int = Field(default=2, ge=1, le=10)


class LangGraphContextInput(BaseModel):
    query: str = Field(min_length=1, max_length=4000)
    top_k: int = Field(default=3, ge=1, le=10)
    trace_id: str = Field(default="", max_length=200)


def _authorized_admin(token: str | None) -> bool:
    expected = os.getenv("DAIKOKU_MCP_ADMIN_TOKEN") or os.getenv("DAIKOKU_API_TOKEN")
    if not expected:
        return True
    return bool(token) and token == expected


def _sanitize_arguments(arguments: dict) -> dict:
    sanitized = {}
    for key, value in arguments.items():
        if key.lower() in {"authorization_token", "token", "api_key", "secret", "password"}:
            sanitized[key] = "[REDACTED]" if value else None
        elif isinstance(value, str):
            sanitized[key] = sanitize_untrusted_context(value)["sanitized_text"][:4000]
        else:
            sanitized[key] = value
    return sanitized


def mcp_audit(tool_name: str, arguments: dict, started: float, error: str | None = None) -> dict:
    return {
        "timestamp_utc": datetime.now(UTC).isoformat(),
        "tool": tool_name,
        "arguments": arguments,
        "duration_ms": round((time.perf_counter() - started) * 1000.0, 6),
        "error": error,
    }


@mcp.tool()
def buscar_documentos(query: str, top_k: int = 3) -> dict:
    """Busca fragmentos académicos relevantes en el índice local de Daikoku."""
    started = time.perf_counter()
    try:
        payload = SearchInput(query=query, top_k=top_k)
    except ValidationError as exc:
        audit = mcp_audit("buscar_documentos", _sanitize_arguments({"query": query, "top_k": top_k}), started, "invalid_input")
        agent._audit("mcp_tool", **audit)
        return {"ok": False, "results": [], "error": "invalid_input", "details": exc.errors(include_url=False)}

    injection = detect_prompt_injection(payload.query)
    if injection["suspicious"]:
        audit = mcp_audit("buscar_documentos", _sanitize_arguments(payload.model_dump()), started, "prompt_injection")
        agent._audit("mcp_tool", **audit)
        return {"ok": False, "results": [], "error": "prompt_injection"}

    results = agent.buscar_documentos(payload.query.strip(), top_k=payload.top_k)
    audit = mcp_audit("buscar_documentos", _sanitize_arguments(payload.model_dump()), started)
    agent._audit("mcp_tool", **audit)
    return {"ok": True, "results": results, "count": len(results)}


@mcp.tool()
def obtener_historial_sesion(session_id: str = "default") -> dict:
    """Obtiene el historial persistente de una sesión académica existente."""
    started = time.perf_counter()
    try:
        payload = SessionInput(session_id=session_id)
    except ValidationError as exc:
        audit = mcp_audit("obtener_historial_sesion", {"session_id": session_id}, started, "invalid_input")
        agent._audit("mcp_tool", **audit)
        return {"ok": False, "session": {}, "error": "invalid_input", "details": exc.errors(include_url=False)}

    exported = agent.export_session(payload.session_id)
    audit = mcp_audit("obtener_historial_sesion", _sanitize_arguments(payload.model_dump()), started)
    agent._audit("mcp_tool", **audit)
    return {"ok": bool(exported), "session": exported}


@mcp.tool()
def obtener_observabilidad(session_id: str = "default", authorization_token: str | None = None) -> dict:
    """Obtiene observabilidad protegida de una sesión y su trazabilidad persistente."""
    started = time.perf_counter()
    try:
        payload = ObservabilityInput(session_id=session_id, authorization_token=authorization_token)
    except ValidationError as exc:
        audit = mcp_audit("obtener_observabilidad", {"session_id": session_id}, started, "invalid_input")
        agent._audit("mcp_tool", **audit)
        return {"ok": False, "summary": {}, "error": "invalid_input", "details": exc.errors(include_url=False)}

    if not _authorized_admin(payload.authorization_token):
        audit = mcp_audit("obtener_observabilidad", _sanitize_arguments(payload.model_dump()), started, "unauthorized")
        agent._audit("mcp_tool", **audit)
        return {"ok": False, "summary": {}, "error": "unauthorized"}

    summary = agent.get_observability_summary(payload.session_id)
    persistent = agent.get_persistent_session_events(payload.session_id)
    audit = mcp_audit("obtener_observabilidad", _sanitize_arguments(payload.model_dump()), started)
    agent._audit("mcp_tool", **audit)
    return {"ok": True, "summary": summary, "persistent_events": persistent}


@mcp.tool()
def obtener_health() -> dict:
    """Obtiene el estado local de vector store y proveedores sin revelar claves."""
    started = time.perf_counter()
    health = agent.health()
    audit = mcp_audit("obtener_health", {}, started)
    agent._audit("mcp_tool", **audit)
    return {"ok": True, "health": health}


@mcp.tool()
def benchmark_retrieval(query_count: int = 5, top_k: int = 3, authorization_token: str | None = None) -> dict:
    """Ejecuta una comparación ligera de recuperación usando consultas académicas controladas."""
    started = time.perf_counter()
    try:
        payload = BenchmarkInput(query_count=query_count, top_k=top_k, authorization_token=authorization_token)
    except ValidationError as exc:
        audit = mcp_audit("benchmark_retrieval", {"query_count": query_count, "top_k": top_k}, started, "invalid_input")
        agent._audit("mcp_tool", **audit)
        return {"ok": False, "benchmark": [], "error": "invalid_input", "details": exc.errors(include_url=False)}

    if not _authorized_admin(payload.authorization_token):
        audit = mcp_audit("benchmark_retrieval", _sanitize_arguments(payload.model_dump()), started, "unauthorized")
        agent._audit("mcp_tool", **audit)
        return {"ok": False, "benchmark": [], "error": "unauthorized"}

    queries = [
        "¿Qué son las redes neuronales?",
        "¿Cómo aprende el aprendizaje automático?",
        "¿Qué hace RAG en el proyecto?",
        "¿Para qué sirven los embeddings?",
        "¿Cómo separa LangGraph las responsabilidades del agente?",
    ][:payload.query_count]
    benchmark = agent.benchmark_retrieval(queries, top_k=payload.top_k)
    audit = mcp_audit("benchmark_retrieval", _sanitize_arguments(payload.model_dump()), started)
    agent._audit("mcp_tool", **audit)
    return {"ok": True, "benchmark": benchmark}


@mcp.tool()
def buscar_contexto_externo(query: str, top_k: int = 2) -> dict:
    """Busca contexto externo complementario, limitado a resultados relevantes de Wikipedia."""
    started = time.perf_counter()
    try:
        payload = ExternalInput(query=query, top_k=top_k)
    except ValidationError as exc:
        audit = mcp_audit("buscar_contexto_externo", _sanitize_arguments({"query": query, "top_k": top_k}), started, "invalid_input")
        agent._audit("mcp_tool", **audit)
        return {"ok": False, "results": [], "error": "invalid_input", "details": exc.errors(include_url=False)}

    if detect_prompt_injection(payload.query)["suspicious"]:
        audit = mcp_audit("buscar_contexto_externo", _sanitize_arguments(payload.model_dump()), started, "prompt_injection")
        agent._audit("mcp_tool", **audit)
        return {"ok": False, "results": [], "error": "prompt_injection"}

    results = agent.buscar_contexto_externo(payload.query.strip(), top_k=payload.top_k)
    audit = mcp_audit("buscar_contexto_externo", _sanitize_arguments(payload.model_dump()), started)
    agent._audit("mcp_tool", **audit)
    return {"ok": True, "results": results, "count": len(results)}


@mcp.tool()
def usar_langgraph_contexto(query: str, top_k: int = 3, trace_id: str = "") -> dict:
    """Usa LangGraph como orquestador principal y devuelve solo el estado y la respuesta resultantes."""
    started = time.perf_counter()
    try:
        payload = LangGraphContextInput(query=query, top_k=top_k, trace_id=trace_id)
    except ValidationError as exc:
        audit = mcp_audit("usar_langgraph_contexto", _sanitize_arguments({"query": query, "top_k": top_k}), started, "invalid_input")
        agent._audit("mcp_tool", **audit)
        return {"ok": False, "error": "invalid_input", "details": exc.errors(include_url=False)}

    if detect_prompt_injection(payload.query)["suspicious"]:
        audit = mcp_audit("usar_langgraph_contexto", _sanitize_arguments(payload.model_dump()), started, "prompt_injection")
        agent._audit("mcp_tool", **audit)
        return {"ok": False, "error": "prompt_injection"}

    if payload.trace_id:
        state = AgentState(question=payload.query.strip(), session_id="mcp_langgraph", trace_id=payload.trace_id)
    else:
        state = AgentState(question=payload.query.strip(), session_id="mcp_langgraph")

    answer = agent.graph_answer(payload.query.strip(), top_k=payload.top_k, session_id=state.session_id)
    audit = mcp_audit("usar_langgraph_contexto", _sanitize_arguments({"query": payload.query, "top_k": payload.top_k, "trace_id": payload.trace_id}), started)
    agent._audit("mcp_tool", **audit)
    return {"ok": True, "answer": answer, "session_id": state.session_id, "trace_id": payload.trace_id or "generated_by_agent"}


if __name__ == "__main__":
    mcp.run()
