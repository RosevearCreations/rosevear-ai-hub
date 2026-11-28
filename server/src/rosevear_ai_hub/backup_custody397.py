"""Build 397: verified encrypted archive copy and independent recovery rehearsal.

Never restore into the live Hub, delete a retained archive, or copy a key.
A different volume or a successful restore is not independent host attestation.
"""

from __future__ import annotations

import hashlib
import os
import re
import stat
from datetime import UTC, datetime, timedelta
from pathlib import Path

from rosevear_ai_hub.disaster_recovery import drill_archive

CHUNK = 1024 * 1024
MAX_ARCHIVE = 9 * 1024**3
SHA = re.compile(r"^[0-9a-f]{64}$")


class CustodyHold(ValueError):
    """Fixed non-secret refusal."""


def plain_path(path: Path, directory: bool = False) -> Path:
    path = path.absolute()
    for component in (path, *path.parents):
        info = component.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 1024:
            raise CustodyHold("HOLD_LINK_OR_REPARSE_POINT")
    if not (path.is_dir() if directory else path.is_file()):
        raise CustodyHold("HOLD_INVALID_CUSTODY_PATH")
    return path.resolve(strict=True)


def digest(path: Path) -> str:
    value = hashlib.sha256()
    size = 0
    with path.open("rb") as stream:
        while block := stream.read(CHUNK):
            size += len(block)
            if size > MAX_ARCHIVE:
                raise CustodyHold("HOLD_ARCHIVE_SIZE")
            value.update(block)
    return value.hexdigest()


def verify_existing_copy(
    archive: Path, expected: str, secret: bytes, scratch: Path
) -> dict:
    archive = plain_path(archive)
    scratch = plain_path(scratch, directory=True)
    if archive.suffix != ".hubbackup" or not SHA.fullmatch(expected):
        raise CustodyHold("HOLD_ARCHIVE_IDENTITY")
    if scratch == archive.parent or scratch.is_relative_to(archive.parent):
        raise CustodyHold("HOLD_SEPARATE_PRIVATE_SCRATCH_REQUIRED")
    if digest(archive) != expected:
        raise CustodyHold("HOLD_ARCHIVE_HASH_MISMATCH")
    restored = drill_archive(archive, secret, scratch)
    if (
        restored.get("status") != "pass"
        or restored.get("drill_type") != "operator_archive"
        or restored.get("sqlite_integrity") != "ok"
        or restored.get("archive_sha256") != expected
        or digest(archive) != expected
    ):
        raise CustodyHold("HOLD_RESTORE_READBACK")
    return {
        "schema": "rosevear.hub.backup-custody397.v1",
        "status": "COPY_RESTORE_VERIFIED",
        "checked_at_utc": datetime.now(UTC).isoformat(),
        "archive_sha256": expected,
        "sqlite_integrity": "ok",
        "verified_files": restored["verified_files"],
        "live_restore_performed": False,
        "different_physical_machine_verified": False,
        "off_machine_copy_independently_witnessed": False,
        "automatic_deletion_performed": False,
    }


def copy_and_verify(
    source: Path,
    destination: Path,
    expected: str,
    secret: bytes,
    scratch: Path,
    *,
    require_distinct_volume: bool = True,
) -> dict:
    source = plain_path(source)
    destination = plain_path(destination, directory=True)
    if destination == source.parent or destination.is_relative_to(source.parent):
        raise CustodyHold("HOLD_SEPARATE_COPY_DESTINATION")
    different_volume = source.stat().st_dev != destination.stat().st_dev
    if require_distinct_volume and not different_volume:
        raise CustodyHold("HOLD_DISTINCT_VOLUME_REQUIRED")
    if source.suffix != ".hubbackup" or not SHA.fullmatch(expected):
        raise CustodyHold("HOLD_ARCHIVE_IDENTITY")
    if digest(source) != expected:
        raise CustodyHold("HOLD_SOURCE_HASH_MISMATCH")
    target = destination / source.name
    # Exclusive creation protects existing archives even on filesystems without
    # hard-link support. An interrupted/failed copy has no acceptance record.
    with source.open("rb") as reader, target.open("xb") as writer:
        size = 0
        while block := reader.read(CHUNK):
            size += len(block)
            if size > MAX_ARCHIVE:
                raise CustodyHold("HOLD_ARCHIVE_SIZE")
            writer.write(block)
        writer.flush()
        os.fsync(writer.fileno())
    if digest(source) != expected or source.samefile(target):
        raise CustodyHold("HOLD_SOURCE_CHANGED")
    result = verify_existing_copy(target, expected, secret, scratch)
    if digest(source) != expected:
        raise CustodyHold("HOLD_SOURCE_CHANGED")
    result["distinct_volume_observed"] = different_volume
    result["source_archive_preserved"] = True
    return result


def freshness_review(records: list[dict], now: datetime) -> dict:
    """Summarize verified metadata; timestamps alone never establish recoverability."""
    local_times = []
    for record in records:
        if (
            record.get("status") != "pass"
            or record.get("drill_type") != "operator_archive"
            or record.get("sqlite_integrity") != "ok"
            or record.get("scratch_cleanup_verified") is not True
            or record.get("restore_to_live_installation") is not False
        ):
            continue
        try:
            observed = datetime.fromisoformat(record["completed_at_utc"])
            if observed.tzinfo and observed <= now:
                local_times.append(observed)
        except (KeyError, TypeError, ValueError):
            continue
    newest = max(local_times, default=None)
    return {
        "verified_local_records": len(local_times),
        "latest_local_verification_utc": newest.isoformat() if newest else None,
        "local_freshness": (
            "WITHIN_24_HOURS"
            if newest and now - newest <= timedelta(hours=24)
            else "LOCAL_BACKUP_REVIEW_REQUIRED"
        ),
        "retention_review_records": sum(now - item > timedelta(days=180) for item in local_times),
        "off_machine_copy_independently_witnessed": False,
        "automatic_deletion_performed": False,
    }
