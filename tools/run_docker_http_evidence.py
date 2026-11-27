import json
import subprocess
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def docker_status() -> list[dict]:
    try:
        output = subprocess.check_output(
            ["docker", "compose", "ps", "--format", "json"],
            cwd=ROOT,
            stderr=subprocess.DEVNULL,
            text=True,
        )
        records = []
        for line in output.splitlines():
            if not line.strip():
                continue
            try:
                record = json.loads(line)
                records.append({
                    "service": record.get("Service"),
                    "state": record.get("State"),
                    "health": record.get("Health"),
                    "ports": record.get("Ports"),
                })
            except json.JSONDecodeError:
                continue
        return records
    except (subprocess.SubprocessError, FileNotFoundError, OSError):
        return []


def main() -> None:
    endpoints = {
        "gradio": "http://127.0.0.1:7860/",
        "api_health": "http://127.0.0.1:8000/health",
        "streamlit_health": "http://127.0.0.1:8501/_stcore/health",
        "web_dashboard": "http://127.0.0.1:8080/",
    }
    http = {}
    for name, url in endpoints.items():
        try:
            with urllib.request.urlopen(url, timeout=10) as response:
                http[name] = {"status": response.status, "url": url}
        except Exception as exc:
            http[name] = {"status": "unreachable", "url": url, "error": type(exc).__name__}

    payload = {
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "docker_status": docker_status(),
        "http": http,
        "all_four_http_verified": all(
            item["status"] == 200
            for item in http.values()
        ),
    }

    output_dir = ROOT / "docs" / "data" / "evidence" / "captures"
    output_dir.mkdir(parents=True, exist_ok=True)
    output = output_dir / "docker_http_evidence.json"
    output.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "evidence": str(output.relative_to(ROOT)),
        "all_four_http_verified": payload["all_four_http_verified"],
        "docker_status_count": len(payload["docker_status"]),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
