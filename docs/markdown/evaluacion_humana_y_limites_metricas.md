# Evaluación humana y límites de las métricas automáticas

## Alcance

Este documento complementa las métricas automáticas de `src/quality.py` y los ejecutores de `tools/`. Las métricas sirven para detectar tendencias y fallos reproducibles; no certifican por sí mismas corrección científica, factual o pedagógica.

## Límites

- Precision@k, Recall@k, MRR y nDCG dependen del ground-truth y de la unidad chunk; errores de fragmentación pueden alterar el ranking.
- La fidelidad léxica mide solapamiento textual y no demuestra razonamiento, contradicción ni causalidad.
- La cobertura comprueba términos esperados, no comprensión ni pertinencia didáctica.
- La similitud normalizada puede confundir respuestas equivalentes con respuestas vagas o repetitivas.
- La latencia varía según CPU, red, proveedor externo, caché y carga del entorno.
- Mistral/Gemini requieren cuotas y facturación reales; el fallback local no representa la calidad de esos proveedores.

## Protocolo de evaluación humana

Para cada muestra seleccionada se debe registrar:

1. pregunta y contexto esperado;
2. respuesta generada y proveedor;
3. soporte factual por fuente/chunk;
4. precisión, completitud y claridad;
5. tono académico y ausencia de instrucciones peligrosas;
6. decisión final: correcta, parcial, incorrecta o sin evidencia;
7. revisor, fecha y comentarios.

Se recomienda muestreo estratificado: factual, vaga, ambigua, sin evidencia y repetida. Una muestra inicial razonable es 20–50 consultas por relevo, con al menos dos revisores independientes para muestras críticas.

## Criterio de uso

- Usar métricas automáticas para regresión continua y priorización.
- Usar revisión humana para validar respuestas críticas, citas, alucinaciones y límites semánticos.
- No declarar cierre de calidad si no existen muestra humana, registro de revisores y discrepancias resueltas.
- Conservar límites y contraejemplos junto a cualquier mejora antes/después.
