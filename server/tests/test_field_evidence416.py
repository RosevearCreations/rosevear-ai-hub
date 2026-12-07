"""Synthetic keys and receipts never establish real receiver custody."""

import hashlib
import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from rosevear_ai_hub import field_evidence416 as contract
from rosevear_ai_hub.field_admission417 import FieldAdmission417
from rosevear_ai_hub.service_identity347 import (
    Channel347,
    PublicKey347,
    Registry347,
    _canonical,
    _digest,
)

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
    assert not ledger.admit(
        offer, **{**args, "receiver_key": Ed25519PrivateKey.generate()}
    )["referenceReceiptCommitted"]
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
    assert not ledger.admit(offer, **{**args, "now_ms": NOW + 31_000})[
        "referenceReceiptCommitted"
    ]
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
