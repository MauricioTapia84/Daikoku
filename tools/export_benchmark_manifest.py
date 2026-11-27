import hashlib
import json
import platform
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE_DIR = ROOT / "docs" / "data" / "evidence"
sys.path.insert(0, str(ROOT))


def git_value(*args: str) -> str:
    try:
        return subprocess.check_output(["git", *args], cwd=ROOT, stderr=subprocess.DEVNULL, text=True).strip()
    except Exception:
        return "unknown"


def sha256(path: Path) -> str:
    if not path.exists():
        return ""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    try:
        import faiss
        faiss_version = getattr(faiss, "__version__", "installed")
    except Exception:
        faiss_version = "not_available"

    requirements = (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines()
    evidence_hashes = {
        path.name: sha256(path)
        for path in sorted(EVIDENCE_DIR.glob("phase*.*"))
        if path.is_file()
    }

    manifest = {
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "code": {
            "commit": git_value("rev-parse", "HEAD"),
            "branch": git_value("rev-parse", "--abbrev-ref", "HEAD"),
            "dirty": bool(git_value("status", "--porcelain")),
        },
        "runtime": {
            "python": platform.python_version(),
            "implementation": platform.python_implementation(),
            "platform": platform.platform(),
        },
        "dependencies": {
            "requirements_file": "requirements.txt",
            "declared_packages": [line.strip() for line in requirements if line.strip() and not line.startswith("#")],
            "faiss": faiss_version,
        },
        "configuration": {
            "llm_provider_variable": "DAIKOKU_LLM_PROVIDER",
            "provider_selection": "ollama/mistral/local",
            "secrets_included": False,
            "session_ttl_days": "DAIKOKU_SESSION_TTL_DAYS",
        },
        "vector_backends": ["faiss", "chroma", "in_memory"],
        "evidence_sha256": evidence_hashes,
        "limitations": [
            "Las métricas del corpus fijo no sustituyen evaluación humana.",
            "Las respuestas externas dependen de disponibilidad y cuotas de proveedores.",
            "La comparación local requiere Ollama activo; el respaldo Mistral depende de cuota API.",
        ],
    }

    output = EVIDENCE_DIR / "benchmark_manifest.json"
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"manifest": str(output.relative_to(ROOT)), "commit": manifest["code"]["commit"], "secrets_included": False}, indent=2))


if __name__ == "__main__":
    main()
