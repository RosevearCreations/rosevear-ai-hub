"""Build 392 isolated authenticated sample-link regression, no hardware."""

import time
from datetime import UTC, datetime, timedelta

from rosevear_ai_hub.models import WorkshopEquipment, WorkshopJob
from test_workshop_gateway370 import prepared, signed


def test_sample_association_uses_admitted_receipt_and_revision(tmp_path, monkeypatch):
    client, sessions, key = prepared(tmp_path, monkeypatch)
    path = "/api/v1/workshop-sample-392"
    assert client.get(path).status_code in (401, 403)
    assert (
        client.post(
            "/api/v1/auth/bootstrap",
            json={"username": "owner", "password": "owner-password-123"},
        ).status_code
        == 201
    )
    with sessions() as db:
        equipment = WorkshopEquipment(
            project_key="workshop",
            name="Test printer",
            equipment_type="printer",
            activity_type="3d_print",
            readiness_status="unverified",
        )
        db.add(equipment)
        db.flush()
        job = WorkshopJob(
            title="Test relief",
            category="3d_print",
            equipment_id=equipment.id,
            status="active",
            progress_percent=30,
        )
        db.add(job)
        db.commit()
        jid = job.id
    assert client.get(path).json()["receipt"] is None
    device = {
        "kind": "octoprint",
        "device_id": "controller-test",
        "label": "Test controller",
        "presence": "reported_printing",
        "proof": "octoprint_loopback",
        "progress_percent": 40.0,
    }
    assert (
        client.post(
            "/api/v1/workshop-gateway-370/receipt", json=signed(key, devices=[device])
        ).status_code
        == 202
    )
    board = client.get(path).json()
    request = {
        "job_id": jid,
        "expected_revision": 1,
        "receipt_id": board["receipt"]["receiptId"],
        "device_id": "controller-test",
        "sample_reference": "DND-TEST-001",
        "maker_association_confirmed": False,
    }
    assert client.post(path + "/link", json=request).status_code == 409
    request["maker_association_confirmed"] = True
    assert client.post(path + "/link", json={**request, "device_id": "unknown"}).status_code == 409
    response = client.post(path + "/link", json=request)
    assert response.status_code == 201, response.text
    assert response.json()["physicalFitVerified"] is False
    assert client.post(path + "/link", json=request).status_code == 409
    assert client.post(path + "/link", json={**request, "expected_revision": 2}).status_code == 409
    assert len(client.get(path).json()["links"]) == 1
    with sessions() as db:
        job = db.get(WorkshopJob, jid)
        assert job.status == "active" and job.progress_percent == 30
        assert job.revision == 2

    report = client.get(path).json()
    link_id = report["links"][0]["linkId"]
    review = {
        "job_id": jid,
        "expected_revision": 2,
        "link_id": link_id,
        "identity_checked": True,
        "condition_checked": True,
        "fit_checked": False,
        "duplicate_run_checked": True,
        "disposition": "continue_locally",
    }
    assert client.post(path + "/recovery", json=review).status_code == 409
    review["fit_checked"] = True
    with sessions() as db:
        job = db.get(WorkshopJob, jid)
        equipment = db.get(WorkshopEquipment, job.equipment_id)
        equipment.readiness_status = "blocked"
        db.commit()
    assert client.get(path).json()["jobs"][0]["recoveryHolds404"] == ["INSPECTION_BLOCKED"]
    blocked = client.post(path + "/recovery", json=review)
    assert blocked.status_code == 409
    assert blocked.json()["detail"] == "HOLD_EQUIPMENT_MAINTENANCE_OR_INSPECTION"
    with sessions() as db:
        job = db.get(WorkshopJob, jid)
        equipment = db.get(WorkshopEquipment, job.equipment_id)
        equipment.readiness_status = "unverified"
        equipment.maintenance_due_at = datetime.now(UTC) - timedelta(days=1)
        db.commit()
    assert client.get(path).json()["jobs"][0]["recoveryHolds404"] == ["MAINTENANCE_OVERDUE"]
    overdue = client.post(path + "/recovery", json=review)
    assert overdue.status_code == 409
    assert overdue.json()["detail"] == "HOLD_EQUIPMENT_MAINTENANCE_OR_INSPECTION"
    with sessions() as db:
        job = db.get(WorkshopJob, jid)
        assert job.revision == 2
        equipment = db.get(WorkshopEquipment, job.equipment_id)
        equipment.maintenance_due_at = datetime.now(UTC) + timedelta(days=1)
        db.commit()
    assert client.get(path).json()["jobs"][0]["recoveryHolds404"] == []
    result = client.post(path + "/recovery", json=review)
    assert result.status_code == 201, result.text
    assert result.json()["machineControlEnabled"] is False
    assert client.post(path + "/recovery", json=review).status_code == 409
    assert len(client.get(path).json()["recoveryReviews"]) == 1
    with sessions() as db:
        job = db.get(WorkshopJob, jid)
        assert job.status == "active" and job.progress_percent == 30
        assert job.revision == 3
    # A new job revision alone does not make a previously used disposition reusable.
    repeat = client.post(path + "/recovery", json={**review, "expected_revision": 3})
    assert repeat.status_code == 409
    assert repeat.json()["detail"] == "HOLD_RECOVERY_ALREADY_RECORDED"
    with sessions() as db:
        assert db.get(WorkshopJob, jid).revision == 3

    # A newly admitted and linked observation supersedes the previous association.
    assert (
        client.post(
            "/api/v1/workshop-gateway-370/receipt",
            json=signed(key, devices=[device], nonce="b" * 32),
        ).status_code
        == 202
    )
    fresh = client.get(path).json()["receipt"]
    assert (
        client.post(
            path + "/link",
            json={**request, "expected_revision": 3, "receipt_id": fresh["receiptId"]},
        ).status_code
        == 201
    )
    stale = client.post(path + "/recovery", json={**review, "expected_revision": 4})
    assert stale.status_code == 409
    assert stale.json()["detail"] == "HOLD_SUPERSEDED_SAMPLE_ASSOCIATION"
    latest_link = client.get(path).json()["links"][0]["linkId"]
    with sessions() as db:
        job = db.get(WorkshopJob, jid)
        equipment = db.get(WorkshopEquipment, job.equipment_id)
        equipment.disabled = True
        db.commit()
    disabled = client.post(
        path + "/recovery",
        json={**review, "expected_revision": 4, "link_id": latest_link},
    )
    assert disabled.status_code == 409
    assert disabled.json()["detail"] == "HOLD_ACTIVE_SAMPLE_EQUIPMENT_REQUIRED"
    with sessions() as db:
        assert db.get(WorkshopJob, jid).revision == 4
    client.post("/api/v1/auth/logout")
    assert client.post(path + "/recovery", json=review).status_code in (401, 403)


def test_windows_inventory_has_no_print_progress(tmp_path, monkeypatch):
    client, _, key = prepared(tmp_path, monkeypatch)
    assert (
        client.post(
            "/api/v1/auth/bootstrap",
            json={"username": "owner", "password": "owner-password-123"},
        ).status_code
        == 201
    )
    assert client.post("/api/v1/workshop-gateway-370/receipt", json=signed(key)).status_code == 202
    devices = client.get("/api/v1/workshop-sample-392").json()["receipt"]["devices"]
    assert len(devices) == 1
    assert devices[0]["deviceId"] == "COM7"
    assert devices[0]["kind"] == "serial"
    assert devices[0]["status"] == "enumerated"
    assert devices[0]["progressPercent"] is None


def test_observation_gap_is_not_physical_downtime(tmp_path, monkeypatch):
    client, _, key = prepared(tmp_path, monkeypatch)
    assert (
        client.post(
            "/api/v1/auth/bootstrap",
            json={"username": "owner", "password": "owner-password-123"},
        ).status_code
        == 201
    )
    gateway = "/api/v1/workshop-gateway-370/receipt"
    path = "/api/v1/workshop-sample-392"
    now = int(time.time() * 1000)
    assert client.post(gateway, json=signed(key, observed=now - 70000)).status_code == 202
    stale = client.get(path).json()
    assert stale["receipt"]["fresh"] is False
    assert stale["observationHistory"][0]["observedGapMs"] is None
    assert client.post(gateway, json=signed(key, nonce="b" * 32, observed=now)).status_code == 202
    current = client.get(path).json()
    assert current["receipt"]["fresh"] is True
    assert current["observationHistory"][0]["observedGapMs"] == 70000
    assert len(current["observationHistory"]) == 2
    assert current["physicalFitVerified"] is False
    assert current["machineControlEnabled"] is False


def test_read_only_account_cannot_access_sample_custody(tmp_path, monkeypatch):
    client, _, key = prepared(tmp_path, monkeypatch)
    path = "/api/v1/workshop-sample-392"
    assert (
        client.post(
            "/api/v1/auth/bootstrap",
            json={"username": "owner", "password": "owner-password-123"},
        ).status_code
        == 201
    )
    credentials = {"username": "sample-reader", "password": "reader-password-123"}
    assert (
        client.post("/api/v1/auth/users", json={**credentials, "role": "read_only"}).status_code
        == 201
    )
    assert client.post("/api/v1/workshop-gateway-370/receipt", json=signed(key)).status_code == 202
    assert client.get(path).status_code == 200
    assert client.post("/api/v1/auth/logout").status_code == 200
    assert client.post("/api/v1/auth/login", json=credentials).status_code == 200
    assert client.get("/api/v1/auth/me").json()["role"] == "read_only"
    assert client.get(path).status_code == 403
    assert client.post(path + "/link", json={}).status_code == 403
    assert client.post(path + "/recovery", json={}).status_code == 403
