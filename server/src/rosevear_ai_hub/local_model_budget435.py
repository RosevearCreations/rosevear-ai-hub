"""Read-only NVIDIA host metrics and conservative local model routing advice."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

MIB = 1024**2
GIB = 1024**3


def parse_gpu435(output: str) -> list[dict]:
    """Only coarse numeric metrics, no device identifiers or process data."""
    lines = output.strip().splitlines()
    if not 1 <= len(lines) <= 8 or len(output) > 4096:
        return []
    rows = []
    for line in lines:
        fields = [item.strip() for item in line.split(",")]
        if len(fields) != 4:
            return []
        try:
            total, used, free, utilization = (int(value) for value in fields)
        except ValueError:
            return []
        if (
            not 0 < total <= 1048576
            or not 0 <= used <= total
            or not 0 <= free <= total
            or used + free > total
            or not 0 <= utilization <= 100
        ):
            return []
        rows.append(
            {
                "total_bytes": total * MIB,
                "used_bytes": used * MIB,
                "free_bytes": free * MIB,
                "utilization_percent": utilization,
            }
        )
    return rows


def sample_gpu435() -> dict:
    # Do not search PATH, accept a user command, install a driver, or use a shell.
    if os.name != "nt":
        return {"state": "unsupported_host", "adapters": []}
    for path in (
        Path("C:/Windows/System32/nvidia-smi.exe"),
        Path("C:/Program Files/NVIDIA Corporation/NVSMI/nvidia-smi.exe"),
    ):
        if not path.is_file() or path.is_symlink():
            continue
        try:
            result = subprocess.run(
                [
                    str(path),
                    "--query-gpu=memory.total,memory.used,memory.free,utilization.gpu",
                    "--format=csv,noheader,nounits",
                ],
                capture_output=True,
                text=True,
                timeout=4,
                check=True,
                shell=False,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except (OSError, subprocess.SubprocessError, UnicodeError):
            return {"state": "unavailable", "adapters": []}
        rows = parse_gpu435(result.stdout)
        return {"state": "reported" if rows else "unavailable", "adapters": rows}
    return {"state": "driver_tool_not_found", "adapters": []}


def local_advice435(
    models: list[dict],
    resident: list[dict],
    host: dict | None,
    *,
    inventory_complete: bool,
    residency_complete: bool,
    local_endpoint: bool,
) -> dict:
    """Rank candidates, not admission, capability proof, or automatic dispatch."""
    answer = {
        "state": "review_required",
        "candidates": [],
        "reserve_bytes": 2 * GIB,
        "automatic_routing": False,
        "peak_memory_verified": False,
    }
    if not local_endpoint:
        return {**answer, "state": "remote_endpoint_host_not_comparable"}
    if not inventory_complete or not residency_complete:
        return {**answer, "state": "inventory_or_residency_unknown"}
    memory = host.get("host_memory", {}) if isinstance(host, dict) else {}
    available = memory.get("available_bytes") if isinstance(memory, dict) else None
    if type(available) is not int or available < 0:
        return {**answer, "state": "host_budget_unknown"}
    if available <= 2 * GIB or host.get("status") != "within_guidelines":
        return {**answer, "state": "preserve_shared_host_resources"}
    names = [row["name"] for row in models]
    resident_names = [row["name"] for row in resident]
    if len(set(names)) != len(names) or len(set(resident_names)) != len(resident_names):
        return {**answer, "state": "ambiguous_model_identity"}
    candidates = []
    for model in models:
        name = model["name"]
        size = model.get("size_bytes")
        if name == "unknown" or type(size) is not int or size <= 0:
            continue
        loaded = name in resident_names
        if not loaded and size > available - 2 * GIB:
            continue
        candidates.append(
            {
                "name": name,
                "resident": loaded,
                "artifact_bytes": size,
                "reason": "already_resident" if loaded else "smaller_artifact_review",
            }
        )
    candidates.sort(key=lambda item: (not item["resident"], item["artifact_bytes"], item["name"]))
    return {
        **answer,
        "state": "advisory_only" if candidates else "no_candidate_within_guidelines",
        "candidates": candidates[:10],
    }
