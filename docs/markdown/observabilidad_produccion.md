# Observabilidad operativa y evaluación de Daikoku

## Objetivo

La observabilidad del agente permite diagnosticar el comportamiento del flujo local con una vista de las decisiones del router, la recuperación local/externa, la memoria y el finalizer. Este prototipo no constituye por sí solo una plataforma de monitoreo de producción.

La intención no es solo registrar logs, sino poder responder preguntas como:

- ¿qué ruta eligió el agente para esta consulta?
- ¿qué contexto local y externo se usó?
- ¿cómo se persistió la sesión y el historial?
- ¿qué tan largo fue el contexto usado para producir la respuesta?
- ¿qué trazabilidad queda asociada a esta ejecución?

## Identificadores clave

Cada ejecución del grafo incluye:

- `session_id`: identifica la conversación del usuario
- `trace_id`: identifica una ejecución concreta del flujo
- `tool_name`: herramienta elegida por la capa de routing
- `route`: valor del router (`retrieve` o `external`)

Esto hace que cada respuesta pueda revisarse como una ejecución aislada dentro del comportamiento general del sistema.

## Eventos del flujo

El agente registra eventos como:

- `router_decision`
- `tool_layer`
- `local_retrieval`
- `external_retrieval`
- `memory_snapshot`
- `observability`
- `finalizer_output`
- `benchmark_retrieval`
- `task_progress`, `task_completed` y `task_failed`
- `module_status` para recuperación local, Ollama, Mistral, traducción y Wikipedia

Cada evento se persiste en la estructura de observabilidad del agente y se expone en logs con el payload asociado.

## Progreso y estado operativo

La interfaz Gradio presenta las descripciones de progreso del flujo mientras procesa una consulta, por ejemplo, la selección de ruta, la búsqueda documental, la traducción, la consulta a un proveedor y la preparación de la respuesta.

El endpoint `GET /health` expone `llm_provider`, `modules` y `last_task` para los dashboards. Los módulos se limitan a los resultados asociados a la tarea más reciente; no es una comprobación activa y continua de conectividad. `ollama_configured` y `mistral_configured` indican configuración, no que la inferencia, los permisos o la cuota funcionen. Los identificadores de sesión y traza no se incluyen en esa vista pública. Los errores muestran su tipo, no el contenido de la consulta ni credenciales.

Los dashboards muestran el estado HTTP/configuración y, durante cinco minutos, el resultado de la actividad más reciente (dos minutos para tareas que siguen en ejecución). Streamlit y el dashboard HTML presentan resúmenes de métricas de recuperación, latencia, throughput y generación de evaluaciones guardadas, indicando sus fechas; no son métricas en tiempo real. La captura vigente de Streamlit es `docs/images/captures/streamlit_8501_ep3_2026-11-27.png`. Ninguno muestra series temporales, anomalías históricas ni trazas acumuladas. Los informes, métricas y trazas se conservan en sus archivos para consulta y evaluación; actualizar el dashboard no los elimina. Las recomendaciones sobre recuperación reflejan que la búsqueda híbrida y el reranking ya están implementados: los hallazgos deben guiar la revisión de consultas y evidencia, no proponer duplicar esas funciones.

## Fuentes de respuesta

La respuesta textual presenta una lista de fuentes recuperadas. `POST /answer` también entrega `sources`, con `source`, `title`, `chunk_id`, `document_type`, `location` y `url` cuando aplica. PDF incluye número de página; XLS/XLSX, hoja y rango de filas; PPTX, diapositiva; CSV, filas. Para DOCX no se inventa una página porque la paginación depende del renderizado. La lista refleja las fuentes recuperadas, no certifica por sí sola que cada frase de la respuesta esté correctamente sustentada.

Los índices de archivos de Gradio se mantienen en memoria y se asocian al `session_id`. La API todavía requiere identidad y autorización de sesión antes de considerarse multiusuario: su token es compartido y el cliente puede enviar un `session_id`.

## Estructura de un payload

Un ejemplo de payload típico es:

```python
{
  "event": "observability",
  "domain": "documentos_academicos_universitarios",
  "case_study": "asistente académico para documentos universitarios",
  "trace_id": "session_1-20261027195734516660",
  "session_id": "session_1",
  "route": "external",
  "tool_name": "buscar_en_wikipedia",
  "context_count": 1,
  "external_context_count": 0,
  "vector_backend": "faiss",
}
```

Esto permite auditar el comportamiento del agente sin depender únicamente de la salida final del usuario.

## Memoria y sesión

La persistencia de la memoria por sesión se guarda en disco dentro del directorio `data/sessions/`, con un historial acotado y un resumen persistente que evita saturar la ventana del sistema.

La política actual combina:

- memoria corta por sesión (`short_term_history`)
- resumen persistente (`memory_summary`)
- deduplicación de contenidos repetidos
- acotación del historial para mantener un flujo estable

## Benchmark y medición de calidad

La observabilidad no se limita al flujo de la conversación; también está acoplada a la evaluación del sistema. El benchmark registra:

- latencia por query
- score del mejor resultado
- promedio de score
- número de resultados recuperados
- backend activo utilizado
- comparación entre distintos valores de `top_k` y tamaños de chunk

Esto hace que la evaluación de relevancia y rendimiento sea formal, reproducible y comparable.

## Recomendación final

La trazabilidad operativa y el progreso reciente de tareas se exponen en los dashboards. Para interpretar el rendimiento, consulta los informes guardados fuera de los dashboards y ejecuta nuevamente los benchmarks antes de concluir que una alerta dejó de reproducirse.
