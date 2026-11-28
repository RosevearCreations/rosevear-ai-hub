# Build 396 — Intelligent CI monitoring and recovery

Existing Builds 254/255 observe completed gate durations and trend baselines.
The new standalone monitor observes an explicitly identified Foundation run
while it is still active, verifies repository, workflow, SHA and complete job
page, and separates queue delay, suspected long-running jobs, missing evidence,
failure and all-six success. A 15-minute queue or 45-minute active-job duration
is a diagnostic threshold, not proof that a runner is stuck. Neither missing
logs nor an API rate limit authorizes cancellation or GREEN.

Read-only usage: `python scripts/ci_monitor396.py --run-id <id> --expected-sha <40-character SHA>`.
Optional existing GH_TOKEN is read from the environment, never printed. Public
read-only access may be rate limited. No polling loop, new service or secret is
installed. A completed PR is not independent main proof.

Explicit reviewed recovery only: add `--retry-reviewed-timeout --private-ledger
<existing private directory>` with an authorized Actions-write token. Only
the current main push, first attempt, with all six distinct terminal jobs and
an actual timed-out prerequisite (no ordinary failure except the downstream
budget gate), qualifies. An exclusive persistent reservation precedes the
single POST; re-observe exact branch and run before submitting. If POST outcome
is ambiguous retain reservation and inspect remote state, never blind retry.
No active runner is cancelled, no tests skipped, no merge or deploy invoked.
A retry request is not GREEN; subsequent independent checks must all pass.
The repository automation can use the same conservative policy without adding
a token to the household server. Local task installation is not required.

Fixtures test exact scope, incomplete gates, suspected slow job, real timeout,
duplicate reservation, changed main and no automatic retry of ordinary failures.
Source acceptance is not physical Windows installation.

Additional regressions cover a truncated job page and an ambiguous POST response;
its durable reservation remains in place and suppresses a duplicate retry.
