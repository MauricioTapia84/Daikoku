import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import streamlit as st

from src.dashboard_data import load_api_health, load_dashboard_data


ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))


def _parse_timestamp(value: object) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed.replace(tzinfo=timezone.utc) if parsed.tzinfo is None else parsed


def _format_timestamp(value: object) -> str:
    parsed = _parse_timestamp(value)
    return parsed.astimezone().strftime("%Y-%m-%d %H:%M:%S %Z") if parsed else "sin fecha"


st.set_page_config(page_title="Daikoku Observabilidad", page_icon="DA", layout="wide")
st.title("Daikoku — Dashboard de observabilidad")
st.caption("Evidencia histórica de recuperación, generación y rendimiento; estado de API en vivo.")

data = load_dashboard_data()
quality = data["quality"].get("summary", {})
performance = data["performance"].get("summary", {})
telemetry = data["telemetry"]
generation = data["generation"].get("summary", {})

metrics = quality.get("metrics", {})
st.caption(
    "Evidencia generada: "
    f"recuperación {_format_timestamp(quality.get('summary', {}).get('generated_at_utc'))} · "
    f"rendimiento {_format_timestamp(performance.get('generated_at_utc'))} · "
    f"generación {_format_timestamp(generation.get('generated_at_utc'))}. "
    "Estos resultados no son métricas en tiempo real."
)

c1, c2, c3, c4 = st.columns(4)
c1.metric("Precision@3", f'{metrics.get("precision_at_3", {}).get("mean", 0):.4f}')
c2.metric("Recall@3", f'{metrics.get("recall_at_3", {}).get("mean", 0):.4f}')
c3.metric("Latencia end-to-end", f'{performance.get("end_to_end_latency", {}).get("mean_ms", 0):.1f} ms')
c4.metric("Throughput", f'{performance.get("throughput_queries_per_second", 0):.3f} q/s')

st.divider()

left, right = st.columns(2)

with left:
    st.subheader("Calidad de recuperación")
    ranking_names = ["precision_at_3", "recall_at_3", "mrr", "ndcg_at_3", "context_relevance"]
    ranking_rows = []
    for name in ranking_names:
        value = metrics.get(name, {}).get("mean", 0)
        ranking_rows.append({"métrica": name, "media": float(value)})
    st.bar_chart(ranking_rows, x="métrica", y="media", height=320)

    st.subheader("Errores de recuperación")
    error_counts = quality.get("error_counts", {})
    if error_counts:
        st.bar_chart([{"tipo": key, "cantidad": value} for key, value in error_counts.items()], x="tipo", y="cantidad", height=260)
    else:
        st.info("No hay datos de error en la evidencia actual.")

with right:
    st.subheader("Latencia por nodo")
    node_latency = performance.get("node_latency", {})
    if node_latency:
        rows = [{"nodo": name, "media_ms": values.get("mean_ms", 0)} for name, values in node_latency.items()]
        st.bar_chart(rows, x="nodo", y="media_ms", height=320)
    else:
        st.info("Ejecute Phase 4 para generar latencias por nodo.")

    st.subheader("Calidad de generación")
    generation_metrics = {
        "Cobertura": generation.get("coverage_mean", 0),
        "Soporte": generation.get("supported_ratio_mean", 0),
        "Respuestas evasivas": generation.get("evasive_count", 0),
    }
    st.dataframe([{"métrica": key, "valor": value} for key, value in generation_metrics.items()], use_container_width=True)

st.divider()
st.subheader("Trazabilidad persistente")
telemetry_summary = telemetry.get("telemetry_summary", {})
trace_ids = telemetry.get("trace_complete", {})

m1, m2, m3 = st.columns(3)
m1.metric("Eventos de sesión", telemetry.get("session_event_count", 0))
m2.metric("Trazas", telemetry.get("trace_count", 0))
m3.metric("Registros persistidos", telemetry_summary.get("record_count", 0))

if trace_ids:
    rows = []
    for trace_id, trace in trace_ids.items():
        rows.append({
            "trace_id": trace_id,
            "eventos": trace.get("record_count", 0),
            "node_latency": trace.get("has_node_latency", False),
            "finalizer": trace.get("has_finalizer", False),
        })
    st.dataframe(rows, use_container_width=True)
else:
    st.info("Ejecute Phase 5 para generar una traza persistida.")

st.divider()
st.subheader("Evidencia disponible")
anomalies = data.get("anomalies", {})
evidence_rows = [
    {"Fase": "1–2", "Artefacto": "Calidad y ground-truth", "Estado": "Disponible" if quality else "Pendiente"},
    {"Fase": "3", "Artefacto": "Generación y citas", "Estado": "Disponible" if generation else "Pendiente"},
    {"Fase": "4", "Artefacto": "Latencia y recursos", "Estado": "Disponible" if performance else "Pendiente"},
    {"Fase": "5", "Artefacto": "Trazas JSONL", "Estado": "Disponible" if telemetry else "Pendiente"},
    {"Fase": "7", "Artefacto": "Anomalías", "Estado": "Disponible" if anomalies else "Pendiente"},
]
st.dataframe(evidence_rows, use_container_width=True)

# Controles operativos y filtros reproducibles
st.sidebar.header("Filtros operativos")
provider_status = "local/fallback"
if telemetry:
    provider_status = telemetry.get("provider", "local/fallback")

session_ids = sorted({str(session_id) for session_id in (telemetry.get("sessions", {}) if isinstance(telemetry, dict) else {})})
selected_session = st.sidebar.selectbox("Sesión", ["Todas"] + session_ids) if session_ids else "Todas"
trace_ids = sorted(str(trace_id) for trace_id in telemetry.get("trace_complete", {}).keys() if trace_id)
selected_trace = st.sidebar.selectbox("Trace", ["Todos"] + trace_ids) if trace_ids else "Todos"

st.sidebar.caption("Ruta")
route_filter = st.sidebar.multiselect("Ruta", ["local", "externa", "mixta"], default=[])
result_filter = st.sidebar.multiselect("Resultado", ["con evidencia", "parcial", "sin evidencia"], default=[])

st.sidebar.subheader("Estado en vivo")
runtime = load_api_health()
if runtime:
    st.sidebar.metric("API", str(runtime.get("status", "desconocido")))
    st.sidebar.caption(f"Backend vectorial: {runtime.get('vector_backend', 'desconocido')}")
    st.sidebar.caption(f"Proveedor configurado: {os.getenv('DAIKOKU_LLM_PROVIDER', 'ollama')}")
    st.sidebar.caption(
        f"Ollama: {'URL configurada' if runtime.get('ollama_configured') else 'sin configurar'} "
        f"· modelo {runtime.get('ollama_model', 'sin definir')}"
    )
    st.sidebar.caption(f"Mistral: {'clave presente' if runtime.get('mistral_configured') else 'sin clave'}")
    st.sidebar.caption("La URL de Ollama no confirma que el servicio esté en ejecución ni que el modelo exista.")
    st.sidebar.caption("La clave Mistral presente no confirma permisos, facturación ni cuota disponibles.")
    st.sidebar.caption("Wikipedia se consulta como respaldo cuando la evidencia local no basta.")
    modules = runtime.get("modules", {})
    st.sidebar.subheader("Estado de módulos")
    st.sidebar.caption("Cada módulo muestra su último resultado registrado, no una prueba de conectividad en vivo.")
    if modules:
        for module, detail in sorted(modules.items()):
            status = str(detail.get("status", "desconocido"))
            error = f" ({detail['error_type']})" if detail.get("error_type") else ""
            hint = f" — {detail['error_hint']}" if detail.get("error_hint") else ""
            label = "Gemini (histórico)" if module == "gemini" else module
            timestamp = _format_timestamp(detail.get("updated_at"))
            message = f"{label}: {status}{error}{hint} · último resultado {timestamp}"
            if status == "failed":
                st.sidebar.error(message)
            elif status in {"empty", "unconfigured"}:
                st.sidebar.warning(message)
            else:
                st.sidebar.caption(message)
    else:
        st.sidebar.caption("Aún no hay resultados recientes de módulos.")
    last_task = runtime.get("last_task")
    if last_task:
        task_status = str(last_task.get("status", "desconocido"))
        task_updated = _parse_timestamp(last_task.get("updated_at"))
        if (
            task_status == "in_progress"
            and task_updated
            and (datetime.now(timezone.utc) - task_updated.astimezone(timezone.utc)).total_seconds() > 120
        ):
            task_status = "sin actualización reciente"
        st.sidebar.caption(
            f"Última tarea ({task_status}): {last_task.get('task', '')} · "
            f"{_format_timestamp(last_task.get('updated_at'))}"
        )
else:
    st.sidebar.warning("API no disponible; se muestran las métricas de evidencia guardadas.")

st.divider()
st.subheader("Hallazgos del benchmark")
anomaly_summary = anomalies.get("summary", {})
anomaly_timestamp = anomaly_summary.get("generated_at_utc")
if anomaly_timestamp:
    try:
        parsed_timestamp = datetime.fromisoformat(anomaly_timestamp.replace("Z", "+00:00"))
    except ValueError:
        st.warning("La fecha del informe de anomalías no tiene un formato válido.")
    else:
        if parsed_timestamp.tzinfo is None:
            parsed_timestamp = parsed_timestamp.replace(tzinfo=timezone.utc)
        age_hours = (
            datetime.now(timezone.utc) - parsed_timestamp.astimezone(timezone.utc)
        ).total_seconds() / 3600
        label = (
            f"Evaluación del {parsed_timestamp.astimezone().strftime('%Y-%m-%d %H:%M %Z')}. "
            "Los hallazgos son históricos y no equivalen a alertas en vivo."
            if age_hours > 24
            else f"Evaluación del {parsed_timestamp.astimezone().strftime('%Y-%m-%d %H:%M %Z')}; "
            "el estado operativo en vivo se muestra por separado."
        )
        st.caption(label)
else:
    st.warning("El informe de anomalías no tiene fecha de evaluación.")
findings = anomalies.get("findings", [])
if findings:
    current_recommendations = {
        "retrieval_miss": "Revisar las consultas y chunks esperados que fallaron; la búsqueda híbrida y el reranking ya están implementados.",
        "partial_context": "Revisar los casos parciales del benchmark y ajustar chunking o ranking solo si la evidencia lo confirma.",
    }
    st.dataframe([
        {
            "severidad": item.get("severity", "—"),
            "categoría": item.get("category", "—"),
            "hallazgo": item.get("anomaly", "—"),
            "valor": item.get("count", item.get("value_ms", item.get("node", "—"))),
            "acción": current_recommendations.get(
                item.get("anomaly"),
                item.get("recommendation", "—"),
            ),
        }
        for item in findings
    ], use_container_width=True)
else:
    st.success("El último benchmark no registró hallazgos.")

phase2_runs = data["quality"].get("runs", [])
if phase2_runs:
    st.subheader("Evolución temporal por ejecución")
    evolution_rows = []
    for run in sorted({int(row.get("run", 0)) for row in phase2_runs}):
        run_rows = [row for row in phase2_runs if int(row.get("run", 0)) == run]
        if not run_rows:
            continue
        evolution_rows.append({
            "run": run,
            "precision": sum(float(row.get("precision_at_3", 0)) for row in run_rows) / len(run_rows),
            "recall": sum(float(row.get("recall_at_3", 0)) for row in run_rows) / len(run_rows),
            "latencia_ms": sum(float(row.get("latency_ms", 0)) for row in run_rows) / len(run_rows),
        })
    st.line_chart(evolution_rows, x="run", y=["precision", "recall", "latencia_ms"], height=300)
else:
    st.info("No hay ejecuciones repetidas disponibles para evolución temporal.")

st.subheader("Contexto y respuesta")
phase4_executions = data["performance"].get("executions", [])
if phase4_executions:
    avg_context = sum(int(row.get("retrieved_count", 0)) for row in phase4_executions) / len(phase4_executions)
    avg_answer = sum(int(row.get("answer_length", 0)) for row in phase4_executions) / len(phase4_executions)
    c_context, c_answer = st.columns(2)
    c_context.metric("Chunks recuperados promedio", f"{avg_context:.2f}")
    c_answer.metric("Respuesta promedio (caracteres)", f"{avg_answer:.0f}")
else:
    st.info("No hay métricas de contexto/respuesta disponibles.")
