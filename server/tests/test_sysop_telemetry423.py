import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi import Response

from rosevear_ai_hub.api import sysop_telemetry423

CHALLENGE = "b" * 64


def test_build432_hub_source_is_v12_challenge_bound_signed_non_authorizing(
    tmp_path,
    monkeypatch,
):
    private = Ed25519PrivateKey.generate()
    key_path = tmp_path / "hub432.pem"
    key_path.write_bytes(
        private.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )
    monkeypatch.setenv(
        "ROSEVEAR_SYSOP_TELEMETRY_PRIVATE_KEY_PATH",
        str(key_path),
    )
    monkeypatch.setenv(
        "ROSEVEAR_SYSOP_TELEMETRY_SOURCE_COMMIT",
        "a" * 40,
    )
    monkeypatch.setattr(
        sysop_telemetry423.psutil,
        "boot_time",
        lambda: 1_799_999_000.0,
    )

    envelope = sysop_telemetry423.build_sysop_telemetry423(
        now_ms=1_800_000_000_000,
        machine_name="DESKTOP-AE894KC",
        windows_host=True,
        challenge=CHALLENGE,
    )
    payload = envelope["payload"]

    assert payload["protocolVersion"] == "1.2"
    assert payload["challenge"] == CHALLENGE
    assert payload["authorizesAction"] is False
    assert payload["sysop"]["bootTimeMs"] == 1_799_999_000_000
    assert payload["sysop"]["rebootIsIndependentlyWitnessed"] is False
    private.public_key().verify(
        bytes.fromhex(envelope["signature"]),
        sysop_telemetry423._canonical(payload),
    )


def test_build432_hub_source_fails_closed_off_original_host():
    with pytest.raises(
        ValueError,
        match="HOLD_SYSOP423_NOT_ORIGINAL_WINDOWS_HOST",
    ):
        sysop_telemetry423.build_sysop_telemetry423(
            now_ms=1_800_000_000_000,
            machine_name="CI-RUNNER",
            windows_host=False,
            challenge=CHALLENGE,
        )


def test_build432_hub_source_rejects_missing_challenge():
    with pytest.raises(
        ValueError,
        match="HOLD_SYSOP423_CHALLENGE_REQUIRED",
    ):
        sysop_telemetry423.build_sysop_telemetry423(
            now_ms=1_800_000_000_000,
            machine_name="DESKTOP-AE894KC",
            windows_host=True,
            challenge="bad",
        )

@pytest.mark.parametrize("configured", [None, "", "   "])
@pytest.mark.parametrize("supplied", [None, "", "unexpected-token"])
def test_sysop_read_token_unconfigured_denies_before_signing(
    monkeypatch, configured, supplied
):
    name = "ROSEVEAR_SYSOP_TELEMETRY_READ_TOKEN"
    if configured is None:
        monkeypatch.delenv(name, raising=False)
    else:
        monkeypatch.setenv(name, configured)

    def must_not_sign(**kwargs):
        pytest.fail("unauthenticated request reached signer")

    monkeypatch.setattr(sysop_telemetry423, "build_sysop_telemetry423", must_not_sign)
    response = Response()
    result = sysop_telemetry423.get_sysop_telemetry423(response, supplied, CHALLENGE)
    assert response.status_code == 401
    assert result["state"] == "NOT_AUTHORIZED"
    assert result["connected"] is False
    assert "signature" not in result


@pytest.mark.parametrize("supplied", [None, "", "incorrect", "é"])
def test_sysop_configured_token_rejects_wrong_credentials(monkeypatch, supplied):
    monkeypatch.setenv("ROSEVEAR_SYSOP_TELEMETRY_READ_TOKEN", "correct-test-token")
    assert not sysop_telemetry423._authorized(supplied)


def test_sysop_matching_token_still_requires_challenge(monkeypatch):
    token = "correct-test-token"
    monkeypatch.setenv("ROSEVEAR_SYSOP_TELEMETRY_READ_TOKEN", token)
    assert sysop_telemetry423._authorized(token)
    response = Response()
    result = sysop_telemetry423.get_sysop_telemetry423(response, token, None)
    assert response.status_code == 400
    assert result["state"] == "INVALID_CHALLENGE"
    assert "signature" not in result
