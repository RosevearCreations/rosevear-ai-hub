# Build 420 — supervised Windows runtime adoption and schema cutover

This source increment adds a checkpoint equivalence and migration rehearsal tool.
It uses the existing Build394 schema rehearsal and prepared release manager, not
a second migration system. Compare the actual live SQLite schema and table data
with a separately restored checkpoint, before and after migration rehearsal on a
disposable third copy. An older valid backup, alias of the live file, changed
schema, or observed concurrent data change refuses the checkpoint. No private
row, schema digest, path or secret is printed. Both comparisons are point-in-time;
they do not prove writers were stopped or independent physical custody.

## Supervised operator sequence
1. Verify current protected main CI, current installed API/UI identity, database
   revision, process ownership and journal with existing release and schema tools.
   Do not assume the old 0029 report is current. If not 0029, review the migration
   path instead of forcing the helper.
2. Use the existing Build397 encrypted archive and separate-volume/off-machine
   restore workflow. Retain original backup and passphrase separately; verify
   real independent restoration. With operator approval only, stage a restored
   database in the existing access-restricted private recovery directory.
3. Run the reviewed controller Python with scripts/hub_cutover420.py
   --repo-root (existing root) --restored-db (actual private restored DB)
   --expected-commit (exact independently GREEN main SHA). Use real values, not
   literal placeholders. The helper verifies exact release preparation and
   rehearses the existing 0029-to-0040 migration on a disposable private copy.
4. Supervised maintenance only: confirm no active work, identify and stop only
   Hub writers, prevent their restart while the database/runtime pair is being
   switched, then take and independently verify a fresh stopped-Hub checkpoint.
   Re-run equivalence and rehearsal. Do not bypass existing schema/rollback
   gates, edit an unknown journal, or use a schema-incompatible rollback slot.
   Do not stop HA, MQTT, Ollama, Caddy, cameras or workshop equipment.
5. Execute a separately reviewed data-and-runtime cutover and rollback plan
   using the actual installed state; verify real API/UI source, authenticated
   journey, schema and data integrity, and re-enable recovery only when a
   compatible baseline is established. If the switch fails, preserve originals
   and reconcile both data and runtime together, never automatically downgrade.

No automatic live switch is added. Source acceptance and live acceptance are
separate: no physical machine access, independently restored backup, stopped
writers, installed runtime upgrade or migration is established by CI or this
source change. Build 421 requires real supervised reboot evidence.
