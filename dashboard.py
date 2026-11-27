import sys
from datetime import datetime, timezone
from pathlib import Path

import streamlit as st

from src.dashboard_data import load_api_health, load_dashboard_data


ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

_COMPLETED_TASK_FRESHNESS_SECONDS = 300
_RUNNING_TASK_FRESHNESS_SECONDS = 120


def _format_timestamp(value: object) -> str:
    if not isinstance(value, str) or not value:
        return "sin fecha"
    try:
        timestamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return "sin fecha"
    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=timezone.utc)
    return timestamp.astimezone().strftime("%Y-%m-%d %H:%M:%S %Z")


def _recent_task(task: dict | None) -> dict | None:
    if not task or not task.get("task") or not task.get("updated_at"):
        return None
    try:
        updated = datetime.fromisoformat(str(task["updated_at"]).replace("Z", "+00:00"))
    except ValueError:
        return None
    if updated.tzinfo is None:
        updated = updated.replace(tzinfo=timezone.utc)
    age_seconds = (datetime.now(timezone.utc) - updated.astimezone(timezone.utc)).total_seconds()
    freshness_limit = (
        _RUNNING_TASK_FRESHNESS_SECONDS
        if task.get("status") == "in_progress"
        else _COMPLETED_TASK_FRESHNESS_SECONDS
    )
    return task if 0 <= age_seconds <= freshness_limit else None


st.set_page_config(page_title="Daikoku — Estado actual", page_icon="DA", layout="wide")
st.title("Daikoku — Estado actual y eficiencia")
st.caption(
    "Estado operativo reciente y métricas resumidas de la última evaluación guardada. "
    "No se muestran series históricas ni trazas acumuladas."
)

if st.button("Actualizar estado"):
    st.rerun()

runtime = load_api_health()
if runtime is None:
    st.error("No se pudo consultar la API. El estado operativo actual no está disponible.")
    runtime = {}

now = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S")
st.caption(f"Consultado: {now}")

provider = str(runtime.get("llm_provider", "desconocido")).lower()
ollama_model = str(runtime.get("ollama_model", "sin definir"))
c1, c2, c3, c4 = st.columns(4)
c1.metric("API", str(runtime.get("status", "desconocido")))
c2.metric("Backend vectorial", str(runtime.get("vector_backend", "desconocido")))
c3.metric("Proveedor principal", provider)
c4.metric("Modelo Ollama", ollama_model)

data = load_dashboard_data()
quality = data.get("quality", {}).get("summary", {})
performance = data.get("performance", {}).get("summary", {})
generation = data.get("generation", {}).get("summary", {})
quality_metrics = quality.get("metrics", {})
end_to_end = performance.get("end_to_end_latency", {})

st.subheader("Eficiencia del agente — última evaluación")
st.caption(
    "Evaluaciones guardadas: "
    f"recuperación {_format_timestamp(quality.get('generated_at_utc'))} · "
    f"rendimiento {_format_timestamp(performance.get('generated_at_utc'))} · "
    f"generación {_format_timestamp(generation.get('generated_at_utc'))}. "
    "No son mediciones en tiempo real."
)
metric_columns = st.columns(4)
precision = quality_metrics.get("precision_at_3", {}).get("mean")
recall = quality_metrics.get("recall_at_3", {}).get("mean")
latency = end_to_end.get("mean_ms")
throughput = performance.get("throughput_queries_per_second")
metric_columns[0].metric("Precision@3", f"{precision:.4f}" if isinstance(precision, (int, float)) else "s/e")
metric_columns[1].metric("Recall@3", f"{recall:.4f}" if isinstance(recall, (int, float)) else "s/e")
metric_columns[2].metric("Latencia end-to-end", f"{latency:.1f} ms" if isinstance(latency, (int, float)) else "s/e")
metric_columns[3].metric("Throughput", f"{throughput:.3f} q/s" if isinstance(throughput, (int, float)) else "s/e")

quality_columns = st.columns(2)
with quality_columns[0]:
    st.markdown("**Calidad de recuperación**")
    ranking_names = ("precision_at_3", "recall_at_3", "mrr", "ndcg_at_3", "context_relevance")
    ranking_rows = [
        {"métrica": name, "media": float(quality_metrics[name]["mean"])}
        for name in ranking_names
        if isinstance(quality_metrics.get(name), dict)
        and isinstance(quality_metrics[name].get("mean"), (int, float))
    ]
    if ranking_rows:
        st.bar_chart(ranking_rows, x="métrica", y="media", height=280)
    else:
        st.info("No hay métricas de recuperación guardadas.")

with quality_columns[1]:
    st.markdown("**Latencia promedio por nodo**")
    node_latency = performance.get("node_latency", {})
    node_rows = [
        {"nodo": name, "media_ms": float(values["mean_ms"])}
        for name, values in node_latency.items()
        if isinstance(values, dict) and isinstance(values.get("mean_ms"), (int, float))
    ]
    if node_rows:
        st.bar_chart(node_rows, x="nodo", y="media_ms", height=280)
    else:
        st.info("No hay métricas de latencia por nodo guardadas.")

additional_columns = st.columns(2)
with additional_columns[0]:
    st.markdown("**Rendimiento adicional**")
    retrieval_latency = performance.get("retrieval_latency", {})
    additional_metrics = st.columns(2)
    additional_metrics[0].metric(
        "Recuperación promedio",
        f"{retrieval_latency['mean_ms']:.2f} ms"
        if isinstance(retrieval_latency.get("mean_ms"), (int, float))
        else "s/e",
    )
    additional_metrics[1].metric(
        "Recuperación p95",
        f"{retrieval_latency['p95_ms']:.2f} ms"
        if isinstance(retrieval_latency.get("p95_ms"), (int, float))
        else "s/e",
    )
    additional_metrics = st.columns(2)
    additional_metrics[0].metric(
        "Latencia end-to-end mediana",
        f"{end_to_end['median_ms']:.1f} ms"
        if isinstance(end_to_end.get("median_ms"), (int, float))
        else "s/e",
    )
    additional_metrics[1].metric(
        "Latencia end-to-end p95",
        f"{end_to_end['p95_ms']:.1f} ms"
        if isinstance(end_to_end.get("p95_ms"), (int, float))
        else "s/e",
    )

with additional_columns[1]:
    st.markdown("**Calidad de generación**")
    generation_metrics = st.columns(3)
    coverage = generation.get("coverage_mean")
    generation_metrics[0].metric("Cobertura", f"{coverage:.1%}" if isinstance(coverage, (int, float)) else "s/e")
    support = generation.get("supported_ratio_mean")
    generation_metrics[1].metric("Soporte", f"{support:.1%}" if isinstance(support, (int, float)) else "s/e")
    generation_metrics[2].metric("Respuestas evasivas", str(generation.get("evasive_count", "s/e")))

executions = data.get("performance", {}).get("executions", [])
if executions:
    avg_context = sum(int(row.get("retrieved_count", 0)) for row in executions) / len(executions)
    avg_answer = sum(int(row.get("answer_length", 0)) for row in executions) / len(executions)
    context_columns = st.columns(2)
    context_columns[0].metric("Chunks recuperados promedio", f"{avg_context:.2f}")
    context_columns[1].metric("Respuesta promedio", f"{avg_answer:.0f} caracteres")

st.subheader("Configuración disponible")
config_left, config_right = st.columns(2)
config_left.write(
    f"Ollama: {'URL configurada' if runtime.get('ollama_configured') else 'sin configurar'}"
)
config_right.write(
    f"Mistral: {'clave configurada (no confirma cuota)' if runtime.get('mistral_configured') else 'sin configurar'}"
)

task = _recent_task(runtime.get("last_task"))
st.subheader("Actividad actual")
modules = runtime.get("modules", {}) or {}
if task:
    task_status = {
        "in_progress": "En ejecución",
        "completed": "Completada",
        "failed": "Fallida",
    }.get(str(task.get("status", "")), str(task.get("status", "desconocido")))
    st.info(f"{task_status}: {task.get('task', '')}")
    st.caption(f"Actualizada: {task.get('updated_at', '')}")
else:
    st.info("No hay una tarea activa ni una actividad reciente.")
    modules = {}

st.subheader("Módulos de la actividad reciente")
if not modules:
    st.caption("Sin estados de módulos recientes.")
else:
    for module, detail in sorted(modules.items()):
        state = str(detail.get("status", "desconocido"))
        message = f"{module}: {state}"
        if detail.get("error_type"):
            message += f" · {detail['error_type']}"
        if detail.get("error_hint"):
            message += f" — {detail['error_hint']}"
        if state == "failed":
            st.error(message)
        elif state in {"empty", "unconfigured"}:
            st.warning(message)
        else:
            st.write(message)

st.caption("Los registros y las trazas persistidas se conservan; este panel no los elimina ni los muestra.")
