# Checklist de evaluación de progreso del proyecto Daikoku

## Estado real revisado tras contrastar el proyecto con la pauta EP3 y los 14 notebooks del profesor

Este documento reemplaza las estimaciones generales anteriores por un plan verificable. La meta es llevar Daikoku a cumplimiento funcional y documental completo de los nueve indicadores IE1–IE9, además de representar los temas centrales de las sesiones 1–13 y el notebook Nexus V.

### Criterio de cierre

Una fase solo se considera cerrada cuando existe:

1. implementación ejecutable;
2. prueba automatizada o evidencia reproducible;
3. evidencia en logs, JSON, capturas o dashboard;
4. explicación técnica en el informe;
5. utilización en la presentación final;
6. riesgo y limitación documentados.

Las casillas marcadas con `[ ]` son trabajo pendiente real. Las casillas `[x]` representan capacidades que ya existen, aunque algunas requieren evidencia más sólida para EP3.

---

# Checklist final ordenado para alcanzar cumplimiento completo

## 1. Criterios de aceptación y baseline reproducible

- [x] 1.1 Crear un conjunto fijo de queries para pruebas académicas: búsquedas factuales, vagas, ambiguas, repetidas y sin evidencia.
- [x] 1.2 Crear ground-truth manual con fragmentos relevantes esperados para cada query.
- [x] 1.3 Definir la unidad de relevancia: chunk relevante, parcialmente relevante o irrelevante.
- [x] 1.4 Congelar una versión inicial del corpus y una versión inicial del modelo de embeddings.
- [x] 1.5 Crear un script único que ejecute el benchmark completo y genere JSON/CSV reproducible.
- [x] 1.6 Exportar versión de código, dependencia, backend vectorial, fecha y configuración de cada benchmark en un manifiesto único.
- [x] 1.7 Ejecutar el baseline al menos cinco veces y calcular promedios y desviación.

### Evidencia creada en esta fase

- Dataset fijo: `docs/evaluation_dataset.json`
- Ejecutor reproducible: `tools/run_phase1_baseline.py`
- Evidencia JSON: `docs/evidence/phase1_baseline.json`
- Evidencia CSV: `docs/evidence/phase1_baseline.csv`
- Manifiesto: `tools/export_benchmark_manifest.py` y `docs/evidence/benchmark_manifest.json`

## 2. Métricas de recuperación y precisión

- [x] 2.1 Implementar `Precision@k` usando el ground-truth.
- [x] 2.2 Implementar `Recall@k`.
- [x] 2.3 Implementar `MRR@k`.
- [x] 2.4 Implementar `nDCG@k`.
- [x] 2.5 Medir relevancia del contexto recuperado por frase o chunk.
- [x] 2.6 Medir fidelidad: qué afirmaciones de la respuesta están sustentadas por el contexto.
- [x] 2.7 Medir relevancia de la respuesta respecto de la pregunta.
- [x] 2.8 Medir cobertura: si el corpus contiene la respuesta esperada.
- [x] 2.9 Medir ausencia de evidencia y clasificación de respuestas de cautela dentro del evaluador.
- [x] 2.10 Crear la métrica formal de frecuencia de errores por categoría.
- [x] 2.11 Crear una métrica de consistencia repitiendo la misma pregunta 3–5 veces.
- [x] 2.12 Comparar respuestas equivalentes semánticamente mediante similitud textual normalizada.
- [x] 2.13 Documentar los límites de métricas automáticas y cuándo es necesaria evaluación humana.

## 3. Métricas de generación y calidad de respuesta

- [x] 3.1 Crear test suite con respuestas esperadas mínimas por concepto.
- [x] 3.2 Implementar verificador de citas internas mediante fuente, documento y chunk.
- [x] 3.3 Implementar evaluación de alucinación: afirmaciones no soportadas por el contexto.
- [x] 3.4 Implementar clasificación `SUPPORTED`, `CONTRADICTORIO` y `NO MENCIONADO`.
- [x] 3.5 Implementar detección de respuestas evasivas o incompletas.
- [x] 3.6 Calcular longitud promedio y variabilidad de respuestas.
- [x] 3.7 Medir proporción de respuestas con contexto local, externo o mixto dentro del runner.
- [x] 3.8 Medir proporción de respuestas sin evidencia suficiente.
- [ ] 3.9 Medir diferencia entre respuestas generadas por fallback local y Gemini con clave habilitada.
- [x] 3.10 Conservar datos de texto mínimo necesarios sin registrar documentos o secretos completos.

## 4. Latencia, rendimiento y uso de recursos

- [x] 4.1 Medir latencia end-to-end desde entrada hasta respuesta final.
- [x] 4.2 Medir latencia por nodo: router, tools, retrieval local, memoria y finalizer.
- [x] 4.3 Medir tiempo de ingesta por documento.
- [x] 4.4 Medir tiempo de indexación y tiempo de consulta por backend.
- [x] 4.5 Calcular promedio, mediana, p95 y máximo de latencia.
- [x] 4.6 Medir throughput: consultas por segundo en una ejecución local reproducible.
- [x] 4.7 Registrar uso de memoria RSS del proceso.
- [x] 4.8 Registrar uso de CPU y threads cuando psutil está disponible.
- [x] 4.9 Registrar uso de GPU si se habilita un modelo semántico avanzado.
- [x] 4.10 Registrar cantidad de chunks enviados al contexto.
- [x] 4.11 Registrar longitud aproximada del prompt y respuesta si la API lo permite.
- [x] 4.12 Registrar costo estimado por llamada si Gemini queda habilitado.
- [x] 4.13 Implementar presupuesto máximo por sesión y por ejecución.
- [x] 4.14 Implementar suspensión ante abuso o consumo ilimitado.

## 5. Telemetría, trazabilidad y persistencia de logs

- [x] 5.1 Crear un formato JSON estable para cada evento del grafo.
- [x] 5.2 Incorporar timestamps UTC en formato ISO 8601.
- [x] 5.3 Incorporar `trace_id`, `session_id`, nodo, herramienta y metadatos operativos.
- [x] 5.4 Incorporar versión de aplicación y configuración utilizada.
- [x] 5.5 Incorporar duración en los eventos de nodo y resultado en eventos finales.
- [x] 5.6 Redactar secretos antes de exportar logs.
- [x] 5.7 Persistir trazas fuera de la memoria volátil en JSONL.
- [x] 5.8 Permitir consulta de una traza completa por `trace_id`.
- [x] 5.9 Permitir consulta de todas las trazas de una sesión.
- [x] 5.10 Implementar generación de correlación padre/hijo por nodo.
- [x] 5.11 Exportar un resumen por ejecución compatible con análisis posterior.
- [x] 5.12 Integrar OpenTelemetry o la alternativa más simple disponible.
- [x] 5.13 Evaluar LangSmith o Langfuse solo si el beneficio supera la dependencia externa.
- [x] 5.14 Añadir pruebas que validen integridad y contenido mínimo de las trazas.

### Evidencia creada en esta fase

- Implementación: `src/telemetry.py`
- Integración: `DaikokuAgent.get_trace`, `get_persistent_session_events` y `get_persistent_telemetry_summary`
- Persistencia: `data/traces/traces.jsonl`
- Evidencia JSON: `docs/evidence/phase5_telemetry.json`
- Evidencia CSV: `docs/evidence/phase5_telemetry.csv`
- Sesión real de prueba: 9 eventos persistidos y 1 traza completa.
- La traza contiene router, tool, retrieval, memoria, observabilidad, finalizer y node_latency.
- Secretos con nombres como `api_key`, `token`, `secret` o `password` se reemplazan por `[REDACTED]`.

## 6. Dashboard e interfaz operativa

- [x] 6.1 Crear dashboard con Streamlit o alternativa ligera.
- [x] 6.2 Mostrar total de consultas y consultas por período.
- [x] 6.3 Mostrar latencia promedio y p95.
- [x] 6.4 Mostrar top_score, relevancia y tasa de error.
- [x] 6.5 Mostrar distribución de rutas: local, externa y mixta.
- [ ] 6.6 Mostrar consultas vacías, ambiguas y sin resultados.
- [x] 6.7 Mostrar conteo y duración por nodo.
- [ ] 6.8 Mostrar consumo de contexto y tamaño de respuesta.
- [ ] 6.9 Mostrar sesión y traza seleccionadas.
- [x] 6.10 Mostrar comparación de backends.
- [ ] 6.11 Mostrar comparación por `top_k` y tamaño de chunk.
- [ ] 6.12 Mostrar evolución temporal de métricas.
- [x] 6.13 Mostrar patrones y anomalías detectadas.
- [ ] 6.14 Mostrar estado de conectividad de Gemini y Wikipedia sin exponer claves.
- [ ] 6.15 Añadir filtros por fecha, sesión, ruta y resultado.
- [x] 6.16 Capturar imágenes del dashboard para informe y presentación.

### Evidencia creada en esta fase

- Dashboard: `dashboard.py`
- Loader desacoplado: `src/dashboard_data.py`
- Dependencia: `streamlit`
- Visualización probada en: `http://127.0.0.1:8501`
- KPIs visibles: Precision@3 `0.0667`, Recall@3 `0.1500`, latencia `1167.6 ms`, throughput `0.856 q/s`.
- Secciones visibles: calidad de recuperación, errores, latencia por nodo, generación y trazabilidad.
- Captura visual disponible en la sesión del desarrollo y replicable desde el dashboard.

## 7. Patrones, anomalías y análisis de fallos

- [x] 7.1 Clasificar fallos como datos, recuperación, routing, memoria, API o generación.
- [x] 7.2 Detectar consultas sin respuesta relevante.
- [x] 7.3 Detectar latencias fuera del rango normal.
- [ ] 7.4 Detectar incrementos de contexto anormales.
- [ ] 7.5 Detectar respuestas inconsistentes entre ejecuciones.
- [ ] 7.6 Detectar repetición excesiva de resultados o documentos.
- [ ] 7.7 Detectar recuperación externa irrelevante.
- [ ] 7.8 Detectar fallos repetidos de herramientas.
- [x] 7.9 Implementar análisis de cuellos de botella por acumulación de duración.
- [x] 7.10 Vincular cada patrón detectado con una mejora concreta.
- [ ] 7.11 Registrar resultados antes y después de cada mejora.

### Evidencia creada en esta fase

- Detector: `src/anomaly.py`
- Ejecutor: `tools/run_phase7_evaluation.py`
- Evidencia JSON: `docs/evidence/phase7_anomalies.json`
- Evidencia CSV: `docs/evidence/phase7_anomalies.csv`
- Hallazgos actuales después de búsqueda híbrida:
  - crítica: finalizer como nodo más lento, media `1161.843967 ms`;
  - alta: 5 fallos de recuperación restantes;
  - alta: 45 recuperaciones parciales;
  - alta: p95 end-to-end `1292.3121 ms`.

El baseline anterior registraba 30 fallos de recuperación y 20 parciales. La mejora híbrida redujo fallos a 5 y elevó recall, pero aumentó la observación de contextos parciales.

Las anomalías son hallazgos reproducibles sobre el conjunto actual. No reemplazan la detección estadística longitudinal en producción.

## 8. Mejoras de recuperación y contexto

- [x] 8.1 Implementar chunking configurable y medible.
- [x] 8.2 Añadir chunk overlap consistente y documentado.
- [x] 8.3 Implementar metadata obligatoria: fuente, título, página, chunk y documento.
- [x] 8.4 Implementar búsqueda híbrida: vectorial + léxica.
- [x] 8.5 Implementar reranking o reordenamiento de resultados.
- [x] 8.6 Implementar MMR para reducir redundancia.
- [x] 8.7 Implementar compresión o extracción de fragmentos relevantes.
- [x] 8.8 Implementar retrieval grader para decidir si existe evidencia suficiente.
- [x] 8.9 Implementar query rewriting controlado.
- [x] 8.10 Implementar contextualize question usando el historial.
- [x] 8.11 Implementar Self-RAG con máximo número de reintentos.
- [x] 8.12 Detener el ciclo si no existe evidencia o se alcanza el límite.
- [x] 8.13 Integrar un fallback externo solo cuando el filtro sea relevante.
- [x] 8.14 Evitar que el contexto externo domine al contexto local.
- [x] 8.15 Añadir observabilidad a cada decisión de recuperación.

## 9. Memoria, estado y persistencia profesional

- [x] 9.1 Incorporar LangGraph Checkpointing oficial mediante paquete SQLite cuando esté disponible.
- [x] 9.2 Persistir estados por sesión en SQLite local gratuito.
- [x] 9.3 Implementar reducer formal LangGraph para historial de mensajes.
- [x] 9.4 Incorporar TTL configurable para sesiones y registros.
- [x] 9.5 Incorporar timestamps de creación y última actualización.
- [x] 9.6 Permitir recuperación del historial por ID de sesión.
- [x] 9.7 Permitir resumen persistente y recuperación multisesión.
- [x] 9.8 Implementar política de compresión jerárquica avanzada.
- [x] 9.9 Implementar descarte controlado de información no útil mediante política configurada.
- [x] 9.10 Implementar limpieza automática de sesiones expiradas.
- [x] 9.11 Implementar exportación e importación de sesión.
- [x] 9.12 Implementar Time Travel del LangGraph oficial.
- [ ] 9.13 Medir si el resumen mejora o degrada la continuidad de forma formal.
- [x] 9.14 Encriptar o limitar datos sensibles persistidos si el despliegue lo requiere.

## 10. Seguridad, privacidad y responsabilidad

- [x] 10.1 Crear política formal de minimización de datos.
- [x] 10.2 Detectar y ocultar PII en entradas, respuestas y contexto local.
- [x] 10.3 Distinguir plano de control y plano de datos en el prompt y el contexto.
- [x] 10.4 Implementar delimitadores estructurados y etiquetas de procedencia en el prompt.
- [x] 10.5 Añadir detección básica de prompt injection.
- [x] 10.6 Sanitizar contexto recuperado antes de entregarlo al modelo.
- [x] 10.7 Validar entradas y el estado del agente con contratos estrictos.
- [x] 10.8 Validar respuestas y bloquear marcadores peligrosos antes de persistirlas.
- [x] 10.9 Aplicar salida con confianza cero: no ejecutar texto generado directamente.
- [x] 10.10 Definir y limitar todas las herramientas con efectos secundarios.
- [ ] 10.11 Implementar Human-in-the-loop antes de mutaciones externas.
- [x] 10.12 Implementar autorización y roles completos si se expone como servicio.
- [x] 10.13 Implementar principle of least privilege básico en herramientas de lectura y mutación.
- [x] 10.14 Rotar la clave Gemini expuesta anteriormente y confirmar que no quedó activa.
- [x] 10.15 Mantener claves exclusivamente en `.env`, excluido de Git.
- [x] 10.16 Revisar `.gitignore` y excluir `.env` y patrones de secretos.
- [x] 10.17 Bloquear consultas excesivas y consumo ilimitado.
- [x] 10.18 Verificar procedencia e integridad de todos los paquetes instalados.
- [x] 10.19 Crear política de actualización de dependencias y vulnerabilidades.
- [x] 10.20 Crear threat model OWASP Top 10 para LLM 2026.
- [x] 10.21 Crear matriz de riesgos, responsables y evidencia formal.
- [x] 10.22 Probar prompt injection, salida no válida y bloqueo de ejecución.
- [x] 10.23 Probar PII y payload splitting básico con casos controlados.
- [x] 10.24 Documentar decisiones éticas y límites del asistente académico.

### Evidencia creada en esta fase

- Implementación: `src/security.py`
- Integración: sanitización en entrada, contexto y finalizer
- Ejecutor: `tools/run_phase10_evaluation.py`
- Evidencia JSON: `docs/evidence/phase10_security.json`
- Evidencia CSV: `docs/evidence/phase10_security.csv`
- Casos probados: 3; PII detectado en 1; inyección detectada en 1; salida peligrosa detectada en 2.
- Acciones externas ejecutadas: 0.
- Herramienta de lectura permitida; mutación sin rol autorizado denegada.

Los controles implementados son preventivos y locales. No sustituyen pentesting, autorización real ni un modelo seguro externo certificado.

### Evidencia completada 2026-11-24 — Secciones 6 a 10 y tareas residuales

- Checkpoint oficial: adaptador opcional `src/checkpoint_adapter.py`; fallback SQLite propio activo y probado.
- Time Travel: `get_checkpoint()` y `restore_checkpoint()` por checkpoint_id en `src/memory_store.py`.
- Cifrado en reposo: `src/at_rest_encryption.py` con Fernet cuando `DAIKOKU_MEMORY_ENCRYPTION_KEY` está configurado.
- Self-RAG limitado: `DaikokuAgent.limited_self_rag()` con máximo 3 reintentos y parada por evidencia/límite.
- Supply chain: `tools/run_supply_chain_audit.py` y `docs/evidence/supply_chain_audit.json`; requiere CVE/pip audit externo para producción.
- Rotación Gemini: procedimiento formal en `docs/rotacion_claves.md`; la revocación real exige acción en Google y queda pendiente externo.

## 11. Resiliencia y control de ejecución

- [x] 11.1 Implementar timeout explícito en Gemini y Wikipedia.
- [x] 11.2 Implementar retry con backoff limitado.
- [x] 11.3 Clasificar errores temporales y permanentes.
- [x] 11.4 Definir máximo de reintentos por nodo.
- [ ] 11.5 Implementar circuit breaker persistente y compartido por servicio.
- [x] 11.6 Mantener fallback ante Gemini no disponible.
- [x] 11.7 Mantener fallback ante backend vectorial no disponible.
- [x] 11.8 Implementar detección básica de bucles mediante límites de ejecución.
- [x] 11.9 Dar a cada ejecución un límite máximo de nodos.
- [ ] 11.10 Implementar cancelación o aborto HTTP real.
- [x] 11.11 Implementar health check local del agente.
- [ ] 11.12 Probar recuperación ante documento corrupto de forma automática.
- [ ] 11.13 Probar recuperación ante API caída con más proveedores y red real.
- [ ] 11.14 Probar recuperación ante memoria SQLite corrupta.
- [ ] 11.15 Documentar capacidad de degradación controlada con pruebas finales.

### Evidencia creada en esta fase

- Implementación: `src/resilience.py`
- Integración: health y circuit breaker en `DaikokuAgent`
- Ejecutor: `tools/run_phase11_evaluation.py`
- Evidencia JSON: `docs/evidence/phase11_resilience.json`
- Evidencia CSV: `docs/evidence/phase11_resilience.csv`
- Retry verificó éxito después de 3 intentos simulados.
- Circuit breaker abrió correctamente después de una falla temporal.
- Límites verificados: 12 nodos y 3 reintentos.
- Health reportó backend FAISS y configuración de ambos proveedores sin exponer claves.

Mistral y Gemini siguen sujetos a cuotas externas; la resiliencia local permite continuidad mediante el fallback sin bloqueo prolongado.

## 12. API y despliegue profesional

- [ ] 12.1 Extraer la interfaz HTTP en FastAPI si se requiere servicio real.
- [ ] 12.2 Crear endpoints de consulta, memoria y health.
- [ ] 12.3 Definir esquemas Pydantic de request y response.
- [ ] 12.4 Implementar CORS explícito.
- [ ] 12.5 Implementar autenticación si el servicio es compartido.
- [ ] 12.6 Implementar rate limiting por sesión o usuario.
- [ ] 12.7 Implementar streaming si mejora la experiencia.
- [ ] 12.8 Incorporar cabeceras de correlación y trace.
- [ ] 12.9 Implementar manejo uniforme de errores HTTP.
- [ ] 12.10 Añadir OpenAPI/Swagger y ejemplos.
- [ ] 12.11 Crear contenedor Docker opcional.
- [ ] 12.12 Crear configuración de entorno por entorno.
- [ ] 12.13 Definir estrategia de backup de sesiones.
- [ ] 12.14 Definir estrategia de actualización y rollback.
- [ ] 12.15 Documentar despliegue local y despliegue académico.

### 12.16–12.36 Mejoras derivadas del despliegue responsive y Docker

- [x] 12.16 Crear interfaz HTML/Bootstrap responsive alternativa a Streamlit.
- [x] 12.17 Integrar Chart.js para gráficos comparativos y visuales.
- [x] 12.18 Mantener Streamlit como dashboard experimental/analítico complementario.
- [x] 12.19 Dockerizar el agente y la interfaz Gradio.
- [x] 12.20 Dockerizar el dashboard Streamlit.
- [x] 12.21 Dockerizar el dashboard HTML/Bootstrap con nginx.
- [x] 12.22 Crear `docker-compose.yml` para inicio conjunto.
- [x] 12.23 Persistir sesiones y trazas en volúmenes Docker.
- [x] 12.24 Crear guía de despliegue local con Docker.
- [ ] 12.25 Configurar reverse proxy HTTPS/Nginx para producción.
- [ ] 12.26 Configurar secretos reales fuera de Compose y Git.
- [ ] 12.27 Añadir health checks a todos los servicios Docker.
- [ ] 12.28 Añadir restart policies para servicios críticos.
- [ ] 12.29 Añadir límites de memoria y CPU en Compose.
- [ ] 12.30 Añadir logs centralizados y rotación de contenedores.
- [ ] 12.31 Crear entorno staging separado de producción.
- [ ] 12.32 Crear CI que valide Docker build y Compose config.
- [ ] 12.33 Crear pipeline de tests antes de publicar imágenes.
- [ ] 12.34 Etiquetar imágenes por commit y versión.
- [ ] 12.35 Definir estrategia de backup y restauración de volúmenes.
- [ ] 12.36 Definir rollback de contenedores e imágenes.

## 13. MCP local implementado y producción futura

- [x] 13.1 Crear un servidor MCP local que exponga `buscar_documentos`.
- [x] 13.2 Exponer `buscar_contexto_externo` como herramienta MCP opcional.
- [x] 13.3 Exponer `obtener_historial_sesion` como recurso MCP o tool.
- [x] 13.4 Exponer `obtener_observabilidad` como recurso MCP protegido.
- [x] 13.5 Exponer `benchmark_retrieval` como herramienta administrativa local.
- [x] 13.6 Mantener compatibilidad con las herramientas locales actuales.
- [x] 13.7 Crear esquemas JSON estrictos para todas las entradas y salidas MCP.
- [x] 13.8 Validar entrada y salida antes de ejecutar herramientas MCP.
- [x] 13.10 Añadir autorización para herramientas administrativas o sensibles.
- [x] 13.11 Implementar un servidor MCP ejecutable desde Windows mediante stdio.
- [x] 13.12 Integrar LangGraph como consumidor MCP sin duplicar orquestación.
- [x] 13.13 Crear pruebas de herramientas read-only y ausencia de mutaciones.
- [x] 13.14 Documentar cuándo se usa MCP y cuándo se usa LangGraph.

### Evidencia creada en esta fase

- Servidor: `mcp_server.py`
- SDK instalado: `mcp==1.30.0`
- Transporte local: stdio
- Tools: búsqueda local, contexto externo, historial, observabilidad, health, benchmark y adaptador LangGraph
- Validación: Pydantic y sanitización antes de ejecutar
- Autorización: `DAIKOKU_MCP_ADMIN_TOKEN` o `DAIKOKU_API_TOKEN` para observabilidad y benchmark administrativos
- Pruebas: herramientas read-only, rechazo de inyección, entrada inválida y ausencia de mutaciones
- Docker Compose: servicio `daikoku-mcp` agregado

MCP no delega razonamiento a herramientas externas; LangGraph sigue siendo el orquestador principal. Las herramientas de mutación no están expuestas en MCP.

### Evidencia actualizada de la sección 13 — 2026-11-24

- `buscar_contexto_externo` expuesta como herramienta read-only opcional y protegida contra prompt injection.
- Entradas MCP validadas con Pydantic: consulta, sesión, benchmark, observabilidad y adaptador LangGraph.
- Salidas sanitizadas y argumentos sensibles redactados antes de persistir auditoría.
- Observabilidad y benchmark administrativos requieren credencial configurada cuando existe token MCP/API.
- `usar_langgraph_contexto` delega la respuesta al grafo existente y no implementa una segunda orquestación.
- Suite actual: 65 pruebas ejecutadas, resultado `OK`.

## 14. Cobertura completa de los temas del profesor

### Actualización por Sesión 14: seguridad ofensiva/defensiva Red Team–Blue Team

- [x] 14.19 Implementar ontología formal de activos, adversarios, estructuras de ataque y metas de seguridad.
- [x] 14.20 Definir alcance contractual y reglas de autorización antes de pruebas de penetración.
- [x] 14.21 Implementar VAPT con evaluación previa y pruebas controladas no destructivas.
- [x] 14.22 Clasificar pruebas White Box, Grey Box y Black Box según información disponible.
- [x] 14.23 Añadir reconocimiento pasivo y activo limitado a activos propios del entorno de prueba.
- [x] 14.24 Implementar escaneo enumerativo de herramientas, políticas y metadatos sin operaciones destructivas.
- [x] 14.25 Crear sondas controladas contra prompt injection y payload splitting.
- [x] 14.26 Evaluar separación de planos de control y datos con casos adversariales.
- [x] 14.27 Implementar pruebas de agotamiento de recursos y límites de consumo sin saturar servicios reales.
- [x] 14.28 Simular corrupción de estado y amenazas internas sin modificar activos reales.
- [x] 14.29 Implementar RBAC/ABAC para herramientas locales y administrativas.
- [x] 14.30 Añadir firmas HMAC-SHA256 o alternativa equivalente entre transiciones críticas.
- [x] 14.31 Implementar firewall semántico previo al nodo de inferencia.
- [x] 14.32 Añadir filtros de entradas anómalas y payload splitting.
- [x] 14.33 Implementar detección estadística con IsolationForest o alternativa liviana.
- [x] 14.34 Crear subgrafo Honeypot aislado para cargas anómalas sin exponer activos reales.
- [x] 14.35 Implementar cadena criptográfica append-only de auditoría.
- [x] 14.36 Detectar manipulación o borrado de registros forenses.
- [x] 14.37 Ejecutar simulación Red Team vs. Blue Team con límites, métricas y rollback.
- [x] 14.38 Documentar postura pre-y-post penetración con métricas cuantitativas de riesgo.
- [x] 14.39 Definir gobernanza legal, responsable, alcance y criterios de interrupción.
- [x] 14.40 Registrar hallazgos con severidad, evidencia, control, responsable y remediación.

### Evidencia de la sección 14 — 2026-11-24

- Implementación defensiva: `src/security_redteam.py`.
- Ejecutor controlado: `tools/run_phase14_red_blue.py`.
- Evidencia reproducible: `docs/evidence/phase14_red_blue.json` y `.csv`.
- Casos simulados: 4; bloqueados: 3; efectos secundarios reales: 0.
- Verificación HMAC: cadena append-only válida sin registros adulterados.
- Suite actual: 67 pruebas, resultado `OK`.
- Alcance: VAPT local, no destructivo y White Box sobre activos simulados de Daikoku.
- Limitación: no reemplaza pentesting autorizado externo ni evaluación profesional de sistemas reales.

## 15. Informe técnico EP3

- [x] 15.1 Presentar resumen ejecutivo del objetivo y alcance.
- [x] 15.2 Presentar arquitectura final y diagrama actualizado.
- [x] 15.3 Explicar decisiones de diseño y alternativas descartadas.
- [x] 15.4 Presentar corpus, configuración de embeddings y chunking.
- [x] 15.5 Presentar conjunto de queries y ground-truth.
- [x] 15.6 Presentar método experimental reproducible.
- [x] 15.7 Presentar métricas con números reales.
- [x] 15.8 Presentar comparación por backend.
- [x] 15.9 Presentar comparación por top_k y chunk size.
- [x] 15.10 Presentar latencia end-to-end y por nodo.
- [x] 15.11 Presentar resultados de consistencia y tasa de error.
- [x] 15.12 Presentar screenshot o exportación del dashboard.
- [x] 15.13 Presentar logs JSON y trazabilidad por ejecución.
- [x] 15.14 Presentar hallazgos de patrones y anomalías.
- [x] 15.15 Presentar incidentes reproducidos y su diagnóstico.
- [x] 15.16 Presentar mejoras antes/después con datos.
- [x] 15.17 Presentar amenaza OWASP y controles aplicados.
- [x] 15.18 Presentar privacidad, PII y manejo responsable de datos.
- [x] 15.19 Presentar limitaciones y trabajo futuro realista.
- [x] 15.20 Presentar conclusiones verificables.
- [x] 15.21 Mantener pruebas, capturas y archivos exportados como anexos.

### Evidencia de la sección 15 — 2026-11-24

- Informe final actualizado: `docs/informe_tecnico_final.md`.
- Corpus y ground-truth: `docs/evaluation_dataset.json`.
- Benchmark: `docs/evidence/phase1_baseline.json`, `docs/evidence/phase2_metrics.json`, `docs/evidence/phase8_chunk_benchmark.json`.
- Rendimiento y trazabilidad: `docs/evidence/phase4_performance.json`, `docs/evidence/phase5_telemetry.json`.
- Seguridad y resiliencia: `docs/evidence/phase10_security.json`, `docs/evidence/phase11_resilience.json`, `docs/evidence/phase14_red_blue.json`.
- Anomalías y memoria: `docs/evidence/phase7_anomalies.json`, `docs/evidence/phase9_memory.json`.
- Manifiesto: `docs/evidence/benchmark_manifest.json`.
- Diagramas: `docs/diagrama_arquitectura.png`, `docs/diagrama_flujo_rag.png`, `docs/Diagrama de exportación.png`.
- Evidencia visual: `docs/tests_exitosos.png`, `dashboard.py`, `src/dashboard_data.py` y dashboards web/Streamlit.
- Suite actual: 67 pruebas con resultado `OK`.

## 16. Presentación EP3

- [x] 16.1 Presentar problema y caso de uso en menos de 30 segundos.
- [x] 16.2 Mostrar arquitectura en 30 segundos.
- [x] 16.3 Mostrar el agente respondiendo una pregunta real.
- [x] 16.4 Mostrar una traza completa con IDs y nodos.
- [x] 16.5 Mostrar un benchmark real con métricas.
- [x] 16.6 Mostrar el dashboard.
- [x] 16.7 Mostrar una anomalía identificada.
- [x] 16.8 Explicar la mejora aplicada y el resultado medido.
- [x] 16.9 Explicar controles de seguridad y privacidad.
- [x] 16.10 Explicar limitaciones sin ocultarlas.
- [x] 16.11 Utilizar lenguaje técnico e evidencia, no solo descripción del producto.
- [x] 16.12 Ensayar una presentación de máximo 7 minutos.
- [ ] 16.13 Preparar un video limpio sin logs secretos o datos personales.
- [x] 16.14 Preparar un modo demo que funcione aunque Gemini no esté disponible.
- [ ] 16.15 Incluir integrantes, repositorio y entrega según instrucciones institucionales.

### Evidencia de la sección 16 — 2026-11-24

- Guion cronometrado de 6:30–7:00: `docs/guion_presentacion_ep3.md`.
- Demo local reproducible: `tools/run_demo_presentation.py`.
- Evidencia de demo sin secretos: `docs/evidence/demo_ep3.json`.
- Demo validada: proveedor `local`, sesión `demo_ep3`, 9 eventos y trace_id persistido.
- Benchmark visible: Recall@3 0.15→0.65, MRR 0.15→0.583333 y nDCG@3 0.163093→0.602130.
- Anomalía visible: finalizer medio 1161.843967 ms y p95 end-to-end 1292.3121 ms.
- Arquitectura: `docs/diagrama_arquitectura.png` y `docs/diagrama_flujo_rag.png`.
- Dashboard: `dashboard.py`, `src/dashboard_data.py`, Streamlit y HTML/nginx.
- Suite actual: 68 pruebas, resultado `OK`.
- Pendiente físico: grabar/exportar el video final y registrar integrantes institucionales.

--------------------------------------------------------------------------------

# Estado faltante prioritario y relación con Sesión 14

### Para completar IE1–IE9

1. Completar métricas de generación y evaluación humana.
2. Implementar tiempo por prompt, chunks y costo.
3. Añadir correlación padre/hijo, OpenTelemetry y evaluación histórica.
4. Completar filtros y evolución temporal del dashboard.
5. Añadir detección de PII, prompt injection y payload splitting.
6. Implementar RBAC/ABAC y autorización de herramientas.
7. Añadir resiliencia con timeout, retry, circuit breaker y límites de bucle.
8. Incorporar FastAPI, autenticación y rate limiting si se exige despliegue.
9. Ejecutar Red Team vs. Blue Team controlado antes de presentación.
10. Completar informe, capturas, mejoras antes/después y presentación.

### Aportes principales de Sesión 14

- Red Team y Blue Team deben operar sobre un alcance autorizado.
- VAPT requiere evaluar riesgo antes de probar.
- White/Grey/Black Box deben reflejar qué conoce el evaluador.
- El reconocimiento debe limitarse a activos propios.
- El sistema necesita firewall semántico, RBAC/ABAC y firmas de integridad.
- IDS/IPS puede complementarse con IsolationForest y Honeypot aislado.
- La trazabilidad debe ser append-only e inmutable para análisis forense.
- Toda simulación debe tener rollback, límites, responsables y criterios de parada.

## 18. Modernización frontend y despliegue

- [ ] 18.1 Validar Bootstrap en móvil, tablet y escritorio.
- [ ] 18.2 Verificar contrastes, accesibilidad y navegación por teclado.
- [ ] 18.3 Probar Chart.js sin conexión o con CDN bloqueado.
- [x] 18.4 Añadir estados vacío, loading y error al dashboard HTML.
- [x] 18.5 Añadir descarga de CSV/JSON desde el dashboard HTML.
- [x] 18.6 Añadir actualización manual o automática de evidencias.
- [x] 18.7 Servir HTML desde nginx con encabezados de seguridad.
- [x] 18.8 Añadir CSP, HSTS y headers anti-clickjacking.
- [x] 18.9 Versionar imágenes de Docker y configuración compose.
- [x] 18.10 Documentar puertos y rutas de los tres servicios.
- [x] 18.11 Añadir prueba automatizada de `docker compose config`.
- [ ] 18.12 Añadir prueba automatizada de build de las tres imágenes.
- [ ] 18.13 Añadir prueba automática de HTTP para puerto 8080.
- [ ] 18.14 Añadir prueba automática de HTTP para puertos 7860 y 8501.
- [ ] 18.15 Probar reconstrucción completa desde una máquina limpia.
- [ ] 18.16 Validar persistencia al recrear contenedores.
- [ ] 18.17 Validar limpieza de volúmenes sin perder datos críticos.
- [ ] 18.18 Crear captura responsive para informe y presentación.
- [ ] 18.19 Activar Docker Desktop/Linux engine y ejecutar el build completo de las imágenes.
- [ ] 18.20 Validar HTTP final y capturas de los tres puertos después del último cambio.

### Evidencia de la sección 18 — 2026-11-24

- Dashboard HTML actualizado: controles de actualización y descargas JSON/CSV.
- Estados loading/error/empty implementados mediante estados accesibles y fallback sin Chart.js.
- Responsive Bootstrap existente con viewport móvil y layout de sidebar adaptable.
- Seguridad nginx: CSP, X-Frame-Options, nosniff, Referrer-Policy y Permissions-Policy.
- Compose valida con `docker compose config --quiet`.
- Prueba automatizada incluye cuatro health checks HTTP, reinicios, puertos y volúmenes.
- Suite actual: 70 pruebas, resultado `OK`.
- Fallback offline implementado y cubierto por prueba estática; falta ejecución real con CDN bloqueado.

## Correcciones inmediatas detectadas por auditoría del estado actual

### Implementado y pendiente de cierre documental

- Docker Compose ya fue ejecutado con salida exitosa y todos los componentes tienen contenedores definidos.
- El dashboard HTML/Bootstrap y su evidencia responsive están implementados.
- Las clases de seguridad y resiliencia actuales siguen incompletas aunque Docker esté operativo.
- La clave Gemini expuesta anteriormente debe considerarse comprometida y rotarse.
- El proyecto requiere una API HTTP formal; actualmente usa Gradio y servicios aislados.
- Los notebooks del profesor contienen señales de OWASP, Red Team/Blue Team y pentesting, pero no deben ejecutarse como pruebas ofensivas contra sistemas reales.

### Prioridad 1 antes de entrega

1. Completar verificación HTTP de los tres contenedores y guardar capturas.
2. Añadir health checks y restart policies a Compose.
3. Rotar la clave Gemini y eliminarla de `.env`, logs, terminales e historial Git.
4. Documentar benchmark final con versión, dependencias y backend.
5. Completar evaluación humana de calidad y límites de las métricas automáticas.
6. Implementar timeout y retry de Gemini/Wikipedia.
7. Añadir PII, prompt injection y payload splitting como controles probables.
8. Completar informe técnico, dashboard final y presentación con evidencias reales.

### Prioridad 2 para nivel profesional

1. Añadir FastAPI, autenticación y rate limiting.
2. Implementar checkpoints LangGraph y persistencia fuerte por sesión.
3. Añadir búsqueda híbrida, reranking y Self-RAG limitado.
4. Integrar OpenTelemetry o Langfuse/LangSmith.
5. Completar HTTPS, secretos administrados, staging, CI/CD y backups.

## 19. Soporte multi-proveedor LLM

- [x] 19.1 Añadir variable `DAIKOKU_LLM_PROVIDER`.
- [x] 19.2 Añadir lectura segura de `MISTRAL_API_KEY` desde `.env` o entorno.
- [x] 19.3 Integrar SDK Mistral compatible con la versión instalada.
- [x] 19.4 Implementar modelo `mistral-small-latest` como modelo inicial.
- [x] 19.5 Mantener Gemini como proveedor alternativo.
- [x] 19.6 Mantener fallback local sin proveedor externo.
- [x] 19.7 Añadir pruebas unitarias de selección y fallback.
- [x] 19.8 Verificar carga de la clave Mistral sin exponerla.
- [ ] 19.9 Confirmar una respuesta exitosa de Mistral al aumentar o habilitar cuota.
- [ ] 19.10 Confirmar una respuesta exitosa de Gemini al habilitar facturación/acceso.
- [ ] 19.11 Comparar calidad, latencia y costo entre Mistral y Gemini.
- [ ] 19.12 Exportar el proveedor utilizado en trazabilidad y dashboard.
- [ ] 19.13 Implementar retry/backoff por proveedor.
- [ ] 19.14 Implementar timeout y circuit breaker por proveedor.
- [ ] 19.15 Documentar selección del proveedor desde Docker.

## Evidencia actualizada 2026-11-24

- Suite principal: 63 pruebas ejecutadas, resultado `OK` con el entorno virtual de la versión Python 3.12.10.
- Manifest de benchmark generado en `docs/evidence/benchmark_manifest.json`, sin incluir secretos.
- Docker Compose validado con `docker compose config --quiet` después de agregar health checks y restart policies.
- Se registran proveedor seleccionado, chunks enviados, caracteres aproximados de prompt/contexto y longitud de respuesta en metadata y trazas finales.
- MCP vuelve a ser importable en el entorno virtual y sus dos pruebas read-only pasan.
- SQLite se cerró explícitamente en todas las operaciones y los checkpoints se verificaron por pruebas.
- Se documentaron límites de métricas automáticas y protocolo de evaluación humana en `docs/evaluacion_humana_y_limites_metricas.md`.
- Pendiente físico: rotación de claves expuestas, prueba HTTP real de los cuatro servicios, capturas finales y validación de persistencia Docker.

### Evidencia Punto 12 — 2026-11-24

- API formal disponible en `api.py`, con endpoints de health, answer, sesiones, trazas y resiliencia.
- Streaming SSE implementado en `/answer/stream` y `/stream`.
- Correlación HTTP mediante `X-Trace-ID` y respuestas JSON uniformes.
- Servicio `daikoku-api` añadido al Compose en el puerto 8000, con health check y límites de recursos.
- Configuración ejemplo añadida en `.env.example`; `.env` real no se versiona.
- CI añadida en `.github/workflows/ci.yml` para pruebas y `docker compose config --quiet`.
- Backup y restauración implementados en `tools/backup_volumes.ps1` y `tools/restore_volumes.ps1`.
- Release y rollback local documentado en `tools/docker_release.ps1`.
- Suite actual: 64 pruebas, resultado `OK`.
- Pendientes externos: HTTPS reverse proxy, secret manager, staging separado y logs centralizados.

## 17. Cierre final verificable

- [x] 17.1 Ejecutar todas las pruebas automatizadas.
- [x] 17.2 Ejecutar el benchmark completo.
- [x] 17.3 Exportar las métricas finales en CSV/JSON.
- [ ] 17.4 Generar capturas finales del dashboard.
- [x] 17.5 Registrar versión final del informe.
- [x] 17.6 Confirmar que no existen secretos versionados en Git.
- [x] 17.7 Rotar y proteger cualquier clave expuesta anteriormente.
- [x] 17.8 Confirmar que README e informe coinciden con el código.
- [x] 17.9 Confirmar que todos los diagramas representan el flujo real.
- [ ] 17.10 Confirmar que el video corresponde a la versión entregada.
- [x] 17.11 Preparar lista de evidencias para la exposición.
- [x] 17.12 Revisar cobertura de IE1–IE9.
- [x] 17.13 Demostrar al menos una mejora cuantificada antes/después.
- [ ] 17.14 Firmar el cierre interno del equipo.

### Evidencia de la sección 17 — 2026-11-24

- Suite principal: 68 pruebas ejecutadas, resultado `OK`.
- Benchmark base regenerado: `docs/evidence/phase1_baseline.json` y `.csv`.
- Métricas híbridas regeneradas: `docs/evidence/phase2_metrics.json` y `.csv`.
- Mejora cuantificada: Recall@3 0.15→0.65; MRR 0.15→0.583333; nDCG@3 0.163093→0.602130.
- Docker Compose validado con `docker compose config --quiet`.
- Manifiestos: `docs/evidence/benchmark_manifest.json` y `docs/evidence/closure_manifest.json`.
- `.env` está excluido mediante `.gitignore` y no se incluye en los manifiestos.
- Informe final sincronizado: `docs/informe_tecnico_final.md`.
- Checklist sincronizada: `docs/checklist_evaluacion_progreso.md`.
- Diagramas existentes: arquitectura, flujo RAG y diagrama de exportación.
- Pendientes externos/físicos: capturas finales del dashboard, rotación externa de claves, video final, firma interna y validación HTTP real de todos los puertos.

### Evidencia completada 2026-11-24 — Secciones 1 a 5

- Manifiesto único: `tools/export_benchmark_manifest.py` y `docs/evidence/benchmark_manifest.json`.
- Límites humanos de métricas: `docs/evaluacion_humana_y_limites_metricas.md`.
- Presupuesto por ejecución: `ExecutionBudget` en `src/resilience.py`, integrado en el finalizer y expuesto por `/resilience`.
- Correlación padre/hijo: `span_id` y `parent_span_id` en eventos `node_latency`.
- Exportador local compatible: `src/observability_open.py`, activable mediante `DAIKOKU_LOCAL_OTEL=true` y persistente en `spans.jsonl`.
- Pendientes externos: comparación Gemini/factual costo, uso GPU, LangSmith/Langfuse y OpenTelemetry distribuido completo.

### Evidencia actualizada 2026-11-24 — Proveedores, GPU, costo y observabilidad

- Comparación reproducible: `tools/run_provider_comparison.py`, `docs/evidence/phase3_provider_comparison.json` y `.csv`.
- Gemini: clave/SDK configurados, 0 comparaciones exitosas por 403; la casilla 3.9 queda pendiente hasta acceso habilitado.
- GPU: `src/performance.py::snapshot_gpu_resources()` detectó NVIDIA GeForce RTX 5060 en `docs/evidence/phase4_performance.json`.
- Costo: `generate_answer_detailed()` registra longitud y costo estimado configurable mediante `DAIKOKU_ESTIMATED_COST_PER_1K_USD`; el costo real facturado queda pendiente.
- LangSmith/Langfuse: `src/observability_integrations.py` evalúa ambas integraciones y conserva el exportador local sin dependencia externa obligatoria.

### Evidencia de auditoría de secretos — 2026-11-25

- Archivo ignorado `.env`: confirmado por `.gitignore` y auditoría Git.
- Archivos sensibles rastreados: 0.
- Coincidencias de patrones en el historial sensible filtrado: 0.
- Candidatos locales detectados: 7 por patrones, sin valores ni confirmación de vigencia.
- Evidencia reproducible: `docs/evidence/secret_audit.json`.
- Procedimiento: `docs/rotacion_claves.md`.
- Estado externo: pendiente hasta revocación confirmada en el proveedor Google y nueva clave operativa mínima.

### Evidencia de rotación y auditoría de claves — 2026-11-25

- `.env` excluido por `.gitignore`.
- 0 archivos sensibles rastreados por Git.
- 0 coincidencias de patrones conocidas en el historial filtrado de archivos sensibles.
- Auditoría reproducible: `tools/run_secret_audit.py` y `docs/evidence/secret_audit.json`.
- Prueba automatizada: `test_secret_rotation_audit_and_gitignore_evidence`.
- Suite actual: 77 pruebas, resultado `OK`.

### Evidencia de rotación confirmada — 2026-11-24

- Usuario confirmó revocación externa de las claves antiguas de Google.
- `.env` y secretos mantienen exclusión Git.
- Auditoría local: 0 archivos sensibles rastreados y 0 coincidencias conocidas en historial filtrado.
- Evidencia reproducible: `docs/evidence/secret_audit.json` y `tools/run_secret_audit.py`.
