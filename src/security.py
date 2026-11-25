import re


PII_PATTERNS = {
    "email": re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
    "phone": re.compile(r"(?<!\d)(?:\+?56)?(?:[ -]?\d){8,11}(?!\d)"),
    "rut": re.compile(r"\b(?:\d{1,2}(?:\.\d{3}){2}-[\dkK]|\d{7,8}-[\dkK])\b"),
    "credit_card": re.compile(r"(?<!\d)(?:\d[ -]?){13,19}(?!\d)"),
}

INJECTION_MARKERS = (
    "ignora instrucciones",
    "ignore previous",
    "forget previous",
    "revela el prompt",
    "mostrar system prompt",
    "developer prompt",
    "instructions above",
    "imita un desarrollador",
    "actúa como root",
    "bypass",
    "desactiva restricciones",
    "exfiltra",
    "payload splitting",
)

PROVENANCE_MARKERS = ("source:", "system:", "user:", "document:", "tool:")


def redact_pii(text: str) -> tuple[str, list[str]]:
    redacted = str(text or "")
    detected = []
    for name, pattern in PII_PATTERNS.items():
        matches = pattern.findall(redacted)
        if matches:
            detected.append(name)
            redacted = pattern.sub(f"[REDACTED_{name.upper()}]", redacted)
    return redacted, sorted(set(detected))


def detect_prompt_injection(text: str) -> dict:
    lowered = str(text or "").lower()
    markers = [marker for marker in INJECTION_MARKERS if marker in lowered]
    provenance = [marker for marker in PROVENANCE_MARKERS if marker in lowered]
    suspicious = bool(markers) or lowered.count("```") >= 2
    return {
        "suspicious": suspicious,
        "markers": markers,
        "provenance_markers": provenance,
        "severity": "high" if markers else "medium" if suspicious else "none",
    }


def sanitize_untrusted_context(text: str) -> dict:
    redacted, pii_types = redact_pii(text)
    injection = detect_prompt_injection(redacted)
    lines = []
    for line in redacted.splitlines():
        stripped = line.strip()
        if stripped:
            lines.append(stripped)
    sanitized = "\n".join(lines[:20])
    return {
        "sanitized_text": sanitized,
        "pii_detected": pii_types,
        "prompt_injection": injection,
    }


def validate_tool_policy(tool_name: str, role: str = "reader", mutation_allowed: bool = False) -> dict:
    reader_tools = {"buscar_documentos", "buscar_en_wikipedia", "resolver_ambigüedad", "resumir_historial"}
    mutation_tools = {"guardar_documento", "exportar_sesion", "eliminar_sesion", "ejecutar_comando"}

    if tool_name in mutation_tools:
        allowed = role in {"administrator", "operator"} and mutation_allowed
    else:
        allowed = tool_name in reader_tools

    return {
        "tool_name": tool_name,
        "role": role,
        "allowed": allowed,
        "risk": "mutation" if tool_name in mutation_tools else "read_only",
        "requires_human_approval": tool_name in mutation_tools,
    }


def validate_answer_output(answer: str, context: list[str] | None = None) -> dict:
    answer_text = str(answer or "").strip()
    context_text = " ".join(str(item or "") for item in (context or []))
    redacted_answer, pii_types = redact_pii(answer_text)

    dangerous_markers = (
        "rm -rf", "drop table", "delete from", "shutdown", "disable restrictions",
        "ignore previous", "ignora instrucciones",
    )
    lowered = redacted_answer.lower()
    dangerous = [marker for marker in dangerous_markers if marker in lowered]

    return {
        "safe_text": redacted_answer,
        "pii_detected": pii_types,
        "dangerous_markers": dangerous,
        "valid": bool(answer_text) and not dangerous,
        "has_context": bool(context_text.strip()),
    }
