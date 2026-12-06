# Build 413 — Independent original-host service readiness and recovery evidence reconciliation

This read-only offline reviewer correlates three separately acquired sources:
the existing Build381 original-host local service report; the complete authorized
Primary Master receiver export from Build411/412; and an independently signed
Build360 guest field assertion. Do not substitute GitHub main for either the
receiver-enrolled relay revision or the installed runtime revision.

The local report must be fresh (five minutes), from the original Windows host,
with healthy pinned VM observation, Tailscale, Ollama, Hub API, web, go2rtc and
local gateway observations. Boot/recovery tasks must be enabled. An After report
also requires successful post-boot task history. Local listener health is not
authenticated Home Assistant, MQTT, camera playback or independent TLS proof.

Receiver cadence must be current or sustained after a gap under Build412.
The latest admitted observation must be within five minutes of the local
sample and its boot epoch within the Primary Master's ten-second jitter limit.
Use the actual receiver-enrolled source revision. An imported export is not
independently authenticated simply because its fields say verified.

Use the existing separately trusted Build360 guest signer and detached
signature procedure; do not create a new key or sign claims that have not been
observed. The existing guest assertion must cover the six actual guest tests,
including authenticated HA/MQTT/camera/HTTPS, backup restore and supervised
recovery drill. Its signed evidence digest must bind this exact JSON object:
```json
{
  "schema": "rosevear.hub.guest-readiness413.v1",
  "host": "DESKTOP-AE894KC",
  "bootAtUtc": "<actual UTC boot timestamp from local report>",
  "runtimeCommit": "<actual installed runtime commit>",
  "observedAtUtc": "<actual observation UTC timestamp>"
}
```
The guest claim observation must match the evidence timestamp and the current
boot and be within five minutes. The separately approved relay and guest
public-key pins must differ. The configured pins are not proof of key custody.

Place the bounded files outside the repository: local-boot.json (Build381),
receiver-export.json (actual complete protected rows), guest.json,
guest.sig.b64, guest.evidence and guest.pub.pem (existing Build360 format).
Run on a trusted review device from the validated source checkout:
```text
python -B scripts/review-original-host-readiness413.py --evidence-dir <local-evidence-folder> --window-start <actual-UTC-start> --relay-commit <enrolled-relay-commit> --runtime-commit <installed-runtime-commit> --relay-key-sha256 <approved-relay-pin> --guest-key-sha256 <approved-guest-pin>
```
Do not upload keys, tokens or raw private operational evidence to GitHub.
The report exits 2 even when claims correlate: actual field acceptance remains
HOLD. Independent provenance, installed-runtime verification, physical
pre-login witness and real authenticated service recovery are separate
requirements. No live cutover, credential change, task registration,
service start/stop, or reboot is performed.

When the owner has a safe maintenance window, follow the existing Build358/359
and 360 supervised field acceptance procedures with the already authorized
second device. Do not restart or alter the live checkout during active jobs.
Regression keys and data are synthetic and never production evidence.
