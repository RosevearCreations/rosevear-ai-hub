"""Build 424: separately approved dependency export recovery, never live restore."""

from __future__ import annotations

import hashlib
import json
import os
import re
import tarfile
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path

from rosevear_ai_hub.backup import (
    CHUNK,
    MAX_FILE_BYTES,
    BackupError,
    _decrypt,
    _encrypt,
    _passphrase,
    _sha256,
)
from rosevear_ai_hub.backup_custody397 import digest, plain_path

KINDS = {"home_assistant_export", "offline_vm_export", "reviewed_config_export"}
MANIFEST = "dependency-manifest.json"
PAYLOAD = "dependency-export.bin"
SHA = re.compile(r"^[a-f0-9]{64}$")


def _export_time(value: str, now: datetime) -> datetime:
    observed = datetime.fromisoformat(value)
    if observed.tzinfo is None or observed > now:
        raise BackupError("HOLD_EXPORT_TIME")
    return observed.astimezone(UTC)


def _restore_dependency(
    archive: Path, secret: bytes, scratch: Path, expected: str
) -> dict:
    started = time.monotonic()
    at = datetime.now(UTC)
    if not SHA.fullmatch(expected) or digest(archive) != expected:
        raise BackupError("HOLD_DEPENDENCY_ARCHIVE_DIGEST")
    with tempfile.TemporaryDirectory(dir=scratch, prefix="dependency424-") as temp:
        area = Path(temp)
        tar_path = area / "archive.tar.gz"
        _decrypt(archive, tar_path, _passphrase(secret))
        with tarfile.open(tar_path, "r:gz") as tar:
            manifest = tar.next()
            if (
                manifest is None
                or manifest.name != MANIFEST
                or not manifest.isfile()
                or not 0 < manifest.size <= 4096
            ):
                raise BackupError("HOLD_DEPENDENCY_MANIFEST")
            stream = tar.extractfile(manifest)
            if stream is None:
                raise BackupError("HOLD_DEPENDENCY_MANIFEST")
            metadata = json.loads(stream.read(4097))
            if (
                not isinstance(metadata, dict)
                or set(metadata) != {"schema", "kind", "exported_at", "size", "sha256"}
                or metadata["schema"] != "rosevear.hub.dependency424.v1"
                or metadata["kind"] not in KINDS
                or type(metadata["size"]) is not int
                or not 0 < metadata["size"] <= MAX_FILE_BYTES
                or not isinstance(metadata["sha256"], str)
                or not SHA.fullmatch(metadata["sha256"])
            ):
                raise BackupError("HOLD_DEPENDENCY_METADATA")
            exported = _export_time(metadata["exported_at"], at)
            entry = tar.next()
            if (
                entry is None
                or entry.name != PAYLOAD
                or not entry.isfile()
                or entry.size != metadata["size"]
            ):
                raise BackupError("HOLD_DEPENDENCY_PAYLOAD")
            content = tar.extractfile(entry)
            if content is None:
                raise BackupError("HOLD_DEPENDENCY_PAYLOAD")
            restored = area / "restored.bin"
            copied = 0
            with restored.open("xb") as writer:
                while block := content.read(CHUNK):
                    copied += len(block)
                    if copied > metadata["size"]:
                        raise BackupError("HOLD_DEPENDENCY_SIZE")
                    writer.write(block)
            if tar.next() is not None:
                raise BackupError("HOLD_UNEXPECTED_DEPENDENCY_MEMBER")
            if _sha256(restored) != (metadata["size"], metadata["sha256"]):
                raise BackupError("HOLD_DEPENDENCY_RESTORE_DIGEST")
        if digest(archive) != expected:
            raise BackupError("HOLD_DEPENDENCY_ARCHIVE_CHANGED")
    return {
        "schema": "rosevear.hub.dependency-rehearsal424.v1",
        "status": "EXPORT_BYTES_RESTORED",
        "kind": metadata["kind"],
        "archive_sha256": expected,
        "verified_bytes": copied,
        "owner_declared_export_age_seconds": int((at - exported).total_seconds()),
        "isolated_restore_seconds": round(time.monotonic() - started, 3),
        "scratch_cleanup_verified": not Path(temp).exists(),
        "service_start_verified": False,
        "rpo_certified": False,
        "rto_certified": False,
        "different_physical_machine_verified": False,
        "live_restore_performed": False,
    }


def verify_dependency(
    archive: Path, secret: bytes, scratch: Path, expected: str
) -> dict:
    archive = plain_path(archive)
    scratch = plain_path(scratch, directory=True)
    if (
        archive.suffix != ".hubdependency"
        or scratch == archive.parent
        or scratch.is_relative_to(archive.parent)
    ):
        raise BackupError("HOLD_SEPARATE_DEPENDENCY_SCRATCH")
    return _restore_dependency(archive, secret, scratch, expected)


def create_dependency(
    source: Path,
    destination: Path,
    secret: bytes,
    scratch: Path,
    *,
    kind: str,
    exported_at: str,
    approved: bool = False,
) -> dict:
    if not approved or kind not in KINDS:
        raise BackupError("HOLD_EXPLICIT_DEPENDENCY_APPROVAL")
    exported = _export_time(exported_at, datetime.now(UTC))
    source = plain_path(source)
    parent = plain_path(destination.parent, directory=True)
    scratch = plain_path(scratch, directory=True)
    destination = parent / destination.name
    if (
        destination.suffix != ".hubdependency"
        or destination.exists()
        or destination.is_symlink()
        or parent == source.parent
        or scratch == parent
        or scratch.is_relative_to(parent)
        or scratch == source.parent
        or scratch.is_relative_to(source.parent)
        or source.name.lower().endswith((".pem", ".key", ".dpapi", ".env", ".vdi", ".vhdx"))
    ):
        raise BackupError("HOLD_DEPENDENCY_PATH_OR_TYPE")
    allowed = {
        "home_assistant_export": {".tar"},
        "offline_vm_export": {".ova"},
        "reviewed_config_export": {".zip"},
    }
    if source.suffix.lower() not in allowed[kind]:
        raise BackupError("HOLD_DEPENDENCY_EXPORT_FORMAT")
    secret = _passphrase(secret)
    size, source_sha = _sha256(source)
    if size == 0:
        raise BackupError("HOLD_EMPTY_EXPORT")
    with tempfile.TemporaryDirectory(dir=scratch, prefix="dependency424-create-") as temp:
        area = Path(temp)
        staged = area / PAYLOAD
        copied_hash = hashlib.sha256()
        copied = 0
        with source.open("rb") as reader, staged.open("xb") as writer:
            while block := reader.read(CHUNK):
                copied += len(block)
                if copied > size:
                    raise BackupError("HOLD_EXPORT_CHANGED")
                copied_hash.update(block)
                writer.write(block)
        if copied != size or copied_hash.hexdigest() != source_sha:
            raise BackupError("HOLD_EXPORT_CHANGED")
        if _sha256(source) != (size, source_sha):
            raise BackupError("HOLD_EXPORT_CHANGED")
        metadata = {
            "schema": "rosevear.hub.dependency424.v1",
            "kind": kind,
            "exported_at": exported.isoformat(),
            "size": size,
            "sha256": source_sha,
        }
        manifest = area / MANIFEST
        manifest.write_text(json.dumps(metadata, sort_keys=True), encoding="utf-8")
        tar_path = area / "archive.tar.gz"
        with tarfile.open(tar_path, "w:gz") as tar:
            tar.add(manifest, arcname=MANIFEST, recursive=False)
            tar.add(staged, arcname=PAYLOAD, recursive=False)
        with tempfile.TemporaryDirectory(dir=parent, prefix=".dependency424-") as final:
            encrypted = Path(final) / "archive.tmp"
            _encrypt(tar_path, encrypted, secret)
            expected = digest(encrypted)
            report = _restore_dependency(encrypted, secret, scratch, expected)
            if _sha256(source) != (size, source_sha):
                raise BackupError("HOLD_EXPORT_CHANGED")
            os.link(encrypted, destination)
    report["creation_scratch_cleanup_verified"] = not Path(temp).exists()
    return report
