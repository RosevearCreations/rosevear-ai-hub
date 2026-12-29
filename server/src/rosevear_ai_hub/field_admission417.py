"""Counterpart reference implementation, not an enrolled or deployed service.

Only trusted adapters supply the channel, approved expectations, clock and
receiver key. Never mount this primitive on a TEST route. The SQLite store is
for isolated conformance testing; real provider custody remains separate.
"""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from rosevear_ai_hub import field_evidence416 as contract
from rosevear_ai_hub.service_identity347 import (
    Channel347,
    Registry347,
    _canonical,
    _digest,
    _sha,
)


class FieldAdmission417:
    """Explicit isolated ledger; no automatic enrollment, route or network."""

    def __init__(self, path: Path):
        self.path = path

    def initialize(self) -> bool:
        """Explicit reference-store provisioning, never called by admission."""
        try:
            if self.path.is_symlink() or not self.path.parent.is_dir():
                return False
            with closing(sqlite3.connect(self.path, timeout=3)) as db, db:
                db.execute("PRAGMA synchronous=FULL")
                db.execute("""CREATE TABLE IF NOT EXISTS field_challenge417 (
                    challenge TEXT PRIMARY KEY,
                    handoff_sha TEXT NOT NULL,
                    manifest_sha TEXT NOT NULL,
                    issued_ms INTEGER NOT NULL,
                    expires_ms INTEGER NOT NULL
                )""")
                db.execute("""CREATE TABLE IF NOT EXISTS field_receipt417 (
                    receipt_id TEXT PRIMARY KEY,
                    challenge TEXT NOT NULL UNIQUE,
                    handoff_sha TEXT NOT NULL UNIQUE,
                    offer_sha TEXT NOT NULL UNIQUE,
                    signed_receipt TEXT NOT NULL,
                    committed_record TEXT NOT NULL
                )""")
            return True
        except (OSError, sqlite3.Error):
            return False

    def _open(self, *, readonly: bool = False) -> sqlite3.Connection:
        if self.path.is_symlink() or not self.path.is_file():
            raise ValueError("REFERENCE_LEDGER_NOT_PROVISIONED")
        mode = "ro" if readonly else "rw"
        db = sqlite3.connect(self.path.resolve().as_uri() + "?mode=" + mode, uri=True, timeout=3)
        try:
            if readonly:
                db.execute("PRAGMA query_only=ON")
            else:
                db.execute("PRAGMA synchronous=FULL")
            return db
        except sqlite3.Error:
            db.close()
            raise

    def provision_challenge(
        self,
        *,
        challenge: str,
        handoff_sha: str,
        manifest_sha: str,
        now_ms: int,
        expires_ms: int,
    ) -> bool:
        """Trusted receiver administration only; never accepts a caller grant."""
        if not (
            all(_sha(v) for v in (challenge, handoff_sha, manifest_sha))
            and len({challenge, handoff_sha, manifest_sha}) == 3
            and type(now_ms) is int
            and type(expires_ms) is int
            and 0 < now_ms < expires_ms <= now_ms + contract.MAX_AGE_MS
        ):
            return False
        try:
            with closing(self._open()) as db, db:
                db.execute(
                    "INSERT INTO field_challenge417 VALUES(?,?,?,?,?)",
                    (challenge, handoff_sha, manifest_sha, now_ms, expires_ms),
                )
            return True
        except (OSError, ValueError, sqlite3.Error):
            return False

    @staticmethod
    def _receipt_valid(signed: Any, record: Any, offer: Any, expected: dict[str, Any]) -> bool:
        try:
            p = contract._payload(
                signed,
                contract.RECEIPT_FIELDS,
                contract.RECEIPT_SCHEMA,
                contract.RECEIVER,
                contract.SOURCE,
                **expected,
            )
            projected = contract.committed_record416(p)
            receipt_id = UUID(p["receiptId"])
            return (
                receipt_id.version == 4
                and str(receipt_id) == p["receiptId"]
                and type(p["committedAtMs"]) is int
                and offer["payload"]["issuedAtMs"] <= p["committedAtMs"] <= p["issuedAtMs"]
                and p["issuedAtMs"] < offer["payload"]["expiresAtMs"]
                and p["offerDigest"] == _digest(offer)
                and _canonical(record) == _canonical(projected)
                and p["recordDigest"] == _digest(projected)
            )
        except (ValueError, TypeError, KeyError, AttributeError, OverflowError):
            return False

    def admit(
        self,
        offer: Any,
        *,
        registry: Registry347,
        channel: Channel347,
        handoff_sha: str,
        manifest_sha: str,
        challenge: str,
        now_ms: int,
        receiver_key: Ed25519PrivateKey,
        receiver_key_id: str,
    ) -> dict[str, Any]:
        """Atomically consume a provisioned challenge and store one signed receipt."""
        report = {
            "state": "HOLD",
            "referenceReceiptCommitted": False,
            "idempotentRetry": False,
            "liveReceiverDeploymentVerified": False,
            "operationalFieldAcknowledgementVerified": False,
            "automaticRecoveryAuthorized": False,
        }
        if not (
            isinstance(channel, Channel347)
            and channel.verified_tls is True
            and channel.authenticated_peer == contract.SOURCE
            and channel.recipient_service == contract.RECEIVER
            and isinstance(receiver_key, Ed25519PrivateKey)
        ):
            return {**report, "reason": "TRUSTED_ADAPTER_OR_RECEIVER_KEY_REQUIRED"}
        expected = {
            "registry": registry,
            "handoff_sha": handoff_sha,
            "manifest_sha": manifest_sha,
            "challenge": challenge,
            "now_ms": now_ms,
        }
        try:
            p = contract.verify_offer416(offer, **expected)
            offer_sha = _digest(offer)
            with closing(self._open()) as db, db:
                db.execute("BEGIN IMMEDIATE")
                grant = db.execute(
                    """SELECT handoff_sha,manifest_sha,issued_ms,expires_ms
                    FROM field_challenge417 WHERE challenge=?""",
                    (challenge,),
                ).fetchone()
                if not (
                    grant
                    and grant[:2] == (handoff_sha, manifest_sha)
                    and grant[2] <= p["issuedAtMs"] <= now_ms < grant[3]
                ):
                    raise ValueError("CHALLENGE_NOT_AUTHORIZED_OR_EXPIRED")
                existing = db.execute(
                    """SELECT challenge,handoff_sha,offer_sha,receipt_id,
                    signed_receipt,committed_record
                    FROM field_receipt417 WHERE handoff_sha=? OR challenge=?""",
                    (handoff_sha, challenge),
                ).fetchall()
                retry = bool(existing)
                if retry:
                    if len(existing) != 1 or existing[0][:3] != (challenge, handoff_sha, offer_sha):
                        raise ValueError("CONFLICTING_REPLAY")
                    signed = json.loads(existing[0][4])
                    record = json.loads(existing[0][5])
                    if existing[0][3] != signed["payload"]["receiptId"]:
                        raise ValueError("RECEIPT_INDEX_MISMATCH")
                else:
                    receipt = {
                        **p,
                        "schema": contract.RECEIPT_SCHEMA,
                        "issuer": contract.RECEIVER,
                        "audience": contract.SOURCE,
                        "keyId": receiver_key_id,
                        "issuedAtMs": now_ms,
                        "expiresAtMs": min(p["expiresAtMs"], grant[3]),
                        "receiptId": str(uuid4()),
                        "offerDigest": offer_sha,
                        "committedAtMs": now_ms,
                    }
                    record = contract.committed_record416(receipt)
                    receipt["recordDigest"] = _digest(record)
                    signed = {
                        "payload": receipt,
                        "signature": receiver_key.sign(_canonical(receipt)).hex(),
                    }
                if not self._receipt_valid(signed, record, offer, expected):
                    raise ValueError("RECEIVER_RECEIPT_SIGNATURE_OR_RECORD_INVALID")
                if not retry:
                    db.execute(
                        "INSERT INTO field_receipt417 VALUES(?,?,?,?,?,?)",
                        (
                            signed["payload"]["receiptId"],
                            challenge,
                            handoff_sha,
                            offer_sha,
                            _canonical(signed).decode("ascii"),
                            _canonical(record).decode("ascii"),
                        ),
                    )
            # Return only after the transaction context has successfully committed.
            return {
                **report,
                "state": "REFERENCE_COMMITTED_RECEIPT",
                "referenceReceiptCommitted": True,
                "idempotentRetry": retry,
                "receipt": signed,
            }
        except (
            OSError,
            sqlite3.Error,
            ValueError,
            TypeError,
            KeyError,
            AttributeError,
            OverflowError,
        ):
            return {**report, "reason": "ADMISSION_OR_DURABLE_COMMIT_REJECTED"}

    def readback(
        self,
        offer: Any,
        *,
        registry: Registry347,
        channel: Channel347,
        handoff_sha: str,
        manifest_sha: str,
        challenge: str,
        receipt_id: str,
        now_ms: int,
    ) -> dict[str, Any] | None:
        """Separate read-only connection; only the trusted auditor scope can read."""
        if not (
            isinstance(channel, Channel347)
            and channel.verified_tls is True
            and channel.authenticated_peer == contract.AUDITOR
            and channel.recipient_service == contract.RECEIVER
            and type(receipt_id) is str
            and len(receipt_id) == 36
        ):
            return None
        expected = {
            "registry": registry,
            "handoff_sha": handoff_sha,
            "manifest_sha": manifest_sha,
            "challenge": challenge,
            "now_ms": now_ms,
        }
        try:
            p = contract.verify_offer416(offer, **expected)
            with closing(self._open(readonly=True)) as db:
                row = db.execute(
                    # Read authorization and evidence from the same database snapshot.
                    """SELECT r.signed_receipt,r.committed_record FROM field_receipt417 r
                    JOIN field_challenge417 c ON c.challenge=r.challenge
                    AND c.handoff_sha=r.handoff_sha
                    WHERE r.receipt_id=? AND r.challenge=? AND r.handoff_sha=? AND r.offer_sha=?
                    AND c.manifest_sha=? AND c.issued_ms<=? AND c.expires_ms>?""",
                    (
                        receipt_id,
                        challenge,
                        handoff_sha,
                        _digest(offer),
                        manifest_sha,
                        p["issuedAtMs"],
                        now_ms,
                    ),
                ).fetchone()
            if row is None:
                return None
            signed, record = map(json.loads, row)
            if (
                not self._receipt_valid(signed, record, offer, expected)
                or signed["payload"]["receiptId"] != receipt_id
            ):
                return None
            return {
                "receipt": signed,
                "record": record,
                "recordDigest": _digest(record),
                "referenceReadbackOnly": True,
                "independentLiveCustodyVerified": False,
            }
        except (OSError, sqlite3.Error, ValueError, TypeError, KeyError, OverflowError):
            return None
