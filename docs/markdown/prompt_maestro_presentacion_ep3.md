# Prompt maestro — Presentación PowerPoint EP3 de Daikoku

Copia este prompt en la herramienta de generación de presentaciones y adjunta, como fuente prioritaria:

1. `informe_tecnico_final.md`
2. `guion_presentacion_ep3.md`
3. `checklist_evaluacion_progreso.md`
4. `docs/data/evidence/phase2_metrics.json`
5. `docs/data/evidence/phase4_performance.json`
6. `docs/data/evidence/phase7_anomalies.json`
7. `docs/data/evidence/phase14_red_blue.json`
8. `docs/data/evidence/demo_ep3.json`
9. `docs/images/diagrama_arquitectura.png` y `docs/images/diagrama_flujo_rag.png`, si están disponibles.

## Prompt listo para copiar

```text
Actúa como diseñador de presentaciones académicas y comunicador técnico. Crea una presentación PowerPoint editable (.pptx) para la Entrega 3 (EP3) del proyecto Daikoku. La presentación debe estar en español y durar como máximo 7 minutos, más preguntas.

FUENTES Y VERACIDAD
- Usa como fuentes principales los archivos adjuntos: informe_tecnico_final.md, guion_presentacion_ep3.md, checklist_evaluacion_progreso.md y las evidencias JSON mencionadas.
- Si dos fuentes discrepan, prioriza el artefacto de evidencia más reciente y deja explícita la discrepancia; nunca inventes una cifra o estado.
- No atribuyas a Ollama, Mistral o Gemini una respuesta que no esté registrada como éxito real del proveedor.
- Distingue claramente: (a) servicio/API saludable, (b) proveedor configurado, (c) último resultado registrado del proveedor, y (d) benchmark histórico.
- No afirmes que la app está lista para producción pública, que es multiusuario segura, que tiene evaluación humana formal ni que está certificada.
- No incluyas claves, tokens, contenido de .env, información personal, logs con secretos ni capturas que los contengan.
- Presenta las cifras con su fecha, dataset y alcance. Aclara que las métricas automáticas no reemplazan la revisión humana.

CONTEXTO ACTUAL DEL PROYECTO
Daikoku es un asistente académico RAG que prioriza documentos cargados por el usuario, conserva referencias documentales, utiliza LangGraph para orquestar recuperación, memoria y finalización, y puede complementar con Wikipedia cuando falta evidencia local.
El modelo principal configurado es Ollama con qwen3:4b; Mistral está configurado como respaldo. El contenedor Ollama y el modelo estaban disponibles después del rebuild, pero la última generación de Ollama registrada antes de ese rebuild agotó un timeout de 120 segundos. Mistral falló en su última solicitud registrada con HTTP 402 PaymentRequired. Gemini es un estado histórico, no el proveedor activo. No presentes esos proveedores como operativos sin una nueva inferencia comprobada.
El índice de documentos cargados en Gradio vive en memoria. Tras recrear los contenedores hay que volver a cargar el archivo antes de la demo.

RESULTADOS QUE PUEDES USAR (SOLO SI COINCIDEN CON LOS ARCHIVOS ADJUNTOS)
- Dataset de recuperación: 8 fragmentos y 10 consultas, cinco ejecuciones.
- Precision@3: baseline 0.066667; híbrida 0.233333.
- Recall@3: baseline 0.150000; híbrida 0.650000.
- MRR: baseline 0.150000; híbrida 0.583333.
- nDCG@3: baseline 0.163093; híbrida 0.602130.
- En las ejecuciones quedaron 5 fallos de recuperación y 45 resultados parciales.
- Rendimiento (phase4_performance, 24 nov 2026, 40 ejecuciones): latencia end-to-end media 2008.870610 ms, mediana 2074.744300 ms, p95 2284.103600 ms, máximo 2708.722000 ms, throughput 0.497763 consultas/s y finalizer medio 1988.462860 ms.
- Seguridad (simulación local): 4 casos, 3 bloqueados, 0 efectos secundarios y cadena HMAC válida con 15 registros. No equivale a pentest externo.
- Demo local documentada: 9 eventos de traza; consulta y respuesta de demo_ep3.json. No inventes un éxito de modelo externo.
- Health y dashboards responden localmente según el informe; eso no demuestra inferencia exitosa del proveedor.

OBJETIVO DE LA PRESENTACIÓN
Explicar el problema académico, el valor de consultar documentos propios, el flujo completo de ingesta/recuperación/respuesta, la arquitectura del agente, la evidencia de evaluación, seguridad y limitaciones. La audiencia incluye docentes, evaluadores y compañeros con distintos niveles técnicos.

ESTRUCTURA OBLIGATORIA: 10 DIAPOSITIVAS
1. Portada: Daikoku, asistente académico documental; incluir [integrantes], [curso], [institución] y [fecha] como campos editables.
2. Problema y propuesta: documentos dispersos, búsqueda manual, respuestas sin evidencia; mostrar el flujo documento → evidencia → respuesta.
3. Ingesta y citación: formatos compatibles, extracción/chunking y metadata de ubicación; advertir que OCR es opcional.
4. Arquitectura: diagrama LangGraph con router → tool layer → recuperación local/externa → memoria → observabilidad → finalizer.
5. Recuperación y benchmark: comparar baseline/híbrido con Precision@3, Recall@3, MRR y nDCG; indicar tamaño del dataset y cinco ejecuciones.
6. Respuesta, fuentes y memoria: ejemplo de referencia documental y trace/session IDs; explicar que cita no equivale automáticamente a fidelidad perfecta.
7. Rendimiento y dashboard: latencia, throughput, finalizer como cuello de botella; diferenciar benchmark fechado de estado API en vivo.
8. Proveedores y resiliencia: Ollama principal, Mistral respaldo, Wikipedia complemento, fallback prudente; mostrar el timeout Ollama y HTTP 402 Mistral como últimos resultados registrados, no como estado garantizado actual.
9. Seguridad y límites: pruebas locales (4 casos, 3 bloqueados, cero efectos secundarios), falta de evaluación humana formal, límites de aislamiento y ausencia de certificación/pentest externo.
10. Demo, conclusiones y próximos pasos: demo basada en archivo recién cargado, resultados y pasos pendientes; terminar con invitación a preguntas.

DISEÑO
- Formato 16:9, editable, contraste alto, tipografía legible y diseño profesional académico.
- Mantén una idea principal por diapositiva; evita párrafos largos y jerga sin explicar.
- Usa diagramas sencillos, etiquetas en español, tablas compactas y gráficos con unidades.
- Señala con fecha si una cifra es histórica; no uses un gráfico de benchmark como monitor en vivo.
- Incluye notas del presentador por diapositiva con una versión oral resumida del guion adjunto y transición a la siguiente.
- Añade referencias discretas en pie de página (archivo de evidencia y fecha) en cada diapositiva con datos.
- No generes logotipos institucionales, imágenes de personas ni capturas ficticias. Reutiliza diagramas adjuntos si su contenido coincide con el código.

ENTREGABLES
1. Archivo PowerPoint .pptx editable.
2. Guion oral en español organizado por diapositiva, con tiempos que no superen 7 minutos.
3. Lista final de fuentes utilizadas y de datos no disponibles.
4. Si el entorno puede renderizar, exporta también un PDF de revisión y verifica que las diapositivas no tengan texto cortado, errores de acentuación ni fuentes ilegibles.

Antes de finalizar, revisa todas las afirmaciones del deck contra los adjuntos. Si una evidencia falta o no es consistente, reemplaza la afirmación por una limitación explícita en lugar de completarla con una suposición.
```

## Revisión antes de entregar el PPT

- Los números coinciden con `phase2_metrics.json`, `phase4_performance.json` y `phase14_red_blue.json`.
- Las capturas no contienen `.env`, claves ni datos personales.
- Ollama/Mistral aparecen como configurados y con resultados históricos fallidos; no como una inferencia exitosa posterior al rebuild.
- Se muestran los límites de corpus, evaluación, aislamiento y despliegue.
- El guion y las notas del presentador siguen la secuencia del [guion oral EP3](guion_presentacion_ep3.md).
