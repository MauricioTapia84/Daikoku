# Despliegue Docker de Daikoku

## Servicios

El proyecto se puede desplegar con tres servicios:

- `daikoku-agent`: interfaz Gradio en el puerto 7860.
- `daikoku-dashboard`: dashboard Streamlit en el puerto 8501.
- `daikoku-web`: dashboard HTML/Bootstrap servido por nginx en el puerto 8080.

## Requisitos

- Docker Desktop instalado y iniciado.
- Docker Compose v2 o compatible.
- Archivo local `.env` con `GOOGLE_API_KEY` si Gemini estará habilitado.

## Inicio

Desde la raíz del proyecto:

```powershell
docker compose up --build
```

URLs locales:

- Agente: http://localhost:7860
- Dashboard Streamlit: http://localhost:8501
- Dashboard HTML: http://localhost:8080

## Volúmenes persistentes

- `daikoku_sessions`: historial por sesión.
- `daikoku_traces`: trazas JSONL persistentes.

## Detener

```powershell
docker compose down
```

## Reinicio limpio

```powershell
docker compose down -v
docker compose up --build
```

> El reinicio limpio elimina los volúmenes persistentes. Utilízalo solo si deseas borrar sesiones y trazas.

## Seguridad

- No copie `.env` dentro de la imagen.
- No suba claves reales a GitHub.
- Revise imágenes y logs antes de publicar.
- Para despliegue público, use Secret Manager o una plataforma de secretos administrada.
