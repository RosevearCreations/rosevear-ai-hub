"""Actual encrypted fixture archives, no original Windows data or devices."""

import sqlite3
from contextlib import closing
from datetime import UTC, datetime, timedelta

import pytest

from rosevear_ai_hub.backup import BackupError, create_backup
from rosevear_ai_hub.backup_custody397 import (
    CustodyHold,
    copy_and_verify,
    digest,
    freshness_review,
    verify_existing_copy,
)


@pytest.fixture
def archives(tmp_path):
    root = tmp_path / "hub"
    database = root / "data" / "rosevear_ai_hub.db"
    database.parent.mkdir(parents=True)
    with closing(sqlite3.connect(database)) as db:
        db.execute("CREATE TABLE fixture (value TEXT)")
        db.execute("INSERT INTO fixture VALUES ('original fixture')")
        db.commit()
    secret = b"synthetic archive recovery passphrase"
    source = tmp_path / "local" / "fixture.hubbackup"
    source.parent.mkdir()
    create_backup(root, source, secret)
    dest = tmp_path / "copy"
    dest.mkdir()
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    return source, dest, scratch, secret


def test_real_copy_restore_and_no_overwrite(archives):
    source, dest, scratch, secret = archives
    expected = digest(source)
    # CI uses one volume; this is not independent physical custody evidence.
    with pytest.raises(CustodyHold, match="DISTINCT_VOLUME"):
        copy_and_verify(source, dest, expected, secret, scratch)
    report = copy_and_verify(
        source, dest, expected, secret, scratch, require_distinct_volume=False
    )
    assert report["status"] == "COPY_RESTORE_VERIFIED"
    assert report["distinct_volume_observed"] is False
    assert report["off_machine_copy_independently_witnessed"] is False
    assert report["live_restore_performed"] is False
    target = dest / source.name
    assert digest(target) == expected == digest(source)
    assert list(scratch.iterdir()) == []
    with pytest.raises(FileExistsError):
        copy_and_verify(
            source, dest, expected, secret, scratch, require_distinct_volume=False
        )
    assert digest(target) == expected


def test_offline_readback_needs_no_original_file(archives):
    source, dest, scratch, secret = archives
    expected = digest(source)
    target = dest / source.name
    target.write_bytes(source.read_bytes())
    source.unlink()
    assert verify_existing_copy(target, expected, secret, scratch)["sqlite_integrity"] == "ok"
    with pytest.raises(BackupError):
        verify_existing_copy(target, expected, b"wrong fixture passphrase sufficiently long", scratch)
    target.write_bytes(target.read_bytes() + b"changed")
    with pytest.raises(CustodyHold, match="HASH_MISMATCH"):
        verify_existing_copy(target, expected, secret, scratch)


def test_freshness_never_claims_off_machine_custody():
    now = datetime.now(UTC)
    record = {
        "status": "pass",
        "drill_type": "operator_archive",
        "sqlite_integrity": "ok",
        "scratch_cleanup_verified": True,
        "restore_to_live_installation": False,
        "completed_at_utc": (now - timedelta(hours=1)).isoformat(),
    }
    report = freshness_review([record, {**record, "drill_type": "synthetic_only"}], now)
    assert report["verified_local_records"] == 1
    assert report["local_freshness"] == "WITHIN_24_HOURS"
    assert not report["off_machine_copy_independently_witnessed"]
    assert not report["automatic_deletion_performed"]
    assert freshness_review([], now)["local_freshness"] == "LOCAL_BACKUP_REVIEW_REQUIRED"
