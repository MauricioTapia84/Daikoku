# Informe técnico EP3 — Daikoku

> **Corte de evidencia:** 27-11-2026. Este informe resume el comportamiento verificable del prototipo y sus límites. Antes de entregar, comprueben que la diagramación final no exceda las cinco páginas que permite la pauta. No se redactan aquí conclusiones, justificaciones técnicas personales ni reflexiones individuales; la pauta las reserva a los estudiantes.

## 1. Problema, objetivo y alcance

Daikoku es un asistente académico RAG orientado a consultar documentos cargados por el usuario. El flujo extrae texto, lo fragmenta, conserva metadata disponible, recupera evidencia local y genera una respuesta con referencias. Si el material local no basta, puede consultar Wikipedia como fuente complementaria. El sistema busca apoyar la consulta y el estudio; no reemplaza la lectura crítica ni la revisión humana.

El proyecto se valida como prototipo local. Los índices de documentos cargados desde Gradio son volátiles y se separan por `session_id` mientras vive el proceso. La API utiliza un token compartido y recibe el identificador de sesión del cliente; no acredita propiedad de esa sesión, por lo que Daikoku no debe ofrecerse como servicio multiusuario público sin autenticación individual y autorización de acceso.

## 2. Arquitectura y recorrido de una consulta

El usuario adjunta documentos o texto y formula una pregunta. `src/ingesta.py` extrae y normaliza TXT, Markdown, RST, CSV, PDF, DOCX, XLSX, XLS y PPTX. El contenido se divide en fragmentos y se indexa para recuperación; cuando el formato lo permite, se conserva origen, título, tipo, identificador de fragmento y ubicación (página, hoja/filas, diapositiva o filas CSV). No se inventa una página para DOCX. La recuperación local combina señales vectoriales y léxicas, con FAISS como backend preferido y alternativas Chroma/en memoria.

LangGraph orquesta router, capa de herramientas, recuperación local o externa, memoria, observabilidad y finalizador. La memoria y las trazas se correlacionan por sesión y ejecución. El finalizador compone la respuesta y sus referencias. Ollama está configurado como proveedor principal; Mistral es respaldo opcional sujeto a cuota y permisos. Si los proveedores no están disponibles, el sistema conserva un fallback local basado en evidencia. La traducción usa el modelo configurado para traducción en Ollama. Wikipedia es complementaria y no debe desplazar evidencia local pertinente.

Interfaces incluidas: Gradio, FastAPI/SSE, dashboard Streamlit, dashboard HTML y MCP de solo lectura. MCP expone herramientas y no sustituye al grafo como orquestador.

## 3. Evaluación de recuperación

La comparación reproducible de fases 1 y 2 utilizó el mismo conjunto de 8 fragmentos y 10 consultas. El benchmark híbrido se ejecutó cinco veces:

| Métrica | Baseline | Híbrida | Variación observada |
|---|---:|---:|---:|
| Precision@3 | 0.066667 | 0.233333 | +0.166666 |
| Recall@3 | 0.150000 | 0.650000 | +0.500000 |
| MRR | 0.150000 | 0.583333 | +0.433333 |
| nDCG@3 | 0.163093 | 0.602130 | +0.439037 |

En las ejecuciones registradas, los fallos de recuperación disminuyeron de 30 a 5 y los resultados con contexto parcial aumentaron de 20 a 45. La mejora de ranking y recall es real para este conjunto, pero el aumento de parciales requiere revisar cobertura y ground truth; no se interpreta como una mejora universal de la respuesta generada. Evidencia: `docs/data/evidence/phase1_baseline.json` y `phase2_metrics.json`.

La evaluación de generación de fase 3 registró cobertura media `0.683333`, soporte `0.293323`, 9 citas agregadas y 0 respuestas evasivas. Estas métricas son automáticas y no equivalen a revisión humana de veracidad, completitud o calidad pedagógica.

## 4. Rendimiento y observabilidad

La fase 4 midió 40 ejecuciones sobre 8 consultas. Registró throughput de `0.497763` consultas/s y latencia end-to-end media de `2008.870610 ms`, mediana de `2074.7443 ms`, p95 de `2284.1036 ms` y máximo de `2708.722 ms`. El finalizer promedió `1988.462860 ms`; fue el principal cuello de botella de esa ejecución. La recuperación promedió `0.110645 ms`. La evidencia de recursos —RSS cercano a 552 MB, 75 threads y una muestra GPU— corresponde al entorno de medición, no a un perfil sostenido. Evidencia: `phase4_performance.json`.

El agente registra decisiones, recuperación, memoria, finalización, duración y estado de módulos con `session_id`/`trace_id`; las trazas se persisten en JSONL. Streamlit y el dashboard HTML muestran estado operativo reciente y métricas de evaluaciones guardadas, con fechas. No son métricas de generación en tiempo real ni presentan series históricas o trazas acumuladas. La captura vigente de Streamlit es [streamlit_8501_ep3_2026-11-27.png](../images/captures/streamlit_8501_ep3_2026-11-27.png).

## 5. Seguridad, riesgos y límites

El proyecto incorpora controles locales de redacción de PII/secretos, detección de prompt injection, validación de estado y salida, límites de ejecución, reintentos y fallback. Las evaluaciones de seguridad y Red Team–Blue Team son casos simulados sobre activos locales; no constituyen pentest externo ni certificación. No se deben incluir credenciales, datos personales ni trazas sensibles en la demo.

La salud y configuración actuales no prueban acceso efectivo a proveedores. La comparación histórica disponible es anterior a Ollama y no permite concluir que Ollama o Mistral rindan mejor. Mistral requiere permisos/saldo/cuota. Las cifras de benchmark no son un SLA; el corpus es pequeño y falta evaluación humana. La API no ofrece todavía autorización de propiedad de sesión para multiusuario, y el índice Gradio se pierde al reiniciar.

La fase 7 identificó como anomalías el tiempo del finalizer, fallos de recuperación, resultados parciales y p95. Son observaciones del conjunto medido, no detección estadística longitudinal. Evidencia: `phase7_anomalies.json`.

## 6. Reproducibilidad y anexos

Desde la raíz, la suite se ejecuta con `python -m unittest tests.test_daikoku -q`; el resultado observado el 27-11-2026 fue **127 pruebas, OK**. Compose puede validarse con `docker compose config --quiet`. El dataset y los resultados están en `docs/data/evaluation_dataset.json` y `docs/data/evidence/`; los ejecutores reproducibles están en `tools/`. Regenerar resultados en archivos nuevos si cambian código, corpus o configuración; preservar la evidencia histórica.

Artefactos principales: `phase1_baseline.json`, `phase2_metrics.json`, `phase3_generation.json`, `phase4_performance.json`, `phase5_telemetry.json`, `phase7_anomalies.json`, `phase10_security.json`, `phase11_resilience.json` y `phase14_red_blue.json`. El nombre y fecha del artefacto deben acompañar cada cifra en la presentación.

## 7. Referencias y apartados del equipo

- *EP3 ISY0101: Pauta de evaluación* [Documento PDF]. (s. f.). Material de curso. `docs/pdf/EP3_ISY0101_estudiante.pdf`.
- Daikoku. (2026). *Evidencia reproducible de evaluación* [Conjunto de datos JSON/CSV]. `docs/data/evidence/`.
- Daikoku. (2026). *Código fuente y pruebas del proyecto* [Código]. `src/`, `tests/` y `tools/`.

**Declaración/cita del uso de IA:** [completar por el equipo según la pauta institucional].

**Justificación de decisiones técnicas:** [redactar por los estudiantes].

**Conclusiones y reflexiones individuales:** [redactar por los estudiantes; no usar texto generado por IA].
