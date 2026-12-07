# Build 417 — Counterpart field-evidence admission and durable replay/receipt readback integration

This Hub source release supplies an isolated SQLite reference implementation of
the proposed Build416 contract. It is not a production receiver, a new HTTP
route, a provider credential, or a grant to access another application.
The Primary Master and Comms Hub still require separately authorized releases
with their actual provider-backed identity and storage boundaries. No live
counterpart Build416 contract was found at the reviewed revisions.

## Reference admission

The trusted receiver adapter supplies authenticated channel facts, the current
independently approved Build352 registry, expected handoff and manifest digests,
a receiver-issued challenge, a trusted clock, and the enrolled receiver signer.
These are never fields that the incoming request may use to assert authority.
Explicit reference-store provisioning and challenge insertion are separate from
admission. The receiver binds each challenge to one handoff and manifest with
a bounded lifetime. Missing or expired grants fail closed.

Admission verifies the exact Build416 signed offer. An immediate database
transaction and uniqueness constraints bind the challenge, handoff digest,
offer digest, receipt ID and canonical signed receipt. The receipt is returned
only after commit. An identical still-valid retry returns the original signed
receipt, including the same receipt ID and timestamps. A different signed
offer, reused challenge, or a new challenge for an already committed handoff
is rejected. Expired requests fail closed; do not refresh or re-sign their
receipts automatically. Store errors and signer mismatches roll back.

The reference clock denotes the transaction's logical commit instant; the
receipt becomes externally usable only when the transaction actually commits.
A real provider adapter must independently verify its committed transaction
and readback chronology. The local reference is not proof of that deployment.

## Independent readback

The readback function uses a separate read-only database connection, requires
the independently authenticated Comms auditor scope, and matches the exact
receipt ID, handoff, challenge, signed offer and canonical committed record.
It revalidates enrolled signatures and current expiry. No caller-provided
receipt alone is sufficient; a missing, tampered or mismatched row is rejected.
Only the actual authorized counterpart auditor can sign the Build416 readback
claim after independently obtaining the committed row.

No live endpoint is mounted and no Windows service or task is changed.
Reference results deliberately leave live deployment, operational ACK,
independent live custody and recovery authorization false. The reference
store contains digest-only records, not raw evidence, customer data or keys.
Never use a live outbox or production database as the reference store.
Do not repurpose TEST routes or their acknowledgements.

## Deployment handoff

AI Data Platform must adopt the exact Build416 canonical schema and transaction
semantics in its protected provider database, including independently approved
challenge issuance, scoped identities, commit-before-response, unique admission,
conflicting replay rejection and protected auditor readback. Comms Hub must
adopt independently authenticated read-only custody verification and the
distinct auditor signer. Both must verify real provider-backed tests with
authorized isolated non-customer evidence and durable committed readback.
Then use the existing Hub Build416 offline verifier on genuine counterpart
evidence. Keep operational field acceptance HOLD until actual installed
runtime, service readiness and physical pre-login acceptance are established.

Regression tests use temporary SQLite files, ephemeral signing keys and
simulated channel facts only. They cover commit, exact retries after reopen,
concurrent duplicates, missing and expired grants, conflicting replay,
wrong signer, wrong channel and canonical record tampering. No network call,
production admission or owner restart is performed.
