import logging
import math
import os
import re
import time
from collections.abc import Callable, Iterable
from pathlib import Path

import requests

from .traduccion import translate_to_spanish

try:
    from mistralai.client import Mistral
except ImportError:  # pragma: no cover - optional provider dependency
    Mistral = None

_OLLAMA_DEFAULT_MODEL = "qwen3:4b"


def _read_env_value(name: str) -> str | None:
    environment_value = os.getenv(name)
    if environment_value and environment_value.strip():
        return environment_value.strip()

    env_path = Path(__file__).resolve().parents[1] / ".env"
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or "=" not in stripped:
                continue
            key, value = stripped.split("=", 1)
            if key.strip() == name:
                candidate = value.strip().strip("\"'")
                if candidate:
                    return candidate
    return None


def get_llm_provider() -> str:
    provider = (_read_env_value("DAIKOKU_LLM_PROVIDER") or "ollama").strip().lower()
    if provider not in {"ollama", "mistral", "local"}:
        return "ollama"
    return provider


def _get_ollama_base_url() -> str:
    return (_read_env_value("OLLAMA_BASE_URL") or "http://localhost:11434").rstrip("/")


def _get_ollama_model() -> str:
    return _read_env_value("OLLAMA_MODEL") or _OLLAMA_DEFAULT_MODEL


def _get_ollama_translation_model() -> str:
    return _read_env_value("OLLAMA_TRANSLATION_MODEL") or "translategemma:4b"


def get_llm_provider_status() -> dict:
    provider = get_llm_provider()
    return {
        "provider": provider,
        "ollama_configured": bool(_get_ollama_base_url() and _get_ollama_model()),
        "ollama_model": _get_ollama_model(),
        "mistral_configured": bool(_read_env_value("MISTRAL_API_KEY")),
        "mistral_sdk_available": Mistral is not None,
    }


def _get_max_output_tokens() -> int:
    raw_value = _read_env_value("DAIKOKU_MAX_OUTPUT_TOKENS") or "512"
    try:
        max_output_tokens = int(raw_value)
    except ValueError as exc:
        raise ValueError("DAIKOKU_MAX_OUTPUT_TOKENS debe ser un entero entre 1 y 8192.") from exc
    if not 1 <= max_output_tokens <= 8192:
        raise ValueError("DAIKOKU_MAX_OUTPUT_TOKENS debe estar entre 1 y 8192.")
    return max_output_tokens


def _get_provider_timeout_ms() -> int:
    raw_value = _read_env_value("DAIKOKU_PROVIDER_TIMEOUT_MS") or "2000"
    try:
        timeout_ms = int(raw_value)
    except ValueError as exc:
        raise ValueError("DAIKOKU_PROVIDER_TIMEOUT_MS debe ser un entero entre 250 y 60000.") from exc
    if not 250 <= timeout_ms <= 60000:
        raise ValueError("DAIKOKU_PROVIDER_TIMEOUT_MS debe estar entre 250 y 60000.")
    return timeout_ms


def _get_ollama_timeout_ms() -> int:
    raw_value = _read_env_value("OLLAMA_TIMEOUT_MS") or "120000"
    try:
        timeout_ms = int(raw_value)
    except ValueError as exc:
        raise ValueError("OLLAMA_TIMEOUT_MS debe ser un entero entre 1000 y 300000.") from exc
    if not 1000 <= timeout_ms <= 300000:
        raise ValueError("OLLAMA_TIMEOUT_MS debe estar entre 1000 y 300000.")
    return timeout_ms


def _get_ollama_translation_timeout_ms() -> int:
    raw_value = _read_env_value("OLLAMA_TRANSLATION_TIMEOUT_MS") or "300000"
    try:
        timeout_ms = int(raw_value)
    except ValueError as exc:
        raise ValueError("OLLAMA_TRANSLATION_TIMEOUT_MS debe ser un entero entre 1000 y 300000.") from exc
    if not 1000 <= timeout_ms <= 300000:
        raise ValueError("OLLAMA_TRANSLATION_TIMEOUT_MS debe estar entre 1000 y 300000.")
    return timeout_ms


def _provider_error_details(provider: str, exc: Exception) -> tuple[str, str]:
    response = getattr(exc, "response", None)
    status_code = getattr(exc, "status_code", None) or getattr(response, "status_code", None)
    error_types = {
        401: "AuthenticationFailed",
        402: "PaymentRequired",
        403: "PermissionDenied",
        429: "RateLimited",
    }
    if provider == "ollama" and status_code == 404:
        error_type = "ModelNotFound"
    elif provider == "ollama" and isinstance(exc, requests.exceptions.Timeout):
        error_type = "ProviderTimeout"
    elif provider == "ollama" and isinstance(exc, requests.exceptions.ConnectionError):
        error_type = "ProviderUnavailable"
    elif status_code in error_types:
        error_type = error_types[status_code]
    elif status_code and status_code >= 500:
        error_type = "ProviderUnavailable"
    else:
        error_type = type(exc).__name__

    hints = {
        ("ollama", "ModelNotFound"): (
            "descarga el modelo configurado con «ollama pull» y revisa OLLAMA_MODEL "
            "u OLLAMA_TRANSLATION_MODEL"
        ),
        ("ollama", "ProviderTimeout"): "aumenta OLLAMA_TIMEOUT_MS o selecciona un modelo más pequeño",
        ("ollama", "ProviderUnavailable"): "inicia Ollama y verifica OLLAMA_BASE_URL",
        ("mistral", "AuthenticationFailed"): "verifica la clave y la organización de Mistral",
        ("mistral", "PaymentRequired"): "revisa saldo y facturación de API en Mistral AI Studio; Education no incluye automáticamente acceso a la API",
        ("mistral", "PermissionDenied"): "verifica los permisos de la organización en Mistral",
        ("mistral", "RateLimited"): "revisa los límites de solicitudes/tokens de la organización en Mistral",
    }
    return error_type, hints.get((provider, error_type), "")


_STOPWORDS = {
    "que", "qué", "son", "es", "las", "los", "una", "uno", "unos", "unas", "de",
    "del", "la", "el", "en", "por", "para", "con", "como", "cómo", "sobre", "explica",
    "cuál", "cuáles", "quién", "quiénes", "dónde", "cuándo", "hace", "hacen", "hizo",
    "sirve", "sirven", "funciona", "funcionan",
    "explain", "what", "are", "the", "is", "a", "an", "of", "for", "how", "does",
}
_TERM_ALIASES = {
    "red": "network",
    "redes": "network",
    "network": "network",
    "networks": "network",
    "neural": "neural",
    "neuron": "neural",
    "neuronal": "neural",
    "neuronales": "neural",
}
_LOCAL_EVIDENCE_RATIO = 0.75
TRANSLATION_FAILURE_MESSAGE = (
    "No puedo responder con fiabilidad en español porque la evidencia recuperada está en inglés "
    "y no fue posible traducirla con los proveedores disponibles."
)
_SPANISH_MARKERS = {
    "el", "la", "los", "las", "de", "que", "y", "en", "un", "una", "para", "con",
    "son", "como", "se", "por", "del", "al",
}
_ENGLISH_MARKERS = {
    "the", "and", "is", "are", "of", "to", "in", "a", "for", "with", "that", "it",
    "this", "what", "people", "say", "means", "actually", "from",
}


def _content_terms(text: str) -> set[str]:
    words = re.findall(r"[a-záéíóúüñ]+", text.lower())
    return {
        _TERM_ALIASES.get(word, word)
        for word in words
        if word not in _STOPWORDS and len(word) > 2
    }


def _language_marker_count(text: str, markers: set[str]) -> int:
    return sum(word in markers for word in re.findall(r"[a-záéíóúüñ]+", text.lower()))


def _is_spanish(text: str) -> bool:
    if re.search(r"[¿¡áéíóúñ]", text.lower()):
        return True
    return _language_marker_count(text, _SPANISH_MARKERS) > _language_marker_count(text, _ENGLISH_MARKERS)


def _is_english(text: str) -> bool:
    return _language_marker_count(text, _ENGLISH_MARKERS) > _language_marker_count(text, _SPANISH_MARKERS)


def _spanish_evidence_abstention() -> str:
    return TRANSLATION_FAILURE_MESSAGE


def _local_grounded_fallback(question: str, context_parts: list[str]) -> str:
    evidence = _select_local_evidence(question, context_parts)
    if evidence is None:
        return (
            "No puedo responder con precisión: la evidencia disponible no coincide lo suficiente "
            "con la pregunta."
        )

    return (
        "Evidencia de los documentos académicos disponibles: "
        f"«{evidence}»"
    )


def _select_local_evidence(question: str, context_parts: list[str]) -> str | None:
    query_terms = _content_terms(question)
    sentences_by_context = [
        [
            sentence.strip()
            for sentence in re.split(r"(?<=[.!?])\s+|\n+", part)
            if sentence.strip()
        ]
        for part in context_parts
    ]
    sentences = [sentence for group in sentences_by_context for sentence in group]
    ranked = sorted(
        (
            (len(query_terms & _content_terms(sentence)), sentence)
            for sentence in sentences
        ),
        key=lambda item: item[0],
        reverse=True,
    )
    minimum_matches = max(1, math.ceil(len(query_terms) * _LOCAL_EVIDENCE_RATIO))
    if not ranked or not query_terms or ranked[0][0] < minimum_matches:
        return None

    related = [sentence for score, sentence in ranked if score and score >= ranked[0][0]][:2]
    if len(related) == 1:
        for group in sentences_by_context:
            if related[0] not in group:
                continue
            position = group.index(related[0])
            neighbor = position + 1 if position + 1 < len(group) else position - 1
            if neighbor >= 0:
                related.append(group[neighbor])
            break
    return "\n\n".join(related)


def _request_with_providers(
    prompt: str,
    provider: str,
    progress_callback: Callable[[str], None] | None = None,
    status_callback: Callable[[dict], None] | None = None,
    translation: bool = False,
) -> str | None:
    max_output_tokens = _get_max_output_tokens()
    provider_order = [provider] + [name for name in ("ollama", "mistral") if name != provider]

    for current_provider in provider_order:
        if current_provider not in {"ollama", "mistral"}:
            continue
        started = time.perf_counter()
        if progress_callback:
            progress_callback(f"Consultando {current_provider.capitalize()}...")
        if status_callback:
            status_callback({"module": current_provider, "status": "started"})

        try:
            if current_provider == "ollama":
                model = _get_ollama_translation_model() if translation else _get_ollama_model()
                response = requests.post(
                    f"{_get_ollama_base_url()}/api/chat",
                    json={
                        "model": model,
                        "messages": [{"role": "user", "content": prompt}],
                        "stream": False,
                        "options": {"num_predict": max_output_tokens},
                    },
                    timeout=(
                        _get_ollama_translation_timeout_ms()
                        if translation
                        else _get_ollama_timeout_ms()
                    ) / 1000,
                )
                response.raise_for_status()
                payload = response.json()
                message = payload.get("message", {}) if isinstance(payload, dict) else {}
                answer = message.get("content") if isinstance(message, dict) else None
            else:
                timeout_ms = _get_provider_timeout_ms()
                mistral_key = _read_env_value("MISTRAL_API_KEY")
                if not mistral_key:
                    if status_callback:
                        status_callback({
                            "module": current_provider,
                            "status": "unconfigured",
                            "error_type": "MissingApiKey",
                        })
                    continue
                if Mistral is None:
                    if status_callback:
                        status_callback({
                            "module": current_provider,
                            "status": "failed",
                            "error_type": "SdkUnavailable",
                        })
                    continue
                client = Mistral(api_key=mistral_key)
                response = client.chat.complete(
                    model="mistral-small-latest",
                    messages=[{"role": "user", "content": prompt}],
                    max_tokens=max_output_tokens,
                    retries=None,
                    timeout_ms=timeout_ms,
                )
                choices = getattr(response, "choices", None)
                answer = None
                if choices:
                    message = getattr(choices[0], "message", None)
                    answer = getattr(message, "content", None)

            if answer:
                latency = (time.perf_counter() - started) * 1000
                length = len(answer.split())
                logging.info(
                    "%s provider used: latency=%.2fms, length=%d",
                    current_provider.capitalize(),
                    latency,
                    length,
                )
                if status_callback:
                    status_callback({"module": current_provider, "status": "ok"})
                return str(answer).strip()
            if status_callback:
                status_callback({
                    "module": current_provider,
                    "status": "failed",
                    "error_type": "EmptyResponse",
                })
        except ValueError:
            raise
        except Exception as exc:
            latency = (time.perf_counter() - started) * 1000
            error_type, error_hint = _provider_error_details(current_provider, exc)
            logging.getLogger("DaikokuAgent").warning(
                "%s provider unavailable: error=%s latency=%.2fms",
                current_provider.capitalize(),
                error_type,
                latency,
            )
            if status_callback:
                status_callback({
                    "module": current_provider,
                    "status": "failed",
                    "error_type": error_type,
                    "error_hint": error_hint,
                })
            if progress_callback:
                progress_callback(
                    f"{current_provider.capitalize()} falló; intentando el siguiente respaldo..."
                )

    return None


def generate_answer(
    question: str,
    context: Iterable[str] | None = None,
    domain: str = "documentos_academicos_universitarios",
    case_study: str = "asistente académico para documentos universitarios",
    progress_callback: Callable[[str], None] | None = None,
    status_callback: Callable[[dict], None] | None = None,
) -> str:
    context_parts = [str(part) for part in (context or [])]
    context_text = " ".join(context_parts)
    if not context_text:
        return (
            f"No tengo evidencia suficiente en el dominio de {domain} para responder de forma fiable "
            f"la pregunta: {question}."
        )

    provider = get_llm_provider()
    local_answer = _local_grounded_fallback(question, context_parts)
    local_evidence = _select_local_evidence(question, context_parts)
    english_evidence_needs_translation = (
        _is_spanish(question)
        and local_evidence is not None
        and _is_english(local_evidence)
    )
    if provider == "local":
        if local_answer.startswith("No puedo responder con precisión:") or english_evidence_needs_translation:
            provider = "ollama"
        else:
            return local_answer

    if english_evidence_needs_translation:
        if progress_callback:
            progress_callback("Traduciendo al español el fragmento recuperado...")
        if status_callback:
            status_callback({"module": "translation", "status": "started"})
        translation_evidence = "\n\n".join(
            part.strip() for part in context_parts if part.strip()
        )
        translated = translate_to_spanish(
            translation_evidence or local_evidence or "",
            lambda prompt: _request_with_providers(
                prompt,
                provider,
                progress_callback=progress_callback,
                status_callback=status_callback,
                translation=True,
            ),
        )
        if translated and not _is_english(translated):
            if status_callback:
                status_callback({"module": "translation", "status": "ok"})
            return translated
        if status_callback:
            status_callback({
                "module": "translation",
                "status": "failed",
                "error_type": "OutputNotSpanish" if translated else "ProvidersUnavailable",
            })
        return _spanish_evidence_abstention()

    prompt = (
        "Responde en español, con base exclusivamente en la evidencia y con una explicación clara. "
        "Contesta la pregunta directamente. No presentes un concepto relacionado como si fuera una definición. "
        "Si la evidencia no responde directamente, indícalo y no inventes.\n\n"
        f"Pregunta: {question}\n\n"
        f"Evidencia recuperada:\n{context_text}\n\n"
        f"Dominio: {domain}\n"
        "Si la evidencia no es suficiente, dilo de forma honesta."
    )

    answer = (
        _request_with_providers(
            prompt,
            provider,
            progress_callback=progress_callback,
            status_callback=status_callback,
        )
        if provider in {"ollama", "mistral"}
        else None
    )
    return answer or local_answer


def generate_answer_with_citations(
    question: str,
    context: Iterable[str] | None = None,
    domain: str = "documentos_academicos_universitarios",
    case_study: str = "asistente académico para documentos universitarios",
    sources: Iterable[dict] | None = None,
) -> str:
    context_parts = [str(part) for part in (context or [])]
    source_items = list(sources or [])
    answer = generate_answer(
        question,
        context_parts,
        domain=domain,
        case_study=case_study,
    )

    if not context_parts:
        return answer

    citations = []
    for index, source in enumerate(source_items[:3], start=1):
        source_name = str(source.get("source") or source.get("title") or "fuente_local")
        chunk_id = source.get("chunk_id")
        suffix = f", chunk {chunk_id}" if chunk_id not in (None, "") else ""
        citations.append(f"[Fuente {index}] {source_name}{suffix}")

    if not citations:
        citations = [f"[Fuente {index}: fuente_local]" for index in range(1, min(3, len(context_parts)) + 1)]

    return f"{answer}\n\nCitas: " + " ".join(citations)


def format_source_citations(sources: Iterable[dict] | None) -> str:
    citations = []
    seen = set()
    for source in sources or []:
        metadata = source.get("metadata", source)
        if not isinstance(metadata, dict):
            continue
        title = str(metadata.get("title") or metadata.get("source") or "fuente")
        location = metadata.get("location") or {}
        location_parts = []
        if isinstance(location, dict):
            for key, label in (("page", "pág."), ("sheet", "hoja"), ("slide", "diap."), ("row", "fila")):
                if location.get(key) not in (None, ""):
                    location_parts.append(f"{label} {location[key]}")
            if location.get("row_start") is not None:
                end = location.get("row_end", location["row_start"])
                location_parts.append(f"filas {location['row_start']}-{end}")
        chunk_id = metadata.get("chunk_id")
        if chunk_id not in (None, ""):
            location_parts.append(f"fragmento {chunk_id}")
        url = str(metadata.get("url") or "").strip()
        details = ", ".join(location_parts)
        citation = f"[{title}{f', {details}' if details else ''}]"
        if url:
            citation += f" — {url}"
        if citation not in seen:
            seen.add(citation)
            citations.append(f"[{len(citations) + 1}] {citation}")
        if len(citations) == 5:
            break
    return "\n\nFuentes:\n" + "\n".join(citations) if citations else ""


def generate_answer_detailed(
    question: str,
    context: Iterable[str] | None = None,
    domain: str = "documentos_academicos_universitarios",
    case_study: str = "asistente académico para documentos universitarios",
) -> dict:
    started = time.perf_counter()
    context_parts = [str(part) for part in (context or [])]
    provider_before = get_llm_provider()
    answer = generate_answer(question, context_parts, domain=domain, case_study=case_study)
    elapsed_ms = (time.perf_counter() - started) * 1000.0

    prompt_chars = len(str(question)) + sum(len(item) for item in context_parts)
    response_chars = len(answer)
    cost_per_1k = _read_env_value("DAIKOKU_ESTIMATED_COST_PER_1K_USD")
    try:
        cost = (prompt_chars + response_chars) / 1000.0 * float(cost_per_1k or "0")
    except (TypeError, ValueError):
        cost = 0.0

    usage = {
        "prompt_tokens": None,
        "completion_tokens": None,
        "total_tokens": None,
        "usage_source": "not_exposed_by_fallback",
    }

    return {
        "provider_requested": provider_before,
        "provider_status": get_llm_provider_status(),
        "answer": answer,
        "latency_ms": round(elapsed_ms, 6),
        "prompt_chars": prompt_chars,
        "response_chars": response_chars,
        "estimated_cost_usd": round(cost, 8),
        "cost_configured": bool(cost_per_1k),
        "usage": usage,
    }
