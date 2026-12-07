# Build 415 — Authenticated receiver evidence custody and durable acknowledgement

This is the Hub-side read-only source receipt review. It does not deploy a
receiver, send a field report, queue a message or close operational acceptance.

The reviewed AIDP main bd912bb5cbd251251273078fcb2bed1aa2a993ac implements Build483
receiver trust proof and Build476 synthetic operational test proof. Build476
requires SYNTHETIC_OPERATIONAL_TEST; Build478/QL535 receipts authorize only
PRIVATE_TEST_HELD_EFFECT_ONLY. Neither is evidence custody for Build414.
The older Hub Build352 signed Master-event contract expects protocol 1.1,
an independently enrolled receiver, pinned mTLS and a signed RECEIVED ACK.
No matching production field-evidence custody contract has been verified.

New `--review-field-handoff` mode reuses the original-host owner-signed
manifest and key registry; it checks the existing source outbox only, in
SQLite read-only mode without initialization or mutation. Provide the actual
independently reviewed Build414 handoff digest, not an invented/test digest.
The exact deterministic event ID must bind the digest, approved transport
manifest, master.health event type and AI Data Platform audience. A matching
TRANSPORT_ACKED row requires cryptographic verification of the source event
and receiver ACK, exact message scope, current enrolled keys and valid
queue/ACK/commit chronology. An old receipt is historical evidence, not
current peer health. The receipt must have been valid at the stored commit
time. Never use an arbitrary event or TEST acknowledgement as field closure.

On the original host, after a genuine approved compatible receiver and field
handoff exist, use the existing Build352 protected environment and installed
Python with server/src on PYTHONPATH:

```powershell
$env:PYTHONPATH = (Resolve-Path .\server\src).Path
.\.venv\Scripts\python.exe .\scripts\hub_master_event_delivery352.py --review-field-handoff <actual-reviewed-digest>
```

Do not run with literal placeholders. No new keys or local changes are needed
for source release. The review intentionally exits 2 even if the historical
source ACK matches, because receiver-side field custody is still HOLD.
The approved receiver must independently implement the field-purpose contract,
validate source authority, bind the actual digest to durable receiver storage
and return a scoped signed ACK with independent committed readback. Until then
do not use the existing generic master.health sender to transmit this digest.
Actual installed runtime and physical service acceptance remain separate.
No owner restart, key rotation, credential disclosure or public route is
authorized by this release.

Regression tests use ephemeral keys and a temporary outbox, not live receipts.
