import logging
import math
import os
import re
import time
from collections.abc import Callable, Iterable
from pathlib import Path

from .traduccion import translate_to_spanish

try:
    from google import genai
except ImportError:  # pragma: no cover - fallback to legacy SDK if present
    genai = None

if genai is None:
    try:
        import google.generativeai as genai
    except ImportError:  # pragma: no cover - dependency not installed
        genai = None

try:
    from mistralai.client import Mistral
except ImportError:  # pragma: no cover - optional provider dependency
    Mistral = None

_GEMINI_MODEL = "gemini-2.5-flash"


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
    provider = (_read_env_value("DAIKOKU_LLM_PROVIDER") or "gemini").strip().lower()
    if provider not in {"gemini", "mistral", "local"}:
        return "gemini"
    return provider


def get_llm_provider_status() -> dict:
    provider = get_llm_provider()
    return {
        "provider": provider,
        "mistral_configured": bool(_read_env_value("MISTRAL_API_KEY")),
        "gemini_configured": bool(_read_env_value("GOOGLE_API_KEY")),
        "mistral_sdk_available": Mistral is not None,
        "gemini_sdk_available": genai is not None,
    }


def _read_google_api_key() -> str | None:
    api_key = os.getenv("GOOGLE_API_KEY")
    if api_key and api_key.strip():
        return api_key.strip()

    env_path = Path(__file__).resolve().parents[1] / ".env"
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or "=" not in stripped:
                continue
            key, value = stripped.split("=", 1)
            if key.strip() == "GOOGLE_API_KEY":
                candidate = value.strip().strip("\"'")
                if candidate:
                    return candidate
    return None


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


def _provider_error_details(provider: str, exc: Exception) -> tuple[str, str]:
    response = getattr(exc, "response", None)
    status_code = getattr(exc, "status_code", None) or getattr(response, "status_code", None)
    error_types = {
        401: "AuthenticationFailed",
        402: "PaymentRequired",
        403: "PermissionDenied",
        429: "RateLimited",
    }
    if status_code in error_types:
        error_type = error_types[status_code]
    elif status_code and status_code >= 500:
        error_type = "ProviderUnavailable"
    else:
        error_type = type(exc).__name__

    hints = {
        ("gemini", "AuthenticationFailed"): "verifica la clave de Google AI Studio",
        ("gemini", "PermissionDenied"): "habilita facturación y acceso a Gemini para el proyecto",
        ("mistral", "AuthenticationFailed"): "verifica la clave y la organización de Mistral",
        ("mistral", "PaymentRequired"): "habilita una suscripción o presupuesto de API en Mistral",
        ("mistral", "PermissionDenied"): "verifica los permisos de la organización en Mistral",
    }
    return error_type, hints.get((provider, error_type), "")


_STOPWORDS = {
    "que", "qué", "son", "es", "las", "los", "una", "uno", "unos", "unas", "de",
    "del", "la", "el", "en", "por", "para", "con", "como", "sobre", "explica",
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
        "El modo local no sintetiza texto; para evitar inventar, estos son los fragmentos que coinciden "
        f"con la consulta: «{evidence}»"
    )


def _select_local_evidence(question: str, context_parts: list[str]) -> str | None:
    query_terms = _content_terms(question)
    sentences = [
        sentence.strip()
        for part in context_parts
        for sentence in re.split(r"(?<=[.!?])\s+|\n+", part)
        if sentence.strip()
    ]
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
    return " ".join(related)


def _get_gemini_client(timeout_ms: int):
    api_key = _read_google_api_key()
    if not api_key or genai is None:
        return None

    try:
        if hasattr(genai, "Client"):
            return genai.Client(
                api_key=api_key,
                http_options={
                    "timeout": timeout_ms,
                    "retry_options": {"attempts": 1},
                },
            )
        genai.configure(api_key=api_key)
        return genai.GenerativeModel(_GEMINI_MODEL)
    except Exception:  # pragma: no cover - defensive fallback for missing configuration
        return None


def _request_with_providers(
    prompt: str,
    provider: str,
    progress_callback: Callable[[str], None] | None = None,
    status_callback: Callable[[dict], None] | None = None,
) -> str | None:
    timeout_ms = _get_provider_timeout_ms()
    max_output_tokens = _get_max_output_tokens()
    provider_order = [provider] + [name for name in ("gemini", "mistral") if name != provider]

    for current_provider in provider_order:
        if current_provider not in {"gemini", "mistral"}:
            continue
        started = time.perf_counter()
        if progress_callback:
            progress_callback(f"Consultando {current_provider.capitalize()}...")
        if status_callback:
            status_callback({"module": current_provider, "status": "started"})

        try:
            if current_provider == "mistral":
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
                if choices:
                    message = getattr(choices[0], "message", None)
                    answer = getattr(message, "content", None)
                    if answer:
                        latency = (time.perf_counter() - started) * 1000
                        length = len(answer.split())
                        cost = length * 0.0001
                        logging.info(
                            "Mistral provider used: latency=%.2fms, length=%d, cost=%.4f",
                            latency,
                            length,
                            cost,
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
                continue

            if not _read_google_api_key():
                if status_callback:
                    status_callback({
                        "module": current_provider,
                        "status": "unconfigured",
                        "error_type": "MissingApiKey",
                    })
                continue
            if genai is None:
                if status_callback:
                    status_callback({
                        "module": current_provider,
                        "status": "failed",
                        "error_type": "SdkUnavailable",
                    })
                continue
            gemini_client = _get_gemini_client(timeout_ms)
            if gemini_client is None:
                if status_callback:
                    status_callback({
                        "module": current_provider,
                        "status": "failed",
                        "error_type": "ClientUnavailable",
                    })
                continue
            if hasattr(gemini_client, "models"):
                response = gemini_client.models.generate_content(
                    model=_GEMINI_MODEL,
                    contents=prompt,
                    config={"max_output_tokens": max_output_tokens},
                )
            else:
                response = gemini_client.generate_content(
                    prompt,
                    generation_config={"max_output_tokens": max_output_tokens},
                    request_options={"timeout": timeout_ms // 1000},
                )
            answer = getattr(response, "text", None)
            if answer:
                latency = (time.perf_counter() - started) * 1000
                length = len(answer.split())
                cost = length * 0.0001
                logging.info(
                    "Gemini provider used: latency=%.2fms, length=%d, cost=%.4f",
                    latency,
                    length,
                    cost,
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
            if _read_google_api_key():
                provider = "gemini"
            elif _read_env_value("MISTRAL_API_KEY"):
                provider = "mistral"
            else:
                if english_evidence_needs_translation and status_callback:
                    status_callback({
                        "module": "translation",
                        "status": "failed",
                        "error_type": "NoProviderConfigured",
                    })
                return _spanish_evidence_abstention() if english_evidence_needs_translation else local_answer
        else:
            return local_answer

    if english_evidence_needs_translation:
        if progress_callback:
            progress_callback("Traduciendo al español el fragmento recuperado...")
        if status_callback:
            status_callback({"module": "translation", "status": "started"})
        translated = translate_to_spanish(
            local_evidence or "",
            lambda prompt: _request_with_providers(
                prompt,
                provider,
                progress_callback=progress_callback,
                status_callback=status_callback,
            ),
        )
        if translated and not _is_english(translated):
            if status_callback:
                status_callback({"module": "translation", "status": "ok"})
            return f"Traducción fiel al español de la evidencia recuperada: «{translated}»"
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
        if provider in {"gemini", "mistral"}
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
