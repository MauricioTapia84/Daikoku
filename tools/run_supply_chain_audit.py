import hashlib
import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def sha256(path: Path) -> str:
    if not path.exists():
        return ""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def git_status() -> str:
    try:
        return subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT, stderr=subprocess.DEVNULL, text=True).strip()
    except (subprocess.SubprocessError, FileNotFoundError, OSError):
        return "unknown"


def main() -> None:
    requirements = ROOT / "requirements.txt"
    declared = [
        line.strip()
        for line in requirements.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]

    artifacts = {}
    for name in (
        "Dockerfile", "docker-compose.yml", "api.py", "main.py", "mcp_server.py",
        "src/agente.py", "src/memory_store.py", "src/security.py", "src/resilience.py",
    ):
        path = ROOT / name
        artifacts[name] = {"exists": path.exists(), "sha256": sha256(path)}

    payload = {
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "format": "Daikoku SBOM-lite",
        "requirements_sha256": sha256(requirements),
        "declared_dependencies": declared,
        "artifacts": artifacts,
        "git_dirty": bool(git_status()),
        "git_status_present": git_status() != "unknown",
        "limitations": [
            "No consulta CVE online ni firma de artefactos.",
            "Verificar procedencia con pip audit/SBOM de generación antes de producción.",
        ],
    }

    output = ROOT / "docs" / "data" / "evidence" / "supply_chain_audit.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    print(json.dumps({
        "evidence": str(output.relative_to(ROOT)),
        "dependencies": len(declared),
        "git_dirty": payload["git_dirty"],
        "limitations": payload["limitations"],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
