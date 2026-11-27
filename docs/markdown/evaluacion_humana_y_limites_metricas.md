# Evaluación humana y límites de las métricas automáticas

## Alcance

Los runners de `tools/` y las métricas de `src/quality.py` permiten detectar regresiones reproducibles. No certifican veracidad científica, atribución correcta, utilidad pedagógica ni ausencia de alucinaciones. En el corte documental EP3 no hay un resultado de evaluación humana que permita afirmar que las respuestas fueron revisadas por evaluadores.

## Límites interpretativos

- Precision@k, Recall@k, MRR y nDCG dependen del dataset, ground truth y unidad de fragmento.
- `consistency = 1.0` en la evaluación disponible describe estabilidad de recuperación entre repeticiones; no es consistencia semántica de la respuesta generada.
- La cobertura y el soporte automáticos pueden basarse en señales textuales; no demuestran comprensión ni detectan necesariamente contradicciones.
- Una cita o metadata de fuente identifica evidencia recuperada, pero no prueba que cada oración esté correctamente respaldada por ella.
- La latencia cambia con hardware, carga, modelo, caché y red; los resultados guardados no son un SLA.
- La comparación de proveedores existente es anterior a Ollama. No hay un benchmark comparable actual de calidad/latencia de Ollama y Mistral.

## Protocolo humano recomendado

Este es un procedimiento futuro, no una evaluación ya realizada:

1. Seleccionar consultas factual, vaga, ambigua, sin evidencia y repetida.
2. Registrar pregunta, documentos disponibles, fragmentos recuperados, respuesta y proveedor comprobado.
3. Revisar por separado exactitud factual, completitud, claridad, pertinencia, seguridad y correspondencia cita-afirmación.
4. Clasificar respuesta como correcta, parcial, incorrecta o abstención adecuada.
5. Usar al menos dos revisores en una muestra compartida; conservar desacuerdos y forma de resolución.
6. Eliminar o proteger datos personales y limitar el acceso a registros.

No presentar tamaño de muestra ni resultados humanos hasta que el protocolo se ejecute y sus resultados queden registrados.

## Uso de resultados

Usa métricas automáticas para regresión y priorización; usa revisión humana para respaldar afirmaciones de calidad de respuesta. Acompaña cada resultado con fecha, corpus, configuración y limitación. No conviertas ausencia de errores en el conjunto pequeño en una afirmación de seguridad o exactitud general.
