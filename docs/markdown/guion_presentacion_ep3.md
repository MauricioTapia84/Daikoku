# Guion EP3 — Daikoku

Duración objetivo: 6:30–7:00 minutos.

## 0:00–0:30 — Problema y caso de uso

"Daikoku es un asistente académico para consultar documentación propia. El problema no es que falte información, sino localizar evidencia útil dentro de apuntes, PDFs y resúmenes sin perder trazabilidad."

Mostrar: diagrama de problema o portada del proyecto.

## 0:30–1:00 — Demo real

Abrir Gradio o API local y ejecutar:

`¿Qué son las redes neuronales y cómo aprende un modelo?`

Explicar: la consulta se ejecuta con `DAIKOKU_LLM_PROVIDER=local`, por lo que no depende de Gemini ni Mistral.

## 1:00–1:45 — Arquitectura

"El flujo LangGraph separa router, tool layer, recuperación local o externa, memoria, observabilidad y finalizer."

Mostrar `docs/images/diagrama_arquitectura.png` y `docs/images/diagrama_flujo_rag.png`.

## 1:45–2:30 — Recuperación y benchmark

"La recuperación híbrida combina embeddings, solapamiento léxico, reranking y MMR."

Mostrar las cifras verificadas:

- Recall@3: 0.15 → 0.65
- MRR: 0.15 → 0.583333
- nDCG@3: 0.163093 → 0.602130
- fallos: 30 → 5

No presentar precision/recall como evaluación humana final.

## 2:30–3:00 — Memoria y traza

Abrir `docs/data/evidence/demo_ep3.json` o `data/traces/traces.jsonl`.

Mostrar `trace_id`, `session_id`, nodos y backend FAISS. Explicar que la demostración generó 9 eventos y 2 chunks de contexto.

## 3:00–3:45 — Rendimiento y anomalía

Mostrar `docs/data/evidence/phase4_performance.json`:

- throughput 0.856375 consultas/s
- end-to-end medio 1167.622322 ms
- p95 1292.3121 ms
- finalizer 1161.843967 ms medio

"La anomalía principal es que el finalizer concentra casi todo el tiempo end-to-end."

## 3:45–4:30 — Seguridad y resiliencia

Mostrar controles:

- PII redactado
- prompt injection bloqueado
- validación de salida
- retry y circuit breaker
- límite de nodos/reintentos
- HMAC append-only y honeypot local

Advertir: fueron simulaciones locales; no constituyen pentesting externo.

## 4:30–5:15 — Dashboard y Docker

Mostrar Streamlit en 8501, HTML en 8080 y API 8000 si está disponible. Mostrar también health checks y reinicio automático.

No mostrar `.env`, claves, terminales con secretos ni datos personales reales.

## 5:15–5:45 — MCP y API

Explicar que MCP expone herramientas read-only y LangGraph conserva la orquestación.

## 5:45–6:30 — Limitaciones y cierre

"El corpus sigue siendo pequeño, las métricas requieren evaluación humana y Mistral/Gemini dependen de cuotas externas. El fallback local permite demostrar el sistema sin esas APIs."

Cerrar con las capacidades verificadas: RAG, memoria, trazabilidad, benchmark, seguridad y despliegue local.

## 6:30–7:00 — Respeto de tiempo y preguntas

Invitar a mostrar una segunda consulta o cerrar con la arquitectura.

## Preparación antes de grabar

1. Limpiar variables que puedan imprimir claves.
2. Ejecutar `python tools/run_demo_presentation.py`.
3. Ejecutar `python -m unittest tests.test_daikoku -q`.
4. Abrir solo puertos necesarios.
5. Ocultar terminales con logs externos 429/403.
6. Enseñar primero la demo y luego la evidencia técnica.
