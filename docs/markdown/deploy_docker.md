# Despliegue Docker de Daikoku

## Servicios

Compose levanta cinco servicios:

- `daikoku-agent`: chat Gradio en el puerto 7860.
- `daikoku-api`: API FastAPI en el puerto 8000.
- `daikoku-dashboard`: dashboard Streamlit en el puerto 8501; consulta el health de la API para mostrar el backend y los indicadores de configuración de proveedores.
- `daikoku-web`: dashboard HTML servido por nginx en el puerto 8080; combina evidencia JSON/CSV guardada con el estado de salud actual de la API.
- `daikoku-mcp`: servidor MCP por stdio; no publica una interfaz HTTP.

## Requisitos

- Docker Desktop instalado y iniciado.
- Docker Compose v2 o compatible.
- Archivo local `.env`; se puede crear desde `.env.example`.
- Claves `GOOGLE_API_KEY` o `MISTRAL_API_KEY` solo si se habilitan proveedores externos de generación. Wikipedia requiere conexión a Internet y no requiere una clave.

## Inicio

Desde la raíz del proyecto:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
docker compose config --quiet
docker compose up -d --build
docker compose ps
```

URLs locales:

- Agente: http://localhost:7860
- API: http://localhost:8000/docs
- Health de la API: http://localhost:8000/health
- Dashboard Streamlit: http://localhost:8501
- Dashboard HTML: http://localhost:8080

Para preguntas sin evidencia local suficiente, el agente limpia las palabras interrogativas antes de buscar en Wikipedia en español y luego en inglés. Descarta fragmentos incompletos, páginas de desambiguación y coincidencias parciales de palabras para evitar respuestas irrelevantes o cortadas. La solicitud incluye un `User-Agent`; conserva acceso de salida a Internet en el contenedor. Los documentos adjuntos se extraen e indexan antes de la consulta y se usan como contexto de ese mismo turno.

La indicación «clave presente» solo confirma que existe un valor en `.env`; no valida el acceso al proveedor. Si Gemini responde `PermissionDenied`, habilita facturación y acceso a Gemini para el proyecto asociado a la clave en Google AI Studio. Si Mistral responde `PaymentRequired`, habilita una suscripción o presupuesto de API para la organización. Los dashboards muestran estos motivos y Daikoku continúa con Wikipedia/fallback local cuando los proveedores no están disponibles.

## Volúmenes persistentes

- `daikoku_sessions`: historial por sesión.
- `daikoku_traces`: trazas JSONL persistentes.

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
