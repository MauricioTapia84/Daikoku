import json
import os
from datetime import UTC, datetime
from pathlib import Path


def observability_integration_status(root: str | Path) -> dict:
    langsmith_enabled = bool(os.getenv("LANGCHAIN_API_KEY") and os.getenv("LANGCHAIN_TRACING_V2", "").lower() in {"1", "true", "yes"})
    langfuse_enabled = bool(os.getenv("LANGFUSE_PUBLIC_KEY") and os.getenv("LANGFUSE_SECRET_KEY") and os.getenv("LANGFUSE_HOST"))

    return {
        "local_exporter": {
            "enabled": os.getenv("DAIKOKU_LOCAL_OTEL", "false").lower() in {"1", "true", "yes"},
            "transport": "jsonl",
        },
        "langsmith": {
            "enabled": langsmith_enabled,
            "package_required": "langsmith",
            "benefit": "trazas y metadatos de LangChain/LangGraph",
            "dependency_external": True,
        },
        "langfuse": {
            "enabled": langfuse_enabled,
            "package_required": "langfuse",
            "benefit": "trazas, prompts y observabilidad LLM",
            "dependency_external": True,
        },
    }


def export_integration_evaluation(root: str | Path) -> dict:
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    status = observability_integration_status(root)

    recommendations = {
        "langsmith": "Activar solo si el proyecto migra a trazas LangChain/LangGraph administradas y el beneficio supera la dependencia.",
        "langfuse": "Evaluar si se necesita dashboard multiusuario, costos y retención centralizada fuera del entorno local.",
        "local": "Mantener como alternativa gratuita y offline; exportar spans JSONL sin enviar datos externos.",
    }

    payload = {
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "status": status,
        "recommendations": recommendations,
        "secrets_exposed": False,
    }
    output = root / "observability_integrations.json"
    output.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return payload
