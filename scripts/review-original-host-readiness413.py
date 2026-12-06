"""Offline readiness reconciliation; never authorizes changes or certifies physical recovery."""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

LOCAL_CHECKS = ("vm", "tailscale", "ollama", "api", "web", "go2rtc", "gateway")


def load(name):
    path = Path(__file__).with_name(name)
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), path)
    if spec is None or spec.loader is None:
        raise ValueError("DEPENDENT_VERIFIER_UNAVAILABLE")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def reconcile(local, rows, *, window_start, relay_commit, runtime_commit, relay_pin,
              guest_pin, guest_receipt, guest_signature, guest_evidence, guest_public,
              now):
    """Local evidence and imported rows are observations; signatures authenticate claims."""
    result = {
        "schema": "rosevear.hub.original-host-readiness413.v1",
        "state": "HOLD",
        "localServiceObservationsCurrent": False,
        "receiverCadenceCurrent": False,
        "receiverAndLocalBootCorrelated": False,
        "independentGuestClaimSignatureVerified": False,
        "guestClaimSameBootAndFresh": False,
        "distinctConfiguredSignerPins": False,
        "signedReadinessClaimsReconciled": False,
        "receiverExportProvenanceVerified": False,
        "installedRuntimeIndependentlyVerified": False,
        "physicalPreLoginWitnessVerified": False,
        "serviceReadinessCertified": False,
        "originalHostRecoveryAccepted": False,
        "automaticRecoveryAuthorized": False,
        "changesMade": False,
    }
    holds = set()
    receiver = load("review-relay-continuity411.py")
    field = load("assess-supervised-acceptance360.py")
    boot = None
    captured = None
    try:
        if (
            not isinstance(local, dict)
            or local.get("schema") != "rosevear.hub.boot-sequence381.report.v1"
            or local.get("source") != "UNSIGNED_LOCAL_WINDOWS_READ_ONLY"
            or local.get("original_host_name_matched") is not True
            or local.get("operations_performed") is not False
            or local.get("phase") not in ("before", "after")
        ):
            raise ValueError("LOCAL_SCHEMA")
        boot = receiver.utc(local["os_boot_at_utc"])
        captured = receiver.utc(local["captured_at_utc"])
        if not boot <= captured <= now or now - captured > timedelta(minutes=5):
            raise ValueError("LOCAL_TIME")
        checks = local["checks"]
        if not isinstance(checks, dict):
            raise ValueError("LOCAL_CHECKS")
        result["localServiceObservationsCurrent"] = all(
            checks.get(key) == "healthy" for key in LOCAL_CHECKS
        )
        if not result["localServiceObservationsCurrent"]:
            holds.add("LOCAL_SERVICE_OBSERVATION_MISSING_OR_UNHEALTHY")
        tasks = local.get("tasks")
        if not isinstance(tasks, dict) or any(
            tasks.get(key) != "enabled" for key in ("boot", "recovery")
        ):
            holds.add("LOCAL_UNATTENDED_TASKS_NOT_ENABLED")
        elif local["phase"] == "after" and any(
            tasks.get(key) is not True for key in (
                "boot_last_run_after_os_boot", "recovery_last_run_after_os_boot",
            )
        ):
            holds.add("LOCAL_POST_BOOT_TASK_HISTORY_UNCONFIRMED")
    except (ValueError, TypeError, KeyError, OverflowError):
        boot = captured = None
        holds.add("LOCAL_REPORT_MISSING_STALE_OR_INVALID")
    report = receiver.assess_incidents412(
        rows, expected_commit=relay_commit, window_start=window_start,
        now=now.isoformat(),
    )
    result["receiverCadenceCurrent"] = report["state"] in (
        "SUPPLIED_RECEIPT_CADENCE_CURRENT", "RECEIPT_CADENCE_RESTORED_FIELD_HOLD",
    )
    if result["receiverCadenceCurrent"] and boot is not None and captured is not None:
        # A passing Build412 classification has validated every row. Match the
        # newest receiver observation to the local sample, not a historical row.
        latest = max(rows, key=lambda row: receiver.utc(row["received_at"]))
        receiver_at = receiver.utc(latest["received_at"])
        local_boot_ms = int(boot.timestamp() * 1000)
        result["receiverAndLocalBootCorrelated"] = (
            abs(int(latest["observed_boot_time_ms"]) - local_boot_ms)
            <= receiver.BOOT_JITTER_MS412
            and abs(receiver_at - captured) <= timedelta(minutes=5)
        )
    if not result["receiverAndLocalBootCorrelated"]:
        holds.add("RECEIVER_AND_LOCAL_BOOT_NOT_CORRELATED")
    try:
        field.require_hex(relay_pin, field.HEX64, "RELAY_PIN_REQUIRED")
        field.require_hex(guest_pin, field.HEX64, "GUEST_PIN_REQUIRED")
        if relay_pin == guest_pin:
            raise ValueError("SIGNER_PINS_NOT_DISTINCT")
        result["distinctConfiguredSignerPins"] = True
        field.verify_field(
            guest_receipt, guest_signature, guest_evidence, guest_public,
            guest_pin, runtime_commit, "guest", now,
        )
        result["independentGuestClaimSignatureVerified"] = True
        # The existing signature binds the evidence digest. Require that evidence
        # to identify the actual boot and installed revision claimed by the guest.
        evidence = json.loads(guest_evidence)
        claim = json.loads(guest_receipt)
        if (
            not isinstance(evidence, dict)
            or set(evidence) != {"schema", "host", "bootAtUtc", "runtimeCommit", "observedAtUtc"}
            or evidence["schema"] != "rosevear.hub.guest-readiness413.v1"
            or evidence["host"] != field.HOST
            or evidence["runtimeCommit"] != runtime_commit
        ):
            raise ValueError("GUEST_EVIDENCE_SCHEMA")
        observed = receiver.utc(evidence["observedAtUtc"])
        guest_boot = receiver.utc(evidence["bootAtUtc"])
        claim_time = field.utc(claim["observedAt"])
        result["guestClaimSameBootAndFresh"] = (
            boot is not None and captured is not None
            and guest_boot == boot and guest_boot <= observed == claim_time <= now
            and now - observed <= timedelta(minutes=5)
            and abs(observed - captured) <= timedelta(minutes=5)
        )
    except (ValueError, TypeError, KeyError, OSError, OverflowError):
        holds.add("INDEPENDENT_GUEST_CLAIM_MISSING_OR_INVALID")
    if not result["guestClaimSameBootAndFresh"]:
        holds.add("GUEST_CLAIM_NOT_BOUND_TO_CURRENT_BOOT")
    result["signedReadinessClaimsReconciled"] = (
        not holds and result["localServiceObservationsCurrent"]
        and result["receiverAndLocalBootCorrelated"]
        and result["independentGuestClaimSignatureVerified"]
        and result["guestClaimSameBootAndFresh"]
        and result["distinctConfiguredSignerPins"]
    )
    if result["signedReadinessClaimsReconciled"]:
        result["state"] = "READINESS_CLAIMS_CORRELATED_FIELD_HOLD"
    # The pins are independently supplied, not a receiver-key readback. Even
    # valid signed claims cannot establish the actual physical facts alone.
    holds.add("INDEPENDENT_FIELD_ACCEPTANCE_AND_RECEIVER_PROVENANCE_REQUIRED")
    result["holds"] = sorted(holds)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence-dir", type=Path, required=True)
    parser.add_argument("--window-start", required=True)
    parser.add_argument("--relay-commit", required=True)
    parser.add_argument("--runtime-commit", required=True)
    parser.add_argument("--relay-key-sha256", required=True)
    parser.add_argument("--guest-key-sha256", required=True)
    args = parser.parse_args()
    field = load("assess-supervised-acceptance360.py")

    def read(name, limit):
        return field.limited_read(args.evidence_dir, name, limit)

    try:
        report = reconcile(
            json.loads(read("local-boot.json", 128000)),
            json.loads(read("receiver-export.json", 131072)),
            window_start=args.window_start, relay_commit=args.relay_commit,
            runtime_commit=args.runtime_commit, relay_pin=args.relay_key_sha256,
            guest_pin=args.guest_key_sha256,
            guest_receipt=read("guest.json", 8192),
            guest_signature=read("guest.sig.b64", 256),
            guest_evidence=read("guest.evidence", 262144),
            guest_public=read("guest.pub.pem", 8192),
            now=datetime.now(UTC),
        )
        print(json.dumps(report, sort_keys=True))
    except (OSError, ValueError, TypeError, KeyError):
        print("HOLD_BUILD413_EVIDENCE_UNAVAILABLE_OR_INVALID")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
