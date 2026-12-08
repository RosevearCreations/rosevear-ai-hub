# Build 421 — unattended boot, recovery and service dependency acceptance

The existing known boot and five-minute recovery tasks use a single fixed
PowerShell command. PowerShell switch and fixed enum-value casing is
insensitive. Accept this narrowly defined representation difference only
when the entire known argument grammar matches and the quoted absolute
worker path is unchanged byte-for-byte. Keep executable, SID, password logon,
trigger, recurrence, action count and root task path checks. Exact argument
comparison remains visible. Unexpected commands, path-case changes,
whitespace differences and extra arguments remain held. No task registration,
credential replacement, or restart is performed by source promotion.

After independently GREEN main, the original owner may use the existing
installer's read-only Inspect command. It now exposes fixed diagnostic codes
for both tasks. If the diagnostic says path case repair required, privately
compare the existing task action with the canonical worker path in the
reviewed installer. Use the existing Windows Task Scheduler UI to correct only
the confirmed action representation under the existing owner principal, if
approved and idle. Do not reinstall tasks or re-enroll owner identities.
Inspect again before any enable or disable operation.

For actual unattended acceptance follow BUILD_358_QL467_REBOOT_CONTINUITY_AND_WITNESS.md
and BUILD_398_BOOT_COORDINATION.md: verify recoverable backup and healthy
dependencies, capture the baseline, arrange independent private TLS witness,
perform a separately approved real Windows reboot without signing in,
observe both known tasks and a fresh signed boot epoch, and verify private
HTTPS, authenticated Home Assistant/MQTT, Ollama and go2rtc from the trusted
second computer. Record missing services individually. No source fixture or
heartbeat alone proves pre-login operation or independent receiver custody.
Existing Build409 relay enrollment and strict identity remain unchanged.
