import type { HomeAssistantBrowserEntity } from "./api";

const specs: Record<string, {group: "environment" | "utility" | "network"; units: readonly string[]}> = {
  temperature: { group: "environment", units: ["°C", "°F", "K"] },
  humidity: { group: "environment", units: ["%"] },
  pressure: { group: "environment", units: ["Pa", "hPa", "kPa", "mbar", "bar", "inHg", "psi"] },
  illuminance: { group: "environment", units: ["lx"] },
  carbon_dioxide: { group: "environment", units: ["ppm"] },
  pm25: { group: "environment", units: ["µg/m³", "μg/m³"] },
  power: { group: "utility", units: ["W", "kW", "MW"] },
  energy: { group: "utility", units: ["Wh", "kWh", "MWh", "GJ", "MJ"] },
  water: { group: "utility", units: ["L", "m³", "gal", "ft³"] },
  gas: { group: "utility", units: ["m³", "ft³"] },
  voltage: { group: "utility", units: ["V", "mV", "kV"] },
  current: { group: "utility", units: ["A", "mA"] },
  data_rate: { group: "network", units: ["bit/s", "kbit/s", "Mbit/s", "Gbit/s", "B/s", "kB/s", "MB/s", "KiB/s", "MiB/s"] },
  signal_strength: { group: "network", units: ["dB", "dBm"] },
};
const numeric = /^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$/;
const sourceTime = (value: string | null) => value && /(?:Z|[+-]\d{2}:\d{2})$/.test(value) ? Date.parse(value) : NaN;

export function environmentReadings434(entities: HomeAssistantBrowserEntity[], captured: number | null, now: number) {
  const recent = captured !== null && Number.isFinite(captured) && now >= captured && now - captured <= 90_000;
  const counts = new Map<string, number>();
  for (const entity of entities) counts.set(entity.entity_id, (counts.get(entity.entity_id) ?? 0) + 1);
  const rows = entities.flatMap(entity => {
    const kind = entity.device_class ?? "";
    const spec = Object.hasOwn(specs, kind) ? specs[kind] : undefined;
    const connectivity = entity.domain === "binary_sensor" && kind === "connectivity";
    if (!connectivity && (entity.domain !== "sensor" || !spec)) return [];
    const group = connectivity ? "network" as const : spec!.group;
    const stamp = sourceTime(entity.last_updated);
    const unit = entity.unit_of_measurement ?? "";
    let value: number | string | null = null;
    let reason = "source reading available";
    if (!recent) reason = "snapshot expired";
    else if (counts.get(entity.entity_id) !== 1) reason = "duplicate source identity";
    else if (!Number.isFinite(stamp) || stamp > now || now - stamp > 15 * 60_000) reason = "source update absent or stale";
    else if (connectivity) {
      if (entity.state === "on" || entity.state === "off") value = entity.state === "on" ? "reported connected" : "reported disconnected";
      else reason = "connectivity state unavailable";
    } else if (!spec!.units.includes(unit)) reason = "unsupported source unit";
    else if (!numeric.test(entity.state) || !Number.isFinite(Number(entity.state))) reason = "numeric state unavailable";
    else if (kind === "humidity" && (Number(entity.state) < 0 || Number(entity.state) > 100)) reason = "humidity outside valid range";
    else value = Number(entity.state);
    const stateClass = entity.attributes?.state_class;
    const meaning = ["energy", "water", "gas"].includes(kind)
      ? stateClass === "total_increasing" || stateClass === "total"
        ? "reported meter total (not period consumption)" : "reported quantity; meter semantics unverified"
      : connectivity ? "source connectivity claim, not a Hub probe" : "reported measurement";
    return [{ id: entity.entity_id, name: entity.friendly_name || entity.entity_id,
      area: entity.area_name || "Unassigned", kind, group, unit: value !== null && !connectivity ? unit : "",
      value, reason, meaning, updated: Number.isFinite(stamp) && stamp <= now ? stamp : null }];
  });
  return { recent, total: rows.length, rows: rows.slice(0, 200) };
}
