# Benchmark de recuperación de Daikoku

## Propósito y método

Este benchmark evalúa la recuperación local con ground truth fijo; no mide por sí solo la calidad semántica de la respuesta generada. El dataset usado en las fases 1 y 2 contiene 8 fragmentos y 10 consultas. La evaluación híbrida se repitió cinco veces. Los resultados completos se conservan en `docs/data/evidence/phase1_baseline.json`, `phase1_baseline.csv`, `phase2_metrics.json` y `phase2_metrics.csv`.

La búsqueda combina similitud y coincidencia léxica, con ranking posterior. Las métricas principales son Precision@3, Recall@3, MRR y nDCG@3. El significado de cada consulta y sus fragmentos relevantes está definido en `docs/data/evaluation_dataset.json`.

## Resultado baseline versus recuperación híbrida

| Métrica | Fase 1: baseline | Fase 2: híbrida |
|---|---:|---:|
| Precision@3 | 0.066667 | 0.233333 |
| Recall@3 | 0.150000 | 0.650000 |
| MRR | 0.150000 | 0.583333 |
| nDCG@3 | 0.163093 | 0.602130 |

En las ejecuciones registradas, los errores de recuperación pasaron de 30 a 5. Los resultados clasificados como `partial_context` pasaron de 20 a 45: aunque se recuperó más evidencia relevante, algunas consultas aún quedaron con cobertura incompleta. Son conteos de las ejecuciones incluidas, no tasas generalizables fuera de este dataset.

El término `consistency = 1.0` en la evaluación indica estabilidad de recuperación al repetir consultas; no es una puntuación de exactitud, fidelidad factual o calidad de generación.

## Evaluación de generación y tiempo

La fase 3 registró cobertura `0.683333`, soporte `0.293323`, 9 citas agregadas y 0 respuestas evasivas. Son medidas automáticas del conjunto de evaluación; hace falta revisión humana para validar atribución, completitud y significado.

La fase 4 midió 40 ejecuciones y 8 consultas: latencia de recuperación media `0.110645 ms`, latencia end-to-end media `2008.870610 ms`, mediana `2074.7443 ms`, p95 `2284.1036 ms`, máximo `2708.722 ms` y throughput `0.497763 q/s`. El finalizer promedió `1988.462860 ms`. Estas cifras corresponden al entorno y configuración guardados en `phase4_performance.json`; no representan un SLA ni comparan proveedores LLM actuales.

## Chunking

El artefacto `phase8_chunk_benchmark.json` registra estas variantes sobre el corpus usado:

| Tamaño/overlap | Fragmentos | Precision@3 | Recall@3 | Latencia media (ms) |
|---|---:|---:|---:|---:|
| 180/20 | 11 | 0.066667 | 0.200000 | 0.192070 |
| 300/40 | 8 | 0.000000 | 0.000000 | 0.206350 |
| 500/80 | 8 | 0.000000 | 0.000000 | 0.207270 |

La variante 180/20 fue la mejor dentro de esa ejecución. No debe interpretarse como tamaño óptimo para otros corpus: revisar el dataset, los fragmentos recuperados y las métricas después de cualquier cambio.

## Ejecución reproducible

```powershell
python tools/run_phase1_baseline.py
python tools/run_phase2_evaluation.py
python tools/run_phase4_evaluation.py
python tools/run_phase8_chunk_benchmark.py
```

Antes de comparar resultados, registrar commit, fecha, corpus, backend, configuración y entorno. Los runners escriben evidencia en `docs/data/evidence/`; preservar archivos históricos y generar nuevos artefactos para cada ejecución.

## Límites

- El corpus es pequeño y fijo; la validez depende del ground truth y de la unidad chunk.
- Precision/Recall/MRR/nDCG evalúan recuperación, no veracidad o utilidad pedagógica de la respuesta.
- La cobertura y el soporte automáticos pueden no detectar contradicciones ni errores de significado.
- Los datos de rendimiento dependen de la máquina y no son comparables con generaciones actuales de Ollama/Mistral sin repetir el protocolo.
- Una clave o URL configurada no confirma que el servicio remoto/local esté disponible.
- No hay resultados de evaluación humana documentados; revisar respuestas y citas con evaluadores antes de afirmar calidad factual.
