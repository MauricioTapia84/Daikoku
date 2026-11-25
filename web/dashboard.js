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

  const runs = providerComparison?.runs || [];
  const providers = [...new Set(runs.map(row => row.provider_requested).filter(Boolean))];
  const providerText = providers.map(provider => {
    const providerRows = runs.filter(row => row.provider_requested === provider);
    const avgLatency = providerRows.reduce((sum, row) => sum + Number(row.latency_ms || 0), 0) / Math.max(providerRows.length, 1);
    return `${provider}: ${providerRows.length} ejecuciones, ${fmt(avgLatency, 1)} ms promedio`;
  }).join(" · ") || "Sin comparación externa disponible";

  target.textContent = `Chunks: ${chunkText || "sin evidencia"} · Proveedores: ${providerText}`;
}

async function init() {
  const updatedAt = document.getElementById("updatedAt");
  if (updatedAt) updatedAt.textContent = "Actualizando evidencia...";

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
  document.getElementById("findingCount").textContent = `${findings.length} hallazgos`;
  const body = document.getElementById("anomalyRows");
  body.innerHTML = findings.map(finding => {
    const severity = String(finding.severity || "medium").toLowerCase();
    const value = finding.count ?? finding.value_ms ?? finding.node ?? "—";
    return `<tr><td><span class="badge rounded-pill severity-${severity}">${severity.toUpperCase()}</span></td><td>${finding.category || "general"}</td><td><strong>${finding.anomaly || ""}</strong><div class="small text-secondary">${value}</div></td><td>${finding.recommendation || ""}</td></tr>`;
  }).join("") || '<tr><td colspan="4" class="text-secondary text-center py-4">No hay anomalías registradas.</td></tr>';
}

init();
