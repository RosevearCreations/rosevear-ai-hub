"""Opt-in dedicated field custody transport. No installed route or automatic send.

The owner-signed manifest must authorize the precise role and peer. A live
response authenticates signed claims, not independent database access or
physical recovery. Existing generic health/TEST endpoints are never used.
"""

from __future__ import annotations

import hashlib
import http.client
import json
import ssl
import time
from collections.abc import Callable
from typing import Any
from urllib.parse import urlencode
from uuid import UUID

from rosevear_ai_hub import field_evidence416 as contract
from rosevear_ai_hub.master_shell349 import FIELD_CAPABILITIES418
from rosevear_ai_hub.master_transport352 import _on_original_host352
from rosevear_ai_hub.service_identity347 import Registry347, _canonical, _digest
from rosevear_ai_hub.transport348 import PeerEnrollment348, _enrolled, _tls_peer_pin348

ADMIT_PATH = "/internal/rosevear/master/field-evidence/v1/admit"
AUDIT_PATH = "/internal/rosevear/master/field-evidence/v1/readback"
MAX_BYTES = 8192


def _approved_peer(peer: PeerEnrollment348, enrollment: dict[str, Any], role: str) -> bool:
    if not (
        _enrolled(peer)
        and enrollment.get("accepted") is True
        and peer.source == contract.SOURCE
        and peer.destination == role
        and peer.peer_protocols == ("1.1",)
        and FIELD_CAPABILITIES418[role] in peer.peer_capabilities
    ):
        return False
    matches = [p for p in enrollment["payload"]["peers"] if p["id"] == role]
    return len(matches) == 1 and matches[0] == {
        "id": role,
        "hostname": peer.hostname,
        "port": peer.port,
        "tlsLeafPin": peer.server_cert_pin,
        "capabilities": list(peer.peer_capabilities),
        "protocols": list(peer.peer_protocols),
    }


def _clock() -> int:
    return int(time.time() * 1000)


def decode_field_object(raw: bytes) -> dict[str, Any]:
    # Preserve the exact signed envelope even when peers use different JSON parsers.
    def unique_object(pairs):
        obj = dict(pairs)
        if len(obj) != len(pairs):
            raise ValueError("DUPLICATE_PEER_FIELD")
        return obj

    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object)
    except RecursionError as exc:
        raise ValueError("PEER_RESPONSE_TOO_DEEP") from exc
    if type(value) is not dict:
        raise ValueError("PEER_OBJECT_REQUIRED")
    return value


def _check_client_certificate(peer: PeerEnrollment348) -> None:
    # Keep the local certificate selected by the trusted caller for this
    # exchange. A rotation needs a newly reviewed invocation.
    pem = peer.client_cert_file.read_text(encoding="ascii")
    der = ssl.PEM_cert_to_DER_cert(pem)
    if hashlib.sha256(der).hexdigest() != peer.client_cert_pin:
        raise ValueError("CLIENT_CERTIFICATE_CHANGED")


def _request(
    peer: PeerEnrollment348,
    method: str,
    path: str,
    body: bytes | None,
    before_send: Callable[[], None],
) -> Any:
    # Never follow redirects, accept a caller-selected URL or retry an ambiguous
    # admission. No bearer token or raw field evidence is transmitted.
    _check_client_certificate(peer)
    ctx = ssl.create_default_context(cafile=str(peer.ca_file))
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.verify_mode = ssl.CERT_REQUIRED
    ctx.check_hostname = True
    ctx.load_cert_chain(certfile=str(peer.client_cert_file), keyfile=str(peer.client_key_file))
    _check_client_certificate(peer)
    conn = http.client.HTTPSConnection(peer.hostname, peer.port, timeout=5, context=ctx)
    try:
        conn.connect()
        if not _tls_peer_pin348(conn.sock, peer.server_cert_pin):
            raise ValueError("PEER_PIN_MISMATCH")
        # DNS and the pinned TLS handshake can outlast the signed window.
        _check_client_certificate(peer)
        before_send()
        conn.request(
            method,
            path,
            body=body,
            headers={"Content-Type": "application/json", "Accept": "application/json"},
        )
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError("PEER_HTTP_HOLD")
        # A bounded HTTPResponse.read can return a complete JSON prefix on
        # premature EOF without raising IncompleteRead. Check framing first.
        lengths = response.headers.get_all("Content-Length", [])
        transfers = response.headers.get_all("Transfer-Encoding", [])
        if transfers and (
            lengths
            or len(transfers) != 1
            or transfers[0].lower() != "chunked"
            or not response.chunked
        ):
            raise ValueError("AMBIGUOUS_PEER_TRANSFER")
        if lengths and (
            len(lengths) != 1
            or not lengths[0].isascii()
            or not lengths[0].isdecimal()
            or response.length is None
            or response.length > MAX_BYTES
        ):
            raise ValueError("INVALID_PEER_LENGTH")
        expected_length = response.length
        raw = response.read(MAX_BYTES + 1)
        if expected_length is not None and len(raw) != expected_length:
            raise ValueError("INCOMPLETE_PEER_RESPONSE")
        if len(raw) > MAX_BYTES:
            raise ValueError("PEER_RESPONSE_TOO_LARGE")
        return decode_field_object(raw)
    finally:
        conn.close()


def _receipt(signed: Any, offer: Any, expected: dict[str, Any]) -> dict[str, Any]:
    p = contract._payload(
        signed,
        contract.RECEIPT_FIELDS,
        contract.RECEIPT_SCHEMA,
        contract.RECEIVER,
        contract.SOURCE,
        **expected,
    )
    receipt_id = UUID(p["receiptId"])
    o = offer["payload"]
    if not (
        receipt_id.version == 4
        and str(receipt_id) == p["receiptId"]
        and p["offerDigest"] == _digest(offer)
        and p["recordDigest"] == _digest(contract.committed_record416(p))
        and type(p["committedAtMs"]) is int
        and o["issuedAtMs"] <= p["committedAtMs"] <= p["issuedAtMs"] < o["expiresAtMs"]
    ):
        raise ValueError("COMMITTED_RECEIPT_SCOPE_INVALID")
    return p


def _audit419(result, offer, signed, auditor, expected, check_authority):
    # An auditor sees only identifiers, not a source-supplied receipt.
    # Checkpoint I/O can outlast the signed window. Recheck before sharing identifiers.
    expected["now_ms"] = _clock()
    contract.verify_offer416(offer, **expected)
    p = _receipt(signed, offer, expected)
    query = urlencode({"receipt_id": p["receiptId"], "challenge": expected["challenge"]})

    issued = p["issuedAtMs"]
    expires = min(p["expiresAtMs"], offer["payload"]["expiresAtMs"])

    def before_readback():
        if check_authority is not None:
            check_authority()
        expected["now_ms"] = _clock()
        contract.verify_offer416(offer, **expected)
        _receipt(signed, offer, expected)
        if not issued <= _clock() < expires:
            raise ValueError("READBACK_WINDOW_CLOSED")
        result["auditorRequestAttempted"] = True

    read = _request(auditor, "GET", AUDIT_PATH + "?" + query, None, before_readback)
    if type(read) is not dict or set(read) != {"readback"}:
        raise ValueError("DEDICATED_READBACK_REQUIRED")
    bundle = {"offer": offer, "receipt": signed, "readback": read["readback"]}
    expected["now_ms"] = _clock()
    review = contract.review_bundle416(bundle, **expected)
    if not review["signedCustodyClaimsCorrelated"]:
        raise ValueError("INDEPENDENT_SIGNED_READBACK_INVALID")
    return {
        **result,
        "state": "PINNED_PEERS_SIGNED_CUSTODY_CLAIMS_FIELD_HOLD",
        "signedCustodyClaimsCorrelated": True,
        "bundleDigest": review["bundleDigest"],
        "bundle": bundle,
        "reason": "PROVIDER_ADMISSION_AND_INDEPENDENT_COMMITTED_READBACK_REQUIRED",
    }


def resume_readback419(
    *,
    checkpoint: Any,
    receiver: PeerEnrollment348,
    auditor: PeerEnrollment348,
    enrollment: dict[str, Any],
    registry: Registry347,
    handoff_sha: str,
    challenge: str,
    check_authority: Callable[[], None] | None = None,
) -> dict[str, Any]:
    """Readback only, using a freshly revalidated signed receipt, never POST."""
    result = {
        "state": "HOLD",
        "receiverRequestAttempted": False,
        "receiverSignedReceiptVerified": False,
        "auditorRequestAttempted": False,
        "signedCustodyClaimsCorrelated": False,
        "providerBackedIdentityIndependentlyVerified": False,
        "independentReceiverCustodyVerified": False,
        "durableReplayLedgerVerified": False,
        "operationalFieldAcknowledgementVerified": False,
        "originalHostRecoveryAccepted": False,
        "automaticRecoveryAuthorized": False,
    }
    try:
        if not (
            _on_original_host352()
            and _approved_peer(receiver, enrollment, contract.RECEIVER)
            and _approved_peer(auditor, enrollment, contract.AUDITOR)
            and (receiver.hostname, receiver.port) != (auditor.hostname, auditor.port)
            and receiver.server_cert_pin != auditor.server_cert_pin
            and type(checkpoint) is dict
            and set(checkpoint) == {"offer", "receipt"}
        ):
            raise ValueError("DEDICATED_OWNER_APPROVED_CHECKPOINT_REQUIRED")
        offer, signed = checkpoint["offer"], checkpoint["receipt"]
        expected = {
            "registry": registry,
            "handoff_sha": handoff_sha,
            "manifest_sha": _digest(enrollment["payload"]),
            "challenge": challenge,
            "now_ms": _clock(),
        }
        contract.verify_offer416(offer, **expected)
        p = _receipt(signed, offer, expected)
        result["receiverSignedReceiptVerified"] = True
        result["receiptId"] = p["receiptId"]
        return _audit419(result, offer, signed, auditor, expected, check_authority)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, http.client.HTTPException):
        return {**result, "reason": "READBACK_ONLY_HOLD_NO_RESUBMISSION"}


def deliver_field418(
    *,
    offer: Any,
    receiver: PeerEnrollment348,
    auditor: PeerEnrollment348,
    enrollment: dict[str, Any],
    registry: Registry347,
    handoff_sha: str,
    challenge: str,
    check_authority: Callable[[], None] | None = None,
    receipt_checkpoint: Callable[[dict[str, Any]], None] | None = None,
) -> dict[str, Any]:
    """One explicit offer, then a separate authenticated auditor GET.

    Caller loads enrollment and registry from existing trusted local owner
    verification. The pre-signed offer and challenge are independently acquired.
    An ambiguous response must be reconciled by the receiver; never auto-resend.
    """
    result = {
        "state": "HOLD",
        "receiverRequestAttempted": False,
        "receiverSignedReceiptVerified": False,
        "localReceiptCheckpointWritten": False,
        "auditorRequestAttempted": False,
        "signedCustodyClaimsCorrelated": False,
        "providerBackedIdentityIndependentlyVerified": False,
        "independentReceiverCustodyVerified": False,
        "durableReplayLedgerVerified": False,
        "operationalFieldAcknowledgementVerified": False,
        "originalHostRecoveryAccepted": False,
        "automaticRecoveryAuthorized": False,
    }
    try:
        if not (
            _on_original_host352()
            and _approved_peer(receiver, enrollment, contract.RECEIVER)
            and _approved_peer(auditor, enrollment, contract.AUDITOR)
            and (receiver.hostname, receiver.port) != (auditor.hostname, auditor.port)
            and receiver.server_cert_pin != auditor.server_cert_pin
        ):
            raise ValueError("DEDICATED_OWNER_APPROVED_PEERS_REQUIRED")
        expected = {
            "registry": registry,
            "handoff_sha": handoff_sha,
            "manifest_sha": _digest(enrollment["payload"]),
            "challenge": challenge,
            "now_ms": _clock(),
        }
        contract.verify_offer416(offer, **expected)
        raw = _canonical(offer)
        if len(raw) > MAX_BYTES:
            raise ValueError("OFFER_TOO_LARGE")
        issued, expires = offer["payload"]["issuedAtMs"], offer["payload"]["expiresAtMs"]

        def before_admission():
            if check_authority is not None:
                check_authority()
            expected["now_ms"] = _clock()
            contract.verify_offer416(offer, **expected)
            if _canonical(offer) != raw or not issued <= _clock() < expires:
                raise ValueError("OFFER_WINDOW_CLOSED")
            result["receiverRequestAttempted"] = True

        response = _request(receiver, "POST", ADMIT_PATH, raw, before_admission)
        if type(response) is not dict or set(response) != {"receipt"}:
            raise ValueError("DEDICATED_RECEIPT_REQUIRED")
        signed = response["receipt"]
        expected["now_ms"] = _clock()
        p = _receipt(signed, offer, expected)
        result["receiverSignedReceiptVerified"] = True
        result["receiptId"] = p["receiptId"]
        if receipt_checkpoint is not None:
            receipt_checkpoint({"offer": offer, "receipt": signed})
            result["localReceiptCheckpointWritten"] = True
        return _audit419(result, offer, signed, auditor, expected, check_authority)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, http.client.HTTPException):
        return {
            **result,
            "reason": "RECONCILE_RECEIVER_BEFORE_RETRY"
            if result["receiverRequestAttempted"]
            else "DEDICATED_CONTRACT_OR_APPROVAL_UNAVAILABLE",
        }
