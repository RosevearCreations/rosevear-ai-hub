from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from rosevear_ai_hub.api import incident_workbench441 as workbench
from rosevear_ai_hub.database import Base, build_engine, get_session
from rosevear_ai_hub.main import create_app


def test_incident441_dedup_ack_and_fresh_recovery(tmp_path, monkeypatch):
    engine = build_engine(f"sqlite:///{tmp_path / 'incident441.db'}")
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine, expire_on_commit=False)

    def override():
        with sessions() as db:
            yield db

    app = create_app()
    app.dependency_overrides[get_session] = override
    client = TestClient(app)
    assert (
        client.post(
            "/api/v1/auth/bootstrap",
            json={"username": "owner", "password": "owner-password-123"},
        ).status_code
        == 201
    )
    observed = {}
    monkeypatch.setattr(workbench, "observations441", lambda: observed)
    root = "/api/v1/system/master-shell-338-incident/workbench441"
    assert all(
        row["incident"] is None for row in client.post(root + "/scan", json={}).json()["masters"]
    )
    key = "ai-data-platform"
    observed[key] = {"accepted": True, "state": "UNHEALTHY", "issuedAtMs": 100}
    first = client.post(root + "/scan", json={}).json()["masters"][0]["incident"]
    assert first["status"] == "open"
    second = client.post(root + "/scan", json={}).json()["masters"][0]["incident"]
    assert first == second
    assert client.get("/api/v1/notifications/summary").json()["total"] == 1
    body = {"app_id": key, "revision": first["revision"], "action": "acknowledge"}
    ack = client.post(root + "/action", json=body)
    assert ack.status_code == 200
    assert client.post(root + "/action", json=body).status_code == 409
    rev = ack.json()["masters"][0]["incident"]["revision"]
    verify = {"app_id": key, "revision": rev, "action": "verify_source_recovery"}
    assert client.post(root + "/action", json=verify).status_code == 409
    observed[key] = {"accepted": True, "state": "HEALTHY", "issuedAtMs": 101}
    recovered = client.post(root + "/action", json=verify)
    assert recovered.status_code == 200
    assert recovered.json()["masters"][0]["incident"]["status"] == "source_recovered"
    assert recovered.json()["cross_master_closure_verified"] is False
    observed[key] = {"accepted": True, "state": "DEGRADED", "issuedAtMs": 102}
    reopened = client.post(root + "/scan", json={}).json()["masters"][0]["incident"]
    assert reopened["status"] == "open"
    assert reopened["correlation_id"] != first["correlation_id"]
    assert client.get("/api/v1/notifications/summary").json()["total"] == 2
    assert client.post("/api/v1/auth/logout").status_code == 200
    assert client.get(root).status_code == 401
