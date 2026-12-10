# Build 425 — Equipment passport and asset mapping

Extend the existing registered equipment and Build 371/400 signed registry
review. An owner can record one primary USB/camera or manual private IPv4
reference per equipment record, plus a manual/document basename reference.
USB association requires two stable, unambiguous, fresh observations and the
current trusted collector key pin; duplicate current USB assignments are refused
within the bounded 200-passport scope. SQLite serializes revision/assignment
checks and append-only audit writes. Changes require the current revision.
Disabled equipment cannot receive a new mapping. A removal remains possible.
A subsequent stale registry, changed collector/pin/port or ambiguous observation
is a review condition, not a physical disconnection assertion. Network addresses
are manual records only: never pinged, scanned or opened. No credentials, file
access, device actuation or automatic safety clearance. The manual reference
does not upload a document. Last ten audit decisions shown. Actual physical
identity and equipment commissioning remain independent supervised acceptance.

## Production CI publication-race repair

Build 424 exact main run 48578831454 passed the five substantive checks but
failed its independent ci-budget gate because API publication lag omitted a
required successful job. A failed-job retry repeated the omission. Build 425
includes a bounded seven-read, five-second interval retry ONLY for missing or
incomplete API job publication when all workflow needs report success.
Duplicate or failed gates still fail immediately; final unchanged independent
summary verifies all five successful jobs, event/repository and timing.
No check is removed or downgraded. A new exact main push must verify the
combined 424/425 source; historical 424 run remains recorded as failed.
