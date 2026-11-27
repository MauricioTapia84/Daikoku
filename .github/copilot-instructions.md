# Daikoku repository instructions

## Project overview

Daikoku is a Spanish-facing academic RAG assistant. It combines local document retrieval, LangGraph workflow orchestration, session memory, Ollama-first/Mistral-fallback generation, traceability, FastAPI/SSE, a Gradio UI, an MCP read-only server, and Docker deployment. Treat local evidence and persisted session data as the source of truth.

The repository already has general agent guidance in `AGENTS.md`; keep this file and `AGENTS.md` consistent. `README.md`, `docs/markdown/benchmark_retrieval.md`, and `docs/markdown/observabilidad_produccion.md` describe the expected behavior for setup, retrieval, and observability.

## Environment and commands

Use Python 3.12 and Windows/PowerShell-compatible `Path` operations.

From the repository root:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
docker compose config --quiet
docker compose up -d --build
docker compose ps
python -m unittest tests.test_daikoku -q
```

Run one test by its fully qualified unittest name:

```powershell
python -m unittest tests.test_daikoku.TestDaikoku.test_agent_answer -v
```

There is no configured pytest, Ruff, Flake8, or mypy command. The CI and project validation use the unittest suite plus Docker Compose validation:

```powershell
python -m unittest tests.test_daikoku -q
docker compose config --quiet
```

Docker development stack:

```powershell
docker compose up -d --build
docker compose ps
docker compose down
```

`.env.example` selects local generation and contains no credentials. Keep `.env` untracked; blank API tokens are suitable only for local development. `docker compose down` preserves named volumes; avoid `docker compose down -v` unless you intend to delete persisted sessions and traces.

The Compose stack exposes:

- Gradio: `7860`
- API: `8000`
- Streamlit: `8501`
- static HTML dashboard: `8080`
- MCP server: stdio/process service, not an HTTP port

Run components directly when Docker is not needed:

```powershell
python main.py
uvicorn api:app --reload
streamlit run dashboard.py --server.address=0.0.0.0 --server.port=8501
python mcp_server.py
```

Phase and evidence runners are under `tools/`. Relevant repository-provided examples include:

```powershell
python tools/run_phase1_baseline.py
python tools/run_phase2_evaluation.py
python tools/run_phase3_evaluation.py
python tools/run_phase4_evaluation.py
python tools/run_phase7_evaluation.py
python tools/run_phase8_chunk_benchmark.py
python tools/run_phase10_evaluation.py
python tools/run_phase11_evaluation.py
```

Do not invent a benchmark or evidence result; run the corresponding tool and preserve its generated JSON/CSV under `docs/data/evidence/`. See [docs/README.md](docs/README.md) for the documentation folder map and local run instructions.

## Architecture

### Core agent and graph

`src/agente.py` owns `AgentState`, `DaikokuAgent`, LangGraph orchestration, routing, tool dispatch, memory, security, resilience, telemetry, and persistence.

The graph flow is:

`router -> tool_layer -> retrieve_context | retrieve_external -> memory -> observability -> finalizer`

Nodes use `AgentState` as their state contract. Before changing state fields or node transitions, use `AgentState.from_dict()` and `DaikokuAgent.validate_workflow_state()` so malformed route, session, tool, context, or history data is rejected early.

`DaikokuAgent.answer()` is a convenience entry point used by the UIs and API. `DaikokuAgent.graph_answer()` is the LangGraph path and includes ambiguity/rate-limit handling. Preserve both paths and their fallback behavior when modifying orchestration.

### Retrieval and ingestion

`src/ingesta.py` extracts and normalizes `.txt`, `.md`, `.rst`, `.csv`, PDF, DOCX, XLSX, XLS, and PPTX input. Prefer `chunk_text_with_metadata()` for new ingestion paths so traceable metadata remains attached to chunks.

`src/retrieval.py` implements `VectorStore` and hybrid retrieval. FAISS is the preferred backend when available, Chroma is an optional alternative, and in-memory cosine/token-overlap similarity is the fallback. Code that adds retrieval behavior must not assume FAISS or Chroma is installed.

Retrieved chunks must retain `source`, `title`, `chunk_id`, `document_type`, and `ingested_at` metadata when applicable. Preserve the metadata in agent context and benchmark output.

`src/embeddings.py` defines embedding and cosine behavior. `src/quality.py` contains retrieval and answer quality metrics.

### Generation

`src/generacion.py` selects `ollama`, `mistral`, or `local` using `DAIKOKU_LLM_PROVIDER`. Ollama uses `OLLAMA_BASE_URL`, `OLLAMA_MODEL`, and `OLLAMA_TIMEOUT_MS`; Mistral uses `MISTRAL_API_KEY`. Generation must remain evidence-grounded and must fall back locally when Ollama/Mistral fail.

Do not make provider network access a requirement for unit tests. Mock provider SDK calls as in `tests/test_daikoku.py`.

### Memory and persistence

`src/memory_store.py` persists sessions and checkpoints in SQLite. `data/memory.db` is runtime state; session JSON files live in `data/sessions/` and traces live in `data/traces/`. Compose mounts these directories in named volumes.

Short-term history is capped at 20 entries. Long-term memory summarizes earlier history. When changing memory behavior, keep `formal_message_reducer()` deduplication and session TTL behavior in mind.

### Interfaces

- `main.py`: Gradio chat UI on port `7860`.
- `api.py`: FastAPI REST/SSE API on port `8000`, including auth, roles, rate limits, session export, traces, health, resilience, and `X-Trace-ID`.
- `dashboard.py`: Streamlit dashboard on port `8501`.
- `web/`: static dashboard served on port `8080`.
- `mcp_server.py`: FastMCP read-only tools for local search, session history, observability, benchmark, external retrieval, and LangGraph context.

The API and MCP surfaces must preserve session and trace correlation. MCP tools must remain read-only unless a new mutation is explicitly authorized and justified.

## Key conventions

- Keep all user-facing and prompt content in the repository's Spanish academic context unless a test or API contract requires English.
- Every request should carry `session_id` and `trace_id` where applicable. Add trace events for each significant node or tool execution and avoid logging secrets or complete sensitive content.
- Apply PII redaction, prompt-injection detection, context sanitization, tool-policy validation, output validation, retries, and circuit-breaker behavior from `src/security.py`, `src/resilience.py`, and `src/persistent_circuit.py`.
- External providers are fallbacks. A provider failure must return a safe local answer rather than breaking the workflow or test suite.
- Preserve the existing metadata and response shapes; tests assert provider selection, fallback, graph routing, memory continuity, retrieval metadata, and quality metrics.
- Use UTF-8 for text reads/writes and `ensure_ascii=False` when serializing Spanish JSON.
- Runtime SQLite/session/trace files are data, not source. Do not edit historical evidence to hide failures.
- Docker changes require `docker compose config --quiet`; HTTP changes should also be checked against `/health` and relevant session/trace endpoints.
- Retrieval changes must report Precision@k, Recall@k, MRR, nDCG, latency, and before/after results in `docs/data/evidence/` when an evaluation runner can produce them.
- Security changes require negative tests for PII, prompt injection, dangerous output, and tool-policy violations.
- Performance changes should preserve and record average, median, p95, maximum, throughput, and resource context.
- Evidence and checklist updates in `docs/markdown/checklist_evaluacion_progreso.md` require reproducible code, tests, and generated evidence. Do not mark a checklist item complete solely from intent or a test name.

## Secrets

Keep `.env` untracked and never print or commit API keys. Relevant variables include `DAIKOKU_LLM_PROVIDER`, `OLLAMA_BASE_URL`, `OLLAMA_MODEL`, `OLLAMA_TIMEOUT_MS`, `MISTRAL_API_KEY`, `DAIKOKU_API_TOKEN`, `DAIKOKU_MCP_ADMIN_TOKEN`, and `DAIKOKU_SESSION_TTL_DAYS`. Docker Compose loads `.env` for the UI, API, and MCP services.
