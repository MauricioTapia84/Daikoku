# Informe técnico final EP3: Daikoku

## 1. Resumen ejecutivo

Daikoku es un asistente académico RAG que responde consultas sobre documentos locales con LangGraph, recuperación híbrida, memoria por sesión, trazabilidad y proveedores LLM intercambiables. El alcance verificado combina Gradio, FastAPI, Streamlit, dashboard HTML/nginx y MCP local. El enfoque prioritario es mantener el corpus local como fuente principal y tratar las fuentes externas como apoyo complementario.

El proyecto cuenta con 80 pruebas unitarias integradas, benchmark reproducible, evidencias JSON/CSV, trazas persistidas, Docker Compose, controles PII/inyección, resiliencia y una simulación Red Team–Blue Team controlada. Los cinco servicios Docker se desplegaron y verificaron localmente en un rebuild final; las interfaces HTTP respondieron en los puertos 7860, 8000, 8501 y 8080. Los resultados no deben interpretarse como calidad humana final: las métricas automáticas son herramientas de regresión y priorización, no certificación científica.

## 2. Objetivo y alcance

El objetivo fue construir un asistente universitario que: ingiera documentos, recupere evidencia, conserve continuidad por sesión, genere respuestas citables, registre trazas y permita evaluar recuperaciones y fallos. El caso de uso se limita a documentación académica propia del usuario y consultas de estudio. No reemplaza lectura crítica, revisión humana ni asesoría especializada.

## 3. Arquitectura final

### 3.1 Flujo RAG

1. `AgentState` recibe pregunta, sesión y trace.
2. El router decide ruta local o externa.
3. El tool layer selecciona documento, Wikipedia, ambigüedad o memoria.
4. Recuperación local usa embeddings, FAISS/Chroma y fallback en memoria.
5. La búsqueda híbrida combina similitud semántica, solapamiento léxico, reranking y MMR.
6. El nodo de memoria carga/sintetiza la sesión persistida.
7. Observabilidad registra contexto, backend y nodos.
8. El finalizer genera, valida y persiste la respuesta.

### 3.2 Componentes

- `src/agente.py`: estado, LangGraph, router y finalizer.
- `src/retrieval.py`: chunking, embeddings, backends y ranking híbrido.
- `src/ingesta.py`: extracción TXT/Markdown/CSV/PDF/DOCX.
- `src/generacion.py`: Gemini, Mistral y fallback local.
- `src/memory_store.py`: SQLite de sesiones y checkpoints propios.
- `src/telemetry.py`: trazas JSONL con redacción.
- `src/security.py`: PII, inyección y salida peligrosa.
- `src/resilience.py`: timeout lógico, retry, breaker y guards.
- `src/security_redteam.py`: ontología, firewall, RBAC, HMAC y honeypot.
- `api.py`: API FastAPI, SSE y autenticación/rate limiting.
- `mcp_server.py`: herramientas locales MCP read-only.
- `dashboard.py` y `web/`: observabilidad Streamlit y HTML.

Diagramas disponibles en `docs/images/diagrama_arquitectura.png`, `docs/images/diagrama_flujo_rag.png` y `docs/images/Diagrama de exportación.png`.

## 4. Corpus, embeddings y chunking

El corpus de evaluación contiene 8 fragmentos y 10 consultas categorizadas en factual, arquitectura, memoria, observabilidad, vaga y sin evidencia. El ground-truth está congelado en `docs/data/evaluation_dataset.json` y usa la unidad chunk/source/chunk_id con grados relevantes y parciales.

Las variantes de chunking evaluadas fueron:

| chunk/overlap | chunks | Precision@3 | Recall@3 | latencia media |
|---|---:|---:|---:|---:|
| 180/20 | 11 | 0.066667 | 0.200000 | 0.192070 ms |
| 300/40 | 8 | 0.000000 | 0.000000 | 0.206350 ms |
| 500/80 | 8 | 0.000000 | 0.000000 | 0.207270 ms |

La variante 180/20 fue la mejor, pero estos resultados son específicos del corpus fijo y no permiten generalizar sin ampliar datos reales.

## 5. Método experimental reproducible

Los ejecutores están en `tools/run_phase*.py`. Generan JSON/CSV en `docs/data/evidence/`. El corpus y ground-truth se mantienen separados del resultado, y `tools/export_benchmark_manifest.py` exporta commit, runtime, dependencias, backend y hashes de artefactos sin incluir secretos.

El benchmark final debe interpretarse junto con:

- Precision@k, Recall@k, MRR y nDCG.
- relevancia de contexto y cobertura.
- fidelidad y relevancia de respuesta.
- consistencia entre cinco ejecuciones.
- latencia, throughput y recursos.
- clasificación de errores y anomalías.

## 6. Recuperación y calidad

### 6.1 Mejora antes/después

El baseline inicial sobre búsqueda directa obtuvo:

- Precision@3: 0.066667
- Recall@3: 0.150000
- MRR: 0.150000
- nDCG@3: 0.163093

La evaluación híbrida posterior obtuvo:

- Precision@3: 0.233333
- Recall@3: 0.650000
- MRR: 0.583333
- nDCG@3: 0.602130
- cobertura: 0.933333
- consistencia global: 1.000000

Los fallos de recuperación bajaron de 30 a 5 sobre las ejecuciones registradas, mientras los resultados parciales aumentaron de 20 a 45. La latencia híbrida fue 0.241524 ms frente al baseline directo cercano a 0.025144 ms registrado en fases anteriores.

La mejora demuestra mayor recall y ranking, pero el aumento de contextos parciales confirma que precision no sustituye revisión humana.

### 6.2 Generación

La evidencia de generación registró cobertura media 0.683333, soporte medio 0.293323, 9 citas agregadas y cero respuestas evasivas en la ejecución inicial. Las métricas léxicas no prueban comprensión ni causalidad. El protocolo humano está documentado en `docs/markdown/evaluacion_humana_y_limites_metricas.md`.

## 7. Backend y proveedores

FAISS fue el backend activo en las evidencias principales. Chroma e in-memory están disponibles como alternativas, y la aplicación conserva un fallback local ante proveedores externos.

La comparación final con Mistral/Gemini no puede cerrarse con cifras reales bajo el entorno actual:

- Mistral respondió 429 en pruebas recientes.
- Gemini respondió 403 por restricciones de acceso o facturación del proyecto.
- El fallback local permitió continuidad y pruebas reproducibles.

Por seguridad, las claves nunca se registran en el manifiesto ni en la salida de benchmarks.

## 8. Rendimiento y recursos

La ejecución de 40 respuestas registró:

- throughput: 0.856375 consultas/s
- latencia retrieval: 0.086092 ms media
- latencia end-to-end: 1167.622322 ms media
- p95 end-to-end: 1292.3121 ms
- máximo end-to-end: 1372.2452 ms
- finalizer: 1161.843967 ms medio
- RSS: 512.175781 MB a 512.199219 MB
- 77 threads al inicio

El cuello de botella es el finalizer, que concentra aproximadamente el 99.5% del tiempo medido. Las cifras dependen del entorno, proveedor y red, por lo que no representan un SLA industrial.

## 9. Observabilidad y memoria

Una traza de ejemplo incluyó 9 eventos y tiene router, retrieval, memoria, observabilidad, finalizer y latencias. Las trazas persistentes se almacenan en `data/traces/traces.jsonl` y el estado de sesión en SQLite.

Se incorporaron session_id, trace_id, timestamps UTC, redacción de secretos, metadata de backend, chunks/contexto y proveedor usado en el finalizer. La evidencia actual no reemplaza OpenTelemetry, pero mantiene una trazabilidad local consultable.

## 10. Seguridad y privacidad

Controles implementados:

- detección y redacción PII.
- detección básica de prompt injection.
- sanitización de contexto.
- validación de estado y salida.
- allowlist de herramientas y denegación de mutaciones.
- firewall semántico previo a inferencia.
- RBAC/ABAC local para herramientas administrativas.
- firma HMAC-SHA256 y cadena append-only.
- detección de adulteración de trazas forenses.
- honeypot aislado sin activos expuestos.

La fase de seguridad registró PII en 1 caso, inyección en 1 y salida peligrosa en 2 casos simulados. No se ejecutaron acciones externas.

El modelo OWASP y la matriz formal quedan como controles locales preventivos: no constituyen certificación ni pentesting externo.

## 11. Resiliencia y degradación

Se verificaron retry con backoff, clasificación temporal/permanente, circuit breaker y límites de 12 nodos y 3 reintentos. El health reportó backend FAISS y estado de proveedores sin exponer claves.

La evidencia simulada mostró:

- retry: éxito después de 3 intentos.
- breaker: abierto después de una falla temporal.
- fallback local disponible ante proveedores externos.

Se añadió recuperación controlada de SQLite: una base corrupta se mueve a cuarentena y se recrean las tablas vacías para volver a operar. También existe degradación local reproducible para documentos corruptos y caída de proveedores. La interrupción prolongada real de dos proveedores simultáneos sigue dependiendo de pruebas con cuotas/red externas.

## 12. API y despliegue

La API formal incluye health, answer, sesiones, trazas, resiliencia y SSE. Usa Pydantic, CORS, token opcional, rate limiting y X-Trace-ID. Docker Compose incorpora Gradio, Streamlit, HTML/nginx, MCP y API con health checks y restart policies.

Se incluyen scripts de backup/restauración y CI para tests/Compose. HTTPS público, secret manager, logs centralizados y staging permanecen fuera del alcance local verificado.

## 13. MCP

MCP expone herramientas read-only para búsqueda local, contexto externo, sesión, observabilidad, health, benchmark y LangGraph. Los argumentos usan Pydantic y se sanitizan. Las herramientas administrativas requieren credencial cuando el token está configurado.

La suite MCP prueba ausencia de mutaciones y bloqueo de prompt injection. MCP no reemplaza LangGraph: MCP expone capacidades, mientras LangGraph conserva la orquestación.

## 14. Seguridad ofensiva/defensiva local

La sección 14 se ejecutó en alcance local controlado y White Box:

- ontología de activos y adversarios
- alcance sin sistemas reales ni datos personales reales
- 4 casos: inyección, payload splitting, consulta normal y salida peligrosa
- 3 casos bloqueados
- 0 efectos secundarios reales
- 15 registros de auditoría validados
- cadena HMAC válida sin adulteración

Los hallazgos se clasificaron con severidad, evidencia, control, responsable y remediación. No sustituye un VAPT profesional externo.

## 15. Incidentes y anomalías

La fase 7 identificó:

- crítica: finalizer como nodo más lento.
- alta: 5 recuperaciones fallidas.
- alta: 45 contextos parciales.
- alta: p95 end-to-end 1292.3121 ms.

Diagnóstico:

- el finalizer depende de generación externa y domina el costo.
- la búsqueda híbrida mejora recall, pero los resultados parciales siguen siendo frecuentes.
- el corpus fijo es pequeño y el ground-truth limitado.

## 16. Incertidumbre y limitaciones

- corpus pequeño y bilingüe limitado;
- métricas automáticas no equivalentes a evaluación humana;
- claves externas sujetas a cuotas;
- sin comparación real final Mistral/Gemini;
- Docker reconstruido y HTTP local final verificado en 7860, 8000, 8501 y 8080;
- sin HTTPS público, secret manager ni staging;
- sin corpus ampliado ni evaluación humana registrada;
- sin OpenTelemetry/LangSmith/Langfuse;
- sin cifrado avanzado de sesiones locales.

## 17. Trabajo futuro realista

Prioridades:

1. ampliar corpus y ground-truth;
2. realizar evaluación humana doble y documentar discordancias;
3. habilitar y comparar proveedores con costos reales;
4. reducir latencia del finalizer;
5. agregar OpenTelemetry y evolución histórica;
6. probar backups y persistencia Docker HTTP;
7. completar HTTPS, staging y secretos administrados;
8. ejecutar VAPT externo autorizado si el despliegue sale del entorno local.

## 18. Conclusiones verificables

- LangGraph separa explícitamente routing, tools, retrieval, memoria y finalización.
- El hybrid retrieval elevó recall y nDCG sobre el baseline local.
- Las trazas permiten correlacionar sesiones, nodos y respuestas.
- MCP, API y Docker hacen el sistema accesible sin convertir MCP en orquestador.
- Seguridad y resiliencia están implementadas en alcance local, con límites documentados.
- La suite actual ejecuta 80 pruebas con resultado OK.

El entregable es funcional y verificable para EP3, pero no debe presentarse como un sistema certificado de producción externa.

## 19. Anexos

- Dataset: `docs/data/evaluation_dataset.json`.
- Benchmark: `docs/data/evidence/phase1_baseline.*`, `phase2_metrics.*`, `phase8_chunk_benchmark.*`.
- Generación y rendimiento: `phase3_generation.*`, `phase4_performance.*`.
- Observabilidad y memoria: `phase5_telemetry.*`, `phase9_memory.*`.
- Anomalías: `phase7_anomalies.*`.
- Seguridad y resiliencia: `phase10_security.*`, `phase11_resilience.*`, `phase14_red_blue.*`.
- Manifiesto: `docs/data/evidence/benchmark_manifest.json`.
- Diagramas: `docs/images/diagrama_arquitectura.png`, `docs/images/diagrama_flujo_rag.png`, `docs/images/Diagrama de exportación.png`.
- Dashboard y evidencia visual: `dashboard.py`, `src/dashboard_data.py`, `docs/images/tests_exitosos.png`, `docs/videos/Proceso_de_Análisis.mp4` y `docs/videos/Video Project.mp4`.

Anexos verificables:

- [x] `docs/data/evidence/phase1_baseline.json` y `.csv`
- [x] `docs/data/evidence/phase2_metrics.json` y `.csv`
- [x] `docs/data/evidence/phase8_chunk_benchmark.json` y `.csv`
- [x] `docs/data/evidence/benchmark_manifest.json`
- [x] `docs/images/diagrama_arquitectura.png`
- [x] `docs/images/diagrama_flujo_rag.png`
- [x] `docs/images/Diagrama de exportación.png`
- [x] `docs/images/tests_exitosos.png`
- [x] `dashboard.py` y `src/dashboard_data.py`
- [x] `docs/videos/Proceso_de_Análisis.mp4` y `docs/videos/Video Project.mp4`
