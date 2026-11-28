# Build 397 — Encrypted disaster recovery and independent backup custody

Reuse Builds 47/50/382 and current-user DPAPI enrollment. Preserve every existing archive,
key, database, installation and equipment. This increment adds an explicitly authorized
copy-to-existing-distinct-volume command with byte readback and isolated authenticated
restore; an offline verification command that needs only the encrypted copy, separately
retained SHA-256 and privately entered passphrase; and a local backup freshness/retention
review plus daily worker. Different volume is not proof of different physical hardware.
No external destination is guessed, no cloud upload, no deletion or automatic live restore.

The original server has a previously reported revision 0029 and needs supervised cutover
to 0040. Backup does not migrate it. Use the approved controller and existing DPAPI key,
not a new key or passphrase file. The daily worker reuses verified fresh evidence and
otherwise creates and rehearses a local encrypted archive under the existing maintenance
lock. Its 180-day retention review is advisory only. The existing archive format covers
SQLite and selected knowledge/go2rtc data, not an entire Windows/HA VM image, external
services, all signing material, or the separately escrowed master key. An independently
witnessed physical restore and those dependencies remain field HOLD.

After source GREEN and review of the installed controller, owner can use the existing
Python environment and a reviewed script copy:
- inspect --repo-root <existing root> (readback)
- daily --repo-root <existing root> (create only if no verified recent local archive)
- copy --repo-root <existing root> --evidence <existing verified evidence> --destination
  <explicitly approved existing private separate volume directory>
- offline-verify --archive <copy> --sha256 <separately retained digest> --scratch
  <existing approved private scratch directory>, on a trusted offline computer with
  the approved runtime/package. Prompt privately for the existing passphrase.
A failed or partial copy has no success evidence; never blindly overwrite or delete it.
The separate volume must be reviewed by the owner; a disk letter alone is not physical
independence. Scratch must be protected, and no secret should appear in chat or logs.

Daily scheduling enrollment remains separately supervised, using the existing owner
identity. The separate install-hub-backup397.ps1 has Inspect (default) and Enroll actions.
Enroll verifies the existing worker first, refuses an existing task, and registers a
limited interactive-user task at local 02:00 and at sign-in. It cannot certify pre-login
backups. Native Windows CI constructs the triggers without registering a task. Source tests exercise
actual encrypted copies and restore without original archive, tampering/wrong key,
same-volume refusal, no-clobber and freshness. CI synthetic tests do not certify actual
Windows scheduling, recovery custody or an off-machine restore.

Freshness readback is bounded to the seven newest metadata candidates, explicitly labeled
as a partial retention review if more exist. The daily worker puts its backup subprocess
TEMP/TMP in a new restricted directory, then restores the original environment. No existing
archive or backup directory is removed.
