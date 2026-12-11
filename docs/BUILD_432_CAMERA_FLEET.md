# Build 432 — Camera fleet health, playback and private access

Extend the existing camera dashboard, wall and playback acceptance workspace.
The fleet summary derives eligibility from the exact registered camera, unique
health row, fresh dashboard (90 seconds), fresh online probe and private
loopback-only transport. It does not claim video, open streams, show URLs or
export data. Unknown/expired evidence is explicitly unavailable. The existing
30-second visible-page refresh reads registry, dashboard and transport together;
request generations prevent an older response from replacing a later refresh.
A stale dashboard blocks both existing viewing workspaces. No automatic
health probe, discovery, recording or reconnect is introduced. Private playback
requires exact single source parameter, at most one approved go2rtc mode
parameter, no fragment or other parameters; credentials and transport remain
local. Actual moving video, physical camera identity, remote printer-PC camera
transport and external access are not certified by source tests.
