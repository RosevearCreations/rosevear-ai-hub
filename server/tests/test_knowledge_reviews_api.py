"""Build 055 private source reviews; metadata stays local without schema changes."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from rosevear_ai_hub.database import Base, build_engine, get_session
from rosevear_ai_hub.main import create_app
from rosevear_ai_hub.models import KnowledgeChunk, KnowledgeCollection, KnowledgeDocument


def make_client(tmp_path):
    engine = build_engine(f"sqlite:///{tmp_path / 'knowledge-reviews.db'}")
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine, expire_on_commit=False)
    with sessions() as db:
        db.add(KnowledgeCollection(id=1, name="Inbox", local_only=True))
        db.add(
            KnowledgeDocument(
                id=7,
                collection_id=1,
                filename="maker-note.md",
                content_hash="f" * 64,
                mime_type="text/markdown",
                source_path="7.md",
                size_bytes=9,
                extracted_text="Example.",
                metadata_json={"page_count": 1, "origin": "manual"},
                status="ingested",
            )
        )
        db.commit()

    def dependency():
        with sessions() as db:
            yield db

    app = create_app()
    app.dependency_overrides[get_session] = dependency
    client = TestClient(app)
    assert (
        client.post(
            "/api/v1/auth/bootstrap",
            json={"username": "owner", "password": "owner-password-123"},
        ).status_code
        == 201
    )
    return client, sessions


def test_source_review_persists_without_losing_ingestion_metadata(tmp_path) -> None:
    client, sessions = make_client(tmp_path)
    result = client.patch(
        "/api/v1/knowledge/documents/7/review",
        json={"status": "flagged", "note": "Check origin before trusting this."},
    )
    assert result.status_code == 200
    assert result.json()["document_id"] == 7
    assert result.json()["status"] == "flagged"
    assert result.json()["reviewed_by_user_id"] == 1
    assert client.get("/api/v1/knowledge/reviews").json()[0]["status"] == "flagged"
    with sessions() as db:
        record = db.get(KnowledgeDocument, 7)
        assert record.metadata_json["page_count"] == 1
        assert record.metadata_json["origin"] == "manual"
        assert record.metadata_json["hub_source_review"]["status"] == "flagged"
        assert record.status == "ingested"


def test_review_limits_and_unknown_document_do_not_write(tmp_path) -> None:
    client, _ = make_client(tmp_path)
    assert (
        client.patch(
            "/api/v1/knowledge/documents/89/review",
            json={"status": "approved", "note": ""},
        ).status_code
        == 404
    )
    assert (
        client.patch(
            "/api/v1/knowledge/documents/7/review",
            json={"status": "approved", "note": "x" * 501},
        ).status_code
        == 422
    )
    assert (
        client.patch(
            "/api/v1/knowledge/documents/7/review",
            json={"status": "deleted", "note": ""},
        ).status_code
        == 422
    )
    assert client.get("/api/v1/knowledge/reviews").json() == []


def test_viewer_cannot_read_review_notes_or_change_review(tmp_path) -> None:
    client, _ = make_client(tmp_path)
    assert (
        client.patch(
            "/api/v1/knowledge/documents/7/review",
            json={"status": "approved", "note": "Owner-only source assessment"},
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/api/v1/auth/users",
            json={
                "username": "review-reader",
                "password": "reader-password-123",
                "role": "read_only",
            },
        ).status_code
        == 201
    )
    assert client.post("/api/v1/auth/logout").status_code == 200
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"username": "review-reader", "password": "reader-password-123"},
        ).status_code
        == 200
    )
    assert client.get("/api/v1/knowledge/reviews").status_code == 403
    assert (
        client.patch(
            "/api/v1/knowledge/documents/7/review",
            json={"status": "flagged", "note": "Not permitted"},
        ).status_code
        == 403
    )
    assert client.get("/api/v1/knowledge/documents").status_code == 200


def test_436_reviewed_ocr_and_revision_link(tmp_path):
    client, sessions = make_client(tmp_path)
    with sessions() as db:
        db.add(
            KnowledgeDocument(
                id=8,
                collection_id=1,
                filename="scan.pdf",
                content_hash="a" * 64,
                mime_type="application/pdf",
                source_path="originals/scan.pdf",
                size_bytes=100,
                extracted_text="\n\n",
                metadata_json={"page_count": 2},
                status="no_text",
            )
        )
        db.commit()
    base = "/api/v1/knowledge/documents/8"
    assert client.get(base + "/lifecycle436").json()["ocr_eligible"]
    body = {
        "content_hash": "a" * 64,
        "expected_revision": 0,
        "category": "manual",
        "previous_document_id": 7,
        "reviewed": True,
    }
    saved = client.post(base + "/lifecycle436", json=body)
    assert saved.status_code == 200, saved.text
    assert saved.json()["previous_link_current"]
    assert client.post(base + "/lifecycle436", json=body).status_code == 409
    ocr = {"content_hash": "a" * 64, "pages": ["First page", "Second page"], "reviewed": True}
    assert client.post(base + "/ocr436", json={**ocr, "pages": ["Incomplete"]}).status_code == 422
    assert client.post(base + "/ocr436", json={**ocr, "content_hash": "b" * 64}).status_code == 409
    saved = client.post(base + "/ocr436", json=ocr)
    assert saved.status_code == 200, saved.text
    assert saved.json()["ocr_imported"]
    assert saved.json()["index_status"] == "ingested"
    assert client.post(base + "/ocr436", json=ocr).status_code == 409
    with sessions() as db:
        record = db.get(KnowledgeDocument, 8)
        assert record.content_hash == "a" * 64
        assert record.source_path == "originals/scan.pdf"
        assert record.extracted_text == "First page\n\nSecond page"
        assert record.metadata_json["citation_spans"][1]["page"] == 2
        assert record.metadata_json["lifecycle436"]["category"] == "manual"
    assert TestClient(client.app).get(base + "/lifecycle436").status_code == 401


def test_437_scoped_reviewed_workshop_evidence(tmp_path):
    client, sessions = make_client(tmp_path)
    url = "/api/v1/knowledge/documents/7/workshop437"
    request = {
        "content_hash": "f" * 64,
        "collection_id": 1,
        "equipment": "Example model",
        "symptom": "Example",
        "source_matches_equipment": True,
    }
    assert client.post(url, json=request).status_code == 409
    with sessions() as db:
        document = db.get(KnowledgeDocument, 7)
        document.status = "indexed"
        db.add(
            KnowledgeChunk(
                document_id=7,
                ordinal=0,
                text="Example.",
                start_char=0,
                end_char=8,
                citation_metadata={"page": 1},
                embedding_reference=None,
            )
        )
        db.commit()
    assert client.post(url, json=request).status_code == 409
    assert (
        client.post(
            "/api/v1/knowledge/documents/7/lifecycle436",
            json={
                "content_hash": "f" * 64,
                "expected_revision": 0,
                "category": "manual",
                "reviewed": True,
            },
        ).status_code
        == 200
    )
    assert (
        client.patch(
            "/api/v1/knowledge/documents/7/review", json={"status": "approved"}
        ).status_code
        == 200
    )
    assert client.post(url, json={**request, "collection_id": 2}).status_code == 409
    assert client.post(url, json={**request, "source_matches_equipment": False}).status_code == 422
    response = client.post(url, json=request)
    assert response.status_code == 200, response.text
    assert response.json()["hits"][0]["page"] == 1
    assert response.json()["hits"][0]["text"] == "Example."
    assert client.post(url, json={**request, "symptom": "unmatched"}).json()["hits"] == []
    assert (
        client.patch("/api/v1/knowledge/documents/7/review", json={"status": "flagged"}).status_code
        == 200
    )
    assert client.post(url, json=request).status_code == 409
    assert TestClient(client.app).post(url, json=request).status_code in {401, 403}
