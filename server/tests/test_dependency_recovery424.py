"""Actual encrypted dependency export byte recovery, without live host access."""

from datetime import UTC, datetime, timedelta

import pytest

from rosevear_ai_hub.backup import BackupError
from rosevear_ai_hub.dependency_recovery424 import create_dependency, verify_dependency


def test_dependency424_create_offline_restore_and_no_overwrite(tmp_path):
    exports = tmp_path / "exports"
    exports.mkdir()
    source = exports / "ha.tar"
    source.write_bytes(b"synthetic separately exported archive")
    custody = tmp_path / "custody"
    custody.mkdir()
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    target = custody / "ha.hubdependency"
    secret = b"fixture recovery passphrase 424"
    kwargs = {
        "kind": "home_assistant_export",
        "exported_at": (datetime.now(UTC) - timedelta(hours=1)).isoformat(),
    }
    with pytest.raises(BackupError, match="APPROVAL"):
        create_dependency(source, target, secret, scratch, **kwargs)
    result = create_dependency(source, target, secret, scratch, approved=True, **kwargs)
    assert result["status"] == "EXPORT_BYTES_RESTORED"
    assert result["verified_bytes"] == source.stat().st_size
    assert result["owner_declared_export_age_seconds"] >= 3600
    assert result["isolated_restore_seconds"] >= 0
    assert result["rto_certified"] is False
    assert result["different_physical_machine_verified"] is False
    assert list(scratch.iterdir()) == []
    with pytest.raises(BackupError):
        create_dependency(source, target, secret, scratch, approved=True, **kwargs)
    source.unlink()
    expected = result["archive_sha256"]
    assert verify_dependency(target, secret, scratch, expected)["scratch_cleanup_verified"]
    with pytest.raises(BackupError):
        verify_dependency(target, b"wrong fixture recovery passphrase", scratch, expected)
    target.write_bytes(target.read_bytes() + b"tampered")
    with pytest.raises(BackupError, match="DIGEST"):
        verify_dependency(target, secret, scratch, expected)
    assert list(scratch.iterdir()) == []


def test_dependency424_rejects_live_disk_and_future_export(tmp_path):
    exports = tmp_path / "exports"
    exports.mkdir()
    source = exports / "live.vdi"
    source.write_bytes(b"fixture")
    custody = tmp_path / "custody"
    custody.mkdir()
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    target = custody / "vm.hubdependency"
    secret = b"fixture recovery passphrase 424"
    with pytest.raises(BackupError):
        create_dependency(
            source,
            target,
            secret,
            scratch,
            kind="offline_vm_export",
            exported_at=datetime.now(UTC).isoformat(),
            approved=True,
        )
    source = exports / "offline.ova"
    source.write_bytes(b"fixture")
    with pytest.raises(BackupError, match="EXPORT_TIME"):
        create_dependency(
            source,
            target,
            secret,
            scratch,
            kind="offline_vm_export",
            exported_at=(datetime.now(UTC) + timedelta(days=1)).isoformat(),
            approved=True,
        )
    assert not target.exists()
