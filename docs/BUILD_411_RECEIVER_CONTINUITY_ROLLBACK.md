# Build 411 — Receiver-admitted relay continuity and post-cutover rollback verification

This release does not perform a task cutover, rollback, restart, source-pin change,
or runtime installation. It leaves the existing heartbeat and signer undisturbed.

The one-shot relay sender now requires the actual receiver response's application,
source revision, non-authorizing flag, and distinct canonical version-four relay
and telemetry receipt IDs, not merely an ACTIVE state. A matching response remains
a local observation and is not independently read back by that sender.

The offline reviewer accepts only a bounded array of rows separately acquired
from the Primary Master's authorized protected receiver database. The receiver
operator must preserve the genuine export and verify its provenance separately.
Example receiver-side read-only query (use the actual approved UTC window):

```sql
select r.relay_receipt_id, r.telemetry_receipt_id, r.challenge_id,
       r.source_commit, r.observed_boot_time_ms, r.received_at,
       t.source_commit as telemetry_source_commit,
       t.boot_time_ms as telemetry_boot_time_ms,
       t.app_id, t.protocol_version, t.recorded_at,
       t.source_signature_verified, t.source_commit_verified,
       t.challenge_verified, t.anti_replay_verified,
       t.privacy_boundary_verified, t.independent_signer_pin_verified,
       t.transport_verified
from app.master_build432_hub_relay_receipts r
join app.master_build423_sysop_telemetry_receipts t
  on t.receipt_id = r.telemetry_receipt_id
where r.received_at >= :window_start and r.received_at <= :window_end
order by r.received_at;
```

Bind real timestamps through the approved database client; export the rows array,
not credentials or connection details. Include the last five minutes before
the genuine cutover/rollback boundary and the following observation window (up
to one hour, maximum 64 rows). Do not omit adverse observations.

Run the new reviewer with the actual UTC boundary and independently approved
retained baseline and expected post-change commits. For a cutover, the before
revision must equal the retained baseline. For rollback, also provide the
explicit pre-rollback revision using `--before-commit`; the expected restored
revision must equal the retained baseline. The before and after commits may
be the same when only the scheduled task configuration changes.

```text
python -B scripts/review-relay-continuity411.py --rows <receiver-export.json>
  --phase rollback --baseline-commit <retained-40-hex>
  --before-commit <pre-rollback-40-hex> --expected-commit <retained-40-hex>
  --boundary <actual-UTC-boundary>
```

Use one command line. A consistent result needs at least one recent baseline
receipt and three distinct accepted post-change receipts spanning at least two
minutes, with no gap exceeding five minutes, a fresh final receipt, exact
revision and boot identity joins, and all six admission flags. The same boot
session is required within two seconds of clock jitter. The reviewer rejects
straddling admissions, unexpected revisions, replayed IDs and stale windows.

A consistent supplied export is not a cryptographic authentication of the file,
proof of rollback execution, installed runtime, operational transport, or a
physical pre-login witness. The independent receiver operator, original-host
task and rollback artifact verification, safe maintenance window, authenticated
service checks and owner approval remain required. This tool never authorizes
or executes any operational action.
