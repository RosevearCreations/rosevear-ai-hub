from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from rosevear_ai_hub.api import acceptance444 as board
from rosevear_ai_hub.database import Base, build_engine, get_session
from rosevear_ai_hub.main import create_app


def test_444_fixed_denominator_does_not_promote_signed_snapshot_or_backup_names():
    stats = {
        "apps": [
            {"appId": "ai-data-platform", "accepted": True, "state": "HEALTHY"},
            {"appId": "rosevear-ai-hub", "accepted": True, "state": "HEALTHY"},
            {"appId": "rosevear-ai-hub", "accepted": True, "state": "HEALTHY"},
        ]
    }
    backup = {"directory_state": "present", "archive_count": 3, "evidence_file_count": 2}
    result = board.summarize444(stats, backup, "a" * 40)
    assert result["expected_source_count"] == 7
    assert result["signed_snapshot_count"] == 1
    assert result["independently_verified_live_connections"] == 0
    assert result["operational_acceptance_verified"] is False
    assert result["release_ci_verified"] is False
    assert result["backup"]["archive_count"] == 3
    assert result["backup"]["off_machine_restore"] == "not_verified"
    assert result["backup"]["archive_integrity"] == "not_checked"
    assert all(row["live_integration"] == "not_verified" for row in result["apps"])


def test_444_owner_only_no_store_and_no_host_paths(tmp_path, monkeypatch):
    engine = build_engine(f"sqlite:///{tmp_path / 'acceptance444.db'}")
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine, expire_on_commit=False)

    def override():
        with sessions() as db:
            yield db

    app = create_app()
    app.dependency_overrides[get_session] = override
    owner, reader = TestClient(app), TestClient(app)
    root = "/api/v1/system/acceptance444"
    assert reader.get(root).status_code == 401
    assert (
        owner.post(
            "/api/v1/auth/bootstrap",
            json={"username": "owner", "password": "owner-password-123"},
        ).status_code
        == 201
    )
    assert (
        owner.post(
            "/api/v1/auth/users",
            json={"username": "reader", "password": "reader-password-123", "role": "read_only"},
        ).status_code
        == 201
    )
    reader.post(
        "/api/v1/auth/login", json={"username": "reader", "password": "reader-password-123"}
    )
    assert reader.get(root).status_code == 403
    monkeypatch.setattr(board, "local_statistics365", lambda **kwargs: {"apps": []})
    monkeypatch.setattr(
        board, "collect_backup_inventory", lambda path: {"directory_state": "not_found"}
    )
    monkeypatch.setattr(board, "LOADED_SHA389", None)
    response = owner.get(root)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert response.json()["backup"]["archive_count"] is None
    assert response.json()["signed_snapshot_count"] == 0
    assert str(tmp_path) not in response.text
    assert owner.post(root, json={"verified": True}).status_code == 405
