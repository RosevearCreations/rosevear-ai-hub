# Build 409 — Noninteractive heartbeat enrollment and startup recovery safeguards

Preserve the already enrolled Build432 signer, exact source revision, private key,
existing relay worktree and currently functioning heartbeat. Do not start a second
worker, rotate keys, update source pins or change tasks while owner jobs run.

The new inspector is read-only. Use the original Windows owner account, with
the exact existing root-level heartbeat task name, approved existing relay
checkout and Python executable as local parameters. It checks the known worker
reference count, root task, direct action (exact Python executable, working
directory and quoted `-B "worker"` arguments), and account SID. Unrecognized
wrappers or arguments remain HOLD; do not infer identity from a matching basename.

It prepares an in-memory definition only: same user password batch logon,
limited privilege, enabled startup and indefinite two-minute time trigger,
StartWhenAvailable, IgnoreNew and one-minute execution limit. It never
registers, replaces, enables or executes the task. A matching plan is NOT
enrollment authorization or independent pre-login proof.

Before a later supervised cutover, run the Build408 read-only relay preflight
against the exact enrolled worktree. Independently confirm signer custody and
receiver-approved source revision, existing task identity, local backup and a
safe maintenance window. Preserve the old task definition locally for rollback
without exporting secrets. Use the same existing task identity rather than a
duplicate; obtain actual Windows batch-logon authority through the local
approved Windows enrollment procedure. No remote credential submission. If the
action differs or a wrapper is in use, reconcile it explicitly before changing
the task. Never disable the working heartbeat just because a plan exists.

After cutover, require genuine receiver-admitted signed receipts and a witnessed
pre-login reboot with the original server and authorized second device. Check
all Hub/HA/MQTT/HTTPS/camera dependencies separately. Source CI, a task result,
and signed boot time do not prove full field recovery. This build does not
perform the cutover, restart, or runtime adoption. Native Windows tests construct
only in-memory task definitions and exercise negative identity/schedule cases.
