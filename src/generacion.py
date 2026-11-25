import logging
import os
import time
from collections.abc import Iterable
from pathlib import Path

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


def _get_gemini_client():
    api_key = _read_google_api_key()
    if not api_key or genai is None:
        return None

    try:
        if hasattr(genai, "Client"):
            return genai.Client(api_key=api_key)
        genai.configure(api_key=api_key)
        return genai.GenerativeModel("gemini-3.8-flash")
    except Exception:  # pragma: no cover - defensive fallback for missing configuration
        return None


def generate_answer(
    question: str,
    context: Iterable[str] | None = None,
    domain: str = "documentos_academicos_universitarios",
    case_study: str = "asistente académico para documentos universitarios",
) -> str:
    context_parts = [str(part) for part in (context or [])]
    context_text = " ".join(context_parts)
    if not context_text:
        return (
            f"No tengo evidencia suficiente en el dominio de {domain} para responder de forma fiable "
            f"la pregunta: {question}."
        )

    gemini_client = _get_gemini_client()
    provider = get_llm_provider()
    prompt = (
        "Responde en español, con base en la evidencia proporcionada y de manera breve y natural.\n\n"
        f"Pregunta: {question}\n\n"
        f"Evidencia:\n{context_text}\n\n"
        f"Dominio: {domain}\n"
        "Si la evidencia no es suficiente, dilo de forma honesta."
    )

    start_time = time.perf_counter()

    if provider == "mistral":
        mistral_key = _read_env_value("MISTRAL_API_KEY")
        if mistral_key and Mistral is not None:
            try:
                client = Mistral(api_key=mistral_key)
                response = client.chat.complete(
                    model="mistral-small-latest",
                    messages=[{"role": "user", "content": prompt}],
                )
                choices = getattr(response, "choices", None)
                if choices:
                    message = getattr(choices[0], "message", None)
                    answer = getattr(message, "content", None)
                    if answer:
                        latency = (time.perf_counter() - start_time) * 1000  # Convert to milliseconds
                        length = len(answer.split())
                        cost = length * 0.0001  # Suponiendo un costo de $0.0001 por token
                        logging.info(
                            "Mistral provider used: latency=%.2fms, length=%d, cost=%.4f",
                            latency,
                            length,
                            cost,
                        )
                        return str(answer).strip()
            except Exception as exc:
                logging.getLogger("DaikokuAgent").warning("Mistral provider unavailable: %s", type(exc).__name__)
                pass

    if provider in {"gemini", "mistral"} and gemini_client is not None:
        try:
            if hasattr(gemini_client, "models"):
                response = gemini_client.models.generate_content(
                    model="gemini-3.8-flash",
                    contents=prompt,
                )
            else:
                response = gemini_client.generate_content(prompt)
            answer = getattr(response, "text", None)
            if answer:
                latency = (time.perf_counter() - start_time) * 1000  # Convert to milliseconds
                length = len(answer.split())
                cost = length * 0.0001  # Suponiendo un costo de $0.0001 por token
                logging.info(
                    "Gemini provider used: latency=%.2fms, length=%d, cost=%.4f",
                    latency,
                    length,
                    cost,
                )
                return str(answer).strip()
        except Exception as exc:
            logging.getLogger("DaikokuAgent").warning("Gemini provider unavailable: %s", type(exc).__name__)
            pass

    condensed = " ".join(context_text.split())[:90]
    return (
        f"Según la evidencia de {domain}, {question} se explica como: {condensed}. "
        "Es una respuesta breve basada en documentos académicos."
    )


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
