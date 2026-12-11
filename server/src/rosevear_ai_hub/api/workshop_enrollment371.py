"""Build 371: compare already-verified workshop receipts, without probing hardware.

A signed Windows PnP registry report is evidence of Windows enumeration, not
physical identity, active print progress, camera pixels, or host enrollment.
"""

from __future__ import annotations

import ipaddress
import json
import os
import re
import time
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from rosevear_ai_hub.api.workshop_gateway370 import trusted_key370
from rosevear_ai_hub.audit import record_audit_event
from rosevear_ai_hub.auth import require_roles
from rosevear_ai_hub.database import get_session
from rosevear_ai_hub.models import AuditEvent, User, WorkshopEquipment, WorkshopGatewayReceipt370
from rosevear_ai_hub.workshop_identity400 import identity_review400

router = APIRouter(prefix="/api/v1/workshop-enrollment-371", tags=["workshop-enrollment"])
Owner = Annotated[User, Depends(require_roles("owner"))]
DB = Annotated[Session, Depends(get_session)]
USB_KINDS = {"usb_interface", "camera_interface"}


def reconcile371(db: Session, now_ms: int) -> dict[str, object]:
    registered = [
        {
            "equipmentId": row.id,
            "name": row.name,
            "model": row.model_reference,
            "disabled": row.disabled,
        }
        for row in db.scalars(select(WorkshopEquipment).order_by(WorkshopEquipment.id).limit(200))
    ]
    collector = os.environ.get("ROSEVEAR_WORKSHOP370_COLLECTOR_ID", "")
    records = list(
        db.scalars(
            select(WorkshopGatewayReceipt370)
            .where(WorkshopGatewayReceipt370.collector_id == collector)
            .order_by(
                WorkshopGatewayReceipt370.observed_at_ms.desc(),
                WorkshopGatewayReceipt370.id.desc(),
            )
            .limit(2)
        ).all()
    )
    if not records:
        return {
            "state": "HOLD_NO_SIGNED_RECEIPT",
            "collectorId": None,
            "sourceFresh": False,
            "lastObservedAtMs": None,
            "receivedCount": 0,
            "devices": [],
            "identityReview": identity_review400([], [], registered, fresh=False),
            "gates": {
                "signedReceipt": False,
                "repeatReceipt": False,
                "usbRegistryObserved": False,
                "physicalDeviceConfirmed": False,
                "cameraFeedVerified": False,
                "remoteMasterAck": False,
            },
        }
    current = records[0]
    previous = None
    if len(records) > 1 and records[1].collector_id == current.collector_id:
        previous = records[1]
    current_payload = json.loads(current.payload_json)
    earlier_payload = json.loads(previous.payload_json) if previous else {"devices": []}
    current_items = {
        (item["kind"], item["device_id"]): item
        for item in current_payload["devices"]
        if item["kind"] in USB_KINDS
    }
    earlier_items = {
        (item["kind"], item["device_id"]): item
        for item in earlier_payload["devices"]
        if item["kind"] in USB_KINDS
    }
    fresh = (
        now_ms >= current.observed_at_ms
        and now_ms - current.observed_at_ms <= 300_000
        and now_ms <= current.expires_at_ms
    )
    rows: list[dict[str, object]] = []
    for key in sorted(set(current_items) | set(earlier_items)):
        latest = current_items.get(key)
        older = earlier_items.get(key)
        if not fresh:
            transition = "unverified_stale"
        elif latest is None:
            transition = "absent_from_latest_registry"
        elif older is None:
            transition = "first_observed"
        elif latest.get("port_name") != older.get("port_name"):
            transition = "com_port_changed"
        else:
            transition = "observed_in_both"
        entry = latest or older
        assert entry is not None
        rows.append(
            {
                "kind": entry["kind"],
                "deviceId": entry["device_id"],
                "label": entry["label"],
                "currentPort": latest.get("port_name") if latest else None,
                "previousPort": older.get("port_name") if older else None,
                "transition": transition,
                "evidence": "windows_pnp_registry",
                "physicallyVerified": False,
            }
        )
    if not fresh:
        state = "HOLD_STALE_SOURCE"
    elif previous is None:
        state = "HOLD_NEEDS_SECOND_RECEIPT"
    elif not current_items:
        state = "HOLD_NO_USB_PNP_OBSERVATION"
    else:
        state = "SOURCE_REGISTRY_RECONCILED"
    return {
        "state": state,
        "collectorId": current.collector_id,
        "sourceFresh": fresh,
        "lastObservedAtMs": current.observed_at_ms,
        "receivedCount": len(records),
        "devices": rows,
        "identityReview": identity_review400(
            current_payload["devices"], earlier_payload["devices"], registered, fresh=fresh
        ),
        "gates": {
            "signedReceipt": True,
            "repeatReceipt": previous is not None,
            "usbRegistryObserved": bool(current_items),
            "physicalDeviceConfirmed": False,
            "cameraFeedVerified": False,
            "remoteMasterAck": False,
        },
    }


@router.get("/reconciliation")
def get_reconciliation371(_owner: Owner, db: DB, response: Response) -> dict[str, object]:
    response.headers["Cache-Control"] = "no-store"
    return reconcile371(db, int(time.time() * 1000))


class Passport425(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    expected_revision: int = Field(ge=0)
    mapping: Literal["none", "usb_interface", "camera_interface", "network_manual"]
    interface_id: str | None = Field(default=None, max_length=96)
    network_address: str | None = Field(default=None, max_length=15)
    manual_reference: str = Field(default="", max_length=120)
    owner_confirmed: Literal[True]

    @model_validator(mode="after")
    def validate_mapping(self) -> Passport425:
        if self.mapping in USB_KINDS:
            prefix = "usb-" if self.mapping == "usb_interface" else "camera-"
            if not self.interface_id or not re.fullmatch(
                prefix + r"[a-f0-9]{20}", self.interface_id
            ):
                raise ValueError("Choose a hashed Windows interface from the current registry.")
        elif self.interface_id is not None:
            raise ValueError("Unexpected USB reference.")
        if self.mapping == "network_manual":
            try:
                ip = ipaddress.IPv4Address(self.network_address or "")
            except ValueError as exc:
                raise ValueError("Use a private IPv4 address only.") from exc
            networks = ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")
            if not any(ip in ipaddress.IPv4Network(net) for net in networks):
                raise ValueError("Use a private IPv4 address only.")
        elif self.network_address is not None:
            raise ValueError("Unexpected network address.")
        if self.manual_reference and (
            not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 _().-]{0,119}", self.manual_reference)
            or ".." in self.manual_reference
        ):
            raise ValueError("Manual reference must be a label or basename, not a path or URL.")
        return self


_PASSPORT425 = "workshop.equipment.passport425"


def _passport_events425(db: Session, equipment_id: int) -> list[AuditEvent]:
    return list(
        db.scalars(
            select(AuditEvent)
            .where(
                AuditEvent.event_type == _PASSPORT425,
                AuditEvent.object_type == "workshop_equipment",
                AuditEvent.object_id == str(equipment_id),
            )
            .order_by(AuditEvent.id.desc())
            .limit(10)
        )
    )


def _current_binding425(db: Session, body: Passport425) -> dict:
    if body.mapping not in USB_KINDS:
        return {}
    try:
        trusted_key370()
    except ValueError as exc:
        raise HTTPException(status_code=409, detail="Current source trust unavailable.") from exc
    report = reconcile371(db, int(time.time() * 1000))
    if not report["sourceFresh"]:
        raise HTTPException(status_code=409, detail="Fresh signed registry observation required.")
    matches = [
        row
        for row in report["identityReview"]["interfaces"]
        if row["kind"] == body.mapping
        and row["interfaceId"] == body.interface_id
        and row["state"] == "REPEATED_ENUMERATION"
    ]
    if len(matches) != 1:
        raise HTTPException(status_code=409, detail="Two stable unambiguous observations required.")
    return {
        "collector_id": report["collectorId"],
        "public_pin": os.environ.get("ROSEVEAR_WORKSHOP370_PUBLIC_KEY_PIN", "").lower(),
        "port": matches[0]["currentPort"],
        "observed_at_ms": report["lastObservedAtMs"],
    }


def _passport_report425(db: Session, item: WorkshopEquipment) -> dict:
    events = _passport_events425(db, item.id)
    current = events[0] if events else None
    snapshot = current.sanitized_arguments if current else None
    binding = (
        current.result.get("binding", {}) if current and isinstance(current.result, dict) else {}
    )
    state = "NO_MAPPING"
    if item.disabled:
        state = "DISABLED_REVIEW"
    elif isinstance(snapshot, dict):
        if snapshot.get("mapping") in USB_KINDS:
            try:
                body = Passport425.model_validate(snapshot)
                now = _current_binding425(db, body)
                state = (
                    "OWNER_MAPPING_REGISTRY_CORROBORATED"
                    if all(
                        now.get(key) == binding.get(key)
                        for key in ("collector_id", "public_pin", "port")
                    )
                    else "SOURCE_BINDING_CHANGED_REVIEW"
                )
            except (ValueError, HTTPException):
                state = "SOURCE_UNAVAILABLE_OR_CHANGED_REVIEW"
        elif snapshot.get("mapping") == "network_manual":
            state = "OWNER_NETWORK_REFERENCE_UNPROBED"
    return {
        "equipment_id": item.id,
        "revision": current.id if current else 0,
        "state": state,
        "snapshot": snapshot,
        "history": [
            {
                "revision": event.id,
                "recorded_at": event.created_at.isoformat(),
                "actor_id": event.actor_user_id,
                "mapping": event.sanitized_arguments.get("mapping"),
            }
            for event in events
            if isinstance(event.sanitized_arguments, dict)
        ],
        "physical_identity_verified": False,
        "connection_verified": False,
        "historical_receipt_signature_reverified": False,
        "automatic_equipment_control": False,
    }


@router.get("/equipment/{equipment_id}/passport425")
def get_passport425(equipment_id: int, _owner: Owner, db: DB, response: Response) -> dict:
    response.headers["Cache-Control"] = "no-store"
    item = db.get(WorkshopEquipment, equipment_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Equipment not found.")
    return _passport_report425(db, item)


@router.post("/equipment/{equipment_id}/passport425", status_code=201)
def save_passport425(equipment_id: int, body: Passport425, actor: Owner, db: DB) -> dict:
    # SQLite serializes the no-op write with other local passport writers before
    # checking the latest audit revision or an interface already assigned elsewhere.
    if db.get_bind().dialect.name != "sqlite":
        raise HTTPException(status_code=409, detail="Local SQLite passport custody required.")
    changed = db.execute(
        update(WorkshopEquipment)
        .where(WorkshopEquipment.id == equipment_id)
        .values(name=WorkshopEquipment.name, updated_at=WorkshopEquipment.updated_at)
    )
    if changed.rowcount != 1:
        raise HTTPException(status_code=404, detail="Equipment not found.")
    item = db.get(WorkshopEquipment, equipment_id)
    assert item is not None
    events = _passport_events425(db, equipment_id)
    if body.expected_revision != (events[0].id if events else 0):
        raise HTTPException(status_code=409, detail="Passport changed; refresh before saving.")
    if item.disabled and body.mapping != "none":
        raise HTTPException(status_code=409, detail="Disabled equipment cannot be mapped.")
    binding = _current_binding425(db, body)
    if body.mapping in USB_KINDS:
        latest = (
            select(func.max(AuditEvent.id))
            .where(
                AuditEvent.event_type == _PASSPORT425,
                AuditEvent.object_type == "workshop_equipment",
            )
            .group_by(AuditEvent.object_id)
        )
        current = list(db.scalars(select(AuditEvent).where(AuditEvent.id.in_(latest)).limit(201)))
        if len(current) > 200:
            raise HTTPException(
                status_code=409, detail="Passport review scope exceeds 200 records."
            )
        for event in current:
            other = event.sanitized_arguments
            other_binding = (
                event.result.get("binding", {}) if isinstance(event.result, dict) else {}
            )
            if (
                event.object_id != str(equipment_id)
                and isinstance(other, dict)
                and other.get("mapping") == body.mapping
                and other.get("interface_id") == body.interface_id
                and other_binding.get("collector_id") == binding.get("collector_id")
            ):
                raise HTTPException(status_code=409, detail="Interface already assigned elsewhere.")
    record_audit_event(
        db,
        actor_user_id=actor.id,
        event_type=_PASSPORT425,
        object_type="workshop_equipment",
        object_id=str(equipment_id),
        action="owner_reviewed_mapping",
        arguments=body.model_dump(),
        result={"ok": True, "binding": binding, "physical_identity_verified": False},
    )
    db.commit()
    return _passport_report425(db, item)
