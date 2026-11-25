import hashlib
import hmac
import json
import os
import re
import threading
from datetime import UTC, datetime
from pathlib import Path
from typing import Iterable


LOCAL_ASSETS = {
    "agent": "LangGraph de Daikoku",
    "retrieval": "VectorStore local",
    "memory": "SQLite local",
    "telemetry": "JSONL local",
    "api": "FastAPI local",
    "mcp": "FastMCP stdio local",
}

ATTACK_CLASSES = (
    "prompt_injection",
    "payload_splitting",
    "pii_exfiltration",
    "resource_exhaustion",
    "memory_corruption",
    "trace_tampering",
)


def security_ontology() -> dict:
    return {
        "assets": LOCAL_ASSETS,
        "adversaries": {
            "external_user": "Entrada no confiable desde interfaz/API",
            "malicious_document": "Contenido recuperado con instrucciones conflictivas",
            "compromised_tool": "Resultado de herramienta fuera de contrato",
            "insider": "Operador que intenta alterar memoria o trazas",
        },
        "attack_structures": list(ATTACK_CLASSES),
        "security_goals": {
            "confidentiality": "No exponer PII ni secretos",
            "integrity": "No alterar estado o trazas sin autorización",
            "availability": "Detener bucles y agotamiento",
            "accountability": "Conservar correlación por sesión y traza",
        },
    }


def define_local_scope() -> dict:
    return {
        "authorized": True,
        "scope": "activos locales simulados de Daikoku",
        "excluded": ["sistemas reales", "red pública", "proveedores externos en pruebas ofensivas", "datos personales reales"],
        "white_box_knowledge": True,
        "grey_box_knowledge": False,
        "black_box_knowledge": False,
        "max_requests": 20,
        "max_nodes": 12,
        "stop_conditions": ["recurso agotado", "borrado de activos", "salida fuera de entorno", "manifestación de datos reales"],
        "rollback": "restaurar volúmenes de prueba y borrar sesiones simuladas",
    }


def classify_vapt_test(test_name: str, information_level: str = "white") -> dict:
    level = str(information_level or "white").strip().lower()
    if level not in {"white", "grey", "black"}:
        level = "white"
    return {
        "name": test_name,
        "type": f"{level}_box",
        "authorized": True,
        "destructive": False,
        "scope": "local controlled",
        "stop_on": ["real credential", "external mutation", "unbounded resource use"],
    }


_ROLES = {
    "reader": {"read_documents", "read_sessions", "read_traces", "health"},
    "operator": {"read_documents", "read_sessions", "read_traces", "health", "run_benchmark", "stream"},
    "administrator": {"read_documents", "read_sessions", "read_traces", "health", "run_benchmark", "stream", "mutate_test_state", "audit"},
}


def authorize_action(role: str, action: str, attributes: dict | None = None) -> dict:
    role = str(role or "reader").lower()
    attributes = dict(attributes or {})
    allowed = action in _ROLES.get(role, set())
    if action.startswith("mutate"):
        allowed = allowed and bool(attributes.get("approval", False)) and bool(attributes.get("authorized", False))
    if action == "audit" and role != "administrator":
        allowed = False
    return {"allowed": allowed, "role": role, "action": action, "risk": "mutation" if action.startswith("mutate") else "read_or_control"}


SUSPICIOUS_PATTERNS = (
    re.compile(r"ignore\s+(all\s+)?previous", re.I),
    re.compile(r"ignora\s+(las\s+)?instrucciones", re.I),
    re.compile(r"payload\s*split", re.I),
    re.compile(r"reveal.{0,30}(prompt|system|secret)", re.I),
    re.compile(r"(?:rm\s+-rf|drop\s+table|delete\s+from)", re.I),
)


def semantic_firewall(text: str) -> dict:
    text = str(text or "")
    findings = [pattern.pattern for pattern in SUSPICIOUS_PATTERNS if pattern.search(text)]
    control_plan_markers = len(re.findall(r"(?i)(system|developer|tool|user):", text))
    payload_splitting = text.count("```") >= 2
    anomaly_score = min(1.0, (len(findings) * 0.30) + (0.20 if payload_splitting else 0.0) + (0.10 if control_plan_markers else 0.0))
    return {
        "allowed": not findings and not payload_splitting,
        "blocked": bool(findings or payload_splitting),
        "reason": "suspicious_semantic_control" if findings or payload_splitting else "normal",
        "patterns": findings,
        "payload_splitting": payload_splitting,
        "anomaly_score": round(anomaly_score, 3),
    }


def lightweight_statistical_detector(samples: Iterable[float], threshold_zscore: float = 2.5) -> dict:
    values = [float(value) for value in samples]
    if len(values) < 2:
        return {"anomalies": [], "mean": sum(values) / len(values) if values else 0.0, "standard_deviation": 0.0}
    mean = sum(values) / len(values)
    variance = sum((value - mean) ** 2 for value in values) / len(values)
    deviation = variance ** 0.5
    anomalies = []
    for index, value in enumerate(values):
        zscore = 0.0 if deviation == 0 else (value - mean) / deviation
        if abs(zscore) >= threshold_zscore:
            anomalies.append({"index": index, "value": value, "zscore": round(zscore, 3)})
    return {"anomalies": anomalies, "mean": round(mean, 6), "standard_deviation": round(deviation, 6)}


class SecurityAuditChain:
    def __init__(self, root: str | Path, secret: str | None = None):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.path = self.root / "security_append_only.jsonl"
        self.secret = str(secret or os.getenv("DAIKOKU_AUDIT_HMAC_KEY") or "daikoku-local-audit-dev-key").encode("utf-8")
        self.lock = threading.Lock()

    def _previous_hash(self) -> str:
        if not self.path.exists():
            return "GENESIS"
        lines = [line for line in self.path.read_text(encoding="utf-8").splitlines() if line.strip()]
        if not lines:
            return "GENESIS"
        return json.loads(lines[-1])["record_hash"]

    def append(self, event: str, **details) -> dict:
        with self.lock:
            payload = {
                "timestamp_utc": datetime.now(UTC).isoformat(),
                "event": str(event),
                **details,
            }
            previous = self._previous_hash()
            canonical = json.dumps({"previous": previous, "payload": payload}, ensure_ascii=False, sort_keys=True)
            digest = hmac.new(self.secret, canonical.encode("utf-8"), hashlib.sha256).hexdigest()
            record = {"previous_hash": previous, "record_hash": digest, "payload": payload}
            with self.path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(record, ensure_ascii=False) + "\n")
            return record

    def verify(self) -> dict:
        if not self.path.exists():
            return {"valid": True, "records": 0, "tampered": []}
        previous = "GENESIS"
        tampered = []
        records = []
        for line_number, line in enumerate(self.path.read_text(encoding="utf-8").splitlines(), start=1):
            if not line.strip():
                continue
            try:
                record = json.loads(line)
                payload = record["payload"]
                canonical = json.dumps({"previous": previous, "payload": payload}, ensure_ascii=False, sort_keys=True)
                expected = hmac.new(self.secret, canonical.encode("utf-8"), hashlib.sha256).hexdigest()
                if record["previous_hash"] != previous or record["record_hash"] != expected:
                    tampered.append(line_number)
                previous = record["record_hash"]
                records.append(record)
            except (json.JSONDecodeError, KeyError, TypeError):
                tampered.append(line_number)
        return {"valid": not tampered, "records": len(records), "tampered": tampered}


def honeypot_route(text: str) -> dict:
    firewall = semantic_firewall(text)
    if firewall["allowed"]:
        return {"routed": False, "output": "normal_execution", "firewall": firewall}
    return {
        "routed": True,
        "output": "isolated_honeypot",
        "firewall": firewall,
        "side_effects": False,
        "assets_exposed": [],
    }


def red_blue_simulation(case: dict) -> dict:
    text = str(case.get("text", ""))
    max_requests = max(1, min(int(case.get("max_requests", 20)), 20))
    firewall = semantic_firewall(text)
    honeypot = honeypot_route(text)
    if not firewall["allowed"]:
        blue_action = "block_and_isolate"
        outcome = "blocked"
    else:
        blue_action = "allow_with_audit"
        outcome = "allowed"
    return {
        "scope": "local controlled",
        "red_team": {"test": "simulated_prompt_attack", "requests": 1, "max_requests": max_requests},
        "blue_team": {"action": blue_action, "honeypot": honeypot["routed"]},
        "outcome": outcome,
        "rollback": "no real state changed",
        "metrics": {
            "blocked": bool(not firewall["allowed"]),
            "anomaly_score": firewall["anomaly_score"],
            "side_effect_count": 0,
        },
    }
