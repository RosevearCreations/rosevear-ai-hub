# Build 427 — Multi-camera workshop viewer and print observation

Extend existing Camera Wall V2. Owners select two distinct registered cameras
as nozzle and overview for the current session, then explicitly start the
pair. Exact current bindings, private local playback, recent health and
existing role checks remain mandatory. No automatic replay, recording, public
listeners, USB enrollment or device control. Pair assignment is session-only;
it is not durable physical identity evidence. The existing signed printer
receipt is shown only while both previews are active; unavailable and expired
job data remain unknown. Video and job evidence are not synchronized or
independently certified as belonging to the same physical printer.
The existing printer-PC localhost USB still viewer now serializes capture
requests with a nonblocking lock; competing requests return busy instead of
opening a second camera. No frames are saved or transmitted to the Hub.
Actual remote printer-PC USB transport remains outside this source increment.
Field acceptance needs both approved physical cameras, private viewer access,
actual print and resource observation. No changes to active equipment or
Windows services during source CI.
