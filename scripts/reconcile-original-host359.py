"""Build 359: correlate local reboot observation and signed external witness.

Read-only; a signed claim is NOT proof of a signed Windows host receipt,
camera/MQTT health or actual AI Data/Comms worker enrollment. Never activate.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path


def load_verifier():
    path = Path(__file__).with_name("verify-signed-prelogin-witness359.py")
    spec = importlib.util.spec_from_file_location("ql468_signed_witness359", path)
    if spec is None or spec.loader is None:
        raise ValueError("HOLD_SIGNED_WITNESS_VERIFIER_MISSING")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def utc410(value: object) -> datetime:
    if not isinstance(value, str) or not value.endswith(("Z", "+00:00")):
        raise ValueError("HOLD_BOOT410_TIMESTAMP_MISSING_OR_INVALID")
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)


def same_reboot410(local_report: dict, signed_report: dict) -> bool:
    """Correlate a verified signed claim with unsigned local chronology only."""
    try:
        prior, baseline, boot, captured = (
            utc410(local_report.get(name))
            for name in (
                "priorBootAtUtc410", "baselineCapturedAtUtc410",
                "currentBootAtUtc410", "localCapturedAtUtc410",
            )
        )
        failure, recovery, observed = (
            utc410(signed_report.get(name))
            for name in (
                "witnessFailureAtUtc410", "witnessRecoveryAtUtc410",
                "witnessObservedAtUtc410",
            )
        )
        # Do not mistake sub-second boot clock jitter for a reboot. Evidence
        # must span this baseline and a new boot, not an older same-source claim.
        return (
            prior <= baseline <= failure < recovery <= observed <= captured
            and boot > prior + timedelta(seconds=2)
            and baseline < boot <= recovery
            and failure <= boot
            and captured - baseline <= timedelta(hours=24)
            and captured <= datetime.now(timezone.utc) + timedelta(seconds=2)
        )
    except (ValueError, TypeError, OverflowError):
        return False


def correlate(local_report: dict, signed_report: dict, expected_commit: str) -> dict:
    if (
        local_report.get("schema") != "rosevear.hub.ql467-original-host-continuity358.v1"
        or local_report.get("phase") != "AfterReboot"
        or local_report.get("sourceCommit") != expected_commit
        or signed_report.get("schema") != "rosevear.hub.ql468.signed-prelogin-acceptance359.v1"
        or signed_report.get("originalHost") != "DESKTOP-AE894KC"
    ):
        raise ValueError("HOLD_ORIGINAL_HOST_OR_SOURCE_CORRELATION")
    local_ok = all(
        local_report.get(field) is True
        for field in (
            "originalHostVerified",
            "taskIdentitiesVerified",
            "taskStatesEnabled",
            "originalVmHubOllamaTailscaleHealthy",
            "baselineMatched",
            "newWindowsBootObserved",
            "tasksRanSuccessfullyAfterBoot",
            "localContinuityObserved",
        )
    )
    signed_ok = all(
        signed_report.get(field) is True
        for field in (
            "trustedPublicKeyFingerprintVerified",
            "exactSourceCommitVerified",
            "signatureCryptographicallyVerified",
            "externalProbeChainVerified",
            "witnessClaimsSigned",
        )
    )
    timeline_ok = local_ok and signed_ok and same_reboot410(local_report, signed_report)
    return {
        "schema": "rosevear.hub.ql468.reconciled-boot359.v1",
        "originalHost": "DESKTOP-AE894KC",
        "expectedSourceCommit": expected_commit,
        "localWindowsBootContinuityObserved": local_ok,
        "trustedIndependentWitnessSignatureVerified": signed_ok,
        "reconciledHostAndSource": timeline_ok,
        "sameRebootChronologyCorrelated410": timeline_ok,
        "chronologyHold410": None if timeline_ok else "HOLD_SAME_REBOOT_TIMELINE_UNPROVEN",
        "physicalLoginScreenCorroborationIndependentlyApproved": False,
        "authenticatedHomeAssistantMqttCameraContinuityVerified": False,
        "aiDataPlatformWorkerInstalledAndSignedAckVerified": False,
        "commsHubNonReceiverWorkerInstalledAndSignedAckVerified": False,
        "commsQl340cPrivateReceiverAuthorized": False,
        "physicalUnattendedAndThreeMasterProductionGreen": False,
        "changesMade": False,
    }


def main() -> None:
    p = argparse.ArgumentParser(description="Read-only signed/off-host + original-PC review")
    p.add_argument("--local-json", required=True, type=Path)
    p.add_argument("--receipt", required=True, type=Path)
    p.add_argument("--signature-base64", required=True, type=Path)
    p.add_argument("--witness-jsonl", required=True, type=Path)
    p.add_argument("--trusted-ed25519-public-pem", required=True, type=Path)
    p.add_argument("--trusted-key-sha256", required=True)
    p.add_argument("--expected-commit", required=True)
    args = p.parse_args()
    try:
        local_raw = args.local_json.read_bytes()
        if len(local_raw) > 128_000:
            raise ValueError("HOLD_LOCAL_REPORT_TOO_LARGE")
        local = json.loads(local_raw)
        signed = load_verifier().verify(
            args.receipt.read_bytes(),
            args.signature_base64.read_bytes(),
            args.witness_jsonl.read_bytes(),
            args.trusted_ed25519_public_pem.read_bytes(),
            args.trusted_key_sha256,
            args.expected_commit,
        )
        print(json.dumps(correlate(local, signed, args.expected_commit), sort_keys=True))
    except (OSError, ValueError) as error:
        reason = str(error)
        if not reason.startswith("HOLD_"):
            reason = "HOLD_ORIGINAL_HOST_RECONCILIATION"
        p.exit(2, reason + "\n")


if __name__ == "__main__":
    main()
