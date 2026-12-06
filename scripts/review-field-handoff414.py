"""Review raw evidence offline and prepare a digest-only receiver handoff.

No network access, task changes, new keys, or operational approval. The digest
identifies reviewed bytes; it is not a signature or proof of receiver custody.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

FILES = {
    "local-boot.json": 128000,
    "local-after-reboot.json": 128000,
    "receiver-export.json": 131072,
    "guest.json": 8192,
    "guest.sig.b64": 256,
    "guest.evidence": 262144,
    "guest.pub.pem": 8192,
    "prelogin-receipt.json": 8192,
    "prelogin.sig.b64": 256,
    "prelogin-probes.jsonl": 12000000,
    "prelogin.pub.pem": 8192,
}


def load(name):
    spec = importlib.util.spec_from_file_location(
        name.replace("-", "_"), Path(__file__).with_name(name)
    )
    if spec is None or spec.loader is None:
        raise ValueError("DEPENDENT_VERIFIER_UNAVAILABLE")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def review(files, *, relay_commit, runtime_commit, window_start, relay_pin,
           guest_pin, prelogin_pin, endpoint_digest, now):
    result = {
        "schema": "rosevear.hub.field-handoff414.v1",
        "state": "HOLD",
        "readinessClaimsReconciled": False,
        "signedPreLoginClaimCorrelated": False,
        "sameBootAcrossReports": False,
        "expectedEndpointDigestMatched": False,
        "configuredSignerPinsDistinct": False,
        "handoffDigest": None,
        "receiverHandoffDelivered": False,
        "receiverAcknowledgementVerified": False,
        "receiverExportProvenanceVerified": False,
        "installedRuntimeIndependentlyVerified": False,
        "physicalPreLoginWitnessVerified": False,
        "originalHostRecoveryAccepted": False,
        "automaticRecoveryAuthorized": False,
        "changesMade": False,
    }
    holds = set()
    field = load("assess-supervised-acceptance360.py")
    ready = load("review-original-host-readiness413.py")
    reboot = load("reconcile-original-host359.py")
    witness = load("verify-signed-prelogin-witness359.py")
    receiver = load("review-relay-continuity411.py")
    try:
        if not isinstance(files, dict) or set(files) != set(FILES):
            raise ValueError("EVIDENCE_SET")
        if any(not isinstance(files[k], bytes) or not 2 <= len(files[k]) <= limit
               for k, limit in FILES.items()):
            raise ValueError("EVIDENCE_SIZE")
        for commit in (relay_commit, runtime_commit):
            field.require_hex(commit, field.HEX40, "COMMIT_REQUIRED")
        for pin in (relay_pin, guest_pin, prelogin_pin, endpoint_digest):
            field.require_hex(pin, field.HEX64, "INDEPENDENT_PIN_REQUIRED")
        if len({relay_pin, guest_pin, prelogin_pin}) != 3:
            raise ValueError("SIGNER_PIN_REUSE")
        result["configuredSignerPinsDistinct"] = True
        local = json.loads(files["local-boot.json"])
        after = json.loads(files["local-after-reboot.json"])
        rows = json.loads(files["receiver-export.json"])
        readiness = ready.reconcile(
            local, rows, window_start=window_start, relay_commit=relay_commit,
            runtime_commit=runtime_commit, relay_pin=relay_pin, guest_pin=guest_pin,
            guest_receipt=files["guest.json"], guest_signature=files["guest.sig.b64"],
            guest_evidence=files["guest.evidence"], guest_public=files["guest.pub.pem"],
            now=now,
        )
        result["readinessClaimsReconciled"] = readiness["signedReadinessClaimsReconciled"]
        if not result["readinessClaimsReconciled"]:
            holds.add("READINESS_RECONCILIATION_HOLD")
        verified = witness.verify(
            files["prelogin-receipt.json"], files["prelogin.sig.b64"],
            files["prelogin-probes.jsonl"], files["prelogin.pub.pem"],
            prelogin_pin, runtime_commit, now=now,
        )
        probe_start = json.loads(files["prelogin-probes.jsonl"].splitlines()[0])
        result["expectedEndpointDigestMatched"] = (
            probe_start.get("endpointSha256") == endpoint_digest
        )
        if not result["expectedEndpointDigestMatched"]:
            holds.add("PRELOGIN_ENDPOINT_NOT_PINNED")
        correlated = reboot.correlate(after, verified, runtime_commit)
        result["signedPreLoginClaimCorrelated"] = correlated["reconciledHostAndSource"]
        if not result["signedPreLoginClaimCorrelated"]:
            holds.add("PRELOGIN_REBOOT_CORRELATION_HOLD")
        boot = receiver.utc(local["os_boot_at_utc"])
        local_at = receiver.utc(local["captured_at_utc"])
        after_at = receiver.utc(after["localCapturedAtUtc410"])
        after_boot = receiver.utc(after["currentBootAtUtc410"])
        observed = receiver.utc(verified["witnessObservedAtUtc410"])
        guest = json.loads(files["guest.json"])
        prelogin = json.loads(files["prelogin-receipt.json"])
        result["sameBootAcrossReports"] = (
            local.get("phase") == "after"
            and after.get("source") == "UNSIGNED_LOCAL_ONLY"
            and after.get("changesMade") is False
            and after_boot == boot
            and boot <= observed <= field.utc(guest["observedAt"])
            and boot <= receiver.utc(window_start)
            and boot <= after_at <= now
            and now - after_at <= timedelta(minutes=5)
            and abs(after_at - local_at) <= timedelta(minutes=5)
            and guest["nonce"] != prelogin["witnessNonce"]
        )
        if not result["sameBootAcrossReports"]:
            holds.add("CROSS_REPORT_BOOT_OR_TIME_MISMATCH")
        if not holds:
            # Commit to exactly the verified byte snapshots, including all signatures
            # and separately configured expectations. No file paths or raw evidence.
            manifest = {
                "schema": "rosevear.hub.field-handoff-manifest414.v1",
                "relayCommit": relay_commit,
                "runtimeCommit": runtime_commit,
                "windowStart": receiver.utc(window_start).isoformat(),
                "reviewedAt": now.isoformat(),
                "bootAt": boot.isoformat(),
                "relayPin": relay_pin,
                "guestPin": guest_pin,
                "preloginPin": prelogin_pin,
                "expectedEndpointDigest": endpoint_digest,
                "fileSha256": {
                    name: hashlib.sha256(files[name]).hexdigest() for name in sorted(FILES)
                },
            }
            result["handoffManifest"] = manifest
            result["handoffDigest"] = hashlib.sha256(field.canonical(manifest)).hexdigest()
            result["state"] = "CORRELATED_EVIDENCE_READY_FOR_RECEIVER_REVIEW_FIELD_HOLD"
    except (ValueError, TypeError, KeyError, OSError, OverflowError, AttributeError, IndexError):
        holds.add("EVIDENCE_MISSING_INVALID_OR_UNMATCHED")
    holds.add("INDEPENDENT_RECEIVER_CUSTODY_AND_PHYSICAL_ACCEPTANCE_REQUIRED")
    result["holds"] = sorted(holds)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence-dir", type=Path, required=True)
    for name in ("relay-commit", "runtime-commit", "window-start", "relay-pin",
                 "guest-pin", "prelogin-pin", "endpoint-digest"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    field = load("assess-supervised-acceptance360.py")
    try:
        files = {name: field.limited_read(args.evidence_dir, name, limit)
                 for name, limit in FILES.items()}
        report = review(
            files, relay_commit=args.relay_commit, runtime_commit=args.runtime_commit,
            window_start=args.window_start, relay_pin=args.relay_pin,
            guest_pin=args.guest_pin, prelogin_pin=args.prelogin_pin,
            endpoint_digest=args.endpoint_digest, now=datetime.now(UTC),
        )
        print(json.dumps(report, sort_keys=True))
    except (OSError, ValueError, TypeError):
        print("HOLD_BUILD414_EVIDENCE_UNAVAILABLE")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
