# Daikoku

Daikoku es un prototipo local de asistente académico RAG para consultar documentos cargados por el usuario. Prioriza la evidencia local, conserva metadata y citas, puede complementar con Wikipedia cuando falta evidencia pertinente y mantiene trazabilidad por sesión y ejecución.

## Estado documentado

- Orquestación del agente con LangGraph; recuperación local híbrida con FAISS preferido y alternativas Chroma/en memoria.
- Ollama está configurado como proveedor principal de generación; Mistral es un respaldo opcional sujeto a acceso, saldo y cuota. Si los proveedores fallan, se conserva una respuesta local basada en evidencia.
- La traducción de fragmentos seleccionados usa el modelo de traducción configurado para Ollama. La descarga de modelos y el hardware disponible afectan el tiempo de respuesta.
- Gradio permite cargar documentos; esos índices son volátiles y separados por sesión durante la vida del proceso. No se debe presentar la API actual como servicio multiusuario con autorización de propiedad de sesión.
- Streamlit y el dashboard HTML muestran estado operativo reciente y métricas resumidas de evaluaciones guardadas; estas cifras no son métricas de generación en tiempo real ni series históricas.
- La suite principal ejecutó **127 pruebas y terminó en `OK`** el 27-11-2026: `python -m unittest tests.test_daikoku -q`.

La presencia de una URL o clave solo indica configuración; no confirma que un proveedor tenga conectividad, permisos, saldo o cuota. La comparación de proveedores guardada es anterior a Ollama y no demuestra su desempeño actual ni el de Mistral.

## Flujo de datos

```mermaid
flowchart TD
    A[Usuario: documentos y pregunta] --> B[Extracción y normalización]
    B --> C[Fragmentación e indexación por sesión]
    C --> D[Router y capa de herramientas]
    D --> E[Recuperación local híbrida]
    D --> F[Wikipedia si falta evidencia local pertinente]
    E --> G[Memoria de sesión y contexto]
    F --> G
    G --> H[Ollama principal / Mistral de respaldo]
    H --> I[Validación, citas y trazabilidad]
    I --> J[Respuesta]
```

La recuperación externa complementa, no reemplaza, la evidencia local. Las referencias muestran las fuentes recuperadas; no garantizan por sí solas que cada afirmación esté sustentada correctamente. Para limitaciones y resultados medidos, consulta el [informe técnico EP3](docs/markdown/informe_tecnico_final.md) y el [benchmark de recuperación](docs/markdown/benchmark_retrieval.md).

## Requisitos

- Windows 10/11 con PowerShell, Python 3.12 y Docker Desktop con Compose v2.
- Ollama local y los modelos configurados, si se ejecuta sin Docker.
- Acceso a Internet solo para consultas a Wikipedia y para el respaldo Mistral; la suite normal no requiere llamadas de proveedor.

## Inicio con Docker

Desde la raíz del repositorio:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
docker compose config --quiet
docker compose up -d --build
docker compose exec ollama ollama pull qwen3:4b
docker compose exec ollama ollama pull translategemma:4b
docker compose ps
```

Interfaces:

- Gradio: <http://localhost:7860>
- API y OpenAPI: <http://localhost:8000/docs>
- Salud de API: <http://localhost:8000/health>
- Dashboard Streamlit: <http://localhost:8501>
- Dashboard HTML: <http://localhost:8080>
- MCP: proceso por stdio; no publica un endpoint HTTP.

Para reconstruir tras cambios de código:

```powershell
docker compose up -d --build
docker compose ps
```

`docker compose down` conserva los volúmenes. No uses `docker compose down -v` salvo que quieras eliminar deliberadamente sesiones, trazas y modelos persistidos.

## Ejecución local en Windows

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
ollama pull qwen3:4b
ollama pull translategemma:4b
python main.py
```

Para otros componentes, inicia una terminal adicional y ejecuta `uvicorn api:app --reload`, `streamlit run dashboard.py --server.address=0.0.0.0 --server.port=8501` o `python mcp_server.py`, según corresponda. En ejecución directa, configura `OLLAMA_BASE_URL=http://localhost:11434`; Compose configura la URL interna del servicio.

## Documentos compatibles y fuentes

La ingesta admite TXT, Markdown, RST, CSV, PDF, DOCX, XLSX, XLS y PPTX. Se conservan ubicaciones cuando el formato las proporciona: página, hoja/rango de filas, diapositiva o filas CSV. DOCX no recibe una página inventada. OCR es opcional y requiere dependencias externas específicas; no está habilitado por defecto.

La guía de uso y la documentación alineada con EP3 están en [docs/README.md](docs/README.md). Allí se enlazan la [checklist por IE1–IE9](docs/markdown/checklist_evaluacion_progreso.md), el [informe](docs/markdown/informe_tecnico_final.md), el [guion de exposición](docs/markdown/guion_presentacion_ep3.md) y el [prompt maestro](docs/markdown/prompt_maestro_presentacion_ep3.md).

## Validación reproducible

```powershell
python -m unittest tests.test_daikoku -q
docker compose config --quiet
```

Los ejecutores de benchmark están en `tools/`; los resultados históricos se conservan en `docs/data/evidence/`. Regenera evidencia en archivos nuevos cuando cambie código, corpus o configuración. No reescribas resultados previos para ocultar fallos. La captura vigente de Streamlit está en [docs/images/captures/streamlit_8501_ep3_2026-11-27.png](docs/images/captures/streamlit_8501_ep3_2026-11-27.png).

## Alcance y seguridad

Daikoku es un prototipo académico local, no un servicio certificado para exposición pública. Mantén `.env` fuera de Git y no compartas claves, tokens, trazas sensibles ni documentos personales. Antes de ofrecer acceso multiusuario hacen falta identidad y autorización de sesión; el identificador de sesión enviado por un cliente no demuestra que esa sesión le pertenezca.
