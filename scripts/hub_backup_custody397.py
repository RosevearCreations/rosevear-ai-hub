"""Build 397: explicit local backup/copy commands using existing DPAPI custody."""

from __future__ import annotations

import argparse
import getpass
import json
import os
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

import hub_release_manager as releases
from hub_private_backup import protect, secure_folder


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["inspect", "daily", "copy", "offline-verify"])
    parser.add_argument("--repo-root", type=Path)
    parser.add_argument("--evidence", type=Path)
    parser.add_argument("--destination", type=Path)
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--sha256")
    parser.add_argument("--scratch", type=Path)
    args = parser.parse_args()
    if os.name != "nt":
        raise ValueError("HOLD_WINDOWS_OPERATOR_REQUIRED")
    if args.action == "offline-verify":
        if not (args.archive and args.sha256 and args.scratch and sys.stdin.isatty()):
            raise ValueError("HOLD_INTERACTIVE_OFFLINE_RESTORE_INPUT_REQUIRED")
        from rosevear_ai_hub.backup_custody397 import plain_path, verify_existing_copy

        parent = plain_path(args.scratch, directory=True)
        secret = getpass.getpass("Recovery passphrase (local only): ").encode()
        with tempfile.TemporaryDirectory(prefix="hub397-", dir=parent) as temp:
            secure_folder(Path(temp))
            report = verify_existing_copy(args.archive, args.sha256, secret, Path(temp))
        report["scratch_cleanup_verified"] = not Path(temp).exists()
        print(json.dumps(report))
        return
    if not args.repo_root:
        raise ValueError("HOLD_EXISTING_ROOT_REQUIRED")
    root = args.repo_root.resolve(strict=True)
    sys.path.insert(0, str(root / "server/src"))
    from rosevear_ai_hub.backup_custody397 import copy_and_verify, freshness_review, plain_path

    home = plain_path(root / "logs/private-recovery", directory=True)
    if not home.is_relative_to(root):
        raise ValueError("HOLD_PRIVATE_RECOVERY_ROOT")
    records = []
    entries = sorted(home.glob("hub-*-verified.json"), reverse=True)
    # Bounded readback; do not hash years of large archives on each daily pass.
    for entry in entries[:7]:
        try:
            if plain_path(entry).stat().st_size > 32768:
                continue
            record = releases.verify_backup(entry, max_hours=24 * 3660)
            records.append(record)
        except (OSError, ValueError, KeyError, TypeError, releases.Refusal):
            continue
    report = freshness_review(records, datetime.now(UTC))
    report["metadata_candidates"] = len(entries)
    report["readback_sample_limit"] = 7
    report["retention_review_complete"] = len(entries) <= 7
    if args.action == "inspect":
        print(json.dumps(report))
        return
    manager = releases.Manager(root)
    with releases.controller_lock(manager.home / "maintenance.lock"):
        if args.action == "daily":
            if report["local_freshness"] == "WITHIN_24_HOURS":
                print(json.dumps({**report, "action": "RECENT_BACKUP_REUSED"}))
                return
            # The helper inherits a private temporary root for its plaintext work.
            with tempfile.TemporaryDirectory(prefix="hub397-backup-", dir=home) as temp:
                secure_folder(Path(temp))
                previous = os.environ.get("TEMP"), os.environ.get("TMP")
                try:
                    os.environ["TEMP"] = os.environ["TMP"] = temp
                    manager.fresh_backup()
                finally:
                    for key, value in zip(("TEMP", "TMP"), previous):
                        if value is None:
                            os.environ.pop(key, None)
                        else:
                            os.environ[key] = value
            print(
                json.dumps(
                    {
                        "action": "LOCAL_BACKUP_CREATED_AND_RESTORE_VERIFIED",
                        "off_machine_copy_independently_witnessed": False,
                    }
                )
            )
            return
        if not (args.evidence and args.destination):
            raise ValueError("HOLD_EXPLICIT_COPY_DESTINATION_REQUIRED")
        evidence = plain_path(args.evidence)
        if evidence.parent != home:
            raise ValueError("HOLD_LOCAL_EVIDENCE_REQUIRED")
        record = releases.verify_backup(evidence, max_hours=24 * 3660)
        destination = plain_path(args.destination, directory=True)
        if destination.is_relative_to(root):
            raise ValueError("HOLD_DESTINATION_OUTSIDE_LIVE_ROOT_REQUIRED")
        key = plain_path(home / "backup-key.dpapi")
        secret = protect(key.read_bytes(), decrypt=True)
        with tempfile.TemporaryDirectory(prefix="hub397-", dir=home) as temp:
            secure_folder(Path(temp))
            result = copy_and_verify(
                home / record["archive_filename"],
                destination,
                record["archive_sha256"],
                secret,
                Path(temp),
            )
        result["scratch_cleanup_verified"] = not Path(temp).exists()
        name = evidence.stem + "-custody397.json"
        with (home / name).open("x", encoding="utf-8") as writer:
            json.dump(result, writer, indent=2)
        print(json.dumps(result))


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print("BACKUP397_HOLD: " + type(error).__name__, file=sys.stderr)
        raise SystemExit(1) from None
