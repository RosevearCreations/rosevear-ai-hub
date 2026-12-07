# Build 416 — Dedicated field-evidence receiver contract and independent custody verification

This Hub release supplies a proposed dedicated contract and verifier, not a
live receiver installation. Existing Build352 generic health messages, AIDP
Build476 SYNTHETIC_OPERATIONAL_TEST, QL535 PRIVATE_TEST_HELD_EFFECT_ONLY and
Build483 trust probes are not field-evidence custody acknowledgements.

## Exact scope and signatures

Three independently enrolled Ed25519 keys in the existing owner-approved
Build352 registry: Hub (source), AI Data Platform (receiver), Comms Hub
(independent committed-readback auditor). Use separate operator-approved
expectations for the Build414 SHA-256 handoff digest, current signed transport
manifest digest and receiver-issued single-use 32-byte challenge (lowercase
64 hex). Do not obtain these expectations from the bundle being verified.

All three payloads have exactly the common fields defined in
field_evidence416.py: schema, issuer, audience, keyId, purpose, handoffDigest,
manifestDigest, challenge, issuedAtMs, expiresAtMs, authorizesAction,
customerDataIncluded. Purpose is FIELD_EVIDENCE_DIGEST_CUSTODY_ONLY; both
booleans must be false. Canonical JSON is the existing Hub sorted-key compact
ASCII format, with a lowercase 128-hex Ed25519 signature. Each signed envelope
contains only payload and signature; all clocks are integer UTC milliseconds,
and the validity window is no more than five minutes. Keys must be enrolled
both at issuance and at review. Never include raw evidence, customer data,
credentials, paths or commands.

- Hub offer: schema rosevear.hub.field-evidence-offer416.v1, audience AIDP.
- AIDP receipt: schema rosevear.master.field-evidence-receipt416.v1, audience
  Hub; adds offerDigest (entire signed offer), canonical UUID4 receiptId,
  committedAtMs and recordDigest of the exact committed_record416 projection.
- Comms readback: schema rosevear.comms.field-evidence-readback416.v1, audience
  Hub; adds offerDigest, receiptId, recordDigest, receiptDigest (entire signed
  receiver receipt) and readbackAtMs. Sign only after independent access to
  the actual committed row, not after receiving a source-provided copy.

The receiver must separately implement authenticated private admission,
atomic single-use challenge and idempotency storage, committed row readback
and a receiver signer bound to the approved scope. The auditor must have
independent authorized read-only access to that committed record and a
separate signer. Conflicting retries fail closed. Identical retries may return
the original committed receipt, never another effect. Do not use the existing
TEST route or generic master.health route for this contract. No dedicated
production route or grant is asserted by this release; counterpart changes
require their own authorized release and actual provider-backed validation.

## Original-host review

Only after the independently authorized counterparts return real evidence,
use the existing protected owner-signed manifest and registry configuration.
On the original Windows host, with the existing Python environment and
server/src on PYTHONPATH, provide the restricted bundle file and independently
obtained expectations:

```powershell
$env:PYTHONPATH = (Resolve-Path .\server\src).Path
.\.venv\Scripts\python.exe .\scripts\hub_master_event_delivery352.py --review-field-custody-bundle <bundle.json> --expected-handoff-digest <reviewed-digest> --expected-receiver-challenge <independent-challenge>
```

Replace placeholders with actual approved values. This read-only mode does not
initialize the existing outbox, send messages, create keys or change services.
A complete valid bundle reports signed custody claims correlated, not live
custody, deployed receiver proof, replay ledger verification, operational ACK
or physical recovery. The CLI intentionally exits 2 pending independent field
acceptance. A signed claim is not evidence that the signer actually performed
the claimed database read. Synthetic regression keys and receipts are never
production evidence. Preserve owner-deferred restart and active workloads.
