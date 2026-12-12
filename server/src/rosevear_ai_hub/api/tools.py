"""Tool registry administration API for Build 017."""

from __future__ import annotations

import asyncio
from datetime import datetime
from typing import Annotated, Any, Literal
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from rosevear_ai_hub.api.knowledge import (
    ProviderRegistryDependency,
    RetrievalDependency,
    answer_knowledge,
    search_knowledge,
)
from rosevear_ai_hub.audit import record_audit_event
from rosevear_ai_hub.auth import require_roles
from rosevear_ai_hub.config import get_settings
from rosevear_ai_hub.database import get_session
from rosevear_ai_hub.models import (
    Integration,
    KnowledgeCollection,
    KnowledgeDocument,
    ToolRecord,
    User,
)
from rosevear_ai_hub.providers.base import ProviderRequestError
from rosevear_ai_hub.schemas import KnowledgeAnswerRequest, KnowledgeSearchRequest
from rosevear_ai_hub.tool_registry import (
    ToolRiskLevel,
    confirmation_policy,
    risk_label,
    sync_builtin_tools,
)

router = APIRouter(prefix="/api/v1/tools", tags=["tools"])


class ToolResponse(BaseModel):
    id: int
    tool_key: str
    display_name: str
    description: str
    integration_key: str | None
    integration_name: str | None
    capabilities: list[str]
    risk_level: int
    risk_label: str
    confirmation_policy: str
    input_schema: dict[str, Any]
    output_schema: dict[str, Any]
    enabled: bool
    built_in: bool
    created_at: datetime
    updated_at: datetime


class ToolUpdateRequest(BaseModel):
    enabled: bool


class ToolRegistrySummary(BaseModel):
    tool_count: int
    enabled_count: int
    disabled_count: int
    counts_by_risk: dict[str, int]
    capabilities: list[str]


def _response(
    tool: ToolRecord,
    integration: Integration | None,
) -> ToolResponse:
    return ToolResponse(
        id=tool.id,
        tool_key=tool.tool_key,
        display_name=tool.display_name,
        description=tool.description,
        integration_key=integration.integration_key if integration else None,
        integration_name=integration.name if integration else None,
        capabilities=list(tool.capabilities_json or []),
        risk_level=tool.risk_level,
        risk_label=risk_label(tool.risk_level),
        confirmation_policy=confirmation_policy(tool.risk_level),
        input_schema=dict(tool.input_schema_json or {}),
        output_schema=dict(tool.output_schema_json or {}),
        enabled=tool.enabled,
        built_in=tool.built_in,
        created_at=tool.created_at,
        updated_at=tool.updated_at,
    )


def _load_rows(db: Session) -> list[tuple[ToolRecord, Integration | None]]:
    sync_builtin_tools(db)
    db.commit()
    return list(
        db.execute(
            select(ToolRecord, Integration)
            .outerjoin(Integration, ToolRecord.integration_id == Integration.id)
            .order_by(ToolRecord.risk_level.asc(), ToolRecord.tool_key.asc())
        ).all()
    )


@router.get("", response_model=list[ToolResponse])
def list_tools(
    db: Annotated[Session, Depends(get_session)],
) -> list[ToolResponse]:
    return [_response(tool, integration) for tool, integration in _load_rows(db)]


@router.get("/summary", response_model=ToolRegistrySummary)
def registry_summary(
    db: Annotated[Session, Depends(get_session)],
) -> ToolRegistrySummary:
    rows = _load_rows(db)
    counts_by_risk = {
        "read": 0,
        "low_risk_action": 0,
        "confirmation_required": 0,
        "prohibited_autonomous": 0,
    }
    capabilities: set[str] = set()
    enabled_count = 0

    for tool, _ in rows:
        label = risk_label(tool.risk_level)
        counts_by_risk[label] = counts_by_risk.get(label, 0) + 1
        capabilities.update(tool.capabilities_json or [])
        if tool.enabled:
            enabled_count += 1

    return ToolRegistrySummary(
        tool_count=len(rows),
        enabled_count=enabled_count,
        disabled_count=len(rows) - enabled_count,
        counts_by_risk=counts_by_risk,
        capabilities=sorted(capabilities),
    )


@router.get("/{tool_key}", response_model=ToolResponse)
def get_tool(
    tool_key: str,
    db: Annotated[Session, Depends(get_session)],
) -> ToolResponse:
    sync_builtin_tools(db)
    db.commit()
    row = db.execute(
        select(ToolRecord, Integration)
        .outerjoin(Integration, ToolRecord.integration_id == Integration.id)
        .where(ToolRecord.tool_key == tool_key)
    ).one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail="Tool not found.")
    return _response(row[0], row[1])


@router.patch("/{tool_key}", response_model=ToolResponse)
def update_tool(
    tool_key: str,
    payload: ToolUpdateRequest,
    actor: Annotated[User, Depends(require_roles("owner", "administrator"))],
    db: Annotated[Session, Depends(get_session)],
) -> ToolResponse:
    sync_builtin_tools(db)
    tool = db.scalar(select(ToolRecord).where(ToolRecord.tool_key == tool_key))
    if tool is None:
        raise HTTPException(status_code=404, detail="Tool not found.")

    if payload.enabled and tool.risk_level == int(ToolRiskLevel.PROHIBITED_AUTONOMOUS):
        raise HTTPException(
            status_code=409,
            detail="Level 3 tools cannot be enabled for autonomous execution.",
        )

    changed = tool.enabled != payload.enabled
    tool.enabled = payload.enabled
    if changed:
        record_audit_event(
            db,
            actor_user_id=actor.id,
            event_type="tool.registry.updated",
            object_type="tool",
            object_id=tool.tool_key,
            action="enable" if tool.enabled else "disable",
            arguments={"enabled": tool.enabled},
            result={"ok": True},
            tool_key=tool.tool_key,
            risk_level=tool.risk_level,
        )
    db.commit()
    db.refresh(tool)
    integration = db.get(Integration, tool.integration_id) if tool.integration_id else None
    return _response(tool, integration)


class WorkflowStep439(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    run_id: str = Field(pattern=r"^[a-f0-9-]{36}$")
    tool_key: Literal["knowledge.search", "knowledge.answer"]
    collection_id: int = Field(gt=0)
    document_id: int = Field(gt=0)
    content_hash: str = Field(pattern=r"^[a-f0-9]{64}$")
    query: str = Field(min_length=3, max_length=500)
    model: str = Field(default="", max_length=255)
    approved: Literal[True]


@router.post("/workflow439/step")
async def workflow_step439(
    body: WorkflowStep439,
    actor: Annotated[User, Depends(require_roles("owner", "administrator"))],
    db: Annotated[Session, Depends(get_session)],
    retrieval: RetrievalDependency,
    registry: ProviderRegistryDependency,
) -> dict:
    """Execute one approved private read; never dispatch generated commands."""
    document = db.get(KnowledgeDocument, body.document_id)
    collection = db.get(KnowledgeCollection, body.collection_id)
    if (
        document is None
        or collection is None
        or not collection.local_only
        or document.collection_id != collection.id
        or document.content_hash != body.content_hash
        or document.status != "indexed"
    ):
        raise HTTPException(status_code=409, detail="Select an exact indexed private source.")
    query = body.query.strip()
    if len(query) < 3:
        raise HTTPException(status_code=422, detail="Enter a specific question.")
    if body.tool_key == "knowledge.answer":
        if not body.model.strip():
            raise HTTPException(status_code=422, detail="Select a local model.")
        try:
            local_url = urlsplit(get_settings().ollama_base_url)
            provider = registry.get("ollama")
        except (ValueError, ProviderRequestError) as exc:
            raise HTTPException(status_code=409, detail="Local model unavailable.") from exc
        if (
            local_url.scheme not in {"http", "https"}
            or local_url.hostname not in {"localhost", "127.0.0.1", "::1"}
            or local_url.username is not None
            or local_url.password is not None
            or provider.descriptor.provider_type != "local"
        ):
            raise HTTPException(status_code=409, detail="Loopback local model required.")
    sync_builtin_tools(db)
    tool = db.scalar(select(ToolRecord).where(ToolRecord.tool_key == body.tool_key))
    if tool is None or not tool.enabled or tool.risk_level != 0 or not tool.built_in:
        raise HTTPException(status_code=409, detail="Read tool disabled or not approved.")
    record_audit_event(
        db,
        actor_user_id=actor.id,
        event_type="workflow439.step",
        object_type="private_workflow",
        object_id=body.run_id,
        action="start",
        tool_key=body.tool_key,
        risk_level=0,
        arguments={"document_id": body.document_id, "collection_id": body.collection_id},
        result={"status": "started"},
    )
    db.commit()
    options = {
        "query": query,
        "top_k": 5,
        "mode": "keyword",
        "collection_ids": [body.collection_id],
        "document_ids": [body.document_id],
    }
    try:
        async with asyncio.timeout(90):
            if body.tool_key == "knowledge.search":
                output = await search_knowledge(KnowledgeSearchRequest(**options), db, retrieval)
                state = "evidence_found" if output.hits else "insufficient_evidence"
            else:
                output = await answer_knowledge(
                    KnowledgeAnswerRequest(**options, provider="ollama", model=body.model),
                    db,
                    retrieval,
                    registry,
                )
                state = output.grounding_status
            result = output.model_dump()
            if len(str(result)) > 100000:
                raise ValueError("Output limit exceeded.")
    except (HTTPException, TimeoutError, ValueError) as exc:
        record_audit_event(
            db,
            actor_user_id=actor.id,
            event_type="workflow439.step",
            object_type="private_workflow",
            object_id=body.run_id,
            action="finish",
            tool_key=body.tool_key,
            risk_level=0,
            result={"status": "failed"},
        )
        db.commit()
        raise HTTPException(
            status_code=503, detail="Local read step unavailable or exceeded limits."
        ) from exc
    record_audit_event(
        db,
        actor_user_id=actor.id,
        event_type="workflow439.step",
        object_type="private_workflow",
        object_id=body.run_id,
        action="finish",
        tool_key=body.tool_key,
        risk_level=0,
        result={"status": state},
    )
    db.commit()
    return {"tool_key": body.tool_key, "state": state, "output": result}
