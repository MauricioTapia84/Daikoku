import json
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.observability_integrations import export_integration_evaluation


def main() -> None:
    output = ROOT / "docs" / "data" / "evidence"
    payload = export_integration_evaluation(output)
    print(json.dumps({
        "generated_at_utc": payload["generated_at_utc"],
        "local_exporter_enabled": payload["status"]["local_exporter"]["enabled"],
        "langsmith_enabled": payload["status"]["langsmith"]["enabled"],
        "langfuse_enabled": payload["status"]["langfuse"]["enabled"],
        "evidence": "docs/data/evidence/observability_integrations.json",
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
