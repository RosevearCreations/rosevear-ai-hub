# Build 431 — MQTT and radio bridge provenance

Reuse the existing MQTT status, already subscribed and allowlisted redacted
buffer, and HA browser reads. Owner/admin dashboard shows exact registry
platform labels zha, zwave_js, thread and bluetooth, linked device reference
counts and unavailable/unknown entity states. These are integration references,
not proof of physical radio identity. Matter does not prove Thread; MQTT does
not prove Zigbee. A conventional exact zigbee2mqtt/bridge/state topic is only
a candidate message, never an authenticated bridge identity. Retained, stale,
redacted or offline observations are not treated as live. Expire the captured
view after 60 seconds and require explicit refresh. Namespace filtering can
hide evidence, and absence never proves absent hardware. No new subscriptions,
raw payloads, scans, pairing, broker, network endpoint or actuation. Actual
coordinator, controller, border router and Bluetooth adapter/proxy readbacks
require source-specific authenticated field inspection outside this increment.
