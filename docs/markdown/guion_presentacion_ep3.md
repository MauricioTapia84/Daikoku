# Guion oral de presentación EP3 — Daikoku

**Duración objetivo:** máximo 7 minutos, más preguntas.  
**Audiencia:** docente evaluador y curso.  
**Base:** [informe técnico final](informe_tecnico_final.md), checklist EP3 y evidencias JSON/CSV citadas al final.

> Reemplace los campos entre corchetes con sus datos institucionales. No muestre claves, `.env`, sesiones reales ni logs que incluyan información personal. El índice de documentos de Gradio es volátil: vuelva a cargar el archivo antes de la exposición.

## Diapositiva 1 — Daikoku: asistente académico documental (0:00–0:25)

**En pantalla:** nombre del proyecto, propósito y una imagen/diagrama propio.

**Presentador:**

«Buenos días. Presento Daikoku, un asistente académico para consultar documentos de estudio. El problema que aborda es concreto: cuando la información está repartida entre PDFs, planillas y apuntes, encontrar el fragmento correcto y citar de dónde salió toma tiempo. Daikoku busca facilitar esa consulta, sin reemplazar la lectura crítica ni la revisión de las fuentes.»

**Transición:** «Primero, mostraré qué aporta respecto de una respuesta genérica de un chatbot.»

## Diapositiva 2 — Problema y propuesta (0:25–0:55)

**En pantalla:** documento → fragmentos relevantes → respuesta con fuentes.

**Presentador:**

«Un chatbot puede contestar desde su conocimiento general, aunque no haya leído el material de la asignatura. Daikoku prioriza los documentos que carga la persona: extrae su contenido, lo divide en fragmentos, recupera los más relacionados con la pregunta y prepara una respuesta con referencias. Si la evidencia local no alcanza, puede complementar con Wikipedia. La fuente externa no debe borrar ni reemplazar en silencio una fuente documental recuperada.»

## Diapositiva 3 — Flujo de uso e ingesta (0:55–1:35)

**En pantalla:** cargar archivo, escribir consulta y resultado con cita.

**Presentador:**

«El usuario carga archivos y escribe una pregunta. El sistema admite TXT, Markdown, RST, CSV, PDF, DOCX, XLSX, XLS y PPTX. La extracción conserva ubicaciones cuando el formato las ofrece, como página de PDF, hoja y filas de una planilla, diapositiva o filas CSV. La ubicación depende del formato y no se inventa una página cuando no se puede conocer.»

«Después se crean fragmentos con metadata para poder rastrear el origen. En PDF escaneados el OCR es opcional; por eso no afirmaré que todos los documentos escaneados se procesan automáticamente.»

## Diapositiva 4 — Arquitectura del agente (1:35–2:20)

**En pantalla:** diagrama del grafo y nombres de los nodos principales.

**Presentador:**

«La orquestación usa LangGraph. El router elige una ruta; la capa de herramientas prepara la recuperación documental o externa; después se integra la memoria, se registra la ejecución y el finalizer prepara la respuesta. Esta separación permite observar qué tarea está realizando el agente y manejar errores sin convertir una falla externa en una respuesta inventada.»

«La recuperación usa FAISS en las evidencias principales y combina similitud vectorial con señales léxicas, reordenamiento y reducción de redundancia. Chroma y una alternativa en memoria se mantienen como opciones, así que la aplicación no depende exclusivamente de FAISS.»

## Diapositiva 5 — Evidencia y resultados de recuperación (2:20–3:10)

**En pantalla:** tabla comparativa baseline/híbrido; citar el JSON del benchmark.

**Presentador:**

«La evaluación usa un dataset pequeño y fijo: ocho fragmentos y diez consultas, con cinco ejecuciones. En ese conjunto, Recall@3 pasó de 0,15 a 0,65; MRR, de 0,15 a 0,583; y nDCG@3, de 0,163 a 0,602. La Precision@3 pasó de 0,067 a 0,233.»

«Esto muestra una mejora en el ranking para este dataset, no una garantía para cualquier documento. Quedaron cinco fallos de recuperación y 45 resultados parciales en las ejecuciones registradas; por eso la pertinencia de la evidencia todavía necesita revisión.»

## Diapositiva 6 — Respuesta, fuentes y memoria (3:10–3:50)

**En pantalla:** una respuesta de demostración con fuente, chunk y ubicación; vista de trace.

**Presentador:**

«La respuesta debe permitir volver a la evidencia. La lista de fuentes incluye el documento y el fragmento, y la ubicación cuando está disponible. La API entrega las fuentes por separado para que una interfaz pueda presentarlas. La cita identifica el contexto recuperado; no prueba por sí sola que todas las frases estén perfectamente sustentadas.»

«La memoria conserva continuidad por sesión mediante historial acotado y persistencia SQLite. Las trazas correlacionan `session_id` y `trace_id`, y registran eventos del flujo sin exponer claves. Los índices de documentos de Gradio viven en memoria: si se recrea el contenedor, hay que volver a cargar los archivos.»

## Diapositiva 7 — Rendimiento y observabilidad (3:50–4:35)

**En pantalla:** métricas de `phase4_performance.json` y dashboard con fechas.

**Presentador:**

«En el benchmark de rendimiento del 24 de noviembre se midieron 40 ejecuciones. La latencia end-to-end media fue aproximadamente 2.009 milisegundos, el p95 aproximadamente 2.284 milisegundos y el throughput 0,498 consultas por segundo. El finalizer concentró cerca de 1.988 milisegundos de media.»

«El cuello de botella principal está en la generación/finalización, no en la búsqueda vectorial. Estas cifras son una medición local de esa fecha y ese equipo. El dashboard distingue estas métricas históricas del estado actual de la API y fecha los últimos resultados registrados de cada módulo.»

## Diapositiva 8 — Proveedores, seguridad y límites (4:35–5:25)

**En pantalla:** flujo Ollama principal → Mistral respaldo → fallback; controles y tabla de estados.

**Presentador:**

«La configuración actual selecciona Ollama con `qwen3:4b` como generador principal y Mistral como respaldo. El contenedor y el modelo están presentes, pero la última consulta de Ollama registrada antes del rebuild agotó el timeout. Mistral devolvió HTTP 402. Por eso no presentaré ninguno como generación exitosa en esta comprobación. Gemini aparece solo como estado histórico; no es el proveedor activo del selector actual.»

«En seguridad se probaron cuatro casos locales controlados: tres fueron bloqueados y no hubo efectos secundarios. Son pruebas simuladas, no un pentest ni una certificación. También siguen pendientes la evaluación humana formal y un aislamiento/autorización multiusuario más fuerte.»

## Diapositiva 9 — Demostración en vivo (5:25–6:35)

**En pantalla:** Gradio, una pregunta respondible por el documento y luego el dashboard.

**Presentador:**

«Voy a cargar un documento de prueba y hacer una pregunta cuya respuesta esté explícitamente ahí. Primero muestro el archivo cargado; luego la consulta, el progreso del agente y la respuesta con su fuente. Después abro el dashboard para diferenciar la salud de la API de los últimos resultados de los proveedores.»

**Pasos del presentador:**

1. Cargar el archivo de prueba y esperar la confirmación de ingesta.
2. Preguntar por un concepto claramente presente en el documento.
3. Mostrar respuesta, fuente, chunk y ubicación disponible.
4. Abrir `http://localhost:8080` o `http://localhost:8501`.
5. Señalar la fecha de benchmark y los timestamps de los módulos.

**Si Ollama tarda o falla:** «El contenedor está disponible, pero la última inferencia registrada agotó el timeout; no voy a atribuir esta salida a Ollama. Mostraré la recuperación y las citas, y explicaré el fallback que quedó documentado.»  
**Si falta el archivo o se reinició el stack:** vuelva a cargarlo; no use una respuesta anterior como prueba de ingesta de esta sesión.

## Diapositiva 10 — Cierre (6:35–7:00)

**En pantalla:** tres resultados, tres límites y agradecimiento.

**Presentador:**

«En síntesis, Daikoku integra ingesta documental, recuperación local prioritaria, respuestas trazables, memoria por sesión, observabilidad, una API y dashboards. El benchmark del corpus disponible muestra mejora de Recall@3 y nDCG@3 frente al baseline. El siguiente paso es validar más documentos con personas, obtener una generación Ollama repetible, resolver el acceso/cuota de Mistral y fortalecer la identidad por usuario antes de ofrecer el sistema fuera del entorno local. Muchas gracias; quedo atento a sus preguntas.»

## Preparación previa

- Ejecutar `docker compose config --quiet` y revisar `docker compose ps`.
- Confirmar API `/health`, Gradio, Streamlit y dashboard HTML.
- Volver a cargar el documento de demostración y comprobar sus referencias.
- Abrir las evidencias `phase2_metrics.json`, `phase4_performance.json`, `phase14_red_blue.json` y `demo_ep3.json`.
- No iniciar benchmarks externos ni cambiar `.env` durante la presentación.
- Mantener una captura local del dashboard por si falla el CDN o la conectividad.
- Completar nombres, curso, fecha e institución según las instrucciones de entrega.

## Preguntas previsibles

**¿Por qué RAG en lugar de consultar solo un modelo?**  
«Para priorizar documentos propios, recuperar fragmentos verificables y exponer sus referencias. El modelo no sustituye el índice documental.»

**¿Mistral ya está funcionando?**  
«Está configurado como respaldo, pero la última solicitud registrada falló con HTTP 402. Configuración no equivale a cuota o acceso.»

**¿El proyecto está listo para varios usuarios en Internet?**  
«No. La validación corresponde a un entorno local. Aún se requiere identidad/autorización robusta, despliegue HTTPS, gestión de secretos y pruebas de aislamiento multiusuario.»

**¿Las métricas demuestran que las respuestas son correctas?**  
«No por sí solas. Miden el dataset y las reglas automatizadas; falta una evaluación humana formal.»
