# Guion de preparación para la presentación EP3 — Daikoku

**Duración:** 10 minutos de exposición y 10 minutos de preguntas, según la pauta.

**Audiencia:** docentes evaluadores y compañeros.
**Uso:** estructura y tiempos de ensayo; no es un discurso escrito para memorizar.

> **Restricción académica:** la pauta reserva a los estudiantes la redacción de conclusiones, justificaciones técnicas y reflexiones individuales. Las diapositivas 7 y 10 contienen espacios de trabajo, no texto para completar con IA. Añadan también la declaración y cita del uso de IA que exija la institución.

## Antes de exponer

1. Ejecutar `docker compose ps` y comprobar el health de API, Gradio y dashboards.
2. Cargar en Gradio un documento académico no sensible en la sesión actual.
3. Preparar una consulta cuya respuesta pueda localizarse en ese documento; revisar la cita y la ubicación.
4. Confirmar fecha y contenido de los artefactos que se mostrarán. Las métricas son de evaluaciones guardadas, no en vivo.
5. Si un proveedor falla, mostrar la limitación sin afirmar disponibilidad. No mostrar `.env`, claves, datos personales ni trazas con contenido sensible.

## Exposición — 10 minutos

| Tiempo | Diapositiva | Contenido que el equipo debe explicar | Evidencia sugerida |
|---|---|---|---|
| 0:00–0:40 | 1. Daikoku y el caso de uso | Nombre, integrantes/curso y necesidad académica que aborda. Completar los datos institucionales. | Portada propia |
| 0:40–1:30 | 2. Problema y objetivo | Qué dificultad de consulta documental resuelve y cuál es el alcance del prototipo. | Ejemplo de documentos de estudio, sin datos personales |
| 1:30–2:30 | 3. Flujo de usuario | Carga → extracción → fragmentación → pregunta → búsqueda → respuesta con fuentes. Aclarar que la carga Gradio se pierde al reiniciar. | Demo preparada |
| 2:30–3:30 | 4. Arquitectura | Describir router, herramientas, recuperación local/externa, memoria, observabilidad y finalizador en LangGraph. | Diagrama Mermaid de [README](../../README.md) o uno recreado por el equipo |
| 3:30–4:30 | 5. Recuperación | Explicar evidencia local prioritaria, FAISS y metadata/citas; Wikipedia solo complementa si la evidencia local no basta. | Respuesta de demo y metadata de fuente |
| 4:30–5:30 | 6. Evaluación de recuperación | Informar baseline y resultado híbrido sobre 8 fragmentos, 10 consultas y cinco ejecuciones. Presentar Recall@3 `0.15 → 0.65`, MRR `0.15 → 0.583333` y nDCG@3 `0.163093 → 0.602130`; mencionar el aumento de parciales. | `phase1_baseline.json`, `phase2_metrics.json` |
| 5:30–6:20 | 7. Decisiones de diseño | **Completar por estudiantes:** decisión, alternativa considerada y justificación propia. No usar texto de justificación generado por IA. | Referencia al código que sustenta la decisión |
| 6:20–7:20 | 8. Rendimiento y observabilidad | Citar fase 4: 40 ejecuciones, throughput `0.497763 q/s`, latencia media `2008.9 ms`, p95 `2284.1 ms`; distinguir artefactos históricos del estado operativo. | Dashboard y `phase4_performance.json` |
| 7:20–8:30 | 9. Seguridad y límites | Explicar controles locales y pruebas simuladas. Aclarar que no equivalen a pentest externo; señalar límite de autorización multiusuario y evaluación humana pendiente. | Resumen agregado de fases 10/14 |
| 8:30–10:00 | 10. Cierre del equipo | **Completar oralmente por estudiantes:** síntesis propia, aprendizaje y siguiente paso. No generar esta conclusión con IA. | Aportes y limitaciones demostrables |

## Preguntas — hasta 10 minutos

Ensayar respuestas propias, basadas en código y evidencia:

- ¿Cómo se evita que Wikipedia desplace los archivos que cargó el usuario?
- ¿Qué diferencia hay entre el índice local de documentos y la memoria conversacional?
- ¿Qué significan Precision@3, Recall@3 y `partial_context` en este benchmark?
- ¿Por qué la mejora medida no prueba calidad universal?
- ¿Qué mide la latencia y cuál fue el cuello de botella?
- ¿Cómo se verifican las citas y ubicaciones de un documento?
- ¿Mistral está disponible? ¿Qué evidencia lo confirma? Una clave presente no prueba cuota ni acceso.
- ¿Qué datos conserva el sistema y qué riesgo tiene que el cliente proporcione `session_id`?
- ¿Qué hace falta para poder ofrecer acceso multiusuario público?
- ¿Qué no probaron las simulaciones de seguridad?

## Material y referencias

- [Informe técnico EP3](informe_tecnico_final.md)
- [Checklist de evidencia](checklist_evaluacion_progreso.md)
- [Benchmark](benchmark_retrieval.md)
- [Dashboard Streamlit actual](../images/captures/streamlit_8501_ep3_2026-11-27.png)
- Evidencias fuente: `docs/data/evidence/phase1_baseline.json`, `phase2_metrics.json`, `phase4_performance.json`, `phase5_telemetry.json`, `phase7_anomalies.json`, `phase10_security.json` y `phase14_red_blue.json`.
