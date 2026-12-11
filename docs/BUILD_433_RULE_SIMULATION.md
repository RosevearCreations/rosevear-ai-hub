# Build 433 — Individual automation rule simulation and reliability

Existing sequencing376 remains the graph/dependency simulator. The new
owner/admin individual saved-rule endpoint uses the same pure Event Engine
trigger and condition match functions with bounded synthetic HA, MQTT or
Frigate fixtures. No engine instance, queue, provider, tool dispatch, writes,
notification, rule mutation, or fake execution record. Reads existing tool
registration/risk/arguments, HA allowlist and synthetic target states; flags
switch/scene safety review and hazardous names. Does not authorize execution
or attest to live dependencies. Explicit hypothetical cooldown/duplicate
flags are not actual deduplication checks. Returns exact rule fingerprint,
condition/trigger results and static dependency checks without echoing
fixtures or action argument values. Latest ten real run statuses and bounded
failure categories remain separate. Actual live health, friendly names,
provider acceptance and full action sequencing are not simulated. No retry.
