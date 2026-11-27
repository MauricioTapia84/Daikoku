# Índice de documentación

Los documentos y artefactos se agrupan por formato para facilitar su consulta. El README de la raíz conserva las instrucciones principales de instalación y ejecución.

## Carpetas

- [`markdown/`](markdown/): guías, informes, checklist y documentación técnica.
- [`pdf/`](pdf/): pautas y referencias en PDF.
- [`word/`](word/): informes DOCX.
- [`text/`](text/): análisis y notas en texto plano.
- [`images/`](images/): diagramas, capturas y evidencia visual.
- [`videos/`](videos/): videos del proyecto y presentaciones.
- [`data/`](data/): dataset JSON y evidencia reproducible JSON/CSV.

## Ejecución local en Windows con Docker

Desde la raíz del repositorio:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
docker compose config --quiet
docker compose up -d --build
docker compose ps
```

`.env.example` configura el proveedor local para arrancar sin claves de Gemini o Mistral. Mantén `.env` local y no agregues secretos a Git.
Los tokens API/MCP vacíos son solo para desarrollo local: configura credenciales fuertes antes de exponer servicios fuera de tu equipo.
El dashboard Streamlit consulta `/health` para mostrar el estado del API y la configuración no secreta del proveedor. El dashboard HTML también consulta el estado de la API; sus métricas de calidad y rendimiento siguen procediendo de evidencia guardada.

Servicios:

- Gradio: <http://localhost:7860>
- API: <http://localhost:8000/docs>
- Health de la API: <http://localhost:8000/health>
- Dashboard Streamlit: <http://localhost:8501>
- Dashboard web: <http://localhost:8080>
- MCP: servicio local stdio; no expone una interfaz HTTP.

Para actualizar imágenes/servicios, consultar logs y detener el stack:

```powershell
docker compose up -d --build
docker compose ps
docker compose logs -f
docker compose down
```

`docker compose down` conserva las sesiones y trazas en volúmenes. `docker compose down -v` elimina esos datos y no debe usarse para un cierre rutinario.

## Validación final

```powershell
python -m unittest tests.test_daikoku -q
docker compose config --quiet
```

Para probar la interfaz directamente, sin Docker:

```powershell
$env:DAIKOKU_LLM_PROVIDER = "local"
python main.py
```

Después abre <http://localhost:7860>. Puedes pegar texto o adjuntar varios PDF, DOCX, Markdown, TXT, RST, CSV, XLSX, XLS y PPTX (máximo 20 MB cada uno). Escribe la consulta y envíala para que el agente extraiga, fragmente e indexe los documentos. Las instrucciones detalladas y pruebas disponibles están en el [README principal](../README.md).

## Documentos principales

- [Checklist EP3](markdown/checklist_evaluacion_progreso.md)
- [Informe técnico final](markdown/informe_tecnico_final.md)
- [Guion de presentación](markdown/guion_presentacion_ep3.md)
- [Benchmark de recuperación](markdown/benchmark_retrieval.md)
- [Observabilidad](markdown/observabilidad_produccion.md)
- [Privacidad y seguridad](markdown/politica_privacidad_seguridad.md)
- [Evaluación humana y límites de métricas](markdown/evaluacion_humana_y_limites_metricas.md)
- [Despliegue Docker](markdown/deploy_docker.md)
