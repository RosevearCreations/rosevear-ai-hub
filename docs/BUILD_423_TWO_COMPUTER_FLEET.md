# Build 423 — Two-computer fleet diagnostics

Reuse the current printer-PC collector and enrolled signature key, existing
receipt admission and owner-only dashboard. No new service, task or collector.
After the Hub receiver is deployed, the existing collector may be run with
the optional --include-host-diagnostics flag under existing owner approval.
Old receipts remain compatible. Optional psutil on the printer PC supplies
memory, boot time and Print Spooler status; if absent these stay unknown.
Disk free percentage and collector file SHA256 use the standard library.
The operator may pin the reviewed collector file digest in
ROSEVEAR_WORKSHOP423_EXPECTED_COLLECTOR_SHA256; unknown is not a match.
No paths, hostnames, process lists, credentials or customer data are collected.
Original Hub resource values are local read-only observations, not a second
independent authenticated receipt. Printer evidence is admitted under the
existing signing identity and is not reverified on readback. Expired receipts
hide diagnostics, existing continuity distinguishes resumed observations
from measured downtime. No remote execution or automatic recovery actions.

Field acceptance still requires actual source deployment, fresh authenticated
observations from both original computers and supervised gap/reconnect
testing without extra collectors. No actual reboot or key change in CI.
