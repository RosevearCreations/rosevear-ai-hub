# Build 434 — Environmental, utility and network monitoring

Reuse existing authorized Home Assistant browser readings, without new collectors,
subscriptions, control or network scanning. Owner/admin panel groups explicitly
declared sensor classes, validates numeric state, exact supported units, distinct
identity and source timestamps. 90-second client read and 15-minute source-update
windows are conservative review policy, not device availability certification.
Missing, ambiguous, stale, future, unsupported or invalid values are unknown,
not zero. Preserve source units; meter totals are not interval consumption,
billing, or additive totals. HA connectivity and signal/data-rate sensors are
source claims, not independent Hub probes. Show up to 200 rows from the existing
browser response; absence does not certify that hardware is absent.

Existing manual System integration health now expires after 90 seconds, clears
on account changes and reports client status-request durations, not network
round-trip latency. No automatic checks, new endpoints, credentials, hardware
writes, history collection, alarms or safety certification. Field acceptance
requires actual configured source sensors/meters and service status checks.
