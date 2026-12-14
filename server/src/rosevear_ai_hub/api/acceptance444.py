"""Build 444: bounded owner-only acceptance readback, not a release authority."""

import os
import platform
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, Response

from rosevear_ai_hub.api.backup_inventory import collect_backup_inventory
from rosevear_ai_hub.api.server_shell365 import local_statistics365
from rosevear_ai_hub.auth import require_roles
from rosevear_ai_hub.models import User
from rosevear_ai_hub.release_identity389 import LOADED_SHA389
from rosevear_ai_hub.seven_app_stats365 import APPS

router = APIRouter(prefix="/api/v1/system/acceptance444", tags=["acceptance444"])
Owner444 = Annotated[User, Depends(require_roles("owner"))]


def summarize444(stats: dict, backup: dict, loaded_sha: str | None) -> dict:
    # Fixed denominator; a missing or duplicated source never disappears from it.
    rows = stats.get("apps", [])
    apps = []
    for app in APPS:
        matches = [row for row in rows if row.get("appId") == app]
        accepted = len(matches) == 1 and matches[0].get("accepted") is True
        row = matches[0] if accepted else {}
        state = row.get("state")
        apps.append(
            {
                "app_id": app,
                "signed_snapshot_accepted": accepted,
                "source_state": (
                    state if state in ("HEALTHY", "DEGRADED", "UNHEALTHY") else "UNKNOWN"
                ),
                "live_integration": "not_verified",
            }
        )
    accepted_count = sum(row["signed_snapshot_accepted"] for row in apps)
    present = backup.get("directory_state") == "present"
    count = backup.get("archive_count") if present else None
    reports = backup.get("evidence_file_count") if present else None
    return {
        "sampled_at_utc": datetime.now(UTC).isoformat(),
        "loaded_package_sha": loaded_sha,
        "loaded_identity_scope": "local_marker_only_not_independent_production_proof",
        "backup": {
            "archive_count": count,
            "evidence_file_count": reports,
            "archive_integrity": "not_checked",
            "off_machine_restore": "not_verified",
        },
        "apps": apps,
        "signed_snapshot_count": accepted_count,
        "expected_source_count": len(APPS),
        "independently_verified_live_connections": 0,
        "live_connection_scope": "not_verified_by_this_workbench",
        "release_ci_verified": False,
        "operational_acceptance_verified": False,
    }


@router.get("")
def acceptance444(response: Response, _owner: Owner444) -> dict:
    response.headers["Cache-Control"] = "no-store"
    stats = local_statistics365(
        machine_name=platform.node(), windows_host=os.name == "nt", now_ms=int(time.time() * 1000)
    )
    backup = collect_backup_inventory(Path.cwd())
    return summarize444(stats, backup, LOADED_SHA389)
