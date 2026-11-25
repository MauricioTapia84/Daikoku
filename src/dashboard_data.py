import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
EVIDENCE_DIR = ROOT / "docs" / "evidence"


def load_json(filename: str) -> dict:
    path = EVIDENCE_DIR / filename
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}


def load_dashboard_data() -> dict:
    phase1 = load_json("phase1_baseline.json")
    phase2 = load_json("phase2_metrics.json")
    phase3 = load_json("phase3_generation.json")
    phase4 = load_json("phase4_performance.json")
    phase5 = load_json("phase5_telemetry.json")
    phase7 = load_json("phase7_anomalies.json")

    return {
        "baseline": phase1,
        "quality": phase2,
        "generation": phase3,
        "performance": phase4,
        "telemetry": phase5,
        "anomalies": phase7,
        "retrieval": {
            "phase1": phase1,
            "phase2": phase2,
        },
    }
