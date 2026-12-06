"""Synthetic receiver rows never stand for actual receiver-side provenance."""

import base64
import hashlib
import importlib.util
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

ROOT = Path(__file__).resolve().parents[2] / "scripts"
BASELINE = "a" * 40
CANDIDATE = "b" * 40
BOUNDARY = datetime(2026, 12, 5, 12, tzinfo=UTC)
NOW = BOUNDARY + timedelta(minutes=7)
BOOT = int((BOUNDARY - timedelta(days=2)).timestamp() * 1000)


def load_script(name):
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), ROOT / name)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def row(minutes, commit, *, boot=BOOT):
    received = BOUNDARY + timedelta(minutes=minutes)
    return {
        "relay_receipt_id": str(uuid4()),
        "telemetry_receipt_id": str(uuid4()),
        "challenge_id": str(uuid4()),
        "source_commit": commit,
        "telemetry_source_commit": commit,
        "observed_boot_time_ms": str(boot),
        "telemetry_boot_time_ms": str(boot),
        "received_at": received.isoformat(),
        "recorded_at": (received - timedelta(milliseconds=50)).isoformat(),
        "app_id": "rosevear-ai-hub",
        "protocol_version": "1.2",
        "source_signature_verified": True,
        "source_commit_verified": True,
        "challenge_verified": True,
        "anti_replay_verified": True,
        "privacy_boundary_verified": True,
        "independent_signer_pin_verified": True,
        "transport_verified": False,
    }


def check(rows, **kwargs):
    reviewer = load_script("review-relay-continuity411.py")
    arguments = {
        "phase": "cutover",
        "baseline_commit": BASELINE,
        "expected_commit": CANDIDATE,
        "boundary": BOUNDARY.isoformat(),
        "now": NOW.isoformat(),
        **kwargs,
    }
    return reviewer.review(rows, **arguments)


def valid_rows():
    return [row(-1, BASELINE), *(row(n, CANDIDATE) for n in (1, 3, 5))]


def test_continuity_requires_distinct_receiver_admitted_rows_and_never_authorizes():
    result = check(valid_rows())
    assert result["suppliedReceiverRowsConsistent"]
    assert result["afterCount"] == 3
    for field in (
        "independentReceiverProvenanceVerified",
        "physicalPreLoginWitnessVerified",
        "rollbackAuthorized",
        "rollbackExecuted",
        "rollbackCertified",
        "transportVerified",
        "changesMade",
    ):
        assert result[field] is False


@pytest.mark.parametrize(
    "field,value",
    [
        ("source_signature_verified", False),
        ("source_commit_verified", 1),
        ("challenge_verified", False),
        ("anti_replay_verified", False),
        ("privacy_boundary_verified", False),
        ("independent_signer_pin_verified", False),
        ("telemetry_source_commit", BASELINE),
        ("telemetry_boot_time_ms", "0"),
        ("protocol_version", "1.1"),
        ("app_id", "icamp"),
        ("observed_boot_time_ms", True),
    ],
)
def test_reject_unverified_or_mismatched_receiver_row(field, value):
    rows = valid_rows()
    rows[-1][field] = value
    assert not check(rows)["suppliedReceiverRowsConsistent"]


def test_reject_replayed_identifiers_changed_boot_and_bad_cadence():
    rows = valid_rows()
    rows[-1]["challenge_id"] = rows[-2]["challenge_id"]
    assert not check(rows)["suppliedReceiverRowsConsistent"]
    rows = valid_rows()
    rows[-1] = row(5, CANDIDATE, boot=BOOT + 3000)
    assert "BOOT_SESSION_CHANGED_OR_UNSTABLE" in check(rows)["holds"]
    rows = [row(-1, BASELINE), *(row(n, CANDIDATE) for n in (1, 1.1, 1.2))]
    assert "POST_CHANGE_RECEIPT_CADENCE_NOT_ESTABLISHED" in check(rows)["holds"]
    assert not check(valid_rows()[:3])["suppliedReceiverRowsConsistent"]
    assert not check(valid_rows(), now=(NOW + timedelta(hours=2)).isoformat())[
        "suppliedReceiverRowsConsistent"
    ]


def test_rollback_requires_explicit_pre_change_revision_and_retained_baseline():
    rows = [row(-1, CANDIDATE), *(row(n, BASELINE) for n in (1, 3, 5))]
    result = check(rows, phase="rollback", before_commit=CANDIDATE, expected_commit=BASELINE)
    assert result["suppliedReceiverRowsConsistent"]
    assert not result["rollbackCertified"]
    missing_before = check(rows, phase="rollback", expected_commit=BASELINE)
    wrong_target = check(rows, phase="rollback", before_commit=CANDIDATE)
    assert not missing_before["suppliedReceiverRowsConsistent"]
    assert not wrong_target["suppliedReceiverRowsConsistent"]


def test_sender_requires_matching_receiver_response_not_only_active_state():
    sender = load_script("send-build432-sysop-relay.py")
    receipt = {
        "state": "ACTIVE_V12_SIGNED",
        "appId": "rosevear-ai-hub",
        "sourceCommit": BASELINE,
        "authorizesAction": False,
        "receiptId": str(uuid4()),
        "telemetryReceiptId": str(uuid4()),
    }
    assert sender.receipt_matches411(receipt, BASELINE)
    assert not sender.receipt_matches411({"state": "ACTIVE_V12_SIGNED"}, BASELINE)
    for field, value in (
        ("appId", "icamp"),
        ("sourceCommit", CANDIDATE),
        ("authorizesAction", 0),
        ("receiptId", "not-a-uuid"),
        ("telemetryReceiptId", receipt["receiptId"]),
    ):
        assert not sender.receipt_matches411({**receipt, field: value}, BASELINE)


def incidents412(rows, **kwargs):
    reviewer = load_script("review-relay-continuity411.py")
    arguments = {
        "expected_commit": BASELINE,
        "window_start": BOUNDARY.isoformat(),
        "now": (BOUNDARY + timedelta(minutes=20)).isoformat(),
        **kwargs,
    }
    return reviewer.assess_incidents412(rows, **arguments)


def test_build412_current_and_restored_cadence_never_certify_field_recovery():
    current = incidents412([row(n, BASELINE) for n in range(0, 21, 2)])
    assert current["state"] == "SUPPLIED_RECEIPT_CADENCE_CURRENT"
    restored = incidents412([row(n, BASELINE) for n in (1, 3, 13, 15, 17, 19)])
    assert restored["state"] == "RECEIPT_CADENCE_RESTORED_FIELD_HOLD"
    assert restored["gapCount"] == 1
    assert restored["recoverySampleCount"] == 4
    for report in (current, restored):
        for field in (
            "receiverExportProvenanceVerified",
            "completeReceiverWindowVerified",
            "incidentClosed",
            "originalHostRecoveryAccepted",
            "physicalPreLoginWitnessVerified",
            "serviceReadinessCertified",
            "automaticRecoveryAuthorized",
            "changesMade",
        ):
            assert report[field] is False


def test_build412_missing_stale_invalid_and_incomplete_receipts_hold():
    assert incidents412([])["state"] == "NO_RECEIPT_EVIDENCE"
    stale = incidents412([row(n, BASELINE) for n in (0, 2, 4)])
    assert stale["state"] == "RECEIVER_OVERDUE_REVIEW_REQUIRED"
    incomplete = incidents412([row(n, BASELINE) for n in (13, 15, 17, 19)])
    assert "LEADING_WINDOW_COVERAGE_UNCONFIRMED" in incomplete["holds"]
    insufficient = incidents412([row(n, BASELINE) for n in (1, 3, 17, 19)])
    assert insufficient["state"] == "RECOVERY_CADENCE_UNCONFIRMED"
    rows = [row(n, BASELINE) for n in (1, 3, 13, 15, 17, 19)]
    rows[-1]["source_signature_verified"] = False
    assert incidents412(rows)["state"] == "RECEIVER_EVIDENCE_HOLD"
    rows[-1] = rows[-2].copy()
    assert incidents412(rows)["state"] == "RECEIVER_EVIDENCE_HOLD"


def test_build412_new_boot_is_candidate_not_unattended_recovery():
    boot = int((BOUNDARY + timedelta(minutes=10)).timestamp() * 1000)
    rows = [row(n, BASELINE) for n in (1, 3)]
    rows += [row(n, BASELINE, boot=boot) for n in (13, 15, 17, 19)]
    result = incidents412(rows)
    assert result["newBootCandidateObserved"]
    assert result["state"] == "RECEIVER_EVIDENCE_HOLD"
    assert not result["originalHostRecoveryAccepted"]
    jitter = [row(n, BASELINE, boot=BOOT + n * 100) for n in range(0, 21, 2)]
    assert not incidents412(jitter)["newBootCandidateObserved"]
    assert incidents412(jitter)["state"] == "SUPPLIED_RECEIPT_CADENCE_CURRENT"


def readiness413_fixture(*, stale_guest=False, wrong_guest_boot=False, boot_at=None):
    reviewer = load_script("review-original-host-readiness413.py")
    field = load_script("assess-supervised-acceptance360.py")
    now = BOUNDARY + timedelta(minutes=20)
    observed = now - timedelta(minutes=6 if stale_guest else 1)
    boot = boot_at or datetime.fromtimestamp(BOOT / 1000, tz=UTC)
    local = {
        "schema": "rosevear.hub.boot-sequence381.report.v1",
        "source": "UNSIGNED_LOCAL_WINDOWS_READ_ONLY",
        "phase": "after",
        "original_host_name_matched": True,
        "operations_performed": False,
        "captured_at_utc": now.isoformat(),
        "os_boot_at_utc": boot.isoformat(),
        "checks": {key: "healthy" for key in reviewer.LOCAL_CHECKS},
        "tasks": {
            "boot": "enabled",
            "recovery": "enabled",
            "boot_last_run_after_os_boot": True,
            "recovery_last_run_after_os_boot": True,
        },
    }
    key = Ed25519PrivateKey.generate()
    public = key.public_key()
    pin = hashlib.sha256(public.public_bytes(Encoding.Raw, PublicFormat.Raw)).hexdigest()
    evidence = json.dumps(
        {
            "schema": "rosevear.hub.guest-readiness413.v1",
            "host": field.HOST,
            "bootAtUtc": (boot + timedelta(hours=int(wrong_guest_boot))).isoformat(),
            "runtimeCommit": CANDIDATE,
            "observedAtUtc": observed.isoformat(),
        }
    ).encode()
    payload = {
        "schema": field.SCHEMA,
        "scope": "guest",
        "host": field.HOST,
        "sourceCommit": CANDIDATE,
        "observedAt": observed.isoformat().replace("+00:00", "Z"),
        "issuedAt": now.isoformat().replace("+00:00", "Z"),
        "nonce": "f" * 32,
        "evidenceSha256": hashlib.sha256(evidence).hexdigest(),
        "signerKeyFingerprint": pin,
        "checks": dict.fromkeys(field.CHECKS["guest"], True),
    }
    kwargs = {
        "window_start": BOUNDARY.isoformat(),
        "relay_commit": BASELINE,
        "runtime_commit": CANDIDATE,
        "relay_pin": "a" * 64,
        "guest_pin": pin,
        "guest_receipt": json.dumps(payload).encode(),
        "guest_signature": base64.b64encode(key.sign(field.canonical(payload))),
        "guest_evidence": evidence,
        "guest_public": public.public_bytes(Encoding.PEM, PublicFormat.SubjectPublicKeyInfo),
        "now": now,
    }
    rows = [row(n, BASELINE, boot=int(boot.timestamp() * 1000)) for n in range(0, 21, 2)]
    return reviewer, local, rows, kwargs


def test_build413_reconciles_separate_relay_and_runtime_without_field_certification():
    reviewer, local, rows, kwargs = readiness413_fixture()
    result = reviewer.reconcile(local, rows, **kwargs)
    assert result["signedReadinessClaimsReconciled"]
    assert result["state"] == "READINESS_CLAIMS_CORRELATED_FIELD_HOLD"
    for field in (
        "receiverExportProvenanceVerified",
        "installedRuntimeIndependentlyVerified",
        "physicalPreLoginWitnessVerified",
        "serviceReadinessCertified",
        "originalHostRecoveryAccepted",
        "automaticRecoveryAuthorized",
        "changesMade",
    ):
        assert result[field] is False


@pytest.mark.parametrize("option", ["stale_guest", "wrong_guest_boot"])
def test_build413_signed_guest_claim_must_be_current_and_same_boot(option):
    reviewer, local, rows, kwargs = readiness413_fixture(**{option: True})
    result = reviewer.reconcile(local, rows, **kwargs)
    assert result["independentGuestClaimSignatureVerified"]
    assert not result["guestClaimSameBootAndFresh"]
    assert not result["signedReadinessClaimsReconciled"]


def test_build413_invalid_receipts_services_or_shared_pins_fail_closed():
    reviewer, local, rows, kwargs = readiness413_fixture()
    shared = {**kwargs, "relay_pin": kwargs["guest_pin"]}
    assert not reviewer.reconcile(local, rows, **shared)["signedReadinessClaimsReconciled"]
    forged = {**kwargs, "guest_signature": base64.b64encode(b"0" * 64)}
    assert not reviewer.reconcile(local, rows, **forged)["signedReadinessClaimsReconciled"]
    local["checks"]["go2rtc"] = "unavailable"
    assert not reviewer.reconcile(local, rows, **kwargs)["signedReadinessClaimsReconciled"]
    local["checks"]["go2rtc"] = "healthy"
    rows[-1]["challenge_verified"] = False
    assert not reviewer.reconcile(local, rows, **kwargs)["receiverAndLocalBootCorrelated"]


def handoff414_fixture():
    boot = BOUNDARY - timedelta(minutes=2)
    _, local, rows, options = readiness413_fixture(boot_at=boot)
    verifier = load_script("verify-signed-prelogin-witness359.py")
    probe = load_script("witness-hub-prelogin358.py")
    now = options["now"]
    key = Ed25519PrivateKey.generate()
    public = key.public_key()
    pin = hashlib.sha256(public.public_bytes(Encoding.Raw, PublicFormat.Raw)).hexdigest()
    endpoint = "d" * 64
    nonce = "e" * 32
    recovery = boot + timedelta(minutes=1)

    def fmt(value):
        return value.isoformat().replace("+00:00", "Z")

    prior = probe.ZERO
    events = []
    for event in (
        {
            "kind": "START",
            "schema": probe.SCHEMA,
            "nonce": nonce,
            "endpointSha256": endpoint,
            "utc": fmt(boot - timedelta(minutes=2)),
            "signaturePresent": False,
        },
        {
            "kind": "PROBE",
            "sequence": 1,
            "utc": fmt(boot - timedelta(seconds=30)),
            "ok": False,
            "status": "NETWORK_HOLD",
        },
        {
            "kind": "PROBE",
            "sequence": 2,
            "utc": fmt(recovery),
            "ok": True,
            "status": "HTTP_200",
        },
    ):
        chained = probe.chain_record(event, prior)
        prior = chained["sha256"]
        events.append(json.dumps(chained))
    probe_bytes = ("\n".join(events) + "\n").encode()
    claim = {
        "schema": verifier.SCHEMA,
        "host": verifier.HOST,
        "sourceCommit": CANDIDATE,
        "witnessSha256": hashlib.sha256(probe_bytes).hexdigest(),
        "witnessNonce": nonce,
        "observedAt": fmt(recovery),
        "issuedAt": fmt(now),
        "witnessKeyFingerprint": pin,
        "observedAfterWindowsRestart": True,
        "observedWindowsLoginScreen": True,
        "noOwnerDesktopLogin": True,
        "httpsRecoveredWhileScreenLocked": True,
    }
    after = {
        "schema": "rosevear.hub.ql467-original-host-continuity358.v1",
        "source": "UNSIGNED_LOCAL_ONLY",
        "phase": "AfterReboot",
        "sourceCommit": CANDIDATE,
        "priorBootAtUtc410": fmt(boot - timedelta(days=1)),
        "baselineCapturedAtUtc410": fmt(boot - timedelta(minutes=3)),
        "currentBootAtUtc410": fmt(boot),
        "localCapturedAtUtc410": fmt(now),
        "changesMade": False,
    }
    after.update(
        dict.fromkeys(
            (
                "originalHostVerified",
                "taskIdentitiesVerified",
                "taskStatesEnabled",
                "originalVmHubOllamaTailscaleHealthy",
                "baselineMatched",
                "newWindowsBootObserved",
                "tasksRanSuccessfullyAfterBoot",
                "localContinuityObserved",
            ),
            True,
        )
    )
    files = {
        "local-boot.json": json.dumps(local).encode(),
        "local-after-reboot.json": json.dumps(after).encode(),
        "receiver-export.json": json.dumps(rows).encode(),
        "guest.json": options["guest_receipt"],
        "guest.sig.b64": options["guest_signature"],
        "guest.evidence": options["guest_evidence"],
        "guest.pub.pem": options["guest_public"],
        "prelogin-receipt.json": json.dumps(claim).encode(),
        "prelogin.sig.b64": base64.b64encode(key.sign(verifier.canonical_json(claim))),
        "prelogin-probes.jsonl": probe_bytes,
        "prelogin.pub.pem": public.public_bytes(Encoding.PEM, PublicFormat.SubjectPublicKeyInfo),
    }
    kwargs = {
        k: options[k]
        for k in ("relay_commit", "runtime_commit", "window_start", "relay_pin", "guest_pin", "now")
    }
    kwargs.update(prelogin_pin=pin, endpoint_digest=endpoint)
    return load_script("review-field-handoff414.py"), files, kwargs


def test_build414_digest_binds_exact_reviewed_bytes_without_claiming_delivery():
    reviewer, files, kwargs = handoff414_fixture()
    report = reviewer.review(files, **kwargs)
    assert report["state"] == "CORRELATED_EVIDENCE_READY_FOR_RECEIVER_REVIEW_FIELD_HOLD"
    manifest = report["handoffManifest"]
    field = load_script("assess-supervised-acceptance360.py")
    assert report["handoffDigest"] == hashlib.sha256(field.canonical(manifest)).hexdigest()
    assert manifest["fileSha256"] == {
        name: hashlib.sha256(data).hexdigest() for name, data in files.items()
    }
    for name in (
        "receiverHandoffDelivered",
        "receiverAcknowledgementVerified",
        "receiverExportProvenanceVerified",
        "installedRuntimeIndependentlyVerified",
        "physicalPreLoginWitnessVerified",
        "originalHostRecoveryAccepted",
        "automaticRecoveryAuthorized",
        "changesMade",
    ):
        assert report[name] is False
    revised = {**files, "local-boot.json": files["local-boot.json"] + b" "}
    assert reviewer.review(revised, **kwargs)["handoffDigest"] != report["handoffDigest"]


def test_build414_rejects_wrong_endpoint_shared_pin_tampering_and_other_boot():
    reviewer, files, kwargs = handoff414_fixture()
    for changed in (
        {**kwargs, "endpoint_digest": "0" * 64},
        {**kwargs, "prelogin_pin": kwargs["guest_pin"]},
    ):
        assert reviewer.review(files, **changed)["handoffDigest"] is None
    changed = {**files, "prelogin.sig.b64": base64.b64encode(b"0" * 64)}
    assert reviewer.review(changed, **kwargs)["handoffDigest"] is None
    after = json.loads(files["local-after-reboot.json"])
    after["currentBootAtUtc410"] = (
        datetime.fromisoformat(after["currentBootAtUtc410"]) + timedelta(seconds=5)
    ).isoformat()
    changed = {**files, "local-after-reboot.json": json.dumps(after).encode()}
    assert reviewer.review(changed, **kwargs)["handoffDigest"] is None
    missing = {name: data for name, data in files.items() if name != "receiver-export.json"}
    assert reviewer.review(missing, **kwargs)["handoffDigest"] is None
