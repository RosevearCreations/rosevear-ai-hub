"""Synthetic keys and receipts never establish real receiver custody."""

import hashlib
import json
import sqlite3
import ssl
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from rosevear_ai_hub import field_evidence416 as contract
from rosevear_ai_hub import field_transport418 as transport
from rosevear_ai_hub.field_admission417 import FieldAdmission417
from rosevear_ai_hub.master_shell349 import FIELD_CAPABILITIES418
from rosevear_ai_hub.service_identity347 import (
    Channel347,
    PublicKey347,
    Registry347,
    _canonical,
    _digest,
)
from rosevear_ai_hub.transport348 import PeerEnrollment348

NOW = 1_800_000_000_000
HANDOFF = "a" * 64
MANIFEST = "b" * 64
CHALLENGE = "c" * 64


def fixture(*, include_keys=False):
    keys = {
        role: Ed25519PrivateKey.generate()
        for role in (contract.SOURCE, contract.RECEIVER, contract.AUDITOR)
    }
    records = []
    for role, key in keys.items():
        der = key.public_key().public_bytes(Encoding.DER, PublicFormat.SubjectPublicKeyInfo)
        records.append(
            PublicKey347(
                issuer=role,
                key_id="key-" + role + "-416",
                public_der=der,
                pin_sha256=hashlib.sha256(der).hexdigest(),
                active_from_ms=NOW - 300_000,
                active_until_ms=NOW + 300_000,
            )
        )
    registry = Registry347(tuple(records))

    def payload(schema, issuer, audience, issued):
        return {
            "schema": schema,
            "issuer": issuer,
            "audience": audience,
            "keyId": "key-" + issuer + "-416",
            "purpose": contract.PURPOSE,
            "handoffDigest": HANDOFF,
            "manifestDigest": MANIFEST,
            "challenge": CHALLENGE,
            "issuedAtMs": issued,
            "expiresAtMs": NOW + 30_000,
            "authorizesAction": False,
            "customerDataIncluded": False,
        }

    def sign(p):
        return {"payload": p, "signature": keys[p["issuer"]].sign(_canonical(p)).hex()}

    offer = sign(payload(contract.OFFER_SCHEMA, contract.SOURCE, contract.RECEIVER, NOW - 10_000))
    receipt = payload(contract.RECEIPT_SCHEMA, contract.RECEIVER, contract.SOURCE, NOW - 5_000)
    receipt.update(
        offerDigest=_digest(offer),
        receiptId=str(uuid4()),
        committedAtMs=NOW - 6_000,
    )
    receipt["recordDigest"] = _digest(contract.committed_record416(receipt))
    signed_receipt = sign(receipt)
    readback = payload(contract.AUDIT_SCHEMA, contract.AUDITOR, contract.SOURCE, NOW - 1_000)
    readback.update(
        offerDigest=receipt["offerDigest"],
        receiptId=receipt["receiptId"],
        recordDigest=receipt["recordDigest"],
        receiptDigest=_digest(signed_receipt),
        readbackAtMs=NOW - 2_000,
    )
    bundle = {"offer": offer, "receipt": signed_receipt, "readback": sign(readback)}
    kwargs = {
        "registry": registry,
        "handoff_sha": HANDOFF,
        "manifest_sha": MANIFEST,
        "challenge": CHALLENGE,
        "now_ms": NOW,
    }
    if include_keys:
        return bundle, kwargs, sign, keys
    return bundle, kwargs, sign


def test_three_distinct_signatures_correlate_but_do_not_certify_live_custody():
    bundle, kwargs, _ = fixture()
    report = contract.review_bundle416(bundle, **kwargs)
    assert report["signedCustodyClaimsCorrelated"]
    assert report["bundleDigest"] == _digest(bundle)
    for field in (
        "receiverContractDeployedVerified",
        "independentReceiverCustodyVerified",
        "durableReplayLedgerVerified",
        "liveTransportVerified",
        "operationalFieldAcknowledgementVerified",
        "originalHostRecoveryAccepted",
        "automaticRecoveryAuthorized",
        "changesMade",
    ):
        assert report[field] is False


@pytest.mark.parametrize(
    "part,field,value",
    [
        ("offer", "purpose", "SYNTHETIC_OPERATIONAL_TEST"),
        ("offer", "audience", contract.AUDITOR),
        ("offer", "customerDataIncluded", 0),
        ("offer", "authorizesAction", True),
        ("offer", "challenge", "d" * 64),
        ("receipt", "offerDigest", "d" * 64),
        ("receipt", "recordDigest", "d" * 64),
        ("receipt", "committedAtMs", NOW - 20_000),
        ("receipt", "receiptId", "not-a-uuid"),
        ("readback", "receiptDigest", "d" * 64),
        ("readback", "receiptId", str(uuid4())),
        ("readback", "readbackAtMs", NOW - 20_000),
        ("readback", "readbackAtMs", True),
        ("readback", "expiresAtMs", NOW),
        ("readback", "issuedAtMs", NOW + 1),
    ],
)
def test_signed_but_wrong_contract_or_scope_fails(part, field, value):
    bundle, kwargs, sign = fixture()
    bundle[part] = sign({**bundle[part]["payload"], field: value})
    report = contract.review_bundle416(bundle, **kwargs)
    assert not report["signedCustodyClaimsCorrelated"]
    assert "bundleDigest" not in report


def test_independent_expectations_key_enrollment_and_readback_required():
    bundle, kwargs, sign = fixture()
    for overrides in (
        {"handoff_sha": "d" * 64},
        {"manifest_sha": "d" * 64},
        {"challenge": "d" * 64},
        {"now_ms": NOW + 31_000},
        {"registry": Registry347(kwargs["registry"].records[:2])},
    ):
        assert not contract.review_bundle416(bundle, **{**kwargs, **overrides})[
            "signedCustodyClaimsCorrelated"
        ]
    missing = {key: value for key, value in bundle.items() if key != "readback"}
    assert not contract.review_bundle416(missing, **kwargs)["signedCustodyClaimsCorrelated"]
    forged = {**bundle["readback"], "signature": "0" * 128}
    assert not contract.review_bundle416({**bundle, "readback": forged}, **kwargs)[
        "signedCustodyClaimsCorrelated"
    ]
    wrong_issuer = {
        **bundle["readback"]["payload"],
        "issuer": contract.RECEIVER,
        "keyId": "key-" + contract.RECEIVER + "-416",
    }
    assert not contract.review_bundle416({**bundle, "readback": sign(wrong_issuer)}, **kwargs)[
        "signedCustodyClaimsCorrelated"
    ]


def admission_fixture417(tmp_path):
    bundle, expected, sign, keys = fixture(include_keys=True)
    ledger = FieldAdmission417(tmp_path / "reference.sqlite")
    assert ledger.initialize()
    grant = {
        "challenge": CHALLENGE,
        "handoff_sha": HANDOFF,
        "manifest_sha": MANIFEST,
        "now_ms": NOW - 20_000,
        "expires_ms": NOW + 30_000,
    }
    assert ledger.provision_challenge(**grant)
    args = {
        **expected,
        "channel": Channel347(True, contract.SOURCE, contract.RECEIVER),
        "receiver_key": keys[contract.RECEIVER],
        "receiver_key_id": "key-" + contract.RECEIVER + "-416",
    }
    return ledger, bundle["offer"], args, grant, sign


def test_build417_commits_once_and_reads_exact_row_after_reopening(tmp_path):
    ledger, offer, args, _, _ = admission_fixture417(tmp_path)
    first = ledger.admit(offer, **args)
    assert first["referenceReceiptCommitted"]
    assert not first["idempotentRetry"]
    assert not first["liveReceiverDeploymentVerified"]
    reopened = FieldAdmission417(ledger.path)
    retry = reopened.admit(offer, **args)
    assert retry["idempotentRetry"]
    assert retry["receipt"] == first["receipt"]
    read_args = {
        key: args[key] for key in ("registry", "handoff_sha", "manifest_sha", "challenge", "now_ms")
    }
    read_args["channel"] = Channel347(True, contract.AUDITOR, contract.RECEIVER)
    read_args["receipt_id"] = first["receipt"]["payload"]["receiptId"]
    read = reopened.readback(offer, **read_args)
    assert read["receipt"] == first["receipt"]
    assert read["recordDigest"] == first["receipt"]["payload"]["recordDigest"]
    assert not read["independentLiveCustodyVerified"]
    assert reopened.readback(offer, **{**read_args, "channel": args["channel"]}) is None
    assert reopened.readback(offer, **{**read_args, "receipt_id": str(uuid4())}) is None
    with sqlite3.connect(ledger.path) as db:
        record = read["record"]
        record["customerDataIncluded"] = 0
        db.execute("UPDATE field_receipt417 SET committed_record=?", (json.dumps(record),))
    assert reopened.readback(offer, **read_args) is None
    assert not reopened.admit(offer, **args)["referenceReceiptCommitted"]


def test_build417_rejects_unprovisioned_conflicting_expired_and_wrong_key(tmp_path):
    ledger, offer, args, grant, sign = admission_fixture417(tmp_path)
    missing = FieldAdmission417(tmp_path / "missing.sqlite")
    assert not missing.admit(offer, **args)["referenceReceiptCommitted"]
    assert not missing.path.exists()
    assert not ledger.admit(offer, **{**args, "receiver_key": Ed25519PrivateKey.generate()})[
        "referenceReceiptCommitted"
    ]
    assert not ledger.admit(
        offer, **{**args, "channel": Channel347(False, contract.SOURCE, contract.RECEIVER)}
    )["referenceReceiptCommitted"]
    assert ledger.admit(offer, **args)["referenceReceiptCommitted"]
    changed = sign({**offer["payload"], "issuedAtMs": NOW - 9_000})
    assert not ledger.admit(changed, **args)["referenceReceiptCommitted"]
    other = "d" * 64
    assert ledger.provision_challenge(**{**grant, "challenge": other})
    other_offer = sign({**offer["payload"], "challenge": other})
    assert not ledger.admit(other_offer, **{**args, "challenge": other})[
        "referenceReceiptCommitted"
    ]
    assert not ledger.admit(offer, **{**args, "now_ms": NOW + 31_000})["referenceReceiptCommitted"]
    with sqlite3.connect(ledger.path) as db:
        assert db.execute("SELECT count(*) FROM field_receipt417").fetchone() == (1,)


def test_build417_concurrent_identical_submissions_return_one_receipt(tmp_path):
    ledger, offer, args, _, _ = admission_fixture417(tmp_path)

    def send(_):
        return FieldAdmission417(ledger.path).admit(offer, **args)

    with ThreadPoolExecutor(max_workers=4) as pool:
        reports = list(pool.map(send, range(4)))
    assert all(report["referenceReceiptCommitted"] for report in reports)
    assert sum(not report["idempotentRetry"] for report in reports) == 1
    assert len({_digest(report["receipt"]) for report in reports}) == 1


def transport_fixture418(tmp_path, monkeypatch):
    bundle, kwargs, sign = fixture()
    cert = tmp_path / "fixture.pem"
    # Represent a stable certificate fingerprint with synthetic DER bytes.
    # The connection context is mocked in these transport unit tests.
    cert.write_text(ssl.DER_cert_to_PEM_cert(b"synthetic-client-identity"), encoding="ascii")
    peers = []
    for role, pin in ((contract.RECEIVER, "d" * 64), (contract.AUDITOR, "e" * 64)):
        peers.append(
            PeerEnrollment348(
                source=contract.SOURCE,
                destination=role,
                hostname=role + ".invalid",
                port=443,
                server_cert_pin=pin,
                client_cert_pin=hashlib.sha256(b"synthetic-client-identity").hexdigest(),
                ca_file=cert,
                client_cert_file=cert,
                client_key_file=cert,
                peer_protocols=("1.1",),
                peer_capabilities=(FIELD_CAPABILITIES418[role],),
                owner_approved=True,
            )
        )
    enrollment = {
        "accepted": True,
        "payload": {
            "peers": [
                {
                    "id": p.destination,
                    "hostname": p.hostname,
                    "port": p.port,
                    "tlsLeafPin": p.server_cert_pin,
                    "capabilities": list(p.peer_capabilities),
                    "protocols": list(p.peer_protocols),
                }
                for p in peers
            ],
        },
    }
    manifest = _digest(enrollment["payload"])
    offer = sign({**bundle["offer"]["payload"], "manifestDigest": manifest})
    receipt = {
        **bundle["receipt"]["payload"],
        "manifestDigest": manifest,
        "offerDigest": _digest(offer),
    }
    receipt["recordDigest"] = _digest(contract.committed_record416(receipt))
    signed = sign(receipt)
    readback = sign(
        {
            **bundle["readback"]["payload"],
            "manifestDigest": manifest,
            "offerDigest": _digest(offer),
            "recordDigest": receipt["recordDigest"],
            "receiptDigest": _digest(signed),
        }
    )
    monkeypatch.setattr(transport, "_on_original_host352", lambda: True)
    monkeypatch.setattr(transport, "_clock", lambda: NOW)
    args = {
        "offer": offer,
        "receiver": peers[0],
        "auditor": peers[1],
        "enrollment": enrollment,
        "registry": kwargs["registry"],
        "handoff_sha": HANDOFF,
        "challenge": CHALLENGE,
    }
    return args, signed, readback


def test_build418_independent_auditor_receives_identifiers_only(tmp_path, monkeypatch):
    args, receipt, readback = transport_fixture418(tmp_path, monkeypatch)
    calls = []

    def request(peer, method, path, body, before_send):
        before_send()
        calls.append((peer.destination, method, path, body))
        if peer.destination == contract.RECEIVER:
            return {"receipt": receipt}
        return {"readback": readback}

    monkeypatch.setattr(transport, "_request", request)
    result = transport.deliver_field418(**args)
    assert result["signedCustodyClaimsCorrelated"]
    assert calls[0] == (
        contract.RECEIVER,
        "POST",
        transport.ADMIT_PATH,
        _canonical(args["offer"]),
    )
    assert calls[1] == (
        contract.AUDITOR,
        "GET",
        transport.AUDIT_PATH
        + "?receipt_id="
        + receipt["payload"]["receiptId"]
        + "&challenge="
        + CHALLENGE,
        None,
    )
    assert not result["providerBackedIdentityIndependentlyVerified"]
    assert not result["independentReceiverCustodyVerified"]
    assert not result["operationalFieldAcknowledgementVerified"]


def test_build418_unapproved_peers_or_wrong_offer_never_send(tmp_path, monkeypatch):
    args, _, _ = transport_fixture418(tmp_path, monkeypatch)

    def unexpected(*unused):
        pytest.fail("no network attempt expected")

    monkeypatch.setattr(transport, "_request", unexpected)
    for altered in (
        {"handoff_sha": "9" * 64},
        {"challenge": "9" * 64},
        {"auditor": args["receiver"]},
        {"enrollment": {"accepted": False}},
    ):
        result = transport.deliver_field418(**{**args, **altered})
        assert not result["receiverRequestAttempted"]
        assert result["state"] == "HOLD"


def test_build418_ambiguous_or_wrong_receipt_never_retries(tmp_path, monkeypatch):
    args, receipt, _ = transport_fixture418(tmp_path, monkeypatch)
    calls = []

    def request(peer, method, path, body, before_send):
        before_send()
        calls.append(peer.destination)
        if peer.destination == contract.RECEIVER:
            return {"receipt": receipt}
        raise OSError("auditor unavailable")

    monkeypatch.setattr(transport, "_request", request)
    result = transport.deliver_field418(**args)
    assert calls == [contract.RECEIVER, contract.AUDITOR]
    assert result["receiverSignedReceiptVerified"]
    assert result["receiptId"] == receipt["payload"]["receiptId"]
    assert result["reason"] == "RECONCILE_RECEIVER_BEFORE_RETRY"
    assert not result["signedCustodyClaimsCorrelated"]
    calls.clear()
    receipt["signature"] = "0" * 128
    result = transport.deliver_field418(**args)
    assert calls == [contract.RECEIVER]
    assert not result["auditorRequestAttempted"]
    assert result["reason"] == "RECONCILE_RECEIVER_BEFORE_RETRY"


def test_build419_checkpoint_precedes_auditor_and_resume_never_posts(tmp_path, monkeypatch):
    args, receipt, readback = transport_fixture418(tmp_path, monkeypatch)
    events = []
    saved = {}

    def checkpoint(pair):
        saved.update(pair)
        events.append("checkpoint")

    def unavailable(peer, method, path, body, before_send):
        before_send()
        events.append(method)
        if peer.destination == contract.RECEIVER:
            return {"receipt": receipt}
        raise OSError("auditor unavailable")

    monkeypatch.setattr(transport, "_request", unavailable)
    report = transport.deliver_field418(**args, receipt_checkpoint=checkpoint)
    assert events == ["POST", "checkpoint", "GET"]
    assert report["localReceiptCheckpointWritten"]
    assert saved == {"offer": args["offer"], "receipt": receipt}
    assert not report["signedCustodyClaimsCorrelated"]

    def recovered(peer, method, path, body, before_send):
        before_send()
        events.append(method)
        assert peer.destination == contract.AUDITOR
        assert method == "GET" and body is None
        return {"readback": readback}

    monkeypatch.setattr(transport, "_request", recovered)
    resume = {key: value for key, value in args.items() if key != "offer"}
    report = transport.resume_readback419(checkpoint=saved, **resume)
    assert events == ["POST", "checkpoint", "GET", "GET"]
    assert report["signedCustodyClaimsCorrelated"]
    assert not report["receiverRequestAttempted"]
    assert not report["operationalFieldAcknowledgementVerified"]
    assert not report["independentReceiverCustodyVerified"]


def test_build419_checkpoint_failure_prevents_audit_and_invalid_resume_never_sends(
    tmp_path, monkeypatch
):
    args, receipt, _ = transport_fixture418(tmp_path, monkeypatch)
    calls = []

    def request(peer, method, path, body, before_send):
        before_send()
        calls.append(method)
        assert method == "POST"
        return {"receipt": receipt}

    def disk_failure(pair):
        raise OSError("checkpoint storage unavailable")

    monkeypatch.setattr(transport, "_request", request)
    report = transport.deliver_field418(**args, receipt_checkpoint=disk_failure)
    assert calls == ["POST"]
    assert report["receiverSignedReceiptVerified"]
    assert not report["localReceiptCheckpointWritten"]
    assert not report["auditorRequestAttempted"]
    resume = {key: value for key, value in args.items() if key != "offer"}
    pair = {"offer": args["offer"], "receipt": receipt}
    for bad in (
        {},
        {**pair, "receipt": {**receipt, "signature": "0" * 128}},
        {**pair, "extra": True},
    ):
        report = transport.resume_readback419(checkpoint=bad, **resume)
        assert not report["auditorRequestAttempted"]
        assert not report["receiverRequestAttempted"]
    monkeypatch.setattr(transport, "_clock", lambda: NOW + 31_000)
    report = transport.resume_readback419(checkpoint=pair, **resume)
    assert not report["auditorRequestAttempted"]
    assert calls == ["POST"]


def test_build422_expired_during_checkpoint_skips_auditor(tmp_path, monkeypatch):
    args, receipt, _ = transport_fixture418(tmp_path, monkeypatch)
    calls = []

    def request(peer, method, path, body, before_send):
        before_send()
        calls.append(method)
        return {"receipt": receipt}

    def delayed_checkpoint(pair):
        expires = pair["offer"]["payload"]["expiresAtMs"]
        monkeypatch.setattr(transport, "_clock", lambda: expires)

    monkeypatch.setattr(transport, "_request", request)
    report = transport.deliver_field418(**args, receipt_checkpoint=delayed_checkpoint)
    assert calls == ["POST"]
    assert report["localReceiptCheckpointWritten"]
    assert not report["auditorRequestAttempted"]
    assert not report["operationalFieldAcknowledgementVerified"]


@pytest.mark.parametrize(
    "raw",
    [
        b'{"receipt":null,"receipt":{}}',
        b'{"readback":{"payload":{"challenge":"a","challenge":"b"}}}',
        b"[" * 1500 + b"]" * 1500,
    ],
)
def test_build422_ambiguous_or_over_nested_response_rejected(raw):
    with pytest.raises(ValueError):
        transport.decode_field_object(raw)


@pytest.mark.parametrize("phase", ["admission", "audit", "resume", "valid"])
def test_build422_signed_window_at_tls_dispatch(tmp_path, monkeypatch, phase):
    from unittest.mock import Mock

    args, receipt, readback = transport_fixture418(tmp_path, monkeypatch)
    sent = []
    connections = []
    expires = args["offer"]["payload"]["expiresAtMs"]

    def connect(*args, **kwargs):
        conn = Mock()
        connections.append(conn)
        if phase in {"admission", "resume"} or (phase == "audit" and len(connections) == 2):
            conn.connect.side_effect = lambda: monkeypatch.setattr(
                transport, "_clock", lambda: expires
            )
        conn.request.side_effect = lambda method, *a, **kw: sent.append(method)
        response = conn.getresponse.return_value
        response.status = 200
        response.headers.get_all.return_value = []
        response.length = None
        response.read.side_effect = lambda limit: _canonical(
            {"receipt": receipt} if sent[-1] == "POST" else {"readback": readback}
        )
        return conn

    monkeypatch.setattr(transport.ssl, "create_default_context", Mock())
    monkeypatch.setattr(transport.http.client, "HTTPSConnection", connect)
    monkeypatch.setattr(transport, "_tls_peer_pin348", lambda *args: True)
    if phase == "resume":
        pair = {"offer": args.pop("offer"), "receipt": receipt}
        result = transport.resume_readback419(checkpoint=pair, **args)
    else:
        result = transport.deliver_field418(**args)
    assert (
        sent == {"admission": [], "audit": ["POST"], "resume": [], "valid": ["POST", "GET"]}[phase]
    )
    assert result["receiverRequestAttempted"] == ("POST" in sent)
    assert result["auditorRequestAttempted"] == ("GET" in sent)
    assert result["signedCustodyClaimsCorrelated"] == (phase == "valid")
    assert connections
    for connection in connections:
        connection.close.assert_called_once()


@pytest.mark.parametrize("framing", ["short", "conflict", "mixed", "length", "chunked", "close"])
@pytest.mark.parametrize("stage", ["admit", "readback"])
def test_build422_receipt_http_framing(tmp_path, monkeypatch, framing, stage):
    from http.client import HTTPResponse
    from io import BytesIO
    from unittest.mock import Mock

    args, receipt, readback = transport_fixture418(tmp_path, monkeypatch)
    sent = []

    def response(payload, mode):
        body = _canonical(payload)
        size = len(body)
        headers = {
            "short": f"Content-Length: {size + 1}\r\n",
            "conflict": f"Content-Length: {size}\r\nContent-Length: {size + 1}\r\n",
            "mixed": f"Transfer-Encoding: chunked\r\nContent-Length: {size}\r\n",
            "length": f"Content-Length: {size}\r\n",
            "chunked": "Transfer-Encoding: chunked\r\n",
            "close": "Connection: close\r\n",
        }[mode]
        if mode in {"mixed", "chunked"}:
            body = f"{size:x}\r\n".encode() + body + b"\r\n0\r\n\r\n"
        sock = Mock()
        sock.makefile.return_value = BytesIO(f"HTTP/1.1 200 OK\r\n{headers}\r\n".encode() + body)
        reply = HTTPResponse(sock)
        reply.begin()
        return reply

    conn = Mock()
    conn.request.side_effect = lambda method, *a, **kw: sent.append(method)
    conn.getresponse.side_effect = [
        response({"receipt": receipt}, framing if stage == "admit" else "length"),
        response({"readback": readback}, framing if stage == "readback" else "length"),
    ]
    monkeypatch.setattr(transport.ssl, "create_default_context", Mock())
    monkeypatch.setattr(transport.http.client, "HTTPSConnection", lambda *a, **kw: conn)
    monkeypatch.setattr(transport, "_tls_peer_pin348", lambda *args: True)
    result = transport.deliver_field418(**args)
    valid = framing in {"length", "chunked", "close"}
    admitted = valid or stage == "readback"
    assert sent == (["POST", "GET"] if admitted else ["POST"])
    assert result["receiverSignedReceiptVerified"] is admitted
    assert result["signedCustodyClaimsCorrelated"] is valid
    if not valid:
        assert result["reason"] == "RECONCILE_RECEIVER_BEFORE_RETRY"


@pytest.mark.parametrize("change", ["receipt_id", "handoff", "withdrawn", "source", "receiver"])
def test_build422_retry_and_readback_require_current_scope_and_exact_row(tmp_path, change):
    from dataclasses import replace

    ledger, offer, args, _, _ = admission_fixture417(tmp_path)
    receipt = ledger.admit(offer, **args)["receipt"]
    receipt_id = receipt["payload"]["receiptId"]
    with sqlite3.connect(ledger.path) as db:
        if change == "receipt_id":
            db.execute("UPDATE field_receipt417 SET receipt_id=?", (str(uuid4()),))
        elif change == "handoff":
            db.execute("UPDATE field_receipt417 SET handoff_sha=?", ("e" * 64,))
        elif change == "withdrawn":
            db.execute("DELETE FROM field_challenge417 WHERE challenge=?", (CHALLENGE,))
        else:
            role = contract.SOURCE if change == "source" else contract.RECEIVER
            args["registry"] = Registry347(
                tuple(
                    replace(key, revoked_at_ms=NOW) if key.issuer == role else key
                    for key in args["registry"].records
                )
            )
        before = db.execute("SELECT * FROM field_receipt417").fetchall()

    reopened = FieldAdmission417(ledger.path)
    retry = reopened.admit(offer, **args)
    assert not retry["referenceReceiptCommitted"]
    assert not retry["idempotentRetry"]
    assert "receipt" not in retry
    read_args = {
        key: args[key] for key in ("registry", "handoff_sha", "manifest_sha", "challenge", "now_ms")
    }
    assert (
        reopened.readback(
            offer,
            **read_args,
            receipt_id=receipt_id,
            channel=Channel347(True, contract.AUDITOR, contract.RECEIVER),
        )
        is None
    )
    with sqlite3.connect(ledger.path) as db:
        assert db.execute("SELECT * FROM field_receipt417").fetchall() == before


@pytest.mark.parametrize(
    "case",
    [
        "duplicate",
        "nested",
        "withdrawn",
        "registry",
        "audit_revoked",
        "valid",
        "missing",
        "existing",
        "alias",
        "bad_digest",
        "wrong_scope",
        "resume",
    ],
)
def test_build422_cli_rechecks_protected_local_inputs(tmp_path, monkeypatch, case, capsys):
    import runpy
    import sys
    from pathlib import Path
    from unittest.mock import Mock

    args, receipt, readback = transport_fixture418(tmp_path, monkeypatch)
    script = Path(__file__).resolve().parents[2] / "scripts" / "hub_master_event_delivery352.py"
    main = runpy.run_path(str(script))["main"]
    env = main.__globals__
    source = tmp_path / "offer.json"
    checkpoint = tmp_path / "receipt.json"
    output = tmp_path / "result.json"
    raw = _canonical(args["offer"])
    if case == "duplicate":
        raw = b'{"payload":null,' + raw[1:]
    if case == "nested":
        raw = b"[" * 1500 + b"]" * 1500
    source.write_bytes(raw)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            str(script),
            "--deliver-field-offer",
            str(source),
            "--field-result-file",
            str(output),
            "--field-receipt-checkpoint",
            str(checkpoint),
            "--expected-handoff-digest",
            HANDOFF,
            "--expected-receiver-challenge",
            CHALLENGE,
        ],
    )
    if case == "missing":
        del sys.argv[5:7]
    elif case == "existing":
        checkpoint.write_bytes(b"keep")
    elif case == "alias":
        sys.argv[6] = str(output)
    elif case == "bad_digest":
        sys.argv[8] = "invalid"
    elif case == "wrong_scope":
        sys.argv[10] = "e" * 64
    elif case == "resume":
        checkpoint.write_bytes(_canonical({"offer": args["offer"], "receipt": receipt}))
        sys.argv[1:3] = ["--resume-field-readback", str(checkpoint)]
        del sys.argv[5:7]
    local_os = Mock()
    local_os.name = "nt"
    local_os.environ.get.return_value = str(args["receiver"].ca_file)
    env["os"] = local_os
    env["platform"] = Mock()
    env["platform"].node.return_value = env["ORIGINAL_HOST"]
    env["time"] = Mock()
    env["time"].time.return_value = NOW / 1000
    env["ssl"] = Mock()
    env["ssl"].PEM_cert_to_DER_cert.return_value = b"synthetic"
    env["load_local_manifest349"] = Mock(
        side_effect=[
            args["enrollment"],
            {"accepted": False} if case == "withdrawn" else args["enrollment"],
            args["enrollment"],
        ]
    )
    env["load_master_registry352"] = Mock(
        side_effect=[
            args["registry"],
            None if case == "registry" else args["registry"],
            None if case == "audit_revoked" else args["registry"],
        ]
    )
    sent = []

    def request(peer, method, path, body, before_send):
        before_send()
        sent.append(method)
        return {"receipt": receipt} if method == "POST" else {"readback": readback}

    monkeypatch.setattr(transport, "_request", request)
    assert main() == 2
    assert sent == {"valid": ["POST", "GET"], "audit_revoked": ["POST"], "resume": ["GET"]}.get(
        case, []
    )
    if case in {"missing", "alias", "existing", "bad_digest", "wrong_scope"}:
        assert "NO_REQUEST_SENT" in capsys.readouterr().out
    if case == "audit_revoked":
        assert json.loads(checkpoint.read_bytes())["receipt"] == receipt
        assert not json.loads(output.read_bytes())["auditorRequestAttempted"]
    if case in {"valid", "resume"}:
        assert json.loads(output.read_bytes())["signedCustodyClaimsCorrelated"]
    if case == "existing":
        assert checkpoint.read_bytes() == b"keep"
        assert not output.exists()
    if case in {"duplicate", "nested", "missing", "alias", "bad_digest", "wrong_scope"}:
        assert not output.exists() and not checkpoint.exists()


@pytest.mark.parametrize(
    "phase", ["admission", "load", "handshake", "checkpoint", "resume", "valid"]
)
def test_build422_client_identity_continuity(tmp_path, monkeypatch, phase):
    from unittest.mock import Mock

    args, receipt, readback = transport_fixture418(tmp_path, monkeypatch)
    cert = args["receiver"].client_cert_file
    sent = []

    def rotate():
        cert.write_text(ssl.DER_cert_to_PEM_cert(b"changed-client-identity"), encoding="ascii")

    context = Mock()
    if phase == "load":
        context.load_cert_chain.side_effect = lambda **kwargs: rotate()
    conn = Mock()
    if phase == "handshake":
        conn.connect.side_effect = rotate
    conn.request.side_effect = lambda method, *a, **kw: sent.append(method)
    response = conn.getresponse.return_value
    response.status = 200
    response.headers.get_all.return_value = []
    response.length = None
    response.read.side_effect = lambda limit: _canonical(
        {"receipt": receipt} if sent[-1] == "POST" else {"readback": readback}
    )
    monkeypatch.setattr(transport.ssl, "create_default_context", lambda **kwargs: context)
    monkeypatch.setattr(transport.http.client, "HTTPSConnection", lambda *a, **kw: conn)
    monkeypatch.setattr(transport, "_tls_peer_pin348", lambda *args: True)

    if phase in {"admission", "resume"}:
        rotate()
    if phase == "resume":
        pair = {"offer": args.pop("offer"), "receipt": receipt}
        report = transport.resume_readback419(checkpoint=pair, **args)
    else:
        report = transport.deliver_field418(
            **args, receipt_checkpoint=(lambda pair: rotate()) if phase == "checkpoint" else None
        )
    assert sent == {"valid": ["POST", "GET"], "checkpoint": ["POST"]}.get(phase, [])
    assert report["receiverRequestAttempted"] == ("POST" in sent)
    assert report["auditorRequestAttempted"] == ("GET" in sent)
    assert report["signedCustodyClaimsCorrelated"] == (phase == "valid")
