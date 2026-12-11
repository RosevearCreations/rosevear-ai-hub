import { expect, test } from "vitest";
import type { HomeAssistantBrowserEntity } from "./api";
import { environmentReadings434 } from "./environmentMonitorModel434";

const now = Date.parse("2026-12-11T15:00:00Z");
function sensor(id: string, kind: string, state: string, unit: string | null, extra: Partial<HomeAssistantBrowserEntity> = {}) {
  return { entity_id: id, domain: "sensor", device_class: kind, state,
    unit_of_measurement: unit, last_updated: new Date(now - 1000).toISOString(),
    attributes: {}, ...extra } as HomeAssistantBrowserEntity;
}
test("434 preserves units and distinguishes cumulative quantities, connection claims and unknown", () => {
  const entities = [
    sensor("sensor.temp", "temperature", "21.5", "°C"),
    sensor("sensor.energy", "energy", "1234", "kWh", { attributes: { state_class: "total_increasing" } }),
    sensor("sensor.humidity", "humidity", "102", "%"),
    sensor("sensor.bad", "power", "NaN", "W"),
    sensor("sensor.wrong", "temperature", "12", "W"),
    sensor("binary_sensor.router", "connectivity", "on", null, { domain: "binary_sensor" }),
    sensor("sensor.stale", "temperature", "20", "°C", { last_updated: new Date(now - 901000).toISOString() }),
    sensor("sensor.future", "temperature", "20", "°C", { last_updated: new Date(now + 1000).toISOString() }),
  ];
  const view = environmentReadings434(entities, now, now);
  expect(view.rows.map(row => row.value)).toEqual([21.5, 1234, null, null, null, "reported connected", null, null]);
  expect(view.rows[1].meaning).toContain("not period consumption");
  expect(environmentReadings434(entities, now, now + 91000).rows.every(row => row.value === null)).toBe(true);
  expect(environmentReadings434([entities[0], entities[0]], now, now).rows.every(row => row.value === null)).toBe(true);
});
