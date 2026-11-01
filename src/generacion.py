import os
from pathlib import Path
from typing import Iterable

try:
    from google import genai
except ImportError:  # pragma: no cover - fallback to legacy SDK if present
    genai = None

if genai is None:
    try:
        import google.generativeai as genai
    except ImportError:  # pragma: no cover - dependency not installed
        genai = None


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
    if gemini_client is not None:
        prompt = (
            "Responde en español, con base en la evidencia proporcionada y de manera breve y natural.\n\n"
            f"Pregunta: {question}\n\n"
            f"Evidencia:\n{context_text}\n\n"
            f"Dominio: {domain}\n"
            "Si la evidencia no es suficiente, dilo de forma honesta."
        )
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
                return str(answer).strip()
        except Exception:
            pass

    condensed = " ".join(context_text.split())[:90]
    return (
        f"Según la evidencia de {domain}, {question} se explica como: {condensed}. "
        "Es una respuesta breve basada en documentos académicos."
    )
