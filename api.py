import asyncio
import json
import os
import time
import uuid
from collections import deque
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from src.agente import DaikokuAgent


app = FastAPI(
    title="Daikoku API",
    description="API académica para recuperación, memoria y trazabilidad de Daikoku",
    version="1.0.0",
)

cors_origins = [
    origin.strip()
    for origin in os.getenv(
        "DAIKOKU_CORS_ORIGINS",
        "http://localhost:8080,http://127.0.0.1:8080",
    ).split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-API-Role", "X-Trace-ID"],
    expose_headers=["X-Trace-ID"],
)

agent = DaikokuAgent()
RATE_LIMIT_WINDOW_SECONDS = 60.0
RATE_LIMIT_REQUESTS = 20
rate_windows: dict[str, deque[float]] = {}


class AnswerRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=4000)
    session_id: str = Field(default="api", min_length=1, max_length=120)
    top_k: int = Field(default=3, ge=1, le=10)


class AnswerResponse(BaseModel):
    answer: str
    session_id: str
    trace_id: str | None = None
    sources: list[dict[str, Any]] = Field(default_factory=list)


class SessionExportResponse(BaseModel):
    session_id: str
    history: list[dict[str, Any]]
    memory_summary: str = ""
    created_at: str = ""
    updated_at: str = ""
    expires_at: str = ""


class HealthResponse(BaseModel):
    status: str
    vector_backend: str
    llm_provider: str
    mistral_configured: bool
    ollama_configured: bool
    ollama_model: str
    modules: dict[str, Any] = Field(default_factory=dict)
    last_task: dict[str, Any] | None = None


def require_api_token(x_api_token: str | None = Header(default=None)):
    expected = os.getenv("DAIKOKU_API_TOKEN")
    if not expected:
        return "development"
    if x_api_token != expected:
        raise HTTPException(status_code=401, detail="API token inválido")
    return "authorized"


def require_role(required: str):
    def dependency(request: Request, x_api_role: str | None = Header(default="reader")):
        role = str(x_api_role or "reader").strip().lower()
        hierarchy = {"reader": 1, "operator": 2, "administrator": 3}
        if hierarchy.get(role, 0) < hierarchy.get(required, 99):
            raise HTTPException(status_code=403, detail="Rol insuficiente")
        return role

    return dependency


def enforce_rate_limit(request: Request):
    key = request.client.host if request.client else "unknown"
    now = time.monotonic()
    window = rate_windows.setdefault(key, deque())
    while window and now - window[0] > RATE_LIMIT_WINDOW_SECONDS:
        window.popleft()
    if len(window) >= RATE_LIMIT_REQUESTS:
        raise HTTPException(status_code=429, detail="Rate limit excedido")
    window.append(now)


@app.middleware("http")
async def correlation_middleware(request: Request, call_next):
    trace_id = str(request.headers.get("x-trace-id") or uuid.uuid4()).strip()
    request.state.trace_id = trace_id
    try:
        response = await call_next(request)
    except HTTPException as exc:
        return StreamingResponse(
            content=iter([json.dumps({"error": exc.detail, "trace_id": trace_id}, ensure_ascii=False)]),
            status_code=exc.status_code,
            media_type="application/json",
            headers={"X-Trace-ID": trace_id},
        )
    except Exception:
        return StreamingResponse(
            content=iter([json.dumps({"error": "internal_server_error", "trace_id": trace_id}, ensure_ascii=False)]),
            status_code=500,
            media_type="application/json",
            headers={"X-Trace-ID": trace_id},
        )
    response.headers["X-Trace-ID"] = trace_id
    return response


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    trace_id = str(getattr(request.state, "trace_id", "") or uuid.uuid4())
    return StreamingResponse(
        content=iter([json.dumps({"error": "validation_error", "details": exc.errors(), "trace_id": trace_id}, ensure_ascii=False)]),
        status_code=422,
        media_type="application/json",
        headers={"X-Trace-ID": trace_id},
    )


@app.get("/health", response_model=HealthResponse)
def health():
    snapshot = agent.health()
    return HealthResponse(
        status=snapshot["status"],
        vector_backend=snapshot["vector_backend"] or "none",
        llm_provider=snapshot["llm_provider"],
        mistral_configured=snapshot["mistral_configured"],
        ollama_configured=snapshot["ollama_configured"],
        ollama_model=snapshot["ollama_model"],
        modules=snapshot.get("modules", {}),
        last_task=snapshot.get("last_task"),
    )


@app.post("/answer", response_model=AnswerResponse)
def answer(request: AnswerRequest, http_request: Request, _authorization: str = Depends(require_api_token), _role: str = Depends(require_role("reader"))):
    enforce_rate_limit(http_request)
    result = agent.answer_with_sources(
        request.question,
        top_k=request.top_k,
        session_id=request.session_id,
    )
    trace_events = agent.get_persistent_session_events(request.session_id)
    trace_id = result.get("trace_id") or next(
        (event.get("trace_id") for event in reversed(trace_events) if event.get("trace_id")),
        None,
    )
    return AnswerResponse(
        answer=result["answer"],
        session_id=request.session_id,
        trace_id=trace_id,
        sources=result["sources"],
    )


@app.get("/sessions")
def list_sessions(_authorization: str = Depends(require_api_token), _role: str = Depends(require_role("operator"))):
    return {"sessions": agent.list_sessions()}


@app.get("/sessions/{session_id}", response_model=SessionExportResponse)
def get_session(session_id: str, _authorization: str = Depends(require_api_token), _role: str = Depends(require_role("operator"))):
    exported = agent.export_session(session_id)
    if not exported:
        raise HTTPException(status_code=404, detail="Sesión no encontrada")
    return SessionExportResponse(
        session_id=exported["session_id"],
        history=exported.get("history", []),
        memory_summary=exported.get("memory_summary", ""),
        created_at=exported.get("created_at", ""),
        updated_at=exported.get("updated_at", ""),
        expires_at=exported.get("expires_at", ""),
    )


@app.delete("/sessions/{session_id}")
def delete_session(
    session_id: str,
    x_human_approval: str | None = Header(default=None),
    _authorization: str = Depends(require_api_token),
    _role: str = Depends(require_role("administrator")),
):
    if str(x_human_approval or "").strip().lower() != "approved":
        raise HTTPException(status_code=202, detail="Se requiere aprobación humana explícita")
    agent.delete_session(session_id)
    return {"deleted": True, "session_id": session_id}


@app.get("/traces/{trace_id}")
def get_trace(trace_id: str, _authorization: str = Depends(require_api_token), _role: str = Depends(require_role("operator"))):
    events = agent.get_trace(trace_id)
    if not events:
        raise HTTPException(status_code=404, detail="Trace no encontrado")
    return {"trace_id": trace_id, "events": events}


@app.get("/resilience")
def resilience(_authorization: str = Depends(require_api_token), _role: str = Depends(require_role("operator"))):
    return agent.get_resilience_summary()


@app.get("/stream")
async def stream_events(http_request: Request, session_id: str = "api", _authorization: str = Depends(require_api_token), _role: str = Depends(require_role("reader"))):
    async def event_generator():
        try:
            trace_id = str(getattr(http_request.state, "trace_id", "") or uuid.uuid4())
            yield f"event: trace\ndata: {json.dumps({'trace_id': trace_id}, ensure_ascii=False)}\n\n"
            events = agent.get_persistent_session_events(session_id)
            for event_index, event in enumerate(events, start=1):
                payload = json.dumps({"index": event_index, "event": event}, ensure_ascii=False)
                yield f"event: telemetry\ndata: {payload}\n\n"
                await asyncio.sleep(0)
            yield f"event: done\ndata: {json.dumps({'session_id': session_id, 'trace_id': trace_id}, ensure_ascii=False)}\n\n"
        except asyncio.CancelledError:
            agent._audit("api_stream_cancelled", session_id=session_id, trace_id=getattr(http_request.state, "trace_id", ""))
            raise

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-store", "X-Trace-ID": str(getattr(http_request.state, "trace_id", ""))},
    )


@app.post("/answer/stream")
def answer_stream(request: AnswerRequest, http_request: Request, _authorization: str = Depends(require_api_token), _role: str = Depends(require_role("reader"))):
    enforce_rate_limit(http_request)

    async def event_stream():
        try:
            trace_id = str(getattr(http_request.state, "trace_id", "") or uuid.uuid4())
            yield f"event: trace\ndata: {json.dumps({'trace_id': trace_id})}\n\n"
            await asyncio.sleep(0)
            result = agent.answer_with_sources(
                request.question,
                top_k=request.top_k,
                session_id=request.session_id,
            )
            answer_text = result["answer"]
            words = answer_text.split()
            for index in range(0, len(words), 8):
                chunk = " ".join(words[index:index + 8])
                yield f"event: answer\ndata: {json.dumps({'chunk': chunk}, ensure_ascii=False)}\n\n"
                await asyncio.sleep(0)
            yield f"event: done\ndata: {json.dumps({'session_id': request.session_id, 'trace_id': result.get('trace_id') or trace_id, 'sources': result['sources']}, ensure_ascii=False)}\n\n"
        except asyncio.CancelledError:
            agent._audit("api_answer_stream_cancelled", session_id=request.session_id, trace_id=getattr(http_request.state, "trace_id", ""))
            raise

    return StreamingResponse(event_stream(), media_type="text/event-stream", headers={"Cache-Control": "no-store", "X-Trace-ID": str(getattr(http_request.state, "trace_id", ""))})
