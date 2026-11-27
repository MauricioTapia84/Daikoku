import json
import re
import subprocess
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

PATTERNS = {
    "google_api_key": re.compile(r"AIza[0-9A-Za-z_-]{20,}|AQ\.[A-Za-z0-9_-]{20,}"),
    "mistral_api_key": re.compile(r"mstrl_[A-Za-z0-9_-]{20,}"),
    "openai_api_key": re.compile(r"sk-[A-Za-z0-9_-]{20,}"),
    "generic_token_assignment": re.compile(r"(?i)(api[_-]?key|token|secret|password)\s*[:=]\s*[\"']?[A-Za-z0-9_.-]{16,}"),
}

SENSITIVE_NAMES = (".env", ".env.local", ".env.production", ".log", ".jsonl", ".db", ".sqlite3")


def run_command(args: list[str]) -> str:
    try:
        return subprocess.check_output(args, cwd=ROOT, stderr=subprocess.DEVNULL, text=True)
    except (subprocess.SubprocessError, FileNotFoundError, OSError):
        return ""


def git_tracked_files() -> list[str]:
    output = run_command(["git", "ls-files"])
    return [line.strip() for line in output.splitlines() if line.strip()]


def scan_text(text: str) -> dict[str, int]:
    return {name: len(pattern.findall(text)) for name, pattern in PATTERNS.items()}


def main() -> None:
    tracked = git_tracked_files()
    tracked_sensitive = [
        path for path in tracked
        if any(token in path.lower() for token in (".env", ".log", ".jsonl", ".db", ".sqlite3"))
    ]

    tracked_matches = {name: 0 for name in PATTERNS}
    tracked_files_scanned = 0
    for path_text in tracked:
        path = ROOT / path_text
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        tracked_files_scanned += 1
        matches = scan_text(text)
        for name, count in matches.items():
            tracked_matches[name] += count

    history_text = run_command([
        "git", "log", "-p", "--all", "--",
        ".env", ".env.*", "*.log", "*.jsonl", "*.db", "*.sqlite3",
    ])
    history_matches = scan_text(history_text)

    workspace_matches = {name: 0 for name in PATTERNS}
    workspace_sensitive_files = []
    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        if ".git" in path.parts or ".venv" in path.parts or "node_modules" in path.parts:
            continue
        if not any(token in path.name.lower() for token in SENSITIVE_NAMES):
            continue
        workspace_sensitive_files.append(str(path.relative_to(ROOT)))
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        matches = scan_text(text)
        for name, count in matches.items():
            workspace_matches[name] += count

    payload = {
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "git_status": run_command(["git", "status", "--porcelain"]) != "",
        "tracked_sensitive_files": tracked_sensitive,
        "tracked_sensitive_file_count": len(tracked_sensitive),
        "tracked_files_scanned": tracked_files_scanned,
        "tracked_matches": tracked_matches,
        "history_matches": history_matches,
        "workspace_sensitive_files": workspace_sensitive_files,
        "workspace_sensitive_file_count": len(workspace_sensitive_files),
        "workspace_matches": workspace_matches,
        "env_ignored_by_gitignore": ".env" in (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines(),
        "conclusion": {
            "tracked_secret_candidates": sum(tracked_matches.values()),
            "history_secret_candidates": sum(history_matches.values()),
            "workspace_secret_candidates": sum(workspace_matches.values()),
        },
        "rotation_required": True,
        "external_rotation_confirmed_by_user": True,
        "external_rotation_provider": "Google",
        "external_rotation_note": "Las claves antiguas fueron revocadas por el usuario; confirmar el estado operativo de las nuevas claves mediante una llamada controlada.",
        "limitations": [
            "La revocación y rotación deben confirmarse en el proveedor externo.",
            "Esta auditoría no reemplaza búsqueda manual de archivos binarios o historial completo.",
            "Los candidatos son patrones, no confirmación definitiva de claves activas.",
        ],
    }

    output_dir = ROOT / "docs" / "data" / "evidence"
    output_dir.mkdir(parents=True, exist_ok=True)
    output = output_dir / "secret_audit.json"
    output.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    print(json.dumps({
        "evidence": str(output.relative_to(ROOT)),
        "tracked_sensitive_file_count": payload["tracked_sensitive_file_count"],
        "tracked_secret_candidates": payload["conclusion"]["tracked_secret_candidates"],
        "history_secret_candidates": payload["conclusion"]["history_secret_candidates"],
        "workspace_secret_candidates": payload["conclusion"]["workspace_secret_candidates"],
        "env_ignored": payload["env_ignored_by_gitignore"],
        "rotation_required": payload["rotation_required"],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
