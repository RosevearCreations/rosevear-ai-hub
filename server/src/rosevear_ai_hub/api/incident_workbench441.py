"""Build 441: owner-reviewed incident correlation over verified source claims."""

import hashlib
import os
import platform
import time
from typing import Annotated, Literal

from fastapi import Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from rosevear_ai_hub.api.server_shell365 import local_statistics365
from rosevear_ai_hub.audit import record_audit_event
from rosevear_ai_hub.auth import require_roles
from rosevear_ai_hub.database import get_session
from rosevear_ai_hub.models import AppSetting, User
from rosevear_ai_hub.notifications import create_household_notification

MASTERS441 = ("ai-data-platform", "rosevear-ai-hub", "rosevear-comms-hub")
PREFIX441 = "incident441."
Owner441 = Annotated[User, Depends(require_roles("owner"))]
DB441 = Annotated[Session, Depends(get_session)]


def observations441() -> dict:
    now = int(time.time() * 1000)
    source = local_statistics365(
        machine_name=platform.node(), windows_host=os.name == "nt", now_ms=now
    )
    return {row["appId"]: row for row in source["apps"] if row["appId"] in MASTERS441}


def _accepted441(row: dict) -> bool:
    return (
        row.get("accepted") is True
        and row.get("state") in ("HEALTHY", "DEGRADED", "UNHEALTHY")
        and type(row.get("issuedAtMs")) is int
    )


def _record441(db: Session, app: str) -> AppSetting | None:
    return db.scalar(select(AppSetting).where(AppSetting.key == PREFIX441 + app))


def _persist441(db: Session, app: str, old: AppSetting | None, value: dict) -> None:
    # Hub uses SQLite. Exact JSON compare-and-swap and unique setting key prevent
    # simultaneous requests from opening or notifying the same episode twice.
    if db.get_bind().dialect.name != "sqlite":
        raise HTTPException(status_code=503, detail="Incident journal requires Hub SQLite.")
    if old is None:
        db.add(AppSetting(key=PREFIX441 + app, value_json=value))
        try:
            db.flush()
        except IntegrityError as exc:
            db.rollback()
            raise HTTPException(
                status_code=409, detail="Refresh incident; already recorded."
            ) from exc
    else:
        updated = db.execute(
            update(AppSetting)
            .where(AppSetting.id == old.id, AppSetting.value_json == old.value_json)
            .values(value_json=value)
            .execution_options(synchronize_session=False)
        )
        if updated.rowcount != 1:
            db.rollback()
            raise HTTPException(status_code=409, detail="Incident changed; refresh and retry.")


def _audit441(db: Session, actor: User, value: dict, action: str) -> None:
    record_audit_event(
        db,
        actor_user_id=actor.id,
        event_type="incident441.review",
        object_type="master_incident",
        object_id=value["correlation_id"],
        action=action,
        arguments={"app_id": value["app_id"], "revision": value["revision"]},
        result={"status": value["status"], "cross_master_closure_verified": False},
    )


def _public441(db: Session, observations: dict) -> dict:
    rows = []
    for app in MASTERS441:
        record = _record441(db, app)
        observed = observations.get(app, {})
        rows.append(
            {
                "app_id": app,
                "source_state": observed["state"] if _accepted441(observed) else "UNKNOWN",
                "source_observed_ms": observed["issuedAtMs"] if _accepted441(observed) else None,
                "incident": record.value_json if record else None,
            }
        )
    return {
        "masters": rows,
        "comms_delivery_verified": False,
        "aidp_correlation_acknowledged": False,
        "cross_master_closure_verified": False,
    }


class IncidentAction441(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    app_id: Literal["ai-data-platform", "rosevear-ai-hub", "rosevear-comms-hub"]
    revision: int = Field(ge=1)
    action: Literal["acknowledge", "verify_source_recovery"]


def incident_view441(response: Response, _owner: Owner441, db: DB441) -> dict:
    response.headers["Cache-Control"] = "no-store, private"
    return _public441(db, observations441())


def incident_scan441(response: Response, owner: Owner441, db: DB441) -> dict:
    response.headers["Cache-Control"] = "no-store, private"
    observed = observations441()
    for app in MASTERS441:
        row = observed.get(app, {})
        if not _accepted441(row) or row["state"] == "HEALTHY":
            continue
        existing = _record441(db, app)
        prior = existing.value_json if existing else {}
        stamp = row["issuedAtMs"]
        if stamp <= max(prior.get("last_failure_ms", 0), prior.get("recovered_ms", 0)):
            continue
        opening = not prior or prior["status"] == "source_recovered"
        if opening:
            digest = hashlib.sha256(f"{app}:{stamp}".encode()).hexdigest()[:24]
            value = {
                "app_id": app,
                "correlation_id": "hub441-" + digest,
                "status": "open",
                "first_failure_ms": stamp,
                "last_failure_ms": stamp,
                "recovered_ms": 0,
                "revision": prior.get("revision", 0) + 1,
                "source_condition": row["state"],
            }
        else:
            value = {
                **prior,
                "last_failure_ms": stamp,
                "source_condition": row["state"],
                "revision": prior["revision"] + 1,
            }
        _persist441(db, app, existing, value)
        if opening:
            create_household_notification(
                db,
                title="Hub incident review requested",
                message="An authorized owner can review the incident workbench.",
                severity="warning",
                source_type="incident441",
                source_id=value["correlation_id"],
                created_by_user_id=owner.id,
            )
        _audit441(db, owner, value, "open" if opening else "observe")
        db.commit()
        db.expire_all()
    return _public441(db, observed)


def incident_action441(
    body: IncidentAction441, response: Response, owner: Owner441, db: DB441
) -> dict:
    response.headers["Cache-Control"] = "no-store, private"
    existing = _record441(db, body.app_id)
    if existing is None or existing.value_json["revision"] != body.revision:
        raise HTTPException(status_code=409, detail="Refresh incident revision.")
    prior = existing.value_json
    observed = observations441()
    value = {**prior, "revision": prior["revision"] + 1}
    if body.action == "acknowledge":
        if prior["status"] != "open":
            raise HTTPException(status_code=409, detail="Only open incidents can be acknowledged.")
        value["status"] = "acknowledged"
    else:
        row = observed.get(body.app_id, {})
        if (
            prior["status"] != "acknowledged"
            or not _accepted441(row)
            or row["state"] != "HEALTHY"
            or row["issuedAtMs"] <= prior["last_failure_ms"]
        ):
            raise HTTPException(status_code=409, detail="Fresh newer healthy source required.")
        value["status"] = "source_recovered"
        value["recovered_ms"] = row["issuedAtMs"]
    _persist441(db, body.app_id, existing, value)
    _audit441(db, owner, value, body.action)
    db.commit()
    db.expire_all()
    return _public441(db, observed)
