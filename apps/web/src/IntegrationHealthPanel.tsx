import { useEffect, useRef, useState } from "react";
import {
  getCameraDashboard,
  getFrigateStatus,
  getGo2RTCStatus,
  getHomeAssistantStatus,
  getMQTTStatus,
  getOllamaStatus,
} from "./api";
import { IntegrationAcceptancePanel } from "./IntegrationAcceptancePanel";
import { CommsHubConnectionPanel } from "./CommsHubConnectionPanel";
import { SixAppReadinessPanel } from "./SixAppReadinessPanel";
import { MasterShellReadinessPanel283 } from "./MasterShellReadinessPanel283";
import { WindowsRuntimeEvidence285Panel } from "./WindowsRuntimeEvidence285Panel";
import { WindowsLauncherEvidence286Panel } from "./WindowsLauncherEvidence286Panel";
import { WindowsOwnerAcceptance287Panel } from "./WindowsOwnerAcceptance287Panel";
import { MasterShellUptime303Panel } from "./MasterShellUptime303Panel";
import { MasterShellActivation304Panel } from "./MasterShellActivation304Panel";
import { MasterShellAcceptance305Panel } from "./MasterShellAcceptance305Panel";
import { MasterShellAcceptance306Panel } from "./MasterShellAcceptance306Panel";
import { MasterShellAcceptance307Panel } from "./MasterShellAcceptance307Panel";
import { MasterShellAcceptance308Panel } from "./MasterShellAcceptance308Panel";
import { MasterShellAcceptance309Panel } from "./MasterShellAcceptance309Panel";
import { MasterShellAcceptance310Panel } from "./MasterShellAcceptance310Panel";
import { MasterShellAcceptance311Panel } from "./MasterShellAcceptance311Panel";
import { MasterShellAcceptance312Panel } from "./MasterShellAcceptance312Panel";
import { MasterShellAcceptance313Panel } from "./MasterShellAcceptance313Panel";
import { MasterShellAcceptance314Panel } from "./MasterShellAcceptance314Panel";
import { MasterShellAcceptance315Panel } from "./MasterShellAcceptance315Panel";
import { MasterShellAcceptance316Panel } from "./MasterShellAcceptance316Panel";
import { MasterShellAcceptance317Panel } from "./MasterShellAcceptance317Panel";
import { MasterShellAcceptance318Panel } from "./MasterShellAcceptance318Panel";
import { MasterShellAcceptance319Panel } from "./MasterShellAcceptance319Panel";
import { MasterShellAcceptance320Panel } from "./MasterShellAcceptance320Panel";
import { MasterShellAcceptance321Panel } from "./MasterShellAcceptance321Panel";
import { MasterShellAcceptance322Panel } from "./MasterShellAcceptance322Panel";
import { MasterShellAcceptance323Panel } from "./MasterShellAcceptance323Panel";
import { MasterShellAcceptance324Panel } from "./MasterShellAcceptance324Panel";
import { MasterShellAcceptance325Panel } from "./MasterShellAcceptance325Panel";
import { MasterShellAcceptance326Panel } from "./MasterShellAcceptance326Panel";
import { MasterShellAcceptance327Panel } from "./MasterShellAcceptance327Panel";
import { MasterShellAcceptance328Panel } from "./MasterShellAcceptance328Panel";
import { MasterShellAcceptance329Panel } from "./MasterShellAcceptance329Panel";

type IntegrationState = "online" | "offline" | "not_configured" | "unavailable";
type Observation = {
  name: string;
  state: IntegrationState;
  detail: string;
  nextStep: string;
};
const guidance: Record<string, string> = {
  "Home Assistant": "Check VM power and the saved Hub URL/token on the Devices page.",
  MQTT: "Check broker/add-on, network port and credentials on the MQTT page.",
  Ollama: "Check the local Ollama process and installed model on the AI page.",
  Frigate: "Check the Frigate service and its camera/event configuration.",
  go2rtc: "Check local transport and register expected cameras before reconciling streams.",
};
const NAMES = ["Home Assistant", "MQTT", "Ollama", "Frigate", "go2rtc"];

// Build 068: only allow known recovery codes and fixed human-readable guidance.
// Never display backend error messages, private URLs, tokens, broker hosts,
// topic names, or unknown exception strings in this cross-service snapshot.
const haRecovery: Record<string, string> = {
  connected: "Authenticated Home Assistant REST health succeeded. Check entity visibility separately.",
  not_configured: "Check whether the Hub URL and access token are configured in the protected setup.",
  invalid_configuration: "The saved Home Assistant URL format needs correction.",
  timeout: "The Home Assistant request timed out. Check the VirtualBox VM and its responsiveness.",
  authentication_rejected: "Home Assistant rejected the token. Check its validity privately in Secrets.",
  unreachable: "Hub cannot reach the Home Assistant service. Check the VM network and listening port.",
  unexpected_response: "Home Assistant replied unexpectedly. Review its local logs and REST service state.",
  unknown: "The service status needs a separate operator review.",
};
const mqttRecovery: Record<string, string> = {
  connected: "Broker authenticated. Confirm expected subscriptions and messages separately.",
  not_configured: "Review broker host, TLS, account and allowed topic configuration privately.",
  starting_or_reconnecting: "MQTT is connecting or reconnecting. Check the broker/add-on and allow the backoff to proceed.",
  broker_rejected_credentials: "The MQTT broker rejected credentials. Review broker account and password privately.",
  broker_rejected_connection: "The MQTT broker rejected the connection. Check protocol, client ID and broker policy.",
  disconnected_reconnecting: "The MQTT session disconnected; automatic reconnect is active. Check broker stability.",
  unknown: "MQTT is unavailable. Inspect the broker/add-on status and saved connection configuration.",
};
function recoveryDetail(
  reason: string | undefined,
  known: Record<string, string>,
  fallback: string,
): string {
  return reason && Object.prototype.hasOwnProperty.call(known, reason)
    ? known[reason] : fallback;
}
function observation(name: string, state: IntegrationState, detail: string): Observation {
  return { name, state, detail, nextStep: guidance[name] };
}

/** Explicit user refresh; reads existing status APIs only. No writes or hidden retry loop. */
export function IntegrationHealthPanel({ ownerId }: { ownerId: string }) {
  const [items, setItems] = useState<Observation[] | null>(null);
  const [checked, setChecked] = useState("");
  const [busy, setBusy] = useState(false);
  const [observedAt, setObservedAt] = useState<number | null>(null);
  const [clock, setClock] = useState(Date.now);
  const [durations, setDurations] = useState<number[]>([]);
  const request = useRef<AbortController | null>(null);
  useEffect(() => {
    setItems(null); setObservedAt(null); setDurations([]); setBusy(false);
    const timer = window.setInterval(() => setClock(Date.now()), 1000);
    return () => { request.current?.abort(); request.current = null; window.clearInterval(timer); };
  }, [ownerId]);

  async function refresh() {
    request.current?.abort();
    const controller = new AbortController();
    request.current = controller;
    setBusy(true);
    setItems(null); setObservedAt(null); setDurations([]);
    const started = Date.now();
    const elapsed: number[] = [];
    const timed = <T,>(index: number, task: Promise<T>) => {
      const tick = performance.now();
      return task.finally(() => { elapsed[index] = Math.max(0, Math.round(performance.now() - tick)); });
    };
    const tasks = [
      getHomeAssistantStatus(controller.signal).then((s) =>
        observation("Home Assistant", !s.configured ? "not_configured" : s.available ? "online" : "offline",
          recoveryDetail(s.recovery_reason, haRecovery,
            s.available ? "Service status endpoint responded." : "Review on Devices."))),
      getMQTTStatus(controller.signal).then((s) =>
        observation("MQTT", !s.configured ? "not_configured" : s.available ? "online" : "offline",
          recoveryDetail(s.recovery_reason, mqttRecovery,
            s.available ? "Broker connection reported active." : "No active broker connection reported."))),
      getOllamaStatus(controller.signal).then((s) =>
        observation("Ollama", s.available ? "online" : "offline",
          s.available ? `${s.model_count} model(s) reported.` : "Local runtime not available.")),
      getFrigateStatus(controller.signal).then((s) =>
        observation("Frigate", !s.configured ? "not_configured" : s.online ? "online" : "offline",
          s.online ? "Service responded." : "Frigate status not online.")),
      Promise.all([getGo2RTCStatus(controller.signal), getCameraDashboard(controller.signal)])
        .then(([s, dashboard]) =>
          observation("go2rtc", !s.configured ? "not_configured" : s.online ? "online" : "offline",
            `${dashboard.total} Hub camera record(s), ${dashboard.healthy} healthy stream(s); ` +
            (s.online ? "transport online." : "transport offline."))),
    ];
    const settled = await Promise.allSettled(tasks.map((task, index) => timed(index, task)));
    if (request.current !== controller) return;
    const entries = settled.map((value, index) =>
      value.status === "fulfilled"
        ? value.value
        : observation(NAMES[index], "unavailable", "Status request did not complete."));
    setItems(entries);
    setObservedAt(started); setClock(Date.now()); setDurations(elapsed);
    setChecked(new Date().toLocaleString());
    setBusy(false);
  }
  const current = observedAt !== null && clock >= observedAt && clock - observedAt <= 90_000;
  return (
    <section className="panel" aria-label="Integration health evidence">
      <h2>Build 068 — Integration health & safe recovery readiness</h2>
      <p>Manual, read-only status requests. Online means the service's status API
        responded; it does not prove every entity, MQTT message, camera stream or
        model operation works. HA and MQTT reasons are sanitized and operator-directed.
        These results are not a remote server repair. No restarts or database changes.</p>
      <button type="button" disabled={busy} onClick={() => void refresh()}>
        {busy ? "Checking local integrations…" : "Check integration health"}
      </button>
      {items && current ? (
        <>
          <p role="status">Checked from this client: {checked}. No changes made.</p>
          <ul aria-label="Live integration status">
            {items.map((item, index) => (
              <li key={item.name}>
                <strong>{item.name}: {item.state.replaceAll("_", " ")}</strong>
                {" "}{item.detail}{" "}{item.nextStep}
                <small> · Client status request: {durations[index] ?? "unknown"} ms (not network RTT)</small>
              </li>
            ))}
          </ul>
        </>
      ) : <p>{items ? "Infrastructure status expired; check integration health again." : busy ? "Status check in progress." : "No status requests made in this session."}</p>}
      <small>Build 434 · 90-second status snapshot. These are existing service readbacks, not LAN/WAN reachability, bandwidth, packet loss or a network scan.</small>
      <WindowsRuntimeEvidence285Panel />
      <MasterShellUptime303Panel />
      <MasterShellActivation304Panel />
      <MasterShellAcceptance305Panel />
      <MasterShellAcceptance306Panel />
      <MasterShellAcceptance307Panel />
      <MasterShellAcceptance308Panel />
      <MasterShellAcceptance309Panel />
      <MasterShellAcceptance310Panel />
      <MasterShellAcceptance311Panel />
      <MasterShellAcceptance312Panel />
      <MasterShellAcceptance313Panel />
      <MasterShellAcceptance314Panel />
      <MasterShellAcceptance315Panel />
      <MasterShellAcceptance316Panel />
      <MasterShellAcceptance317Panel />
      <MasterShellAcceptance318Panel />
      <MasterShellAcceptance319Panel />
      <MasterShellAcceptance320Panel />
      <MasterShellAcceptance321Panel />
      <MasterShellAcceptance322Panel />
      <MasterShellAcceptance323Panel />
      <MasterShellAcceptance324Panel />
      <MasterShellAcceptance325Panel />
      <MasterShellAcceptance326Panel />
      <MasterShellAcceptance327Panel />
      <MasterShellAcceptance328Panel />
      <MasterShellAcceptance329Panel />
      <WindowsLauncherEvidence286Panel ownerId={ownerId} />
      <WindowsOwnerAcceptance287Panel key={ownerId} ownerId={ownerId} />
      <details className="hub-historical-checks">
        <summary>Historical six-app QL-275 contract checklist (optional reference)</summary>
        <p>This fixed offline checklist records an older planning phase. It is not a current prerequisite or proof of today's connection state. Review authenticated Comms evidence in the connection panel below.</p>
        <SixAppReadinessPanel />
      </details>
      <details className="hub-historical-checks">
        <summary>Master Shell proposed reporting and integration gap assessment (owner review)</summary>
        <MasterShellReadinessPanel283 ownerId={ownerId} />
      </details>
      <IntegrationAcceptancePanel />
      <CommsHubConnectionPanel />
    </section>
  );
}
