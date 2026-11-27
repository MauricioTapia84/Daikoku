# Prompt maestro para preparar la presentación EP3 de Daikoku

Usa este prompt para generar la estructura visual y técnica de las diapositivas. Adjunta únicamente artefactos revisados. No compartas `.env`, claves, tokens, trazas sensibles, datos personales ni documentos privados.

---

## Prompt

Prepara en español una presentación académica sobre Daikoku, un prototipo local de asistente RAG para consulta de documentos académicos. El público son docentes evaluadores y compañeros con distintos niveles de conocimiento técnico. La exposición debe durar **10 minutos**, seguida por **10 minutos de preguntas** según la pauta EP3.

### Fuentes que se deben contrastar

Usa como fuentes primarias los archivos adjuntos y, si están disponibles:

- `docs/pdf/EP3_ISY0101_estudiante.pdf`
- `docs/markdown/informe_tecnico_final.md`
- `docs/markdown/checklist_evaluacion_progreso.md`
- `docs/markdown/guion_presentacion_ep3.md`
- `docs/data/evaluation_dataset.json`
- `docs/data/evidence/phase1_baseline.json`
- `docs/data/evidence/phase2_metrics.json`
- `docs/data/evidence/phase3_generation.json`
- `docs/data/evidence/phase4_performance.json`
- `docs/data/evidence/phase5_telemetry.json`
- `docs/data/evidence/phase7_anomalies.json`
- `docs/data/evidence/phase10_security.json`
- `docs/data/evidence/phase11_resilience.json`
- `docs/data/evidence/phase14_red_blue.json`
- `docs/images/captures/streamlit_8501_ep3_2026-11-27.png`

### Integridad y restricciones de la pauta

1. No inventes características, métricas, resultados, citas, capturas, afiliaciones ni disponibilidad de proveedores. Si un hecho no está en las fuentes, omítelo o márcalo como pendiente.
2. Incluye la ruta y fecha de cada resultado. Diferencia la operación actual de la evidencia histórica.
3. El benchmark de recuperación utilizó 8 fragmentos y 10 consultas. No lo presentes como prueba de calidad universal ni como evaluación humana.
4. Fase 4 registró 40 ejecuciones, throughput `0.497763 q/s`, latencia end-to-end media `2008.870610 ms`, p95 `2284.1036 ms` y finalizer medio `1988.462860 ms`. Usa estos valores solo si los artefactos adjuntos los confirman.
5. La estrategia configurada es Ollama principal, Mistral como respaldo opcional y fallback local basado en evidencia. La comparación histórica de proveedores es anterior a Ollama y no demuestra el rendimiento actual de Ollama o Mistral. Una clave configurada no prueba permisos, cuota ni disponibilidad.
6. La evidencia local es prioritaria; Wikipedia es complementaria cuando falta evidencia local pertinente.
7. Describe Red Team–Blue Team como una simulación local controlada, no como certificación ni pentest externo.
8. No muestres secretos, `.env`, datos personales ni contenido sensible de los logs.
9. **No redactes conclusiones, justificaciones técnicas ni reflexiones individuales.** La pauta reserva estos apartados a los estudiantes. Incluye diapositivas con marcadores explícitos `[Completar por estudiantes]` y déjalos vacíos.
10. Añade un espacio para que el equipo declare y cite el uso de IA de acuerdo con las instrucciones institucionales; no inventes la declaración.

### Contenido técnico comprobable

Daikoku usa LangGraph para coordinar router, capa de herramientas, recuperación local o externa, memoria, observabilidad y finalización. La búsqueda local híbrida prefiere FAISS y conserva alternativas. El sistema incluye ingesta y metadata de documentos, memoria SQLite, trazas `session_id`/`trace_id`, FastAPI/SSE, Gradio, dashboards, MCP de solo lectura y Docker Compose. Las cargas del índice de Gradio son volátiles por sesión; la API actual no acredita propiedad de sesiones para acceso multiusuario.

La comparación de recuperación documentada muestra:

- Precision@3: `0.066667 → 0.233333`
- Recall@3: `0.150000 → 0.650000`
- MRR: `0.150000 → 0.583333`
- nDCG@3: `0.163093 → 0.602130`
- errores de recuperación registrados: `30 → 5`
- resultados parciales registrados: `20 → 45`

Aclara que estos conteos corresponden al conjunto fijo y que la subida de `partial_context` refleja cobertura incompleta en parte de las consultas.

Streamlit y el dashboard HTML muestran métricas de evaluaciones guardadas y estado operativo reciente; ninguno representa métricas de generación en tiempo real.

### Entregables solicitados

1. Una presentación de 10 a 12 diapositivas, formato 16:9.
2. Notas breves para explicar conceptos y cifras, sin redactar los apartados reservados al equipo.
3. Referencias visibles o en notas con ruta del artefacto y fecha cuando estén disponibles.
4. Una sección de preguntas previstas para la conversación de 10 minutos, como lista de temas, sin fabricar respuestas personales.
5. Si la herramienta realmente puede exportar archivos, generar PPTX y PDF; no afirmes que se crearon si solo entregas el guion.

### Orden visual sugerido

1. Portada y equipo: campos institucionales para completar.
2. Problema académico y objetivo.
3. Flujo de uso: documentos → extracción → recuperación → respuesta con fuentes.
4. Arquitectura del grafo y servicios.
5. Recuperación local, metadata y rol complementario de Wikipedia.
6. Resultados de recuperación con tamaño del dataset y límites.
7. Diapositiva vacía para justificaciones técnicas del equipo.
8. Rendimiento, dashboard y trazabilidad.
9. Seguridad, riesgos y límites demostrados.
10. Conclusión del equipo: **solo marcador vacío para completar por estudiantes**.
11. Declaración/cita del uso de IA: **marcador vacío**.
12. Referencias de artefactos, si se necesitan para legibilidad.

### Dirección visual

Estilo sobrio, accesible y académico. Usa diagramas y gráficos derivados únicamente de los archivos fuente. Prioriza la captura real adjunta; no simules capturas de la aplicación. Mantén contraste alto, texto breve y tipografía legible. Distingue claramente los resultados históricos de la salud operativa reciente.
