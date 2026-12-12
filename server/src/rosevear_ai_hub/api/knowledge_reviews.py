"""Build 055: bounded source review metadata for private knowledge projects."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from rosevear_ai_hub.api.knowledge import RetrievalDependency, _search_hit_response
from rosevear_ai_hub.audit import record_audit_event
from rosevear_ai_hub.auth import require_roles
from rosevear_ai_hub.database import get_session
from rosevear_ai_hub.knowledge.citations import page_citation_spans
from rosevear_ai_hub.knowledge.retrieval import RetrievalFilters
from rosevear_ai_hub.models import KnowledgeChunk, KnowledgeDocument, User
from rosevear_ai_hub.schemas import KnowledgeSearchResponse

router = APIRouter(prefix="/api/v1/knowledge", tags=["knowledge-review"])
Reviewer = Annotated[User, Depends(require_roles("owner", "administrator"))]
Database = Annotated[Session, Depends(get_session)]
ReviewStatus = Literal["needs_review", "approved", "flagged"]


class ReviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: ReviewStatus
    note: str = Field(default="", max_length=500)


class ReviewResponse(BaseModel):
    document_id: int
    status: ReviewStatus
    note: str
    updated_at: str
    reviewed_by_user_id: int | None


def _read_review(document: KnowledgeDocument) -> ReviewResponse | None:
    metadata = document.metadata_json
    if not isinstance(metadata, dict):
        return None
    review = metadata.get("hub_source_review")
    if not isinstance(review, dict) or review.get("status") not in (
        "needs_review",
        "approved",
        "flagged",
    ):
        return None
    return ReviewResponse(
        document_id=document.id,
        status=review["status"],
        note=str(review.get("note", ""))[:500],
        updated_at=str(review.get("updated_at", "")),
        reviewed_by_user_id=review.get("reviewed_by_user_id"),
    )


@router.get("/reviews", response_model=list[ReviewResponse])
def list_reviews(
    _actor: Reviewer,
    db: Database,
    limit: int = Query(default=100, ge=1, le=100),
) -> list[ReviewResponse]:
    """Private review notes; readers without review privileges see source metadata only."""
    items = db.scalars(
        select(KnowledgeDocument).order_by(KnowledgeDocument.id.desc()).limit(limit)
    ).all()
    return [review for item in items if (review := _read_review(item)) is not None]


@router.patch("/documents/{document_id}/review", response_model=ReviewResponse)
def review_document(
    document_id: int,
    body: ReviewRequest,
    actor: Reviewer,
    db: Database,
) -> ReviewResponse:
    document = db.get(KnowledgeDocument, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Knowledge source not found.")
    if "\x00" in body.note:
        raise HTTPException(status_code=422, detail="Review note contains invalid characters.")

    metadata = dict(document.metadata_json) if isinstance(document.metadata_json, dict) else {}
    metadata["hub_source_review"] = {
        "status": body.status,
        "note": body.note.strip(),
        "updated_at": datetime.now(UTC).isoformat(),
        "reviewed_by_user_id": actor.id,
    }
    document.metadata_json = metadata
    record_audit_event(
        db,
        actor_user_id=actor.id,
        event_type="knowledge.source.reviewed",
        object_type="knowledge_document",
        object_id=str(document.id),
        action="review",
        arguments={"status": body.status},
        result={"ok": True},
    )
    db.commit()
    db.refresh(document)
    return _read_review(document)


class Lifecycle436(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    expected_revision: int = Field(ge=0)
    content_hash: str = Field(pattern=r"^[a-f0-9]{64}$")
    category: Literal["unclassified", "manual", "procedure", "safety", "reference", "project"]
    previous_document_id: int | None = Field(default=None, ge=1)
    reviewed: Literal[True]


class OCRImport436(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    content_hash: str = Field(pattern=r"^[a-f0-9]{64}$")
    pages: list[Annotated[str, Field(max_length=20000)]] = Field(min_length=1, max_length=50)
    reviewed: Literal[True]


def _document436(db: Session, document_id: int, *, lock: bool = False) -> KnowledgeDocument:
    if lock:
        if db.get_bind().dialect.name != "sqlite":
            raise HTTPException(status_code=409, detail="Local SQLite document custody required.")
        db.execute(
            update(KnowledgeDocument)
            .where(KnowledgeDocument.id == document_id)
            .values(content_hash=KnowledgeDocument.content_hash)
        )
    document = db.get(KnowledgeDocument, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Knowledge source not found.")
    if lock:
        db.refresh(document)
    return document


def _lifecycle436(db: Session, document: KnowledgeDocument) -> dict:
    metadata = document.metadata_json if isinstance(document.metadata_json, dict) else {}
    lifecycle = metadata.get("lifecycle436", {})
    if not isinstance(lifecycle, dict):
        lifecycle = {}
    previous_id = lifecycle.get("previous_document_id")
    previous = db.get(KnowledgeDocument, previous_id) if type(previous_id) is int else None
    valid_link = bool(
        previous
        and previous.collection_id == document.collection_id
        and previous.content_hash == lifecycle.get("previous_content_hash")
    )
    return {
        "document_id": document.id,
        "content_hash": document.content_hash,
        "revision": lifecycle.get("revision", 0),
        "category": lifecycle.get("category", "unclassified"),
        "previous_document_id": previous_id,
        "previous_link_current": valid_link,
        "ocr_imported": isinstance(metadata.get("ocr436"), dict),
        "ocr_eligible": (
            document.mime_type == "application/pdf"
            and not document.extracted_text.strip()
            and document.status in {"ingested", "no_text"}
            and type(metadata.get("page_count")) is int
            and 1 <= metadata["page_count"] <= 50
            and not metadata.get("ocr436")
        ),
        "page_count": metadata.get("page_count"),
        "index_status": document.status,
        "original_modified": False,
        "older_revision_search_excluded": False,
    }


@router.get("/documents/{document_id}/lifecycle436")
def get_lifecycle436(document_id: int, _actor: Reviewer, db: Database) -> dict:
    return _lifecycle436(db, _document436(db, document_id))


@router.post("/documents/{document_id}/lifecycle436")
def save_lifecycle436(document_id: int, body: Lifecycle436, actor: Reviewer, db: Database) -> dict:
    document = _document436(db, document_id, lock=True)
    report = _lifecycle436(db, document)
    if body.content_hash != document.content_hash or body.expected_revision != report["revision"]:
        raise HTTPException(status_code=409, detail="Refresh the current document lifecycle.")
    previous_hash = None
    if body.previous_document_id is not None:
        previous = db.get(KnowledgeDocument, body.previous_document_id)
        if (
            previous is None
            or previous.id >= document.id
            or previous.collection_id != document.collection_id
            or previous.content_hash == document.content_hash
        ):
            raise HTTPException(
                status_code=422, detail="Choose an earlier distinct source in the same collection."
            )
        previous_hash = previous.content_hash
    metadata = dict(document.metadata_json or {})
    metadata["lifecycle436"] = {
        "revision": body.expected_revision + 1,
        "category": body.category,
        "previous_document_id": body.previous_document_id,
        "previous_content_hash": previous_hash,
    }
    document.metadata_json = metadata
    record_audit_event(
        db,
        actor_user_id=actor.id,
        event_type="knowledge.lifecycle436",
        object_type="knowledge_document",
        object_id=str(document.id),
        action="classification_and_revision_link",
        arguments=body.model_dump(),
        result={"ok": True, "original_modified": False},
    )
    db.commit()
    return _lifecycle436(db, document)


@router.post("/documents/{document_id}/ocr436")
def import_ocr436(document_id: int, body: OCRImport436, actor: Reviewer, db: Database) -> dict:
    document = _document436(db, document_id, lock=True)
    report = _lifecycle436(db, document)
    if body.content_hash != document.content_hash or not report["ocr_eligible"]:
        raise HTTPException(status_code=409, detail="Only untranscribed image-only PDFs qualify.")
    if db.scalar(
        select(KnowledgeChunk.id).where(KnowledgeChunk.document_id == document.id).limit(1)
    ):
        raise HTTPException(status_code=409, detail="Existing index evidence requires review.")
    if (
        len(body.pages) != report["page_count"]
        or sum(map(len, body.pages)) > 200000
        or not any(page.strip() for page in body.pages)
        or any("\x00" in page for page in body.pages)
    ):
        raise HTTPException(status_code=422, detail="Supply bounded reviewed text for every page.")
    text, spans = page_citation_spans(body.pages)
    metadata = dict(document.metadata_json or {})
    metadata.update(
        {
            "citation_spans": spans,
            "character_count": len(text),
            "ocr436": {
                "kind": "owner_reviewed_external_ocr_transcript",
                "source_hash": document.content_hash,
                "reviewed_at": datetime.now(UTC).isoformat(),
                "actor_id": actor.id,
                "image_correspondence_machine_verified": False,
            },
        }
    )
    document.metadata_json = metadata
    document.extracted_text = text
    document.status = "ingested"
    document.indexed_at = None
    record_audit_event(
        db,
        actor_user_id=actor.id,
        event_type="knowledge.ocr436",
        object_type="knowledge_document",
        object_id=str(document.id),
        action="reviewed_transcript_import",
        arguments={"content_hash": body.content_hash, "pages": len(body.pages)},
        result={"ok": True, "original_modified": False},
    )
    db.commit()
    return _lifecycle436(db, document)


class WorkshopRequest437(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    content_hash: str = Field(pattern=r"^[a-f0-9]{64}$")
    collection_id: int = Field(ge=1)
    equipment: str = Field(min_length=1, max_length=120)
    symptom: str = Field(min_length=3, max_length=300)
    source_matches_equipment: Literal[True]


@router.post("/documents/{document_id}/workshop437", response_model=KnowledgeSearchResponse)
async def workshop_evidence437(
    document_id: int,
    body: WorkshopRequest437,
    _actor: Reviewer,
    db: Database,
    retrieval: RetrievalDependency,
) -> KnowledgeSearchResponse:
    """Return exact local evidence, never an executable repair plan."""
    document = _document436(db, document_id)
    review = _read_review(document)
    lifecycle = _lifecycle436(db, document)
    if (
        document.content_hash != body.content_hash
        or document.collection_id != body.collection_id
        or document.status != "indexed"
        or review is None
        or review.status != "approved"
        or lifecycle["category"] not in {"manual", "procedure", "safety", "reference", "project"}
    ):
        raise HTTPException(
            status_code=409,
            detail="Select an indexed, classified, approved source matching this equipment.",
        )
    if not body.equipment.strip() or len(body.symptom.strip()) < 3:
        raise HTTPException(status_code=422, detail="Enter equipment and diagnostic search terms.")
    result = await retrieval.search(
        db,
        body.symptom,
        top_k=5,
        filters=RetrievalFilters(
            collection_ids=(document.collection_id,), document_ids=(document.id,)
        ),
        mode="keyword",
    )
    hits = [
        _search_hit_response(hit)
        for hit in result.hits
        if hit.document_id == document.id and hit.collection_id == document.collection_id
    ]
    return KnowledgeSearchResponse(
        query=result.query, method=result.method, fallback_reason=result.fallback_reason, hits=hits
    )
