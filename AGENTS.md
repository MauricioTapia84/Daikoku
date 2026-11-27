# Instrucciones para agentes de Daikoku

## Alcance del proyecto

Daikoku es un asistente académico RAG. Prioriza respuestas sustentadas por documentos locales, mantiene continuidad por sesión y conserva trazabilidad reproducible. No trates la checklist adjunta como prueba automática: contrasta siempre cada casilla con código, pruebas y archivos de evidencia.

## Arquitectura y límites

- `src/agente.py`: estado formal `AgentState`, LangGraph, router, herramientas, memoria y orquestación. LangGraph orquesta el flujo; MCP expone herramientas de lectura y no reemplaza al grafo.
- `src/retrieval.py`: chunking, embeddings, FAISS/Chroma/fallback en memoria, búsqueda híbrida y métricas de recuperación.
- `src/generacion.py`: selección de proveedor (`ollama`, `mistral` o `local`) y generación con cita. Ollama es el principal; Mistral es el respaldo. Nunca registre claves ni contenido sensible completo.
- `src/memory_store.py`: persistencia SQLite de sesiones, resúmenes y checkpoints propios del proyecto.
- `src/telemetry.py` y `data/traces/traces.jsonl`: eventos persistidos, correlación por `session_id`/`trace_id` y redacción de secretos.
- `src/security.py`: PII, prompt injection, sanitización, política de herramientas y validación de salida.
- `src/resilience.py`: reintentos, clasificación de errores, circuit breaker y límites de ejecución.
- `main.py`: interfaz Gradio; `api.py`: FastAPI; `mcp_server.py`: servidor MCP; `dashboard.py` y `web/`: dashboards.
- `tools/`: ejecutores reproducibles por fase. `tests/test_daikoku.py`: suite principal.

## Convenciones obligatorias

- Conserva `AgentState` válido entre nodos: usa `AgentState.from_dict()` o `validate_workflow_state()` antes de asumir campos.
- Toda recuperación debe conservar metadata: `source`, `title`, `chunk_id`, `document_type` e `ingested_at` cuando aplique.
- Mantén la evidencia local como fuente principal; el contexto externo debe ser complementario y filtrado.
- Toda respuesta debe pasar por validación de seguridad y no ejecutar texto generado como comando.
- Toda consulta debe mantener `session_id` y `trace_id`; registra duración, nodo, resultado y configuración sin secretos.
- Usa Ollama local como proveedor principal y fallback basado en evidencia si Ollama/Mistral no están disponibles. No hagas que un proveedor remoto sea dependencia obligatoria de las pruebas.
- Conserva compatibilidad de Python Windows/PowerShell. Usa rutas basadas en `Path` y codificación UTF-8.
- Para cambios Python, conserva las clases y funciones existentes; añade pruebas unitarias antes o junto con la implementación.
- No modifiques evidencias históricas para ocultar fallos. Genera nuevas ejecuciones y conserva baseline, variación y comparación antes/después.

## Secretos y seguridad

- `.env` está excluido de Git; nunca imprimas, pegues ni versionees API keys. Usa `DAIKOKU_LLM_PROVIDER`, `OLLAMA_BASE_URL`, `OLLAMA_MODEL`, `OLLAMA_TIMEOUT_MS`, `MISTRAL_API_KEY` y `DAIKOKU_API_TOKEN` como variables de entorno.
- Antes de cerrar trabajos de seguridad, considera expuesta cualquier clave que haya aparecido anteriormente y exige rotación/revocación externa.
- No ejecutes pruebas ofensivas contra sistemas reales. Para Red Team/Blue Team, limita VAPT a activos locales, alcance autorizado, casos simulados y criterios de parada.
- Las herramientas MCP son read-only por diseño. No agregues mutaciones MCP sin autorización, validación y justificación.

## Comandos habituales

Ejecutar desde la raíz en PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
docker compose config --quiet
docker compose up -d --build
docker compose ps
python -m unittest tests.test_daikoku -q
python -m unittest tests.test_daikoku.TestDaikoku.test_agent_answer -v
docker compose down
python tools/run_phase1_baseline.py
python tools/run_phase2_evaluation.py
python tools/run_phase3_evaluation.py
python tools/run_phase4_evaluation.py
python tools/run_phase7_evaluation.py
python tools/run_phase8_chunk_benchmark.py
python tools/run_phase10_evaluation.py
python tools/run_phase11_evaluation.py
```

Para iniciar componentes sin Docker: `python main.py`, `uvicorn api:app --reload`, `streamlit run dashboard.py` y `python mcp_server.py` según el propósito.

## Evidencia y entrega EP3

- [docs/markdown/checklist_evaluacion_progreso.md](docs/markdown/checklist_evaluacion_progreso.md) es la matriz de cierre. Actualiza una casilla solo con evidencia verificable y no marques `[x]` por intención.
- Los resultados reproducibles van en `docs/data/evidence/` y deben incluir JSON/CSV cuando corresponda.
- La documentación está agrupada por formato en [docs/README.md](docs/README.md); las capturas visuales están en `docs/images/captures/`.
- Al cambiar recuperación, añade datos de Precision@k, Recall@k, MRR, nDCG, latencia y resultado antes/después.
- Al cambiar rendimiento, registra promedio, mediana, p95, máximo, throughput y recursos disponibles.
- Al cambiar seguridad, añade pruebas negativas, casos PII/inyección/salida peligrosa y límites documentados.
- Al cambiar Docker/API, valida Compose, health HTTP y persistencia de volúmenes antes de declarar cierre.
- Mantén la documentación sincronizada con código: README, informe, diagramas, dashboard y presentación deben describir el mismo flujo real.

## Prioridades al implementar

1. Cerrar entrega verificable: pruebas, benchmark final, manifiesto de configuración, capturas y informe.
2. Endurecer Docker: health checks, restart policies, límites, secretos externos y rebuild limpio.
3. Completar API formal ya existente: validación, autenticación, rate limiting, trazabilidad, errores y persistencia.
4. Completar observabilidad: contexto enviado, longitud de prompt/respuesta, proveedor usado y correlación padre/hijo.
5. Completar dashboard: filtros, evolución temporal, contexto, traza/sesión y estados vacíos/error.
6. Completar privacidad y controles avanzados solo dentro de alcance local/controlado.
7. No declares un ítem cerrado sin código ejecutable, prueba o evidencia, explicación técnica, uso en presentación y limitaciones registradas.

Consulta [README.md](README.md) para ejecución general, [docs/markdown/benchmark_retrieval.md](docs/markdown/benchmark_retrieval.md) para recuperación y [docs/markdown/observabilidad_produccion.md](docs/markdown/observabilidad_produccion.md) para trazabilidad. Si aparece una contradicción entre documentación y código, documenta el comportamiento real y limita la afirmación hasta verificarlo.
