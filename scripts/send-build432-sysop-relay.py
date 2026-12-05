"""AIDP Build 432 one-shot original-host signed telemetry relay.

Run only on DESKTOP-AE894KC after signer provisioning and source-commit enrollment.
It obtains a one-time AIDP challenge, signs one non-sensitive aggregate envelope,
posts the fresh envelope, prints the non-secret receipt, and exits.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from uuid import UUID

from rosevear_ai_hub.api.sysop_telemetry423 import _private_key, build_sysop_telemetry423
from rosevear_ai_hub.master_shell349 import ORIGINAL_HOST

BASE = os.environ.get(
    "ROSEVEAR_AIDP_BUILD432_ORIGIN",
    "https://ai-data-platform-beryl.vercel.app",
).rstrip("/")
CHALLENGE = (
    BASE
    + "/internal/rosevear/sysop/build432/challenge/rosevear-ai-hub"
)
INTAKE = BASE + "/internal/rosevear/sysop/build432/intake"


def request_json(
    url: str,
    *,
    method: str = "GET",
    body: dict | None = None,
) -> dict:
    data = (
        None
        if body is None
        else json.dumps(body, separators=(",", ":")).encode()
    )
    request = urllib.request.Request(
        url,
        data=data,
        method=method,
        headers={
            "Accept": "application/json",
            "Content-Type": "application/json",
            "User-Agent": "Rosevear-AI-Hub-Build432/1",
        },
    )
    with urllib.request.urlopen(request, timeout=10) as response:
        if response.status != 200:
            raise RuntimeError(f"AIDP_HTTP_{response.status}")
        return json.loads(response.read(20_000))


# Build408: inspect the existing enrolled relay without sending a challenge,
# signing a receipt, changing the user profile or adopting a new release.
def _user_environment408(name: str) -> str | None:
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment", 0, winreg.KEY_READ) as key:
            value, kind = winreg.QueryValueEx(key, name)
        return value if kind == winreg.REG_SZ and isinstance(value, str) else None
    except OSError:
        return None


def _git408(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "--no-optional-locks", "-C", str(root), *args],
        check=True,
        capture_output=True,
        text=True,
        timeout=10,
    ).stdout.strip()


def preflight408(root: Path, *, windows_host: bool, machine_name: str) -> dict:
    holds = []
    report = {
        "schema": "rosevear.hub.relay-preflight408.v1",
        "state": "HOLD",
        "holds": holds,
        "changesMade": False,
        "networkRequestsSent": 0,
        "signaturesCreated": 0,
        "scheduledTaskIdentityVerified": False,
        "noninteractiveStartupVerified": False,
        "independentRebootWitnessVerified": False,
        "runtimeAdoptionAuthorized": False,
    }
    if not windows_host or machine_name.upper() != ORIGINAL_HOST:
        holds.append("ORIGINAL_HOST_REQUIRED")
        return report
    commit_name = "ROSEVEAR_SYSOP_TELEMETRY_SOURCE_COMMIT"
    key_name = "ROSEVEAR_SYSOP_TELEMETRY_PRIVATE_KEY_PATH"
    commit = os.environ.get(commit_name, "")
    key_path = os.environ.get(key_name, "")
    if not re.fullmatch(r"[a-f0-9]{40}", commit):
        holds.append("SOURCE_COMMIT_MISSING_OR_INVALID")
    try:
        if not commit or _user_environment408(commit_name) != commit:
            holds.append("SOURCE_COMMIT_NOT_PERSISTED_FOR_CURRENT_USER")
        if not key_path or _user_environment408(key_name) != key_path:
            holds.append("SIGNER_PATH_NOT_PERSISTED_FOR_CURRENT_USER")
    except (OSError, ImportError, ValueError):
        holds.append("USER_ENVIRONMENT_UNREADABLE")
    try:
        _private_key(key_path)
    except (ValueError, OSError, TypeError):
        holds.append("EXISTING_SIGNER_UNREADABLE")
    if BASE != "https://ai-data-platform-beryl.vercel.app":
        holds.append("RECEIVER_ORIGIN_REQUIRES_REVIEW")
    try:
        if not root.is_absolute() or not root.is_dir() or root.is_symlink():
            raise ValueError("invalid checkout")
        if Path(_git408(root, "rev-parse", "--show-toplevel")).resolve() != root.resolve():
            raise ValueError("checkout root mismatch")
        worker = root / "scripts" / "send-build432-sysop-relay.py"
        if not worker.is_file() or worker.is_symlink():
            holds.append("RELAY_WORKER_MISSING_OR_UNTRUSTED")
        if _git408(root, "rev-parse", "HEAD") != commit:
            holds.append("CHECKOUT_DOES_NOT_MATCH_ENROLLED_COMMIT")
        if _git408(root, "-c", "core.fsmonitor=false", "status", "--porcelain", "--untracked-files=no"):
            holds.append("TRACKED_CHECKOUT_CHANGES")
    except (OSError, ValueError, subprocess.SubprocessError):
        holds.append("CHECKOUT_READBACK_UNAVAILABLE")
    if not holds:
        report["state"] = "LOCAL_PREFLIGHT_PASS_NOT_STARTUP_CERTIFIED"
    return report


def receipt_matches411(receipt: object, expected_commit: str) -> bool:
    """Match the actual receiver response contract, not just its state string."""
    if not isinstance(receipt, dict) or not re.fullmatch(r"[a-f0-9]{40}", expected_commit):
        return False
    if (
        receipt.get("state") != "ACTIVE_V12_SIGNED"
        or receipt.get("appId") != "rosevear-ai-hub"
        or receipt.get("sourceCommit") != expected_commit
        or receipt.get("authorizesAction") is not False
    ):
        return False
    ids = []
    for field in ("receiptId", "telemetryReceiptId"):
        value = receipt.get(field)
        if not isinstance(value, str):
            return False
        try:
            parsed = UUID(value)
        except ValueError:
            return False
        if str(parsed) != value or parsed.version != 4:
            return False
        ids.append(value)
    return ids[0] != ids[1]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check-only", action="store_true")
    parser.add_argument("--relay-root", type=Path)
    args = parser.parse_args()
    if args.relay_root is not None and not args.check_only:
        parser.error("--relay-root is only supported with --check-only")
    if args.check_only:
        report = preflight408(
            args.relay_root or Path(__file__).resolve().parents[1],
            windows_host=os.name == "nt",
            machine_name=platform.node(),
        )
        print(json.dumps(report, separators=(",", ":")))
        return 0 if not report["holds"] else 2
    if os.name != "nt" or platform.node().upper() != ORIGINAL_HOST:
        print("HOLD_BUILD432_NOT_ORIGINAL_WINDOWS_HOST")
        return 2

    challenge = request_json(CHALLENGE).get("challenge", "")
    envelope = build_sysop_telemetry423(
        now_ms=int(time.time() * 1000),
        machine_name=platform.node(),
        windows_host=True,
        challenge=challenge,
    )
    receipt = request_json(INTAKE, method="POST", body=envelope)
    source_commit = envelope["payload"]["sourceCommit"]
    if not receipt_matches411(receipt, source_commit):
        print("HOLD_BUILD411_RECEIVER_RESPONSE_NOT_MATCHED")
        return 3
    print(
        json.dumps(
            {
                "state": receipt.get("state"),
                "receiptId": receipt.get("receiptId"),
                "sourceCommit": source_commit,
                "telemetryReceiptId": receipt["telemetryReceiptId"],
                "independentReceiverReadbackVerified": False,
            },
            separators=(",", ":"),
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
