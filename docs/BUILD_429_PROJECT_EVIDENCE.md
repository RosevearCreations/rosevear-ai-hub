# Build 429 — project workbench and business handoff reference

Extend the existing private workshop jobs, material/time ledger and photo store.
The owner can hash up to ten approved CAD/STL/G-code files in the browser (50 MB
each), store only their basename and digest, and record a manufacturing note.
The underlying files stay on the original computer; no file execution or upload.
Evidence is appended to the existing audit ledger, tied to the exact job revision
and hashes of existing private photos. A changed job or photo set invalidates
the snapshot. No new schema or duplicate work orders.

Optional Devil n Dove project/operation IDs are checked through the existing
server-side credential and protected GET /api/admin/project-work-orders, using
the exact project and active operation identity. Failed or unauthorized reads
do not save a linked snapshot. Only IDs are retained; no raw response, project
history, customer data, photographs, or credentials are sent or stored in the
new handoff. Verification is historical at save, not ongoing business status.
No POST to Devil n Dove, order changes, stock deductions or financial posting.
The source-owned operator still records milestones in Devil n Dove.

Field acceptance: verify the original private job/actual photos, real permitted
work-order read, and owner-completed handoff in the authoritative application.
CI fixtures do not certify real provider credentials or a live handoff.
