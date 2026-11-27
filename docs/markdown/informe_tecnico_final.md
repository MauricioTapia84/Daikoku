# Informe técnico final EP3 — Daikoku

**Actualizado:** 27 de noviembre de 2026  
**Alcance:** implementación, evidencia local reproducible, validación de despliegue y límites conocidos.

## 1. Resumen ejecutivo

Daikoku es un asistente académico RAG que permite consultar documentos propios mediante recuperación local, orquestación LangGraph, memoria por sesión, fuentes complementarias y respuestas con referencias. Se prioriza la evidencia de los documentos cargados; Wikipedia se usa como complemento cuando la recuperación local no basta, no como sustituto silencioso de la fuente del usuario.

La implementación integra Gradio, FastAPI con SSE, Streamlit, un dashboard HTML servido por Nginx, un servidor MCP de solo lectura y Ollama. Ollama está configurado como generador principal con el modelo `qwen3:4b`; Mistral es un respaldo configurable. La configuración de una clave o URL no significa que el proveedor esté disponible: los errores observados se muestran por separado en los dashboards.

La evidencia principal incluye benchmarks repetibles, pruebas unitarias, trazas JSONL, Docker Compose, controles de privacidad y simulaciones locales de seguridad. Las métricas automáticas no reemplazan la evaluación humana ni certifican calidad científica o seguridad de producción.

## 2. Objetivo, alcance y alineación con EP3

El objetivo es apoyar el estudio de material académico: convertir archivos a texto consultable, localizar fragmentos relevantes, sintetizar una respuesta breve y conservar el origen de la evidencia. El sistema es una herramienta de apoyo y no reemplaza la lectura crítica ni la revisión del usuario.

Este informe ordena el trabajo según las capacidades de evaluación descritas en la checklist del proyecto: problema y solución, arquitectura, recuperación, generación, evaluación reproducible, rendimiento, persistencia, observabilidad, seguridad, interfaz y despliegue. No declara aprobados indicadores institucionales que dependan de una pauta o evaluación humana externa.

## 3. Arquitectura implementada

### 3.1 Flujo de consulta

`router → tool_layer → retrieve_context | retrieve_external → memory → observability → finalizer`

1. Se valida la pregunta y el estado de sesión/trace.
2. El router elige recuperación local o una ruta externa/complementaria.
3. La recuperación local busca fragmentos del corpus y conserva metadata.
4. Si falta evidencia, Wikipedia puede aportar contexto adicional.
5. Se integra la memoria de conversación y se registran eventos del flujo.
6. El finalizer genera o devuelve una respuesta prudente, valida su forma y persiste el historial.

Cuando falla la traducción, el flujo conserva las citas y evidencia local en su idioma original en vez de borrarlas para reemplazarlas por Wikipedia. La generación externa, si falla, no autoriza a inventar una traducción o una cita.

### 3.2 Componentes

| Componente | Responsabilidad |
|---|---|
| `src/agente.py` | Estado `AgentState`, LangGraph, routing, memoria, finalizer y telemetría |
| `src/ingesta.py` | Extracción, normalización, chunking y ubicaciones documentales |
| `src/retrieval.py` | FAISS preferente, alternativas Chroma/in-memory y búsqueda híbrida |
| `src/generacion.py` | Ollama, respaldo Mistral y respuesta local prudente |
| `src/memory_store.py` | Sesiones y checkpoints en SQLite |
| `src/security.py`, `src/resilience.py` | Sanitización, controles de salida, retry y límites |
| `api.py` | API FastAPI, health, consulta, sesiones, trazas y streaming |
| `mcp_server.py` | Herramientas locales de lectura; no sustituye LangGraph |
| `main.py`, `dashboard.py`, `web/` | Gradio y dashboards operativos/analíticos |

## 4. Ingesta, recuperación y citación

Se admiten TXT, Markdown, RST, CSV, PDF, DOCX, XLSX, XLS y PPTX. La extracción por secciones permite adjuntar ubicación cuando el formato la ofrece: página PDF, hoja/rango de filas, diapositiva o filas CSV. El OCR de PDF es opcional; no se debe asumir que los documentos escaneados se procesan si no está habilitado y disponible.

La búsqueda combina similitud vectorial y coincidencia léxica, con reordenamiento y reducción de redundancia. FAISS fue el backend de las evidencias principales. Chroma e in-memory son alternativas; el comportamiento no depende de que FAISS esté instalado.

Las referencias conservan `source`, `title`, `chunk_id`, `document_type`, `ingested_at` y `location` cuando existen. La referencia identifica la evidencia recuperada, pero por sí sola no certifica que cada afirmación de la respuesta esté correctamente sustentada.

El índice de documentos cargados desde Gradio se mantiene en memoria y está aislado por sesión. Al recrear los contenedores ese índice volátil se reinicia: hay que volver a cargar los documentos para una demostración. La API aún necesita identidad/autorización de sesión más fuerte antes de ofrecer aislamiento multiusuario como garantía.

## 5. Evaluación reproducible de recuperación

El dataset versionado contiene 8 fragmentos y 10 consultas de evaluación; la evaluación híbrida se ejecutó cinco veces. Los resultados pertenecen a ese corpus y configuración, no se generalizan automáticamente a documentos nuevos.

| Métrica | Baseline directo | Recuperación híbrida |
|---|---:|---:|
| Precision@3 | 0.066667 | 0.233333 |
| Recall@3 | 0.150000 | 0.650000 |
| MRR | 0.150000 | 0.583333 |
| nDCG@3 | 0.163093 | 0.602130 |

La evidencia híbrida reporta cobertura 0.933333 y consistencia 1.0. En las ejecuciones registradas quedaron 5 fallos de recuperación y 45 resultados parciales: el aumento de recall no elimina la necesidad de revisar la relevancia de cada contexto.

### 5.1 Prueba de tamaño de chunk

| Tamaño / overlap | Chunks | Precision@3 | Recall@3 | Latencia media |
|---|---:|---:|---:|---:|
| 180 / 20 | 11 | 0.066667 | 0.200000 | 0.192070 ms |
| 300 / 40 | 8 | 0.000000 | 0.000000 | 0.206350 ms |
| 500 / 80 | 8 | 0.000000 | 0.000000 | 0.207270 ms |

La variante 180/20 fue la mejor de esta prueba pequeña; se debe revalidar con un corpus más amplio antes de adoptarla como óptimo general.

## 6. Generación y disponibilidad de proveedores

### 6.1 Configuración actual

| Proveedor | Función prevista | Resultado conocido y límite |
|---|---|---|
| Ollama (`qwen3:4b`) | Generador principal local | El contenedor está healthy y el modelo aparece instalado. La última consulta registrada antes del rebuild agotó el timeout de 120 s; no se confirmó una generación nueva después de reconstruir. |
| Mistral | Respaldo externo | La última solicitud registrada falló con HTTP 402 (`PaymentRequired`). La clave presente no aporta saldo ni demuestra acceso operativo. |
| Gemini | Historial, no proveedor activo en el selector actual | El health conserva un estado anterior `PermissionDenied`; la comparación documentada tuvo 0 resultados Gemini reales exitosos. |
| Wikipedia | Contexto externo complementario | La última actividad registrada tuvo resultado en español; la ruta inglesa puede quedar vacía si no encuentra evidencia. No reemplaza documentos cargados. |
| Fallback local | Respuesta acotada y abstención | Mantiene evidencia/citas disponibles y evita presentar como síntesis una respuesta que no pudo generarse con fiabilidad. |

La comparación de proveedores del 24 de noviembre contiene 20 solicitudes (local y Gemini), pero registra `gemini_successful_comparisons = 0` y `gemini_available = false`. Sus filas no deben presentarse como una comparación real de calidad de modelos. Esa evidencia no incluye una comparación real de Mistral ni de Ollama.

### 6.2 Pruebas y comportamiento de degradación

La suite incluye proveedores simulados, errores de cuenta/cuota, timeouts, fallback Ollama→Mistral→local, traducción de evidencia seleccionada, respuestas en español, citas y abstención ante evidencia insuficiente. La suite normal no necesita llamadas de red a modelos externos.

## 7. Rendimiento y recursos

La evidencia `phase4_performance.json`, generada el 24 de noviembre, reúne 40 ejecuciones locales:

| Medición | Resultado |
|---|---:|
| Throughput | 0.497763 consultas/s |
| Latencia end-to-end media / mediana | 2008.870610 / 2074.744300 ms |
| Latencia end-to-end p95 / máximo | 2284.103600 / 2708.722000 ms |
| Recuperación media | 0.110645 ms |
| Finalizer medio | 1988.462860 ms |
| RSS al inicio / fin | 551.953 / 551.973 MB |

El finalizer domina el tiempo observado. El muestreo reportó una NVIDIA GeForce RTX 5060, 4267 MB de 8151 MB asignados y 79% de utilización; es contexto de esa ejecución, no garantía de hardware o rendimiento en otro equipo.

Las métricas de retrieval de submilisegundo son de la búsqueda local medida y no deben confundirse con latencia completa de respuesta del agente.

## 8. Memoria y observabilidad

La memoria combina historial reciente acotado, resumen persistente y checkpoints SQLite. El historial y los resúmenes tienen políticas de deduplicación, TTL y límites; algunas funciones de checkpointing son adaptadores/fallback propios, no implican usar todos los componentes opcionales oficiales de LangGraph.

Cada ejecución correlaciona `session_id` y `trace_id`. Los eventos incluyen decisiones del router, recuperación, memoria, proveedores, progreso y resultado del finalizer. Las trazas se guardan en JSONL con redacción de secretos. La evidencia de demostración `demo_ep3.json` registra una ejecución local con 9 eventos y backend FAISS.

`GET /health` separa la salud de la API de la configuración de proveedor y de los últimos resultados registrados por módulo. Un estado de módulo es el último evento observado, no una prueba activa continua. Los dashboards ahora muestran su timestamp; los benchmarks también conservan su propia fecha y se identifican como históricos.

## 9. Seguridad, privacidad y uso responsable

Controles implementados incluyen detección/redacción de PII, detección básica de prompt injection, sanitización de contexto, validación del estado y salida, política de herramientas, límites de ejecución y redacción de secretos en telemetría. MCP permanece read-only.

La evidencia de seguridad controlada registra cuatro casos locales: prompt injection, payload splitting, consulta académica normal y salida peligrosa. Tres casos fueron bloqueados, hubo cero efectos secundarios y la cadena HMAC se validó con 15 registros.

Esto es una simulación local White Box, no un pentest contra terceros ni una certificación. La rotación/revocación de credenciales históricas, cuando se requiera, es una acción externa y debe verificarse en el proveedor. No incluir credenciales o `.env` en capturas, manifiestos, commits ni presentación.

## 10. Resiliencia y fallos conocidos

El flujo tiene timeouts, reintentos acotados, clasificación de errores, circuit breaker y límites de nodos/reintentos. Se han probado de forma simulada la recuperación de SQLite, archivos problemáticos y fallos de proveedor.

En el health consultado después del rebuild, la API reportó `ok`, recuperación local y Wikipedia en español `ok`; los últimos resultados guardados para Ollama, Mistral y traducción seguían siendo `ProviderTimeout`, `PaymentRequired` y `ProvidersUnavailable`. Sus marcas de tiempo eran anteriores al rebuild. Por ello, el contenedor saludable no se debe interpretar como confirmación de que la inferencia Ollama o la cuenta Mistral ya funcionan.

## 11. API, dashboards y despliegue

La API ofrece health, consulta, sesiones, trazas y streaming; usa esquemas Pydantic, correlación `X-Trace-ID`, rate limiting y autenticación configurable. Una credencial compartida y un `session_id` enviado por el cliente no bastan para un servicio multiusuario público.

Los dashboards son complementarios:

- Streamlit (`8501`): análisis de métricas, errores, latencias, trazas, módulos y hallazgos.
- HTML/Bootstrap (`8080`): vista ejecutiva responsive, Charts.js, filtros y descargas JSON/CSV.
- Ambos separan la salud HTTP/API de resultados de proveedores y de evidencia histórica. Un proveedor “configurado” no se presenta como “operativo”.

El stack de desarrollo incluye seis servicios principales: agente Gradio (`7860`), API (`8000`), dashboard Streamlit (`8501`), dashboard web (`8080`), MCP (stdio) y Ollama (red interna). En la verificación posterior al rebuild del 27 de noviembre, esos contenedores aparecieron healthy; `/health` respondió HTTP 200 y ambos dashboards respondieron HTTP 200. El modelo `qwen3:4b` estaba presente en Ollama. Esta verificación no reemplaza la prueba pendiente de una generación nueva con Ollama.

Docker Compose incluye health checks, políticas de reinicio y volúmenes de sesiones/trazas/modelos. El índice de cargas de Gradio no está en un volumen persistente. HTTPS público, secret manager, staging y aislamiento/identidad multiusuario siguen fuera del alcance validado.

## 12. Incidencias del benchmark y límites

El detector de anomalías se generó el 25 de noviembre a partir de evidencias anteriores y encontró:

- finalizer como cuello de botella principal;
- 5 fallos de recuperación y 45 contextos parciales;
- p95 end-to-end de 2284.1036 ms en el benchmark de rendimiento.

Estos hallazgos son históricos, no alertas operativas actuales. Otras limitaciones:

- corpus de evaluación reducido (8 fragmentos y 10 consultas);
- clasificación automática de generación con limitaciones: en `phase3_generation.json` las 10 respuestas se clasificaron `NOT_MENTIONED`;
- evaluación humana formal pendiente;
- sin benchmark real comparable de Ollama/Mistral/Gemini bajo cuotas disponibles;
- extracción OCR opcional y no certificada para documentos escaneados;
- el aislamiento por sesión en Gradio no equivale a autenticación multiusuario de API;
- un reinicio de contenedor borra los índices documentales volátiles de Gradio.

## 13. Estado verificable para la presentación EP3

### Demostrar

1. Cargar nuevamente un documento (los contenedores fueron recreados y el índice previo era volátil).
2. Preguntar por un dato presente y mostrar respuesta, fuente, chunk y ubicación si el archivo lo permite.
3. Mostrar el progreso de tareas y el estado operativo; explicar que los estados de módulos llevan fecha.
4. Abrir la traza/benchmark y separar resultado reproducible de estado en vivo.
5. Mostrar las limitaciones sin presentar como exitosos los proveedores con errores registrados.

### Evitar afirmar

- que Mistral está operativo solo porque hay una clave configurada;
- que el modelo Ollama respondió correctamente después del rebuild sin repetir la consulta;
- que las métricas automáticas equivalen a evaluación humana;
- que el sistema es multiusuario, certificado o listo para producción pública;
- que Wikipedia reemplaza o demuestra el uso de los archivos del usuario.

## 14. Conclusiones

Daikoku implementa una arquitectura RAG modular con recuperación local prioritaria, generación local configurable, respaldo externo, fuentes trazables, memoria, API, MCP read-only y observabilidad. El benchmark híbrido mejoró Recall@3 de 0.15 a 0.65 y nDCG@3 de 0.163093 a 0.602130 en el conjunto de evaluación registrado.

La entrega es demostrable en un entorno local controlado, con límites y deuda externa explícitos. El cierre técnico debe conservar la distinción entre código/configuración, resultados históricos y disponibilidad real de los servicios.

## 15. Anexos y referencias

- Dataset: `docs/data/evaluation_dataset.json`.
- Evidencia: `docs/data/evidence/phase1_baseline.*`, `phase2_metrics.*`, `phase3_generation.*`, `phase3_provider_comparison.*`, `phase4_performance.*`, `phase5_telemetry.*`, `phase7_anomalies.*`, `phase8_chunk_benchmark.*`, `phase10_security.*`, `phase11_resilience.*` y `phase14_red_blue.*`.
- Manifiestos: `docs/data/evidence/benchmark_manifest.json` y `closure_manifest.json`.
- Diagramas: `docs/images/diagrama_arquitectura.png` y `docs/images/diagrama_flujo_rag.png`.
- Checklist de evaluación: `checklist_evaluacion_progreso.md`.
- Guion oral: `guion_presentacion_ep3.md`.
- Prompt maestro para diapositivas: `prompt_maestro_presentacion_ep3.md`.
- Detalle de operación: `observabilidad_produccion.md` y `deploy_docker.md`.
