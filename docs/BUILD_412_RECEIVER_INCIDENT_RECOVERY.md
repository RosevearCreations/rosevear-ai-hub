# Build 412 — Receiver continuity incident detection and controlled original-host recovery acceptance

Build411's offline receiver reviewer now supports an incident phase. Obtain the
complete protected receiver export using the Build411 SQL and independently
authorized receiver access. Supply a UTC window of ten minutes to one hour and
the exact enrolled relay source revision. Do not replace it with the GitHub
main revision unless that revision is actually enrolled. Include adverse rows
and all receipts in the selected window; no private keys or credentials.

Example (one command line):
```text
python -B scripts/review-relay-continuity411.py --rows receiver-export.json --phase incident --expected-commit <enrolled-40-hex> --window-start <actual-UTC-start>
```

The reviewer distinguishes missing evidence, overdue receipts, internal gaps,
insufficient recovery cadence, restored cadence and unconfirmed boot changes.
It aligns the monitoring threshold (360 seconds), boot tolerance (10 seconds)
and minimum new-boot change (60 seconds) with Primary Master Build475. Build411's
stricter cutover rules remain unchanged. Three distinct accepted receipts over
at least two minutes after the last gap are required before restored cadence can
be reported. A missing leading interval is not proof of an outage. Invalid
rows and repeated receipt IDs hold acceptance rather than being silently ignored.

A new boot candidate requires at least two matching current-epoch receipts,
a significant forward boot epoch and a boot between prior and first new receipt.
This is not physical proof. A restored receiver cadence does not close an
incident or certify a recovery. Imported evidence cannot independently verify
export completeness or provenance. All incident reviews exit 2 because field
acceptance is still outstanding; JSON identifies the exact observation and holds.

The Primary Master owns operational monitoring and incident custody. Use its
actual protected receiver readback and independently validate provenance and
complete coverage before declaring an operational incident. Retain the original
host's approved task identity, signer and checkout. Require a safe maintenance
window, independent pre-login witness, authenticated HA/MQTT and camera playback,
private HTTPS, installed release readback, backup/rollback evidence and separately
authorized peer acceptance as applicable. Do not start or stop the existing
relay or any Windows service based on this review. No automatic recovery,
installation, restart, credential or source pin change is performed.

Regression fixtures are synthetic and cannot establish actual field recovery.
