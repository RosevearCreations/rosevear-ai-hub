# Build 418 — Provider-backed receiver adoption and auditor certification

Hub-side implementation: an explicit original-host transport for the dedicated
Build416 contract and Build417 admission semantics. This is not deployment
of either counterpart, provider identity federation, or operational acceptance.
Existing signed heartbeat and ordinary health/TEST traffic are unaffected.

The existing owner-signed Build349 manifest recognizes two additional
role-specific capabilities only: master.field-evidence.admit for AI Data
Platform, and master.field-evidence.audit for Comms Hub. No existing grant
implicitly authorizes either. Existing owner key, registry, and TLS enrollment
remain the authority; do not mint replacement keys or repeat owner MFA.
Counterparts must independently deploy these compatible routes in an approved
private authenticated gateway and reconcile the signed scope with existing
enrollment. A Vercel or Cloudflare source deployment alone is not that proof.

Proposed dedicated routes (not yet verified deployed):
- AIDP POST /internal/rosevear/master/field-evidence/v1/admit: exact Build416
  signed offer, returns only {"receipt": signedReceipt} after durable commit.
- Comms GET /internal/rosevear/master/field-evidence/v1/readback with receipt_id
  and challenge: independently retrieve the protected AIDP committed row,
  return only {"readback": signedReadback}. Never sign a source-supplied copy.

The Hub validates the distinct owner-enrolled peer endpoints and TLS leaf pins,
uses CA/hostname verification and an enrolled client certificate, and verifies
the exact signed offer, returned receipt and independently signed readback.
The auditor receives only the receipt ID and challenge, not the source copy
of the receipt or raw evidence. No redirects, generic health or TEST endpoint
fallback, automatic retry, broadcast, credential transfer or action authority.
This assumes the approved counterpart gateway supports pinned mutual TLS;
provider-native identity admission remains a separate verified prerequisite.

Only after actual counterpart adoption, an independently obtained receiver
challenge and a genuine authorized pre-signed Build416 offer, use the existing
protected original-host Build352 configuration. Do not run these commands
with literal placeholders or during today's pending supervised restart.

```powershell
$env:PYTHONPATH = (Resolve-Path .\server\src).Path
.\.venv\Scripts\python.exe .\scripts\hub_master_event_delivery352.py --deliver-field-offer <private-signed-offer.json> --expected-handoff-digest <reviewed-digest> --expected-receiver-challenge <receiver-challenge> --field-result-file <new-private-result.json> --field-receipt-checkpoint <new-private-checkpoint.json>
```

Choose two distinct, unused paths in a restricted folder outside the repository.
The checkpoint holds the signed receipt separately from the result. The command
checks the offer and expected scope before reserving files. For a verified
checkpoint, follow [Build 419 readback recovery](BUILD_419_LIVE_ADMISSION_READBACK_ACCEPTANCE.md)
to request only the audit with a fresh result path. Never resend an offer
because a result file is empty or missing. A new local
result file is reserved before the first request; any interrupted or ambiguous
attempt needs actual receiver reconciliation before retry. A successful signed
bundle is not evidence of independent provider/database custody by itself.
The CLI exits 2 intentionally until actual operational acceptance. Independently
verify the provider-backed identity scope, unique challenge/receipt transaction,
negative and duplicate replay tests, independently obtained committed readback,
and real installed runtime/physical service acceptance. No live send or field
certification is performed by the CI tests. No host restart or service changes.
