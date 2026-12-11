# Build 430 — Household device commissioning and dashboard

Extend the existing owner-only Home Assistant inventory snapshot, exact device
identity, source room ID and owner claim. Group saved HA device references by
source room; distinguish captured counts from continuous live health. The owner
can explicitly record identity/room review or investigation with ten recent audit
decisions. Reviewed requires a current snapshot (15 minutes), reported entity
state, an existing claim and nonempty matching room, no duplicate-name ambiguity,
both owner checks and exact source/review revision. A new capture or identity
revision invalidates the review; expired snapshots never show effective review.
No new schema, provider writes, automatic pairing, room changes or permissions.
Existing separately authorized controls remain unchanged. A failed capture
blocks effective review in the current UI. Source CI and owner-local review do
not certify physical commissioning; actual HA pairing, room assignment and
device acceptance must be performed using the existing authoritative HA UI.
