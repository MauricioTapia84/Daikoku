import os
import subprocess
import statistics
import time
from contextlib import contextmanager
from datetime import UTC, datetime

try:
    import psutil
except Exception:
    psutil = None


def summarize_latency(samples_ms):
    values = [float(value) for value in samples_ms if float(value) >= 0]
    if not values:
        return {
            "count": 0,
            "mean_ms": 0.0,
            "median_ms": 0.0,
            "p95_ms": 0.0,
            "min_ms": 0.0,
            "max_ms": 0.0,
        }

    ordered = sorted(values)
    p95_index = max(0, int(0.95 * len(ordered)) - 1)
    return {
        "count": len(values),
        "mean_ms": round(statistics.fmean(values), 6),
        "median_ms": round(statistics.median(values), 6),
        "p95_ms": round(ordered[p95_index], 6),
        "min_ms": round(ordered[0], 6),
        "max_ms": round(ordered[-1], 6),
    }


def snapshot_process_resources():
    pid = os.getpid()
    if psutil is not None:
        try:
            process = psutil.Process(pid)
            with process.oneshot():
                rss_mb = process.memory_info().rss / (1024 * 1024)
                cpu_percent = process.cpu_percent(interval=None)
                threads = process.num_threads()
            return {
                "timestamp_utc": datetime.now(UTC).isoformat(),
                "pid": pid,
                "rss_mb": round(rss_mb, 6),
                "cpu_percent": round(cpu_percent, 6),
                "threads": threads,
            }
        except Exception:
            pass

    return {
        "timestamp_utc": datetime.now(UTC).isoformat(),
        "pid": pid,
        "rss_mb": 0.0,
        "cpu_percent": 0.0,
        "threads": 1,
    }


def throughput_per_second(completed: int, elapsed_seconds: float) -> float:
    if elapsed_seconds <= 0:
        return 0.0
    return round(completed / elapsed_seconds, 6)


@contextmanager
def measured_latency():
    started = time.perf_counter()
    result = {"latency_ms": 0.0}
    try:
        yield result
    finally:
        result["latency_ms"] = round((time.perf_counter() - started) * 1000.0, 6)


def snapshot_gpu_resources() -> dict:
    try:
        result = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.used,memory.total,utilization.gpu", "--format=csv,noheader,nounits"],
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
        if result.returncode == 0 and result.stdout.strip():
            devices = []
            for line in result.stdout.strip().splitlines():
                parts = [part.strip() for part in line.split(",")]
                if len(parts) >= 4:
                    devices.append({
                        "name": parts[0],
                        "memory_used_mb": float(parts[1]),
                        "memory_total_mb": float(parts[2]),
                        "utilization_percent": float(parts[3]),
                    })
            return {"enabled": True, "source": "nvidia-smi", "devices": devices}
    except (FileNotFoundError, subprocess.SubprocessError, OSError, ValueError):
        pass

    try:
        import torch
        if torch.cuda.is_available():
            devices = []
            for index in range(torch.cuda.device_count()):
                props = torch.cuda.get_device_properties(index)
                devices.append({
                    "name": props.name,
                    "memory_used_mb": round(torch.cuda.memory_allocated(index) / (1024 * 1024), 6),
                    "memory_total_mb": round(props.total_memory / (1024 * 1024), 6),
                    "utilization_percent": None,
                })
            return {"enabled": True, "source": "torch", "devices": devices}
    except (ImportError, RuntimeError, OSError):
        pass

    return {"enabled": False, "source": "none", "devices": []}
