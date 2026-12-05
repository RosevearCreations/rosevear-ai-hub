"""Synthetic receiver rows never stand for actual receiver-side provenance."""

import importlib.util
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import pytest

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
