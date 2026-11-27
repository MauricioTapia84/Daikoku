const completedTaskFreshnessMs = 5 * 60 * 1000;
const runningTaskFreshnessMs = 2 * 60 * 1000;

function recentTask(task) {
  if (!task?.task || !task.updated_at) return null;
  const updated = new Date(task.updated_at);
  if (!Number.isFinite(updated.getTime())) return null;
  const age = Date.now() - updated.getTime();
  const freshness = task.status === "in_progress"
    ? runningTaskFreshnessMs
    : completedTaskFreshnessMs;
  return age >= 0 && age <= freshness ? task : null;
}

function renderLastTask(task) {
  const target = document.getElementById("lastTaskStatus");
  if (!target) return false;
  const currentTask = recentTask(task);
  if (!currentTask) {
    target.textContent = "No hay una tarea activa ni una actividad reciente.";
    return false;
  }

  const labels = {
    in_progress: "En ejecución",
    completed: "Completada",
    failed: "Fallida",
  };
  target.textContent = `${labels[currentTask.status] || currentTask.status || "Estado desconocido"}: ${currentTask.task}`;
  return true;
}

function renderModuleStatuses(modules, hasRecentTask) {
  const target = document.getElementById("moduleStatusList");
  if (!target) return;
  target.replaceChildren();

  const statuses = Object.entries(modules || {}).sort(([left], [right]) => left.localeCompare(right));
  if (!hasRecentTask || !statuses.length) {
    target.textContent = "Sin estados de módulos recientes.";
    return;
  }

  for (const [module, detail] of statuses) {
    const state = String(detail?.status || "desconocido");
    const row = document.createElement("div");
    const error = detail?.error_type ? ` · ${detail.error_type}` : "";
    const hint = detail?.error_hint ? ` — ${detail.error_hint}` : "";
    row.className = `module-row ${state === "failed" ? "failed" : state === "ok" ? "ok" : "warn"}`;
    row.textContent = `${module}: ${state}${error}${hint}`;
    target.appendChild(row);
  }
}

async function loadRuntimeStatus() {
  const badge = document.getElementById("apiBadge");
  const target = document.getElementById("runtimeStatus");
  const updatedAt = document.getElementById("updatedAt");
  if (!target) return;

  try {
    const apiUrl = `${window.location.protocol}//${window.location.hostname}:8000/health`;
    const response = await fetch(apiUrl, { cache: "no-store" });
    if (!response.ok) throw new Error(`API health returned ${response.status}`);
    const health = await response.json();
    const provider = String(health.llm_provider || "desconocido");

    document.getElementById("vectorBackend").textContent = health.vector_backend || "desconocido";
    document.getElementById("llmProvider").textContent = provider;
    document.getElementById("ollamaModel").textContent = health.ollama_configured
      ? health.ollama_model || "sin definir"
      : "sin configurar";
    document.getElementById("mistralConfig").textContent = health.mistral_configured
      ? "Clave configurada"
      : "Sin configurar";
    target.textContent = `Ollama: ${health.ollama_configured ? "configurado" : "sin configurar"} · Mistral: ${health.mistral_configured ? "configurado (cuota no verificada)" : "sin configurar"}`;

    const hasRecentTask = renderLastTask(health.last_task);
    const modules = hasRecentTask ? health.modules || {} : {};
    renderModuleStatuses(modules, hasRecentTask);
    const hasFailures = Object.values(modules).some(item => item?.status === "failed");
    const healthy = ["healthy", "ok"].includes(String(health.status || "").toLowerCase());
    badge.className = `badge ${healthy && !hasFailures ? "ok" : "warn"}`;
    badge.textContent = healthy
      ? hasFailures
        ? "Incidencias en la actividad reciente"
        : "API disponible"
      : "API con incidencias";
    if (updatedAt) updatedAt.textContent = `Consultado: ${new Date().toLocaleString("es-CL")}`;
  } catch (error) {
    console.warn("API health unavailable:", error);
    target.textContent = "Estado operativo no disponible; la API no respondió.";
    document.getElementById("vectorBackend").textContent = "—";
    document.getElementById("llmProvider").textContent = "—";
    document.getElementById("ollamaModel").textContent = "—";
    document.getElementById("mistralConfig").textContent = "—";
    renderLastTask(null);
    renderModuleStatuses({}, false);
    badge.className = "badge failed";
    badge.textContent = "API no disponible";
    if (updatedAt) updatedAt.textContent = `Comprobado: ${new Date().toLocaleString("es-CL")}`;
  }
}

document.getElementById("refreshStatus")?.addEventListener("click", loadRuntimeStatus);
loadRuntimeStatus();
window.setInterval(loadRuntimeStatus, 10000);

function numericValue(value) {
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

function metricText(value, digits = 1, suffix = "") {
  const number = numericValue(value);
  return number === null ? "s/e" : `${number.toFixed(digits)}${suffix}`;
}

function renderMetricCards(targetId, metrics) {
  const target = document.getElementById(targetId);
  if (!target) return;
  target.replaceChildren();

  for (const [label, value] of metrics) {
    const card = document.createElement("div");
    const metricLabel = document.createElement("div");
    const metricValue = document.createElement("div");
    card.className = "metric";
    metricLabel.className = "metric-label";
    metricValue.className = "metric-value";
    metricLabel.textContent = label;
    metricValue.textContent = value;
    card.append(metricLabel, metricValue);
    target.appendChild(card);
  }
}

function renderBarChart(targetId, rows, formatValue, fixedMaximum = null) {
  const target = document.getElementById(targetId);
  if (!target) return;
  target.replaceChildren();

  const validRows = rows.filter(row => numericValue(row.value) !== null);
  if (!validRows.length) {
    target.textContent = "No hay métricas guardadas.";
    return;
  }

  const maximum = fixedMaximum || Math.max(...validRows.map(row => row.value), 0);
  for (const row of validRows) {
    const item = document.createElement("div");
    const label = document.createElement("span");
    const track = document.createElement("div");
    const fill = document.createElement("div");
    const value = document.createElement("span");
    item.className = "bar-row";
    label.className = "bar-label";
    track.className = "bar-track";
    fill.className = "bar-fill";
    value.className = "bar-value";
    label.textContent = row.label;
    value.textContent = formatValue(row.value);
    fill.style.width = `${maximum > 0 ? Math.max(0, Math.min(100, row.value / maximum * 100)) : 0}%`;
    track.setAttribute("aria-hidden", "true");
    track.appendChild(fill);
    item.append(label, track, value);
    target.appendChild(item);
  }
}

function evaluationDate(value) {
  const date = typeof value === "string" ? new Date(value) : null;
  return date && Number.isFinite(date.getTime())
    ? date.toLocaleString("es-CL")
    : "sin fecha";
}

async function loadEvidence(filename) {
  const response = await fetch(`./docs/evidence/${filename}`, { cache: "no-store" });
  if (!response.ok) throw new Error(`${filename} devolvió HTTP ${response.status}`);
  return response.json();
}

async function loadEvaluationMetrics() {
  const status = document.getElementById("evaluationLoadStatus");
  if (!status) return;

  try {
    const [qualityData, generationData, performanceData] = await Promise.all([
      loadEvidence("phase2_metrics.json"),
      loadEvidence("phase3_generation.json"),
      loadEvidence("phase4_performance.json"),
    ]);
    const quality = qualityData.summary || {};
    const qualityMetrics = quality.metrics || {};
    const generation = generationData.summary || {};
    const performance = performanceData.summary || {};
    const endToEnd = performance.end_to_end_latency || {};
    const retrieval = performance.retrieval_latency || {};

    document.getElementById("evaluationDates").textContent =
      `Evaluaciones guardadas: recuperación ${evaluationDate(quality.generated_at_utc)} · ` +
      `rendimiento ${evaluationDate(performance.generated_at_utc)} · ` +
      `generación ${evaluationDate(generation.generated_at_utc)} — no son mediciones en tiempo real.`;

    renderMetricCards("headlineMetrics", [
      ["Precision@3", metricText(qualityMetrics.precision_at_3?.mean, 4)],
      ["Recall@3", metricText(qualityMetrics.recall_at_3?.mean, 4)],
      ["Latencia end-to-end", metricText(endToEnd.mean_ms, 1, " ms")],
      ["Throughput", metricText(performance.throughput_queries_per_second, 3, " q/s")],
    ]);

    const retrievalLabels = {
      precision_at_3: "Precision@3",
      recall_at_3: "Recall@3",
      mrr: "MRR",
      ndcg_at_3: "nDCG@3",
      context_relevance: "Relevancia del contexto",
    };
    renderBarChart(
      "retrievalChart",
      Object.entries(retrievalLabels).map(([key, label]) => ({
        label,
        value: numericValue(qualityMetrics[key]?.mean),
      })),
      value => value.toFixed(2),
      1,
    );

    const nodeLatency = performance.node_latency || {};
    renderBarChart(
      "nodeLatencyChart",
      Object.entries(nodeLatency).map(([label, values]) => ({
        label,
        value: numericValue(values?.mean_ms),
      })),
      value => `${value.toFixed(1)} ms`,
    );

    const executions = Array.isArray(performanceData.executions) ? performanceData.executions : [];
    const averageExecutionValue = key => {
      const values = executions.map(row => numericValue(row?.[key])).filter(value => value !== null);
      return values.length ? values.reduce((total, value) => total + value, 0) / values.length : null;
    };
    renderMetricCards("additionalMetrics", [
      ["Recuperación promedio", metricText(retrieval.mean_ms, 2, " ms")],
      ["Recuperación p95", metricText(retrieval.p95_ms, 2, " ms")],
      ["Latencia end-to-end mediana", metricText(endToEnd.median_ms, 1, " ms")],
      ["Latencia end-to-end p95", metricText(endToEnd.p95_ms, 1, " ms")],
      ["Cobertura", metricText(numericValue(generation.coverage_mean) === null ? null : generation.coverage_mean * 100, 1, "%")],
      ["Soporte", metricText(numericValue(generation.supported_ratio_mean) === null ? null : generation.supported_ratio_mean * 100, 1, "%")],
      ["Respuestas evasivas", metricText(generation.evasive_count, 0)],
      ["Chunks recuperados promedio", metricText(averageExecutionValue("retrieved_count"), 2)],
      ["Respuesta promedio", metricText(averageExecutionValue("answer_length"), 0, " caracteres")],
    ]);
    status.textContent = "Métricas cargadas desde las evaluaciones guardadas.";
  } catch (error) {
    console.error("Could not load saved evaluation metrics:", error);
    status.textContent = "No se pudieron cargar las métricas guardadas; revisa la disponibilidad de los artefactos de evaluación.";
  }
}

loadEvaluationMetrics();
