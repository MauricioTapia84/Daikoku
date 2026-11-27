import statistics


def detect_retrieval_anomalies(error_counts: dict) -> list[dict]:
    findings = []
    retrieval_misses = int(error_counts.get("retrieval_miss", 0))
    partial_context = int(error_counts.get("partial_context", 0))
    unjudged_context = int(error_counts.get("unjudged_context", 0))

    if retrieval_misses:
        findings.append({
            "category": "retrieval",
            "severity": "critical" if retrieval_misses >= 20 else "high",
            "anomaly": "retrieval_miss",
            "count": retrieval_misses,
            "recommendation": "Revisar las consultas y chunks esperados que fallaron; la búsqueda híbrida y el reranking ya están implementados.",
        })
    if partial_context:
        findings.append({
            "category": "retrieval",
            "severity": "high" if partial_context >= 10 else "medium",
            "anomaly": "partial_context",
            "count": partial_context,
            "recommendation": "Revisar los casos parciales del benchmark y ajustar chunking o ranking solo si la evidencia lo confirma.",
        })
    if unjudged_context:
        findings.append({
            "category": "retrieval",
            "severity": "medium",
            "anomaly": "unjudged_context",
            "count": unjudged_context,
            "recommendation": "Ampliar las etiquetas del ground truth antes de interpretar estos fragmentos como falsos positivos.",
        })
    return findings


def detect_latency_anomalies(performance_summary: dict) -> list[dict]:
    findings = []
    end_to_end = performance_summary.get("end_to_end_latency", {})
    node_latency = performance_summary.get("node_latency", {})

    e2e_p95 = float(end_to_end.get("p95_ms", 0.0))
    if e2e_p95 >= 1000:
        findings.append({
            "category": "performance",
            "severity": "high",
            "anomaly": "high_end_to_end_p95",
            "value_ms": e2e_p95,
            "recommendation": "Medir duración del proveedor externo y optimizar prompt/contexto o activar timeout/fallback rápido.",
        })

    ranked_nodes = sorted(
        (
            (node, values.get("mean_ms", 0.0))
            for node, values in node_latency.items()
        ),
        key=lambda item: item[1],
        reverse=True,
    )
    if ranked_nodes:
        slowest_node, duration = ranked_nodes[0]
        findings.append({
            "category": "bottleneck",
            "severity": "critical" if duration >= 1000 else "high",
            "anomaly": "slowest_graph_node",
            "node": slowest_node,
            "value_ms": round(float(duration), 6),
            "recommendation": f"Optimizar o separar el nodo '{slowest_node}' y registrar su dependencia externa.",
        })
    return findings


def detect_consistency_anomalies(consistency_by_query: list[dict]) -> list[dict]:
    findings = []
    if not consistency_by_query:
        return findings

    major_variations = [
        item for item in consistency_by_query
        if item.get("error_category") == "major_variation"
    ]
    if major_variations:
        findings.append({
            "category": "consistency",
            "severity": "high",
            "anomaly": "major_consistency_variation",
            "affected_queries": [item.get("id") for item in major_variations],
            "recommendation": "Reducir temperatura, fijar prompt y comparar respuestas equivalentes antes de presentar resultados.",
        })
    return findings


def detect_trace_anomalies(telemetry_summary: dict) -> list[dict]:
    findings = []
    trace_count = int(telemetry_summary.get("trace_count", 0))
    event_counts = telemetry_summary.get("event_counts", {})

    if trace_count and event_counts:
        if event_counts.get("finalizer_output", 0) < trace_count:
            findings.append({
                "category": "traceability",
                "severity": "critical",
                "anomaly": "trace_without_finalizer",
                "trace_count": trace_count,
                "finalizer_count": event_counts.get("finalizer_output", 0),
                "recommendation": "Correlacionar cada trace_id con un evento finalizer o registrar el error terminal.",
            })
    return findings


def detect_context_anomalies(rows: list[dict]) -> list[dict]:
    findings = []
    if not rows:
        return findings
    context_lengths = [float(row.get("context_chars", row.get("context_length", 0)) or 0) for row in rows]
    mean = sum(context_lengths) / len(context_lengths)
    abnormal = [row for row, value in zip(rows, context_lengths) if mean > 0 and value > mean * 2]
    if abnormal:
        findings.append({
            "category": "context",
            "severity": "high",
            "anomaly": "abnormal_context_growth",
            "count": len(abnormal),
            "recommendation": "Aplicar compresión, presupuesto de contexto y descarte controlado.",
        })
    return findings


def detect_consistency_repetition_anomalies(responses: list[dict]) -> list[dict]:
    findings = []
    answer_counts = {}
    for row in responses:
        answer = str(row.get("answer", "") or "").strip().lower()
        if answer:
            answer_counts[answer] = answer_counts.get(answer, 0) + 1
    repeated = [(answer, count) for answer, count in answer_counts.items() if count >= 3]
    if repeated:
        findings.append({
            "category": "consistency",
            "severity": "medium",
            "anomaly": "excessive_repeated_response",
            "count": len(repeated),
            "recommendation": "Revisar variabilidad del proveedor y caché de respuestas.",
        })
    return findings


def detect_external_tool_anomalies(rows: list[dict]) -> list[dict]:
    findings = []
    irrelevant_external = [row for row in rows if row.get("external_context_count", 0) and float(row.get("external_relevance_score", 1.0) or 0) < 0.15]
    repeated_tool_failures = {}
    for row in rows:
        if row.get("tool_error"):
            tool = str(row.get("tool_name", "unknown") or "unknown")
            repeated_tool_failures[tool] = repeated_tool_failures.get(tool, 0) + 1
    if irrelevant_external:
        findings.append({"category": "retrieval", "severity": "high", "anomaly": "irrelevant_external_recovery", "count": len(irrelevant_external), "recommendation": "Endurecer filtro externo y reducir peso en el contexto final."})
    if repeated_tool_failures:
        findings.append({"category": "tools", "severity": "high", "anomaly": "repeated_tool_failures", "count": sum(repeated_tool_failures.values()), "affected_tools": sorted(repeated_tool_failures), "recommendation": "Aplicar circuit breaker persistente y revisión de timeouts."})
    return findings


def rank_anomalies(findings: list[dict]) -> list[dict]:
    severity_rank = {"critical": 0, "high": 1, "medium": 2, "low": 3}
    return sorted(findings, key=lambda item: severity_rank.get(item.get("severity", "low"), 4))


def summarize_bottleneck(node_latency: dict) -> dict:
    ranked = sorted(
        ((name, values.get("mean_ms", 0.0)) for name, values in node_latency.items()),
        key=lambda item: item[1],
        reverse=True,
    )
    if not ranked:
        return {"node": None, "mean_ms": 0.0}
    return {"node": ranked[0][0], "mean_ms": round(float(ranked[0][1]), 6)}
