# Build 410 — Relay cutover readiness and independent recovery witness

The Build409 inspector now reads whether the selected existing task is idle
(Ready), and whether a successful local task result occurred within five
minutes, without executing or changing the task. Neither is proof of a
receiver-admitted heartbeat. The output explicitly holds cutover for independent
receiver evidence, signer/worktree verification, rollback and a safe window.
Continue using the existing functioning relay. No automatic enrollment or
cutover is authorized by this report.

Build358 AfterReboot evidence now includes the previous boot, baseline capture,
current boot and local capture timestamps. Build359 validates the independent
signature and probe chain using the existing separately trusted witness key;
it accepts explicit UTC offsets from the actual probe script, checks every
probe's chronology, and returns the verified outage, recovery and signed
observation times. The reconciliation requires one coherent timeline:
baseline before the new boot, observed outage spanning that boot, recovery
and signed observation before the local after-report. An older same-commit
claim, missing chronology, or boot-clock jitter stays HOLD. Capture fresh
evidence using the existing procedures; legacy reports lack these fields and
cannot pass the new correlation gate. No stored private key or signed payload
is modified.

Even a passing reconciliation remains an attributed signed claim correlated
with unsigned local chronology, not independently proven physical login-screen
state. Independently confirm the exact admitted source, receiver receipts,
authenticated HA/MQTT, camera playback, private HTTPS, installed release,
off-host backup and physical pre-login operation. Do not change the current
Windows installation or restart while owner jobs are active. This build is
read-only and never grants task, deployment, or receiver authority.
