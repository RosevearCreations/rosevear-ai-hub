import type { HomeAssistantBrowserResponse, MQTTStatus, MQTTTopicExplorer } from "./api";

const families = [
  { name: "Zigbee", platforms: ["zha"], guidance: "Review the ZHA coordinator or the separately configured Zigbee2MQTT bridge." },
  { name: "Z-Wave", platforms: ["zwave_js"], guidance: "Review the Z-Wave JS integration and its controller." },
  { name: "Thread", platforms: ["thread"], guidance: "Review Thread border routers in Home Assistant; Matter alone does not establish Thread." },
  { name: "Bluetooth", platforms: ["bluetooth"], guidance: "Review Bluetooth adapters and proxies in Home Assistant." },
] as const;
function recent(value: string | null | undefined, now: number, age: number) {
  const time = Date.parse(value ?? "");
  return Number.isFinite(time) && time <= now && now - time <= age;
}
export function radioProvenance431(ha: HomeAssistantBrowserResponse | null, status: MQTTStatus,
  explorer: MQTTTopicExplorer | null, observedAt: number, now: number) {
  const fresh = now >= observedAt && now - observedAt <= 60_000;
  const entities = Array.isArray(ha?.entities) ? ha.entities : null;
  const broker = !fresh ? "Snapshot expired" : status.available ? "Connected at refresh" :
    status.configured ? "Unavailable at refresh" : "Not configured";
  const topics = fresh && status.available && explorer?.connected &&
    recent(explorer.observed_at, now, 60_000) ? explorer.topics : [];
  // Only a conventional exact namespace; not a trusted bridge identity.
  const candidate = topics.find(row => row.topic === "zigbee2mqtt/bridge/state");
  const bridge = candidate && !candidate.retained && recent(candidate.last_seen_at, now, 60_000) &&
    ["online", "offline"].includes(candidate.state_preview ?? "") ?
    "Recent non-retained bridge-state message (unverified sender): " + candidate.state_preview :
    candidate ? "Bridge-state topic observed; retained, stale or unverified state" : "No current bridge-state evidence";
  return { fresh, broker, bridge, haAvailable: entities !== null, families: families.map(family => {
    const matches = fresh && entities ? entities.filter(row =>
      family.platforms.some(platform => platform === row.platform)) : [];
    const deviceIds = new Set(matches.flatMap(row => row.device_id ? [row.device_id] : []));
    return { name: family.name, guidance: family.guidance,
      entities: matches.length, devices: deviceIds.size,
      unavailable: matches.filter(row => ["unknown", "unavailable"].includes(row.state)).length,
      evidence: !fresh || !entities ? "Source unavailable or expired" : matches.length ?
        "HA registry declares integration platform" : "No matching platform in this read; hardware unknown" };
  }) };
}
