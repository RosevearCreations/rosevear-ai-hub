"""Build 392: explicit local sample association, never a machine command."""

import json
import os
import time
from datetime import UTC, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field, StrictBool
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from rosevear_ai_hub.audit import record_audit_event
from rosevear_ai_hub.auth import require_roles
from rosevear_ai_hub.database import get_session
from rosevear_ai_hub.models import (
    AuditEvent,
    User,
    WorkshopEquipment,
    WorkshopGatewayReceipt370,
    WorkshopJob,
    WorkshopMaintenancePlan,
)

router = APIRouter(prefix="/api/v1/workshop-sample-392", tags=["workshop-sample392"])
Owner = Annotated[User, Depends(require_roles("owner"))]
DB = Annotated[Session, Depends(get_session)]
EVENT = "workshop392.sample_observation_linked"
REVIEW = "workshop392.sample_recovery_reviewed"


class Link392(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    job_id: int = Field(gt=0)
    expected_revision: int = Field(gt=0)
    receipt_id: int = Field(gt=0)
    device_id: str = Field(pattern=r"^[A-Za-z0-9 _.,():/-]{1,96}$")
    sample_reference: str = Field(pattern=r"^DND-[A-Z0-9-]{1,48}$")
    maker_association_confirmed: StrictBool


class Recovery392(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    job_id: int = Field(gt=0)
    expected_revision: int = Field(gt=0)
    link_id: int = Field(gt=0)
    identity_checked: StrictBool
    condition_checked: StrictBool
    fit_checked: StrictBool
    duplicate_run_checked: StrictBool
    disposition: Literal["hold", "continue_locally", "remake", "retire"]


def _latest(db):
    collector = os.environ.get("ROSEVEAR_WORKSHOP370_COLLECTOR_ID", "")
    if not collector:
        return None
    return db.scalar(
        select(WorkshopGatewayReceipt370)
        .where(WorkshopGatewayReceipt370.collector_id == collector)
        .order_by(
            WorkshopGatewayReceipt370.observed_at_ms.desc(), WorkshopGatewayReceipt370.id.desc()
        )
        .limit(1)
    )


def _devices(row):
    if row is None or len(row.payload_json) > 13000:
        return []
    try:
        packet = json.loads(row.payload_json)
        if (
            packet["collector_id"] != row.collector_id
            or packet["observed_at_ms"] != row.observed_at_ms
            or packet["expires_at_ms"] != row.expires_at_ms
            or packet["nonce"] != row.nonce
            or packet.get("commands_sent", 0) != 0
            or packet.get("physical_devices_verified", False) is not False
        ):
            return []
        return [
            {
                "deviceId": d["device_id"],
                "label": d["label"],
                "status": d["presence"],
                "kind": d["kind"],
                "proof": d["proof"],
                "progressPercent": d.get("progress_percent"),
            }
            for d in packet["devices"][:48]
            if (d.get("kind"), d.get("proof"))
            in {
                ("octoprint", "octoprint_loopback"),
                ("serial", "windows_registry"),
                ("printer_queue", "windows_registry"),
            }
        ]
    except (ValueError, TypeError, KeyError):
        return []


def _fresh(row, now):
    return bool(
        row and row.observed_at_ms <= now <= row.expires_at_ms and now - row.observed_at_ms <= 90000
    )


def _recovery_holds404(db, equipment, now: datetime) -> list[str]:
    """Registry and due-date holds only; absence is not a safety certification."""
    if equipment is None or equipment.disabled:
        return ["EQUIPMENT_DISABLED_OR_UNAVAILABLE"]
    holds = []
    if equipment.readiness_status == "blocked":
        holds.append("INSPECTION_BLOCKED")
    plan = db.scalar(
        select(WorkshopMaintenancePlan).where(
            WorkshopMaintenancePlan.equipment_id == equipment.id
        )
    )
    due = plan.next_due_at if plan else equipment.maintenance_due_at
    if due is not None:
        due = due.replace(tzinfo=UTC) if due.tzinfo is None else due.astimezone(UTC)
        if due <= now:
            holds.append("MAINTENANCE_OVERDUE")
    return holds


@router.get("")
def board392(_owner: Owner, db: DB, response: Response):
    response.headers["Cache-Control"] = "no-store"
    row = _latest(db)
    now = int(time.time() * 1000)
    jobs = db.scalars(
        select(WorkshopJob)
        .where(WorkshopJob.archived.is_(False), WorkshopJob.category == "3d_print")
        .order_by(WorkshopJob.id.desc())
        .limit(100)
    ).all()
    eligible = []
    for job in jobs:
        equipment = db.get(WorkshopEquipment, job.equipment_id) if job.equipment_id else None
        if equipment and not equipment.disabled:
            eligible.append(
                {
                    "jobId": job.id,
                    "revision": job.revision,
                    "title": job.title,
                    "stage": job.status,
                    "progressPercent": job.progress_percent,
                    "recoveryHolds404": _recovery_holds404(db, equipment, datetime.now(UTC)),
                }
            )
    events = db.scalars(
        select(AuditEvent)
        .where(AuditEvent.event_type == EVENT)
        .order_by(AuditEvent.id.desc())
        .limit(100)
    ).all()
    reviews = db.scalars(
        select(AuditEvent)
        .where(AuditEvent.event_type == REVIEW)
        .order_by(AuditEvent.id.desc())
        .limit(100)
    ).all()
    history = []
    if row:
        previous = db.scalars(
            select(WorkshopGatewayReceipt370)
            .where(WorkshopGatewayReceipt370.collector_id == row.collector_id)
            .order_by(
                WorkshopGatewayReceipt370.observed_at_ms.desc(),
                WorkshopGatewayReceipt370.id.desc(),
            )
            .limit(30)
        ).all()
        for index, observation in enumerate(previous):
            older = previous[index + 1] if index + 1 < len(previous) else None
            history.append(
                {
                    "receiptId": observation.id,
                    "observedAtMs": observation.observed_at_ms,
                    "observedGapMs": (
                        observation.observed_at_ms - older.observed_at_ms if older else None
                    ),
                    "devices": _devices(observation),
                }
            )
    return {
        "observationHistory": history,
        "jobs": eligible,
        "receipt": (
            {
                "receiptId": row.id,
                "observedAtMs": row.observed_at_ms,
                "fresh": _fresh(row, now),
                "devices": _devices(row),
            }
            if row
            else None
        ),
        "links": [{"linkId": e.id, **e.sanitized_arguments} for e in events],
        "recoveryReviews": [e.sanitized_arguments for e in reviews],
        "source": "PREVIOUSLY_ADMITTED_SIGNED_RECEIPT_NOT_REVERIFIED",
        "physicalFitVerified": False,
        "machineControlEnabled": False,
    }


@router.post("/link", status_code=201)
def link392(body: Link392, actor: Owner, db: DB, response: Response):
    response.headers["Cache-Control"] = "no-store"
    job = db.get(WorkshopJob, body.job_id)
    if not job or job.archived or job.category != "3d_print" or not job.equipment_id:
        raise HTTPException(404, "HOLD_ELIGIBLE_SAMPLE_JOB_REQUIRED")
    equipment = db.get(WorkshopEquipment, job.equipment_id)
    if not equipment or equipment.disabled or not body.maker_association_confirmed:
        raise HTTPException(409, "HOLD_EXPLICIT_ASSOCIATION_REQUIRED")
    row = _latest(db)
    if not row or row.id != body.receipt_id or not _fresh(row, int(time.time() * 1000)):
        raise HTTPException(409, "HOLD_FRESH_ADMITTED_RECEIPT_REQUIRED")
    devices = [d for d in _devices(row) if d["deviceId"] == body.device_id]
    if len(devices) != 1:
        raise HTTPException(409, "HOLD_EXACT_DEVICE_REQUIRED")
    changed = db.execute(
        update(WorkshopJob)
        .where(WorkshopJob.id == job.id, WorkshopJob.revision == body.expected_revision)
        .values(revision=body.expected_revision + 1, updated_at=datetime.now(UTC))
    )
    if changed.rowcount != 1:
        db.rollback()
        raise HTTPException(409, "HOLD_JOB_CHANGED")
    evidence = {
        "jobId": job.id,
        "jobRevision": body.expected_revision,
        "equipmentId": job.equipment_id,
        "sampleReference": body.sample_reference,
        "sampleReferenceSource": "OWNER_ENTERED_EXTERNAL_UNVERIFIED",
        "receiptId": row.id,
        "collectorId": row.collector_id,
        "deviceId": body.device_id,
        "observedAtMs": row.observed_at_ms,
        "deviceStatus": devices[0]["status"],
        "deviceKind": devices[0]["kind"],
        "deviceProof": devices[0]["proof"],
        "reportedProgressPercent": devices[0]["progressPercent"],
        "ownerJobStage": job.status,
        "ownerJobProgressPercent": job.progress_percent,
        "association": "OWNER_REPORTED_NOT_PHYSICAL_IDENTITY",
    }
    prior = db.scalars(
        select(AuditEvent)
        .where(AuditEvent.event_type == EVENT, AuditEvent.object_id == str(job.id))
        .order_by(AuditEvent.id.desc())
        .limit(100)
    ).all()
    if len(prior) >= 100 or any(
        isinstance(e.sanitized_arguments, dict)
        and e.sanitized_arguments.get("receiptId") == row.id
        and e.sanitized_arguments.get("deviceId") == body.device_id
        for e in prior
    ):
        db.rollback()
        raise HTTPException(409, "HOLD_DUPLICATE_OR_CAPACITY")
    record_audit_event(
        db,
        actor_user_id=actor.id,
        event_type=EVENT,
        object_type="workshop_job",
        object_id=str(job.id),
        action="associate_prior_admitted_receipt",
        arguments=evidence,
        result={"ok": True, "machine_commands": 0, "physical_fit": False},
    )
    db.commit()
    return {"link": evidence, "physicalFitVerified": False, "machineControlEnabled": False}


@router.post("/recovery", status_code=201)
def recovery392(body: Recovery392, actor: Owner, db: DB, response: Response):
    """Append a maker's reported disposition, not permission to resume machinery."""
    response.headers["Cache-Control"] = "no-store"
    job = db.get(WorkshopJob, body.job_id)
    link = db.get(AuditEvent, body.link_id)
    if (
        not job
        or job.archived
        or not link
        or link.event_type != EVENT
        or link.object_id != str(job.id)
        or not isinstance(link.sanitized_arguments, dict)
        or link.sanitized_arguments.get("equipmentId") != job.equipment_id
    ):
        raise HTTPException(409, "HOLD_MATCHING_JOB_AND_SAMPLE_LINK_REQUIRED")
    if body.disposition != "hold" and not (
        body.identity_checked
        and body.condition_checked
        and body.fit_checked
        and body.duplicate_run_checked
    ):
        raise HTTPException(409, "HOLD_COMPLETE_PHYSICAL_REVIEW_REQUIRED")
    if body.disposition != "hold":
        equipment = db.get(WorkshopEquipment, job.equipment_id)
        if job.category != "3d_print" or not equipment or equipment.disabled:
            raise HTTPException(409, "HOLD_ACTIVE_SAMPLE_EQUIPMENT_REQUIRED")
        if body.disposition == "continue_locally" and _recovery_holds404(
            db, equipment, datetime.now(UTC)
        ):
            raise HTTPException(409, "HOLD_EQUIPMENT_MAINTENANCE_OR_INSPECTION")
        latest_link = db.scalar(
            select(AuditEvent.id)
            .where(AuditEvent.event_type == EVENT, AuditEvent.object_id == str(job.id))
            .order_by(AuditEvent.id.desc())
            .limit(1)
        )
        if latest_link != body.link_id:
            raise HTTPException(409, "HOLD_SUPERSEDED_SAMPLE_ASSOCIATION")
        prior_reviews = db.scalars(
            select(AuditEvent)
            .where(AuditEvent.event_type == REVIEW, AuditEvent.object_id == str(job.id))
            .order_by(AuditEvent.id.desc())
            .limit(101)
        ).all()
        if len(prior_reviews) > 100:
            raise HTTPException(409, "HOLD_RECOVERY_REVIEW_CAPACITY")
        if any(
            isinstance(event.sanitized_arguments, dict)
            and event.sanitized_arguments.get("link_id") == body.link_id
            and event.sanitized_arguments.get("disposition") != "hold"
            for event in prior_reviews
        ):
            raise HTTPException(409, "HOLD_RECOVERY_ALREADY_RECORDED")
    changed = db.execute(
        update(WorkshopJob)
        .where(WorkshopJob.id == job.id, WorkshopJob.revision == body.expected_revision)
        .values(revision=body.expected_revision + 1, updated_at=datetime.now(UTC))
    )
    if changed.rowcount != 1:
        db.rollback()
        raise HTTPException(409, "HOLD_JOB_CHANGED")
    evidence = {
        **body.model_dump(),
        "sampleReference": link.sanitized_arguments["sampleReference"],
        "reviewedAtMs": int(time.time() * 1000),
        "reviewSource": "MAKER_REPORTED_NOT_INDEPENDENT_PHYSICAL_ACCEPTANCE",
    }
    record_audit_event(
        db,
        actor_user_id=actor.id,
        event_type=REVIEW,
        object_type="workshop_job",
        object_id=str(job.id),
        action="record_local_recovery_disposition",
        arguments=evidence,
        result={"ok": True, "machine_commands": 0, "physical_fit": False},
    )
    db.commit()
    return {"recorded": True, "physicalFitVerified": False, "machineControlEnabled": False}
