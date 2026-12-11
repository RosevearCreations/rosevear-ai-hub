"""Offline rule evaluation: never enqueue, invoke a provider or persist a run."""

from __future__ import annotations

import math
from datetime import UTC, datetime
from typing import Annotated, Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from rosevear_ai_hub.automations import AUTOMATION_EXECUTABLE_TOOL_KEYS, RuleDefinition
from rosevear_ai_hub.confirmations import validate_arguments
from rosevear_ai_hub.event_engine import (
    AutomationEventEngine,
    FrigateEvent,
    MQTTEvent,
    StateEvent,
    _blocked_reason,
)
from rosevear_ai_hub.models import AppSetting, ToolRecord
from rosevear_ai_hub.tool_registry import ToolRiskLevel

EntityId = Annotated[
    str, Field(min_length=3, max_length=255, pattern=r"^[a-z0-9_]+\.[a-z0-9_]+$")
]
State = Annotated[str, Field(max_length=255)]
ShortLabel = Annotated[str, Field(min_length=1, max_length=160)]


class Strict433(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class StateInput433(Strict433):
    type: Literal["state"]
    entity_id: EntityId
    old_state: State | None = None
    new_state: State | None = None


class MQTTInput433(Strict433):
    type: Literal["mqtt"]
    topic: str = Field(min_length=1, max_length=512, pattern=r"^[^+#\x00-\x1f\x7f]+$")
    payload: str = Field(default="", max_length=4096)


class FrigateInput433(Strict433):
    type: Literal["frigate"]
    camera: ShortLabel
    label: ShortLabel
    sub_label: ShortLabel | None = None
    zones: list[ShortLabel] = Field(default_factory=list, max_length=20)
    score: float | None = Field(default=None, ge=0, le=1)
    has_clip: bool = False
    has_snapshot: bool = False
    false_positive: bool = False


class SimulationInput433(Strict433):
    event: Annotated[StateInput433 | MQTTInput433 | FrigateInput433, Field(discriminator="type")]
    states: dict[EntityId, State] = Field(default_factory=dict, max_length=50)
    assume_cooldown_active: bool = False
    assume_duplicate_event: bool = False

    @field_validator("states")
    @classmethod
    def finite_states(cls, states: dict[str, str]) -> dict[str, str]:
        for value in states.values():
            _finite_state(value)
        return states


def _finite_state(value: str | None) -> None:
    if value is None:
        return
    try:
        number = float(value)
    except ValueError:
        return
    if not math.isfinite(number):
        raise ValueError("Nonfinite synthetic state is not supported.")


def evaluate433(db: Session, rule: RuleDefinition, enabled: bool, body: SimulationInput433) -> dict:
    stamp = datetime.now(UTC).isoformat()
    event = body.event
    states = {key: {"state": value} for key, value in body.states.items()}
    if isinstance(event, StateInput433):
        try:
            _finite_state(event.old_state)
            _finite_state(event.new_state)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        simulated = StateEvent(event.entity_id, event.old_state, event.new_state, stamp)
        if event.new_state is not None:
            states[event.entity_id] = {"state": event.new_state}
    elif isinstance(event, MQTTInput433):
        simulated = MQTTEvent(event.topic, event.payload, 0, False, stamp)
    else:
        simulated = FrigateEvent(
            "simulation",
            event.camera,
            event.label,
            event.sub_label,
            0.0,
            None,
            tuple(event.zones),
            event.has_clip,
            event.has_snapshot,
            event.false_positive,
            event.score,
        )

    matches = AutomationEventEngine._trigger_matches(rule, simulated)
    conditions = AutomationEventEngine._conditions_match(rule, states)
    missing = sum(condition.entity_id not in states for condition in rule.conditions)
    keys = {action.tool_key for action in rule.actions}
    tools = {
        row.tool_key: row
        for row in db.scalars(select(ToolRecord).where(ToolRecord.tool_key.in_(keys)))
    }
    setting = db.scalar(
        select(AppSetting).where(AppSetting.key == "home_assistant.safe_control_allowlist")
    )
    allowed = (
        {item for item in setting.value_json if isinstance(item, str)}
        if setting is not None and isinstance(setting.value_json, list)
        else set()
    )
    checks = []
    for index, action in enumerate(rule.actions):
        key = action.tool_key
        tool = tools.get(key)
        reason = "static_checks_passed"
        if key not in AUTOMATION_EXECUTABLE_TOOL_KEYS:
            reason = "no_executor"
        elif tool is None or not tool.enabled:
            reason = "tool_missing_or_disabled"
        elif tool.risk_level != int(ToolRiskLevel.LOW_RISK_ACTION):
            reason = "risk_policy_blocked"
        else:
            try:
                args, _ = validate_arguments(tool, dict(action.arguments))
            except HTTPException:
                reason = "invalid_arguments"
            else:
                if key != "notification.household.send":
                    target = args.get("entity_id")
                    if not isinstance(target, str) or target not in allowed:
                        reason = "target_not_allowlisted"
                    elif _blocked_reason(target, None):
                        reason = "safety_sensitive_target"
                    elif target not in states:
                        reason = "synthetic_target_state_missing"
                    elif key in {"home_assistant.switch.set", "home_assistant.scene.activate"}:
                        reason = "manual_safety_review_required"
        checks.append({"index": index + 1, "tool_key": key, "check": reason})
    blockers = []
    if not enabled:
        blockers.append("rule_disabled")
    if not matches:
        blockers.append("trigger_not_matched")
    if not conditions:
        blockers.append("conditions_not_met")
    if body.assume_cooldown_active and rule.cooldown_seconds:
        blockers.append("hypothetical_cooldown")
    if body.assume_duplicate_event and (
        rule.deduplication_key or rule.trigger.type == "frigate_event"
    ):
        blockers.append("hypothetical_duplicate")
    if any(check["check"] != "static_checks_passed" for check in checks):
        blockers.append("action_dependency_review")
    return {
        "mode": "SIMULATION_ONLY",
        "trigger_matched": matches,
        "conditions_matched": conditions,
        "missing_condition_states": missing,
        "actions": checks,
        "blockers": blockers,
        "outcome": "would_reach_action_checks" if not blockers else "review_required",
        "live_dependencies_verified": False,
        "actions_executed": 0,
        "run_persisted": False,
        "automatic_retry": False,
    }
