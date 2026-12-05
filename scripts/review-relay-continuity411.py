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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rows", type=Path, required=True)
    parser.add_argument("--phase", choices=("cutover", "rollback"), required=True)
    parser.add_argument("--baseline-commit", required=True)
    parser.add_argument("--expected-commit", required=True)
    parser.add_argument("--before-commit", help="Required for rollback review")
    parser.add_argument("--boundary", required=True)
    args = parser.parse_args()
    try:
        if args.rows.is_symlink() or args.rows.stat().st_size > 131072:
            raise ValueError("EXPORT_INVALID")
        rows = json.loads(args.rows.read_bytes())
        report = review(
            rows, phase=args.phase, baseline_commit=args.baseline_commit,
            expected_commit=args.expected_commit, boundary=args.boundary,
            before_commit=args.before_commit,
            now=datetime.now(timezone.utc).isoformat(),
        )
    except (OSError, ValueError, TypeError):
        print("HOLD_BUILD411_RECEIVER_EXPORT_INVALID")
        return 2
    print(json.dumps(report, sort_keys=True))
    return 0 if report["suppliedReceiverRowsConsistent"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
