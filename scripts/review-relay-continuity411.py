"""Read-only review of a separately acquired protected AIDP receiver export.

The caller must obtain genuine rows through an authorized receiver-side read.
This tool does not authenticate an imported file's provenance, contact a receiver,
sign anything, modify tasks, or approve a rollback or physical restart.
"""
from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID

VERIFIED = (
    "source_signature_verified",
    "source_commit_verified",
    "challenge_verified",
    "anti_replay_verified",
    "privacy_boundary_verified",
    "independent_signer_pin_verified",
)
IDS = ("relay_receipt_id", "telemetry_receipt_id", "challenge_id")


def utc(value):
    if not isinstance(value, str) or not value.endswith(("Z", "+00:00")):
        raise ValueError("UTC_REQUIRED")
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def uuid4(value):
    if not isinstance(value, str):
        return False
    try:
        parsed = UUID(value)
        return str(parsed) == value and parsed.version == 4
    except ValueError:
        return False


def review(rows, *, phase, baseline_commit, expected_commit, boundary, now,
           before_commit=None):
    holds = set()
    # A rollback must return to the retained baseline; its pre-change source may
    # differ from the baseline, or be the same source with different task settings.
    if phase == "cutover" and before_commit is None:
        before_commit = baseline_commit
    result = {
        "schema": "rosevear.hub.receiver-continuity411.v1",
        "phase": phase,
        "state": "HOLD",
        "beforeCount": 0,
        "afterCount": 0,
        "suppliedReceiverRowsConsistent": False,
        "independentReceiverProvenanceVerified": False,
        "physicalPreLoginWitnessVerified": False,
        "rollbackAuthorized": False,
        "rollbackExecuted": False,
        "rollbackCertified": False,
        "changesMade": False,
        "transportVerified": False,
    }
    if (
        phase not in ("cutover", "rollback")
        or not all(isinstance(c, str) and re.fullmatch(r"[a-f0-9]{40}", c)
                   for c in (baseline_commit, expected_commit, before_commit))
        or (phase == "rollback" and expected_commit != baseline_commit)
        or (phase == "cutover" and before_commit != baseline_commit)
        or not isinstance(rows, list)
        or not 1 <= len(rows) <= 64
    ):
        result["holds"] = ["REVIEW_CONTRACT_INVALID"]
        return result
    try:
        boundary, now = utc(boundary), utc(now)
        if not timedelta(0) <= now - boundary <= timedelta(hours=1):
            raise ValueError("REVIEW_WINDOW_INVALID")
    except (ValueError, TypeError, OverflowError):
        result["holds"] = ["REVIEW_WINDOW_INVALID"]
        return result
    seen = set()
    before, after, boots = [], [], []
    for row in rows:
        try:
            if not isinstance(row, dict):
                raise ValueError("ROW_INVALID")
            received, recorded = utc(row["received_at"]), utc(row["recorded_at"])
            if not timedelta(0) <= received - recorded <= timedelta(seconds=60):
                raise ValueError("RECEIVER_RECORD_TIME_MISMATCH")
            if not boundary - timedelta(minutes=5) <= received <= now:
                raise ValueError("RECEIPT_OUTSIDE_REVIEW_WINDOW")
            if (
                row.get("app_id") != "rosevear-ai-hub"
                or row.get("protocol_version") != "1.2"
                or not all(row.get(field) is True for field in VERIFIED)
                or row.get("telemetry_source_commit") != row.get("source_commit")
                or row.get("telemetry_boot_time_ms") != row.get("observed_boot_time_ms")
            ):
                raise ValueError("ADMISSION_OR_JOIN_NOT_VERIFIED")
            for field in IDS:
                identifier = row[field]
                if not uuid4(identifier) or identifier in seen:
                    raise ValueError("INVALID_OR_REPEATED_RECEIPT_ID")
                seen.add(identifier)
            if len({row[field] for field in IDS}) != len(IDS):
                raise ValueError("RECEIPT_IDENTITIES_NOT_DISTINCT")
            # Never compare rounded floating point boot times or accept booleans.
            raw = row["observed_boot_time_ms"]
            if not (type(raw) is int or isinstance(raw, str) and re.fullmatch(r"[0-9]{1,16}", raw)):
                raise ValueError("BOOT_EPOCH_INVALID")
            boot = int(raw)
            if not 0 < boot <= int(recorded.timestamp() * 1000):
                raise ValueError("BOOT_EPOCH_INVALID")
            is_before = received < boundary
            expected = before_commit if is_before else expected_commit
            if row.get("source_commit") != expected:
                raise ValueError("SOURCE_REVISION_MISMATCH")
            # A before/after pair that straddles receiver admission is ambiguous.
            if not is_before and recorded < boundary:
                raise ValueError("ADMISSION_STRADDLES_BOUNDARY")
            (before if is_before else after).append(received)
            boots.append(boot)
        except (ValueError, TypeError, KeyError, OverflowError):
            holds.add("INVALID_OR_UNMATCHED_RECEIVER_ROW")
    before.sort()
    after.sort()
    result["beforeCount"], result["afterCount"] = len(before), len(after)
    if len(before) < 1 or len(after) < 3:
        holds.add("INSUFFICIENT_BASELINE_OR_POST_CHANGE_RECEIPTS")
    if boots and max(boots) - min(boots) > 2000:
        holds.add("BOOT_SESSION_CHANGED_OR_UNSTABLE")
    if after:
        if (
            after[0] - boundary > timedelta(minutes=5)
            or now - after[-1] > timedelta(minutes=5)
            or after[-1] - after[0] < timedelta(minutes=2)
            or any(not timedelta(0) < b - a <= timedelta(minutes=5)
                   for a, b in zip(after, after[1:]))
        ):
            holds.add("POST_CHANGE_RECEIPT_CADENCE_NOT_ESTABLISHED")
    if not holds:
        result["state"] = "SUPPLIED_RECEIVER_ROWS_CONSISTENT_REVIEW_REQUIRED"
        result["suppliedReceiverRowsConsistent"] = True
    result["holds"] = sorted(holds)
    return result


# Build412 aligns monitoring thresholds with the Primary Master's Build475.
# The stricter five-minute cutover gate in Build411 remains unchanged.
INCIDENT_GAP_SECONDS412 = 360
BOOT_JITTER_MS412 = 10_000
MIN_NEW_BOOT_MS412 = 60_000


def assess_incidents412(rows, *, expected_commit, window_start, now):
    """Classify supplied receiver observations, not independently proven outages."""
    result = {
        "schema": "rosevear.hub.receiver-incidents412.v1",
        "state": "HOLD",
        "acceptedRowCount": 0,
        "gapCount": 0,
        "latestAgeSeconds": None,
        "recoverySampleCount": 0,
        "newBootCandidateObserved": False,
        "receiverExportProvenanceVerified": False,
        "completeReceiverWindowVerified": False,
        "incidentClosed": False,
        "originalHostRecoveryAccepted": False,
        "physicalPreLoginWitnessVerified": False,
        "serviceReadinessCertified": False,
        "automaticRecoveryAuthorized": False,
        "changesMade": False,
    }
    holds = set()
    try:
        start, end = utc(window_start), utc(now)
        if not timedelta(minutes=10) <= end - start <= timedelta(hours=1):
            raise ValueError("WINDOW")
        if (
            not isinstance(expected_commit, str)
            or not re.fullmatch(r"[a-f0-9]{40}", expected_commit)
            or not isinstance(rows, list)
            or len(rows) > 64
        ):
            raise ValueError("CONTRACT")
    except (ValueError, TypeError, OverflowError):
        result["holds"] = ["REVIEW_CONTRACT_INVALID"]
        return result
    seen = set()
    samples = []
    for row in rows:
        try:
            if not isinstance(row, dict):
                raise ValueError("ROW")
            received, recorded = utc(row["received_at"]), utc(row["recorded_at"])
            if not start <= received <= end:
                raise ValueError("WINDOW")
            if not timedelta(0) <= received - recorded <= timedelta(seconds=60):
                raise ValueError("JOIN_TIME")
            if (
                row.get("app_id") != "rosevear-ai-hub"
                or row.get("protocol_version") != "1.2"
                or row.get("source_commit") != expected_commit
                or row.get("telemetry_source_commit") != expected_commit
                or not all(row.get(field) is True for field in VERIFIED)
                or row.get("telemetry_boot_time_ms") != row.get("observed_boot_time_ms")
            ):
                raise ValueError("ADMISSION")
            for field in IDS:
                identifier = row[field]
                if not uuid4(identifier) or identifier in seen:
                    raise ValueError("IDENTITY")
                seen.add(identifier)
            raw = row["observed_boot_time_ms"]
            if not (
                type(raw) is int
                or isinstance(raw, str) and re.fullmatch(r"[0-9]{1,16}", raw)
            ):
                raise ValueError("BOOT")
            boot = int(raw)
            if not 0 < boot <= int(recorded.timestamp() * 1000):
                raise ValueError("BOOT")
            samples.append((received, boot))
        except (ValueError, TypeError, KeyError, OverflowError):
            holds.add("INVALID_OR_UNMATCHED_RECEIVER_ROW")
    samples.sort()
    result["acceptedRowCount"] = len(samples)
    if not samples:
        result["state"] = "NO_RECEIPT_EVIDENCE"
        holds.add("RECEIVER_HISTORY_REQUIRED")
    else:
        times = [sample[0] for sample in samples]
        age = (end - times[-1]).total_seconds()
        result["latestAgeSeconds"] = int(age)
        gaps = [
            i for i in range(1, len(times))
            if (times[i] - times[i - 1]).total_seconds() > INCIDENT_GAP_SECONDS412
        ]
        result["gapCount"] = len(gaps)
        if len(set(times)) != len(times):
            holds.add("DUPLICATE_RECEIPT_TIMESTAMPS")
        # A leading empty interval may be a partial export, not a proven outage.
        if (times[0] - start).total_seconds() > INCIDENT_GAP_SECONDS412:
            holds.add("LEADING_WINDOW_COVERAGE_UNCONFIRMED")
        suffix = samples[gaps[-1]:] if gaps else samples
        result["recoverySampleCount"] = len(suffix)
        sustained = (
            len(suffix) >= 3
            and (suffix[-1][0] - suffix[0][0]).total_seconds() >= 120
            and age <= INCIDENT_GAP_SECONDS412
        )
        # Compare each boot against the current epoch, not against a moving
        # neighbor that could conceal accumulated clock drift.
        latest_boot = samples[-1][1]
        prefix = 0
        for _, boot in reversed(samples):
            if abs(boot - latest_boot) > BOOT_JITTER_MS412:
                break
            prefix += 1
        if prefix < len(samples):
            prior = samples[-prefix - 1]
            first = samples[-prefix]
            candidate = (
                prefix >= 2
                and latest_boot - prior[1] >= MIN_NEW_BOOT_MS412
                and int(prior[0].timestamp() * 1000) < latest_boot
                <= int(first[0].timestamp() * 1000)
            )
            result["newBootCandidateObserved"] = candidate
            holds.add("INDEPENDENT_NEW_BOOT_OR_EPOCH_REVIEW_REQUIRED")
        if age > INCIDENT_GAP_SECONDS412:
            result["state"] = "RECEIVER_OVERDUE_REVIEW_REQUIRED"
            holds.add("LATEST_RECEIPT_OVERDUE")
        elif holds:
            result["state"] = "RECEIVER_EVIDENCE_HOLD"
        elif gaps and sustained:
            result["state"] = "RECEIPT_CADENCE_RESTORED_FIELD_HOLD"
        elif gaps:
            result["state"] = "RECOVERY_CADENCE_UNCONFIRMED"
            holds.add("SUSTAINED_RECOVERY_NOT_ESTABLISHED")
        elif sustained:
            result["state"] = "SUPPLIED_RECEIPT_CADENCE_CURRENT"
        else:
            result["state"] = "INSUFFICIENT_CADENCE_EVIDENCE"
            holds.add("SUSTAINED_CADENCE_NOT_ESTABLISHED")
    # Receipt cadence cannot establish authenticated HA/MQTT, camera, HTTPS,
    # installed release, safe rollback, or physical pre-login recovery.
    holds.add("INDEPENDENT_ORIGINAL_HOST_FIELD_ACCEPTANCE_REQUIRED")
    result["holds"] = sorted(holds)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rows", type=Path, required=True)
    parser.add_argument("--phase", choices=("cutover", "rollback", "incident"), required=True)
    parser.add_argument("--baseline-commit")
    parser.add_argument("--expected-commit", required=True)
    parser.add_argument("--before-commit", help="Required for rollback review")
    parser.add_argument("--boundary")
    parser.add_argument("--window-start", help="Required UTC start for incident review")
    args = parser.parse_args()
    if args.phase == "incident":
        if not args.window_start:
            parser.error("--window-start is required for incident review")
    elif not args.baseline_commit or not args.boundary:
        parser.error("--baseline-commit and --boundary are required for cutover/rollback")
    try:
        if args.rows.is_symlink() or args.rows.stat().st_size > 131072:
            raise ValueError("EXPORT_INVALID")
        rows = json.loads(args.rows.read_bytes())
        now = datetime.now(timezone.utc).isoformat()
        if args.phase == "incident":
            report = assess_incidents412(
                rows, expected_commit=args.expected_commit,
                window_start=args.window_start, now=now,
            )
        else:
            report = review(
                rows, phase=args.phase, baseline_commit=args.baseline_commit,
                expected_commit=args.expected_commit, boundary=args.boundary,
                before_commit=args.before_commit, now=now,
            )
    except (OSError, ValueError, TypeError):
        print("HOLD_BUILD411_RECEIVER_EXPORT_INVALID")
        return 2
    print(json.dumps(report, sort_keys=True))
    if args.phase == "incident":
        # Even restored receipt cadence must not exit as field acceptance.
        return 2
    return 0 if report["suppliedReceiverRowsConsistent"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
