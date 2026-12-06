# Build 414 — Supervised original-host field acceptance and receiver evidence handoff

This release adds an offline review of the actual raw evidence files, not a
review of self-reported PASS flags. It combines Build413's readiness review
with Build358/359's signed off-host pre-login witness and same-reboot chronology.
All eleven bounded files are read once and hashed in a manifest only when
the claims correlate. No evidence is transmitted and no new key is generated.

## Supervised collection sequence

1. Preserve the current working relay, keys, task identities and rollback
   artifacts. Confirm an owner-approved maintenance window and ensure no active
   workload will be interrupted. Verify installed runtime and approved relay
   revision separately. Do not substitute a GitHub main commit for either.
2. Follow the existing Build358/359 baseline and independent witness procedures
   from the authorized second device. Obtain the actual approved HTTPS endpoint
   digest independently of the supplied probe file. Use the already trusted
   witness key. Do not generate test signatures or claim unobserved facts.
3. Only after all prerequisites pass and the owner approves a supervised reboot,
   collect genuine Before/After observations, independent pre-login witness,
   authenticated guest service checks and receiver-side receipts. The local
   Before/After scripts do not authorize or execute a reboot. If the owner has
   deferred a restart, stop at read-only preflight.
4. Use the genuine Build411 protected receiver SQL export, including every row
   in a ten-minute to one-hour post-boot window. Review the full pre/post-boot
   history separately in the Primary Master. Do not omit adverse rows. Collect
   fresh Build381 After and Build358 AfterReboot reports, and Build360 guest
   claim bound to the current boot using the Build413 evidence schema.
5. On the trusted review device, place the six Build413 files and five
   additional files below in a restricted folder outside the repository:
   local-after-reboot.json, prelogin-receipt.json, prelogin.sig.b64,
   prelogin-probes.jsonl, prelogin.pub.pem. Obtain the three independently
   approved distinct signer public-key pins and approved endpoint digest.
   Keep all private keys and credentials out of this folder and out of GitHub.

Run from a validated checkout, replacing placeholders with actual reviewed values
on one command line:
```text
python -B scripts/review-field-handoff414.py --evidence-dir <folder> --relay-commit <enrolled-relay-commit> --runtime-commit <installed-runtime-commit> --window-start <post-boot-UTC-start> --relay-pin <approved-relay-pin> --guest-pin <approved-guest-pin> --prelogin-pin <approved-witness-pin> --endpoint-digest <approved-endpoint-sha256>
```

A matching report includes a deterministic SHA-256 of a canonical manifest
binding the exact file bytes, expected revisions, pins, boot epoch and review
time. Share only the digest and necessary redacted summary through the
authorized Primary Master operator channel. The manifest itself is local
review metadata, not an authenticated message. A digest is not a signature,
proof of independent custody, or a durable receiver acknowledgement.
The Primary Master must independently obtain and validate the actual protected
receipt evidence, the operator must corroborate the physical service and
pre-login facts, and the existing authenticated communication path must
return a real durable acknowledgement before handoff closure. Do not publish
raw private evidence, public-key pins or endpoint metadata on issue trackers.

The reviewer always exits 2 because field acceptance remains HOLD even when
claims correlate. Missing, altered, stale or unmatched evidence produces no
handoff digest. No automatic restart, task change, runtime installation,
service enrollment or receiver permission is granted.
