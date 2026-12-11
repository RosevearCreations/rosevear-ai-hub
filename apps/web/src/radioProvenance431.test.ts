import { expect, test } from "vitest";
import type { HomeAssistantBrowserResponse, MQTTStatus, MQTTTopicExplorer } from "./api";
import { radioProvenance431 } from "./radioProvenanceModel431";
test("431 distinguishes explicit platforms, retained bridge messages and expired observations", () => {
  const now = Date.parse("2026-12-11T12:00:00Z");
  const ha = { entities: [
    { platform: "zha", device_id: "one", state: "on" },
    { platform: "zha", device_id: "one", state: "unavailable" },
    { platform: "matter", device_id: "two", state: "on" },
    { platform: "mqtt", device_id: "three", state: "on" },
    { platform: "zwave_js", device_id: "four", state: "on" },
  ] } as HomeAssistantBrowserResponse;
  const status = { available: true, configured: true } as MQTTStatus;
  const explorer = { connected: true, observed_at: new Date(now).toISOString(), topics: [{
    topic: "zigbee2mqtt/bridge/state", retained: true, last_seen_at: new Date(now).toISOString(), state_preview: "online",
  }] } as MQTTTopicExplorer;
  const report = radioProvenance431(ha, status, explorer, now, now);
  expect(report.families[0]).toMatchObject({ entities: 2, devices: 1, unavailable: 1 });
  expect(report.families[2].entities).toBe(0);
  expect(report.bridge).toContain("retained");
  explorer.topics[0].retained = false;
  expect(radioProvenance431(ha, status, explorer, now, now).bridge).toContain("unverified sender");
  expect(radioProvenance431(ha, status, explorer, now, now + 61_000).broker).toBe("Snapshot expired");
  expect(radioProvenance431(null, status, explorer, now, now).haAvailable).toBe(false);
});
