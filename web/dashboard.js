const evidenceRoot = "/docs/evidence/";
let evidenceCache = {};

async function loadEvidence(filename) {
  try {
    const response = await fetch(evidenceRoot + filename, { cache: "no-store" });
    if (!response.ok) return {};
    return await response.json();
  } catch (error) {
    console.warn("Evidence unavailable:", filename, error);
    return {};
  }
}

function fmt(value, digits = 3) {
  const number = Number(value || 0);
  return Number.isFinite(number) ? number.toFixed(digits) : "0";
}

function chartOptions(horizontal = false) {
  return {
    responsive: true,
    maintainAspectRatio: false,
    indexAxis: horizontal ? "y" : "x",
    plugins: { legend: { display: false } },
    scales: {
      x: { grid: { display: horizontal }, ticks: { color: "#667085" } },
      y: { grid: { color: "#edf0f5" }, ticks: { color: "#667085" } },
    },
  };
}

function downloadText(filename, content, type) {
  const blob = new Blob([content], { type });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(url);
}

function setupDownloads() {
  document.getElementById("downloadJson")?.addEventListener("click", () => {
    downloadText("daikoku-evidence.json", JSON.stringify(evidenceCache, null, 2), "application/json");
  });
  document.getElementById("downloadCsv")?.addEventListener("click", () => {
    const rows = Object.entries(evidenceCache).map(([filename, payload]) => ({
      filename,
      status: "available",
      generated_at: payload?.generated_at_utc || payload?.summary?.generated_at_utc || "",
    }));
    const csv = "filename,status,generated_at\n" + rows.map(row => `${row.filename},${row.status},${row.generated_at}`).join("\n");
    downloadText("daikoku-evidence.csv", csv, "text/csv;charset=utf-8");
  });
}

function showUnavailable(canvasId, message) {
  const canvas = document.getElementById(canvasId);
  if (!canvas) return;
  const parent = canvas.parentElement;
  if (parent) parent.innerHTML = `<div class="d-flex align-items-center justify-content-center h-100 text-secondary" role="status">${message}</div>`;
}

function renderModuleStatuses(modules) {
  const target = document.getElementById("moduleStatusList");
  if (!target) return;
  target.replaceChildren();

  const labels = {
    ollama: "Ollama",
    gemini: "Gemini (histórico)",
    mistral: "Mistral",
    translation: "Traducción",
    wikipedia: "Wikipedia",
    wikipedia_es: "Wikipedia ES",
    wikipedia_en: "Wikipedia EN",
    retrieval: "Recuperación local",
    fallback: "Fallback",
  };
  const statuses = Object.entries(modules || {});
  if (!statuses.length) {
    target.textContent = "Sin ejecuciones recientes registradas por los módulos.";
    return;
  }

  statuses.sort(([left], [right]) => left.localeCompare(right));
  for (const [module, detail] of statuses) {
    const row = document.createElement("div");
    const state = String(detail?.status || "desconocido");
    const error = detail?.error_type ? ` · ${detail.error_type}` : "";
    const hint = detail?.error_hint ? ` — ${detail.error_hint}` : "";
    const updated = detail?.updated_at ? new Date(detail.updated_at) : null;
    const timeLabel = updated && Number.isFinite(updated.getTime())
      ? ` · último resultado ${updated.toLocaleString("es-CL")}`
      : " · sin fecha de resultado";
    row.className = state === "failed" ? "text-danger" : state === "ok" ? "text-success" : "text-secondary";
    row.textContent = `${labels[module] || module}: ${state}${error}${hint}${timeLabel}`;
    target.appendChild(row);
  }
}

function renderLastTask(task) {
  const target = document.getElementById("lastTaskStatus");
  if (!target) return;
  if (!task?.task) {
    target.textContent = "Última tarea: sin actividad registrada.";
    return;
  }

  let state = task.status || "desconocido";
  const updated = task.updated_at ? new Date(task.updated_at) : null;
  if (state === "in_progress" && updated && Date.now() - updated.getTime() > 120000) {
    state = "sin actualización reciente";
  } else if (state === "in_progress") {
    state = "en ejecución";
  } else if (state === "completed") {
    state = "completada";
  } else if (state === "failed") {
    state = "fallida";
  }
  const timeLabel = updated && Number.isFinite(updated.getTime())
    ? ` · ${updated.toLocaleTimeString("es-CL")}`
    : "";
  target.textContent = `Última tarea ${state}: ${task.task}${timeLabel}`;
}

function populateFilters(phase5) {
  const traceComplete = phase5?.trace_complete || {};
  const traceFilter = document.getElementById("traceFilter");
  if (traceFilter) {
    Object.keys(traceComplete).forEach(traceId => {
      const option = document.createElement("option");
      option.value = traceId;
      option.textContent = traceId;
      traceFilter.appendChild(option);
    });
  }
  const sessionFilter = document.getElementById("sessionFilter");
  if (sessionFilter && phase5?.session_id) {
    const option = document.createElement("option");
    option.value = phase5.session_id;
    option.textContent = phase5.session_id;
    sessionFilter.appendChild(option);
  }
}

function renderContextSummary(phase4) {
  const executions = phase4?.executions || [];
  const target = document.getElementById("contextSummary");
  if (!target) return;
  if (!executions.length) {
    target.textContent = "Sin ejecuciones de contexto disponibles.";
    return;
  }
  const avgChunks = executions.reduce((sum, row) => sum + Number(row.retrieved_count || 0), 0) / executions.length;
  const avgAnswer = executions.reduce((sum, row) => sum + Number(row.answer_length || 0), 0) / executions.length;
  target.textContent = `Contexto promedio: ${avgChunks.toFixed(2)} chunks · Respuesta promedio: ${avgAnswer.toFixed(0)} caracteres`;
}

function renderQueryStates(phase2) {
  const target = document.getElementById("queryStateRows");
  if (!target) return;
  const states = (phase2?.runs || []).filter(row => ["missing_evidence", "retrieval_miss", "partial_context"].includes(row.error_category));
  target.innerHTML = states.length
    ? states.slice(0, 20).map(row => `<tr><td>${row.id || "—"}</td><td>${row.category || "—"}</td><td>${row.error_category || "—"}</td><td>${row.query || "—"}</td></tr>`).join("")
    : '<tr><td colspan="4" class="text-secondary text-center py-3">Sin consultas vacías, ambiguas o sin evidencia registradas.</td></tr>';
}

function renderChunkAndProviderSummary(phase8, providerComparison) {
  const target = document.getElementById("benchmarkSummary");
  if (!target) return;

  const variants = phase8?.summary?.variants || [];
  const chunkText = variants.map(item =>
    `${item.chunk_size}: Recall@3 ${fmt(item.recall_at_3, 3)}, latencia ${fmt(item.mean_latency_ms, 3)} ms`
  ).join(" · ");

  const comparisons = providerComparison?.comparisons || providerComparison?.runs || [];
  const providers = [...new Set(comparisons.map(row => row.provider_requested).filter(Boolean))];
  const requestCounts = providers.map(provider => {
    const count = comparisons.filter(row => row.provider_requested === provider).length;
    return `${provider}: ${count} solicitudes`;
  }).join(" · ");
  const geminiSuccesses = providerComparison?.summary?.gemini_successful_comparisons;
  const providerText = requestCounts
    ? `${requestCounts}. Gemini: ${geminiSuccesses ?? "sin dato"} respuestas reales exitosas; las solicitudes no confirman qué proveedor generó la respuesta.`
    : "Sin comparación externa disponible";

  target.textContent = `Chunks: ${chunkText || "sin evidencia"} · Proveedores: ${providerText}`;
}

async function loadRuntimeStatus() {
  const badge = document.querySelector(".text-end .badge");
  const target = document.getElementById("runtimeStatus");
  if (!target) return;

  try {
    const apiUrl = `${window.location.protocol}//${window.location.hostname}:8000/health`;
    const response = await fetch(apiUrl, { cache: "no-store" });
    if (!response.ok) throw new Error(`API health returned ${response.status}`);
    const health = await response.json();
    target.textContent = `API ${health.status || "desconocida"} · backend ${health.vector_backend || "desconocido"} · Ollama ${health.ollama_configured ? `configurado (${health.ollama_model || "modelo sin definir"})` : "sin configurar"} · Mistral ${health.mistral_configured ? "credencial configurada" : "sin credencial"}`;
    renderModuleStatuses(health.modules);
    renderLastTask(health.last_task);
    if (badge) {
      const modules = Object.values(health.modules || {});
      const hasModuleFailures = modules.some(item => item?.status === "failed");
      const apiHealthy = ["healthy", "ok"].includes(String(health.status || "").toLowerCase());
      badge.className = `badge rounded-pill px-3 py-2 ${apiHealthy && !hasModuleFailures ? "text-bg-success" : "text-bg-warning"}`;
      badge.textContent = !apiHealthy
        ? "API con incidencias"
        : hasModuleFailures
          ? "API disponible · fallos de módulos registrados"
          : "API saludable";
    }
  } catch (error) {
    console.warn("API health unavailable:", error);
    target.textContent = "Estado de la API no disponible; las métricas guardadas siguen visibles.";
    renderModuleStatuses({});
    renderLastTask(null);
    if (badge) {
      badge.className = "badge text-bg-warning rounded-pill px-3 py-2";
      badge.textContent = "API no disponible";
    }
  }
}

async function init() {
  const updatedAt = document.getElementById("updatedAt");
  if (updatedAt) updatedAt.textContent = "Actualizando evidencia...";
  loadRuntimeStatus();

  const [phase2, phase3, phase4, phase5, phase7, phase8, providerComparison] = await Promise.all([
    loadEvidence("phase2_metrics.json"),
    loadEvidence("phase3_generation.json"),
    loadEvidence("phase4_performance.json"),
    loadEvidence("phase5_telemetry.json"),
    loadEvidence("phase7_anomalies.json"),
    loadEvidence("phase8_chunk_benchmark.json"),
    loadEvidence("phase3_provider_comparison.json"),
  ]);

  evidenceCache = { phase2_metrics: phase2, phase3_generation: phase3, phase4_performance: phase4, phase5_telemetry: phase5, phase7_anomalies: phase7, phase8_chunk_benchmark: phase8, phase3_provider_comparison: providerComparison };
  setupDownloads();
  populateFilters(phase5);
  renderContextSummary(phase4);
  renderQueryStates(phase2);
  renderChunkAndProviderSummary(phase8, providerComparison);

  document.getElementById("traceFilter")?.addEventListener("change", event => {
    const trace = phase5.trace_complete?.[event.target.value];
    if (trace) document.getElementById("findingCount").textContent = `${trace.record_count || 0} eventos trace`;
  });
  document.getElementById("sessionFilter")?.addEventListener("change", event => {
    document.getElementById("updatedAt").textContent = event.target.value === "all" ? "Todas las sesiones" : `Sesión seleccionada: ${event.target.value}`;
  });
  document.getElementById("refreshEvidence")?.addEventListener("click", init);

  const quality = phase2.summary?.metrics || {};
  const performance = phase4.summary || {};
  const generation = phase3.summary || {};

  document.getElementById("precision").textContent = fmt(quality.precision_at_3?.mean, 4);
  document.getElementById("recall").textContent = fmt(quality.recall_at_3?.mean, 4);
  document.getElementById("latency").textContent = `${fmt(performance.end_to_end_latency?.mean_ms, 0)} ms`;
  document.getElementById("throughput").textContent = `${fmt(performance.throughput_queries_per_second, 3)} q/s`;
  document.getElementById("updatedAt").textContent = `Última actualización: ${phase4.summary?.generated_at_utc || "sin evidencia"}`;
  document.getElementById("sessionEvents").textContent = phase5.session_event_count || 0;
  document.getElementById("traceCount").textContent = phase5.trace_count || 0;
  document.getElementById("recordCount").textContent = phase5.telemetry_summary?.record_count || 0;

  if (typeof window.Chart === "undefined") {
    ["qualityChart", "generationChart", "latencyChart", "errorChart"].forEach(canvasId => showUnavailable(canvasId, "Gráfico no disponible sin CDN; los datos siguen descargables."));
  } else {
    new Chart(document.getElementById("qualityChart"), { type: "bar", data: { labels: ["Precision", "Recall", "MRR", "nDCG", "Contexto"], datasets: [{ data: [quality.precision_at_3?.mean || 0, quality.recall_at_3?.mean || 0, quality.mrr?.mean || 0, quality.ndcg_at_3?.mean || 0, quality.context_relevance?.mean || 0], backgroundColor: ["#635bff", "#8b5cf6", "#22c55e", "#38bdf8", "#f59e0b"], borderRadius: 8 }] }, options: chartOptions(false) });
    new Chart(document.getElementById("generationChart"), { type: "doughnut", data: { labels: ["Cobertura", "No cubierta"], datasets: [{ data: [generation.coverage_mean || 0, Math.max(0, 1 - (generation.coverage_mean || 0))], backgroundColor: ["#635bff", "#e9edf4"], borderWidth: 0 }] }, options: { responsive: true, maintainAspectRatio: false, cutout: "72%", plugins: { legend: { position: "bottom" } } } });
    const nodeLatency = performance.node_latency || {};
    new Chart(document.getElementById("latencyChart"), { type: "bar", data: { labels: Object.keys(nodeLatency), datasets: [{ data: Object.values(nodeLatency).map(value => value.mean_ms || 0), backgroundColor: Object.keys(nodeLatency).map(name => name === "finalizer" ? "#ef4444" : "#635bff"), borderRadius: 8 }] }, options: chartOptions(true) });
    const errors = phase2.summary?.error_counts || {};
    new Chart(document.getElementById("errorChart"), { type: "bar", data: { labels: Object.keys(errors), datasets: [{ data: Object.values(errors), backgroundColor: ["#22c55e", "#94a3b8", "#f59e0b", "#ef4444"], borderRadius: 8 }] }, options: chartOptions(true) });
  }

  const findings = phase7.findings || [];
  const generatedAt = phase7.summary?.generated_at_utc;
  const generatedDate = generatedAt ? new Date(generatedAt) : null;
  const isStale = !generatedDate || !Number.isFinite(generatedDate.getTime())
    || Date.now() - generatedDate.getTime() > 24 * 60 * 60 * 1000;
  const dateLabel = generatedDate && Number.isFinite(generatedDate.getTime())
    ? generatedDate.toLocaleString("es-CL")
    : "fecha desconocida";
  document.getElementById("findingCount").textContent = `${findings.length} ${isStale ? "históricos" : "hallazgos"}`;
  document.getElementById("findingsMeta").textContent = isStale
    ? `Evaluación del ${dateLabel}. Datos históricos; no representan alertas en vivo.`
    : `Evaluación del ${dateLabel}. Hallazgos del benchmark, complementados por el estado operativo en vivo.`;
  const body = document.getElementById("anomalyRows");
  body.innerHTML = findings.map(finding => {
    const severity = String(finding.severity || "medium").toLowerCase();
    const value = finding.count ?? finding.value_ms ?? finding.node ?? "—";
    const recommendation = {
      retrieval_miss: "Revisar las consultas y chunks esperados que fallaron; la búsqueda híbrida y el reranking ya están implementados.",
      partial_context: "Revisar los casos parciales del benchmark y ajustar chunking o ranking solo si la evidencia lo confirma.",
    }[finding.anomaly] || finding.recommendation || "";
    return `<tr><td><span class="badge rounded-pill severity-${severity}">${severity.toUpperCase()}</span></td><td>${finding.category || "general"}</td><td><strong>${finding.anomaly || ""}</strong><div class="small text-secondary">${value}</div></td><td>${recommendation}</td></tr>`;
  }).join("") || '<tr><td colspan="4" class="text-secondary text-center py-4">No hay anomalías registradas.</td></tr>';
}

init();
window.setInterval(loadRuntimeStatus, 10000);
