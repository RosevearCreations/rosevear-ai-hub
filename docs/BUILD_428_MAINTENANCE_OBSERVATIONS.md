# Build 428 — maintenance, consumable and safety observations

Extend the existing maintenance planner, service checklist, plan revisions and
immutable audit ledger. Owners/administrators can record manual cumulative
minutes since service and an owner-defined service threshold, plus remaining
quantities and low-stock thresholds for existing plan part references. No new
inventory or equipment registry; these are observation snapshots, not stock
transactions or automatic measurement. The latest snapshot is scoped to the
current plan revision and expires after seven days on read. A service event or
plan edit invalidates the old snapshot; new observations are required. Stable
alert IDs derived on read avoid duplicate notification records. Calendar and
existing safety holds are independent and never suppressed by an observation.
No message delivery, automatic purchase, equipment control, or safety clearance.
The UI replaces the entire current manual snapshot; omitted quantities mean
unknown, not zero. No schema migration. Actual equipment/service and measured
usage, source-owned inventory integration and delivered reminders remain field
or future integration work. Tests use temporary SQLite, not live equipment.
