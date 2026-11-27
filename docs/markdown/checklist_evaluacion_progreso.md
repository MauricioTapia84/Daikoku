# Matriz de evidencia EP3 — Daikoku

Esta matriz organiza la evidencia disponible frente a los nueve indicadores de la pauta EP3. No asigna puntajes ni sustituye la evaluación docente. Los estados describen lo que se pudo contrastar con el código, pruebas y artefactos; no son una declaración de cumplimiento total.

## Corte documental: 27-11-2026

| Indicador | Evidencia verificable | Estado y límite |
|---|---|---|
| **IE1 — Precisión, consistencia y errores** | Baseline y búsqueda híbrida sobre el mismo conjunto de 8 fragmentos y 10 consultas: Precision@3 `0.066667 → 0.233333`, Recall@3 `0.15 → 0.65`, MRR `0.15 → 0.583333`, nDCG@3 `0.163093 → 0.602130`. Evidencia: `phase1_baseline.json`, `phase2_metrics.json`. | **Parcial.** Mejora medible en este conjunto pequeño; falta validación humana y ampliar el corpus. La consistencia `1.0` es estabilidad de recuperación, no calidad semántica de respuestas. |
| **IE2 — Latencia y recursos** | Fase 4: 40 ejecuciones, throughput `0.497763 q/s`, latencia E2E media `2008.870610 ms`, mediana `2074.7443 ms`, p95 `2284.1036 ms`, máximo `2708.722 ms`; recursos y latencia por nodo en `phase4_performance.json`. | **Parcial.** Es una muestra local histórica, no un SLA ni una medición comparable de Ollama/Mistral actuales. |
| **IE3 — Revisión de logs** | Eventos correlacionados con `session_id`/`trace_id`, trazas JSONL y resumen de actividad reciente; evidencia de telemetría en `phase5_telemetry.json`. | **Parcial.** Hay trazabilidad implementada; la revisión y explicación individual de una traza real deben demostrarse en la defensa, protegiendo datos sensibles. |
| **IE4 — Dashboard** | Streamlit y HTML muestran estado operativo y métricas resumidas de evaluaciones guardadas; captura Streamlit: `docs/images/captures/streamlit_8501_ep3_2026-11-27.png`. | **Evidenciado con límites.** Las métricas proceden de archivos fechados, no son en vivo; los dashboards no presentan series históricas ni trazas acumuladas. |
| **IE5 — Informe visual y documentado** | Este informe compacto enlaza métricas, código y artefactos; se adjunta una captura actual del dashboard. | **Pendiente de cierre editorial.** La pauta limita el informe a cinco páginas; comprobar paginación en el formato final y completar declaración/citación del uso de IA según instrucciones institucionales. |
| **IE6 — Detección y análisis de anomalías** | Cuatro hallazgos de fase 7: finalizer lento, fallos de recuperación, contextos parciales y p95 elevado. Evidencia: `phase7_anomalies.json`. | **Parcial.** Es un diagnóstico reproducible del conjunto evaluado, no detección longitudinal en producción. |
| **IE7 — Mejoras sostenibles y escalables** | La recuperación híbrida elevó recall/nDCG; Compose y los runners permiten repetir pruebas. Las cargas Gradio se aíslan por sesión mientras vive el proceso. | **Parcial.** No se ha demostrado aislamiento de propiedad de sesión para usuarios de la API ni escalabilidad multiusuario. |
| **IE8 — Ética, seguridad y privacidad** | Pruebas simuladas de PII, inyección y salida peligrosa; redacción de secretos, límites y controles locales. Evidencias: `phase10_security.json`, `phase14_red_blue.json`. | **Parcial.** Simulación local, no pentest externo ni certificación; faltan controles para exposición pública y evaluación humana. |
| **IE9 — Defensa técnica con evidencia** | Dataset, métricas JSON/CSV, manifiesto, logs, dashboard y pruebas permiten sustentar una demostración reproducible. | **Pendiente de desempeño del equipo.** Preparar la defensa de 10 minutos y 10 minutos de preguntas; practicar explicación de fuentes, límites y decisiones sin leer conclusiones redactadas por terceros. |

## Registro de cambios o evidencia nueva

| Fecha | Indicador | Artefacto reproducible | Resultado | Límite |
|---|---|---|---|---|
| Completar por el equipo | IE# | Ruta de JSON/CSV, traza o captura | Valor observado, no una expectativa | Condiciones y limitaciones |

## Apartados reservados a los estudiantes

La pauta EP3 restringe el uso de IA para redactar conclusiones, justificaciones técnicas y reflexiones individuales. Completen estos espacios personalmente; no copiar texto generado automáticamente:

- **Justificación de decisiones técnicas:** [redactar por el equipo]
- **Conclusiones del proyecto:** [redactar por el equipo]
- **Reflexión individual de cada integrante:** [redactar por cada estudiante]
- **Declaración y cita del uso de IA:** [completar según el formato exigido por la institución]

## Interpretación de los resultados

- La evaluación de recuperación usa un conjunto fijo pequeño; no generalizar a otros cursos, documentos o usuarios.
- Los resultados `partial_context` describen cobertura incompleta del ground truth; no equivalen automáticamente a una respuesta incorrecta.
- Las métricas de generación son automáticas y no sustituyen revisión humana.
- Ollama está configurado como principal y Mistral como respaldo, pero la comparación de proveedores guardada es anterior a Ollama. Una clave presente no demuestra que el proveedor esté operativo.
- La información histórica detallada se conserva en `docs/data/evidence/`; no editarla para hacerla parecer una medición nueva.
