# Despliegue Docker de Daikoku

## Servicios

Compose levanta cinco servicios de Daikoku y un servicio de Ollama:

- `daikoku-agent`: chat Gradio en el puerto 7860.
- `daikoku-api`: API FastAPI en el puerto 8000.
- `daikoku-dashboard`: dashboard Streamlit en el puerto 8501; consulta el health de la API para mostrar backend, configuración no secreta y módulos recientes. También muestra métricas resumidas de la última evaluación guardada, con su fecha; no son métricas en tiempo real.
- `daikoku-web`: dashboard HTML servido por nginx en el puerto 8080; muestra estado operativo reciente y métricas de las evaluaciones guardadas (recuperación, generación y rendimiento), no series históricas ni trazas acumuladas.
- `daikoku-mcp`: servidor MCP por stdio; no publica una interfaz HTTP.
- `ollama`: motor local de generación, accesible desde los contenedores Daikoku en `http://ollama:11434`; los modelos se guardan en un volumen Docker.
- `daikoku-node`: herramienta opcional (perfil `tools`) para validar JavaScript; no forma parte del arranque normal.

## Requisitos

- Docker Desktop instalado y iniciado.
- Docker Compose v2 o compatible.
- Archivo local `.env`; se puede crear desde `.env.example`.
- Docker Desktop instalado y con recursos suficientes para Ollama y el modelo elegido.
- `MISTRAL_API_KEY` solo si se quiere usar el respaldo externo. Wikipedia requiere conexión a Internet y no requiere una clave.

## Inicio

Desde la raíz del proyecto:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
docker compose config --quiet
docker compose up -d --build
docker compose exec ollama ollama pull qwen3:4b
docker compose exec ollama ollama pull translategemma:4b
docker compose ps
```

El Compose local enruta Daikoku al servicio `ollama` de Docker, sin publicar su API en la red del host. Para ejecutar Daikoku directamente en Windows, instala Ollama y Node LTS:

```powershell
winget install --id Ollama.Ollama --exact
winget install --id OpenJS.NodeJS.LTS --exact
ollama pull qwen3:4b
ollama pull translategemma:4b
```

Abre una terminal nueva después de instalar para que se actualice `PATH`. En la ejecución directa de Windows configura `OLLAMA_BASE_URL=http://localhost:11434`; el Compose local establece internamente `http://ollama:11434`.

Node también está disponible bajo demanda dentro de Docker, sin añadirlo a las imágenes de producción:

```powershell
docker compose --profile tools run --rm daikoku-node --check web/dashboard.js
```

URLs locales:

- Agente: http://localhost:7860
- API: http://localhost:8000/docs
- Health de la API: http://localhost:8000/health
- Dashboard Streamlit: http://localhost:8501
- Dashboard HTML: http://localhost:8080

Para preguntas sin evidencia local suficiente, el agente limpia las palabras interrogativas antes de buscar en Wikipedia en español y luego en inglés. Descarta fragmentos incompletos, páginas de desambiguación y coincidencias parciales de palabras para evitar respuestas irrelevantes o cortadas. La solicitud incluye un `User-Agent`; conserva acceso de salida a Internet en el contenedor. Los archivos/textos cargados se indexan en memoria y se aíslan por sesión de Gradio mientras el proceso está activo. PDF conserva página; XLS/XLSX conservan hoja y rango aproximado de filas; PPTX conserva diapositiva; CSV conserva filas. DOCX conserva archivo y fragmento, no una página ficticia.

El OCR es opcional y no se instala en la imagen por defecto. Para habilitarlo en un entorno donde estén instalados `pypdfium2`, `pytesseract`, Tesseract y los datos de idioma:

```dotenv
DAIKOKU_ENABLE_OCR=true
DAIKOKU_OCR_LANG=spa+eng
```

La respuesta textual incluye referencias a las fuentes usadas y `POST /answer` devuelve además `sources` con metadata de ubicación/URL.

Ollama usa `OLLAMA_MODEL` para generar respuestas y `OLLAMA_TRANSLATION_MODEL` para traducir evidencia al español (por defecto, `translategemma:4b`). Descarga ambos modelos en el entorno donde corre Daikoku (`docker compose exec ollama ollama pull <modelo>` para Docker o `ollama pull <modelo>` para ejecución directa) y comprueba su presencia con `ollama list`. La traducción emplea TranslateGemma, especializado en traducción; traduce íntegramente los fragmentos ya seleccionados por la recuperación, conserva su estructura de párrafos y no añade conocimiento externo. Mistral se consulta como respaldo cuando Ollama no responde; si Mistral devuelve HTTP 402, revisa saldo y facturación API de la organización en el [panel de facturación](https://admin.mistral.ai/organization/billing). El plan Education es un descuento de Pro y no garantiza saldo/API; consulta la [elegibilidad Education](https://help.mistral.ai/en/articles/698530-i-m-a-student-or-a-teacher-am-i-eligible-for-a-discount). Los dashboards muestran los fallos de proveedor. Si ambos generadores fallan, Daikoku conserva los fragmentos locales en su idioma original, los cita y complementa con Wikipedia en español; Wikipedia ya no reemplaza la evidencia recuperada de los archivos.

`OLLAMA_TIMEOUT_MS` controla la generación normal y su valor predeterminado es 120 segundos. La traducción de evidencia usa `OLLAMA_TRANSLATION_TIMEOUT_MS`, con 300 segundos por defecto, porque TranslateGemma debe procesar todos los fragmentos recuperados y puede tardar más en CPU. Ambos valores se configuran en milisegundos (entre 1.000 y 300.000); el rendimiento depende de la memoria y recursos asignados a Docker Desktop.

La API actual usa un token compartido y el cliente proporciona `session_id`; no debe exponerse como servicio multiusuario público hasta añadir autenticación por identidad y autorización de acceso a sesiones. La separación por `session_id` evita mezclar índices en el flujo, pero no sustituye autenticación.

## Volúmenes persistentes

- `daikoku_sessions`: historial por sesión.
- `daikoku_traces`: trazas JSONL persistentes.
- `ollama_models`: modelos descargados para Ollama en Docker.

## Detener

```powershell
docker compose down
```

`docker compose down` conserva sesiones y trazas en los volúmenes nombrados. Para reconstruir tras cambios de código:

```powershell
docker compose up -d --build
docker compose ps
```

No uses `docker compose down -v` salvo que quieras eliminar deliberadamente sesiones y trazas persistentes.

## Seguridad

- No copie `.env` dentro de la imagen.
- No suba claves reales a GitHub.
- Revise imágenes y logs antes de publicar.
- Para despliegue público, use Secret Manager o una plataforma de secretos administrada.
