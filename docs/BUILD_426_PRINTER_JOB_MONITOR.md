# Build 426 — 3D printer live job monitoring

Extend the existing private printer-PC collector and owner-only receipt dashboard.
Read only the existing fixed loopback GET /api/job and GET /api/printer using
the already configured OctoPrint status credential. Never open serial ports,
upload files, send G-code, start, pause, cancel or otherwise control a print.
Compare job state and printer flags; contradictory/missing state is unknown,
not idle. Report bounded elapsed and OctoPrint estimated remaining seconds,
progress and actual temperatures; omit job metrics outside printing/paused.
A keyed digest of file metadata (when supplied) is a private file reference,
not a unique print run ID. Raw filenames, paths, user names and API keys never
leave the collector in the new observation. Old signed receipts remain valid.
The dashboard hides expired data using the existing expiry, with no extrapolated
completion. A 30-second browser refresh does not accelerate a five-minute
collector; gaps are expected unless a separately approved existing collector
cadence is changed. No second collector or task is installed. Deploy receiver
before collector and preserve existing credentials. Actual Ender print from
start to finish and installed version verification remain field acceptance.

API references: https://docs.octoprint.org/en/main/api/job.html and
https://docs.octoprint.org/en/main/api/datamodel.html .
