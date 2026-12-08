"""Build 420: compare restored checkpoint with live data and rehearse exact candidate.

Read-only on live data. Does not stop writers, switch services or authorize migration.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from contextlib import closing
from pathlib import Path

import hub_release_manager as releases
import hub_schema_recovery394 as recovery
from hub_private_backup import secure_folder


def snapshot(path):
    with closing(recovery.readonly(path)) as db:
        db.execute("BEGIN")
        if not recovery.integrity(db):
            raise ValueError("HOLD_CHECKPOINT_INTEGRITY")
        schema = tuple(db.execute(
            "SELECT type, name, tbl_name, sql FROM sqlite_master "
            "WHERE name NOT LIKE 'sqlite_%' ORDER BY type, name"
        ))
        return recovery.revision(db), schema, recovery.table_state(db)


def compare_checkpoint(live, restored):
    if live.samefile(restored):
        raise ValueError("HOLD_DISTINCT_RESTORED_CHECKPOINT_REQUIRED")
    a, b = snapshot(live), snapshot(restored)
    if a[0] != recovery.SOURCE or b[0] != recovery.SOURCE:
        raise ValueError("HOLD_REVIEW_ACTUAL_SOURCE_REVISION")
    if a != b:
        raise ValueError("HOLD_RESTORED_CHECKPOINT_DIFFERS")
    return a


def verify_and_rehearse(live, restored, scratch, migrate):
    baseline = compare_checkpoint(live, restored)
    result = recovery.rehearse(restored, scratch, migrate)
    if compare_checkpoint(live, restored) != baseline:
        raise ValueError("HOLD_CHECKPOINT_CHANGED_DURING_REHEARSAL")
    return {
        **result,
        "restoredCheckpointMatchesLiveAtBothChecks": True,
        "independentBackupCustodyVerified": False,
        "writersStoppedVerified": False,
        "cutoverAuthorized": False,
        "nextStep": "SUPERVISED_FINAL_CHECKPOINT_AND_RUNTIME_SWITCH_REQUIRED",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, required=True)
    parser.add_argument("--restored-db", type=Path, required=True)
    parser.add_argument("--expected-commit", required=True)
    args = parser.parse_args()
    if sys.platform != "win32" or not releases.SHA.fullmatch(args.expected_commit):
        raise ValueError("HOLD_WINDOWS_AND_EXACT_GREEN_COMMIT_REQUIRED")
    root = args.repo_root.resolve(strict=True)
    sys.path.insert(0, str(root / "server/src"))
    from rosevear_ai_hub.backup_custody397 import plain_path

    manager = releases.Manager(root)
    live = plain_path(root / "data/rosevear_ai_hub.db")
    private = plain_path(root / "logs/private-recovery", directory=True)
    restored = plain_path(args.restored_db)
    if not restored.is_relative_to(private):
        raise ValueError("HOLD_RESTORED_DB_IN_EXISTING_PRIVATE_RECOVERY_REQUIRED")
    sha = args.expected_commit
    with releases.controller_lock(manager.home / "maintenance.lock"):
        if releases.green_main() != sha:
            raise ValueError("HOLD_APPROVED_MAIN_CHANGED")
        if recovery.journal_state(manager) not in {"MANAGED", "LEGACY", "SUPERVISED_BOOTSTRAP"}:
            raise ValueError("HOLD_ACTIVATION_JOURNAL")
        compare_checkpoint(live, restored)
        manifest = manager.prepare(sha, historical=True)
        manager.validate_database_config(sha)
        manager.manifest(sha)
        if manifest["schema_revision"] != recovery.TARGET:
            raise ValueError("HOLD_UNEXPECTED_TARGET_SCHEMA")
        slot = manager.slot(sha)
        python = slot / ".venv/Scripts/python.exe"

        def migrate(path):
            env = releases.clean_test_environment()
            env["DATABASE_URL"] = "sqlite:///" + path.as_posix()
            run = subprocess.run(
                [str(python), "-B", "-m", "alembic", "upgrade", recovery.TARGET],
                cwd=slot, env=env, capture_output=True, timeout=600, check=False,
            )
            if run.returncode:
                raise ValueError("HOLD_ISOLATED_MIGRATION_FAILED")

        with tempfile.TemporaryDirectory(prefix="cutover420-", dir=private) as temp:
            secure_folder(Path(temp))
            report = verify_and_rehearse(live, restored, Path(temp) / "candidate.sqlite3", migrate)
        if releases.green_main() != sha or Path(temp).exists():
            raise ValueError("HOLD_APPROVED_MAIN_OR_SCRATCH_CLEANUP")
        report.update({"approvedCommit": sha, "scratchCleanupVerified": True})
        print(json.dumps(report))


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print("CUTOVER420_HOLD: " + type(error).__name__, file=sys.stderr)
        raise SystemExit(1) from None
