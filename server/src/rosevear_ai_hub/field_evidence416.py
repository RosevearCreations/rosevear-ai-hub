"""Proposed dedicated field-evidence contract; no deployed receiver or network.

The source, receiver and independent readback auditor must use separately
enrolled keys. A validated bundle authenticates their claims, not physical
facts, live provider transport, or independent acquisition of the bundle.
"""

from __future__ import annotations

import re
from typing import Any
from uuid import UUID

from rosevear_ai_hub.master_transport352 import _verify_registry_signature
from rosevear_ai_hub.service_identity347 import Registry347, _digest, _sha

SOURCE = "rosevear-ai-hub"
RECEIVER = "ai-data-platform"
AUDITOR = "rosevear-comms-hub"
PURPOSE = "FIELD_EVIDENCE_DIGEST_CUSTODY_ONLY"
OFFER_SCHEMA = "rosevear.hub.field-evidence-offer416.v1"
RECEIPT_SCHEMA = "rosevear.master.field-evidence-receipt416.v1"
AUDIT_SCHEMA = "rosevear.comms.field-evidence-readback416.v1"
MAX_AGE_MS = 300_000
COMMON = {
    "schema",
    "issuer",
    "audience",
    "keyId",
    "purpose",
    "handoffDigest",
    "manifestDigest",
    "challenge",
    "issuedAtMs",
    "expiresAtMs",
    "authorizesAction",
    "customerDataIncluded",
}
OFFER_FIELDS = COMMON
RECEIPT_FIELDS = COMMON | {"offerDigest", "receiptId", "committedAtMs", "recordDigest"}
AUDIT_FIELDS = COMMON | {
    "offerDigest",
    "receiptId",
    "recordDigest",
    "receiptDigest",
    "readbackAtMs",
}


def _payload(
    signed: Any,
    fields: set[str],
    schema: str,
    issuer: str,
    audience: str,
    *,
    registry: Registry347,
    handoff_sha: str,
    manifest_sha: str,
    challenge: str,
    now_ms: int,
) -> dict[str, Any]:
    if (
        type(signed) is not dict
        or set(signed) != {"payload", "signature"}
        or type(signed["payload"]) is not dict
        or set(signed["payload"]) != fields
        or type(signed["signature"]) is not str
        or re.fullmatch(r"[0-9a-f]{128}", signed["signature"]) is None
    ):
        raise ValueError("EXACT_SIGNED_SCHEMA_REQUIRED")
    p = signed["payload"]
    if not (
        p["schema"] == schema
        and p["issuer"] == issuer
        and p["audience"] == audience
        and p["purpose"] == PURPOSE
        and p["handoffDigest"] == handoff_sha
        and p["manifestDigest"] == manifest_sha
        and p["challenge"] == challenge
        and p["authorizesAction"] is False
        and p["customerDataIncluded"] is False
        and type(p["issuedAtMs"]) is int
        and type(p["expiresAtMs"]) is int
        and 0 < p["issuedAtMs"] <= now_ms < p["expiresAtMs"]
        and p["expiresAtMs"] - p["issuedAtMs"] <= MAX_AGE_MS
        and _verify_registry_signature(
            signed=signed,
            issuer=issuer,
            key_id=p["keyId"],
            registry=registry,
            at_ms=now_ms,
            issued_at_ms=p["issuedAtMs"],
        )
    ):
        raise ValueError("SCOPE_CLOCK_OR_ENROLLED_SIGNATURE_INVALID")
    return p


def _expectations(
    registry: Registry347, handoff_sha: str, manifest_sha: str, challenge: str, now_ms: int
) -> None:
    if not (
        isinstance(registry, Registry347)
        and all(_sha(v) for v in (handoff_sha, manifest_sha, challenge))
        and len({handoff_sha, manifest_sha, challenge}) == 3
        and type(now_ms) is int
        and now_ms > 0
    ):
        raise ValueError("INDEPENDENT_EXPECTATIONS_REQUIRED")


def verify_offer416(
    offer: Any,
    *,
    registry: Registry347,
    handoff_sha: str,
    manifest_sha: str,
    challenge: str,
    now_ms: int,
) -> dict[str, Any]:
    """Pure receiver-side admission check, not a replay ledger or DB commit."""
    _expectations(registry, handoff_sha, manifest_sha, challenge, now_ms)
    return _payload(
        offer,
        OFFER_FIELDS,
        OFFER_SCHEMA,
        SOURCE,
        RECEIVER,
        registry=registry,
        handoff_sha=handoff_sha,
        manifest_sha=manifest_sha,
        challenge=challenge,
        now_ms=now_ms,
    )


def committed_record416(receipt: dict[str, Any]) -> dict[str, Any]:
    """Exact canonical digest-only row a separate readback must match."""
    return {
        "schema": "rosevear.master.field-evidence-record416.v1",
        "sourceApp": SOURCE,
        "receiverApp": RECEIVER,
        "purpose": PURPOSE,
        "receiptId": receipt["receiptId"],
        "offerDigest": receipt["offerDigest"],
        "handoffDigest": receipt["handoffDigest"],
        "manifestDigest": receipt["manifestDigest"],
        "challenge": receipt["challenge"],
        "committedAtMs": receipt["committedAtMs"],
        "authorizesAction": False,
        "customerDataIncluded": False,
    }


def review_bundle416(
    bundle: Any,
    *,
    registry: Registry347,
    handoff_sha: str,
    manifest_sha: str,
    challenge: str,
    now_ms: int,
) -> dict[str, Any]:
    """Verify independently enrolled signed claims without granting authority."""
    report = {
        "schema": "rosevear.hub.field-evidence-custody-review416.v1",
        "state": "HOLD",
        "sourceOfferSignatureVerified": False,
        "receiverReceiptSignatureVerified": False,
        "independentReadbackSignatureVerified": False,
        "signedCustodyClaimsCorrelated": False,
        "receiverContractDeployedVerified": False,
        "independentReceiverCustodyVerified": False,
        "durableReplayLedgerVerified": False,
        "liveTransportVerified": False,
        "operationalFieldAcknowledgementVerified": False,
        "originalHostRecoveryAccepted": False,
        "automaticRecoveryAuthorized": False,
        "changesMade": False,
    }
    try:
        if type(bundle) is not dict or set(bundle) != {"offer", "receipt", "readback"}:
            raise ValueError("COMPLETE_DEDICATED_BUNDLE_REQUIRED")
        expected = {
            "registry": registry,
            "handoff_sha": handoff_sha,
            "manifest_sha": manifest_sha,
            "challenge": challenge,
            "now_ms": now_ms,
        }
        offer = verify_offer416(bundle["offer"], **expected)
        report["sourceOfferSignatureVerified"] = True
        receipt = _payload(
            bundle["receipt"], RECEIPT_FIELDS, RECEIPT_SCHEMA, RECEIVER, SOURCE, **expected
        )
        receipt_id = receipt["receiptId"]
        if type(receipt_id) is not str or len(receipt_id) != 36:
            raise ValueError("RECEIPT_ID_REQUIRED")
        parsed = UUID(receipt_id)
        committed = receipt["committedAtMs"]
        if not (
            parsed.version == 4
            and str(parsed) == receipt_id
            and receipt["offerDigest"] == _digest(bundle["offer"])
            and receipt["recordDigest"] == _digest(committed_record416(receipt))
            and type(committed) is int
            and offer["issuedAtMs"] <= committed <= receipt["issuedAtMs"]
            and receipt["issuedAtMs"] < offer["expiresAtMs"]
        ):
            raise ValueError("RECEIVER_RECORD_OR_CHRONOLOGY_MISMATCH")
        report["receiverReceiptSignatureVerified"] = True
        audit = _payload(
            bundle["readback"], AUDIT_FIELDS, AUDIT_SCHEMA, AUDITOR, SOURCE, **expected
        )
        read_at = audit["readbackAtMs"]
        if not (
            audit["receiptId"] == receipt_id
            and audit["offerDigest"] == receipt["offerDigest"]
            and audit["recordDigest"] == receipt["recordDigest"]
            and audit["receiptDigest"] == _digest(bundle["receipt"])
            and type(read_at) is int
            and receipt["issuedAtMs"] <= read_at <= audit["issuedAtMs"]
            and audit["issuedAtMs"] < receipt["expiresAtMs"]
        ):
            raise ValueError("INDEPENDENT_READBACK_OR_CHRONOLOGY_MISMATCH")
        report["independentReadbackSignatureVerified"] = True
        report["signedCustodyClaimsCorrelated"] = True
        report["state"] = "SIGNED_CUSTODY_CLAIMS_CORRELATED_LIVE_ACCEPTANCE_HOLD"
        report["bundleDigest"] = _digest(bundle)
        report["reason"] = "INDEPENDENT_DEPLOYED_RECEIVER_AND_COMMITTED_CUSTODY_REQUIRED"
    except (ValueError, TypeError, KeyError, AttributeError, OverflowError):
        report["reason"] = "FIELD_EVIDENCE_BUNDLE_MISSING_INVALID_OR_UNMATCHED"
    return report
