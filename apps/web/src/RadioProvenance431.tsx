import { useEffect, useState } from "react";
import type { HomeAssistantBrowserResponse, MQTTStatus, MQTTTopicExplorer } from "./api";
import { radioProvenance431 } from "./radioProvenanceModel431";
export function RadioProvenance431({ ha, status, explorer, observedAt }: {
  ha: HomeAssistantBrowserResponse | null; status: MQTTStatus;
  explorer: MQTTTopicExplorer | null; observedAt: number;
}) {
  const [now, setNow] = useState(Date.now);
  useEffect(() => { const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer); }, []);
  const view = radioProvenance431(ha, status, explorer, observedAt, now);
  return <section className="panel" aria-label="Radio bridge provenance">
    <h2>Radio bridge provenance</h2>
    <p>Broker: {view.broker}. {view.bridge}.</p>
    <p>Read-only snapshot; refresh MQTT to recheck. Registry platform labels are not proof of a physical radio, coordinator, controller or device connection.</p>
    <div className="dashboard-grid">{view.families.map(row => <article className="panel" key={row.name}>
      <h3>{row.name}</h3><p>{row.evidence}</p>
      {view.fresh && view.haAvailable && <p>{row.entities} matching entity references · {row.devices} distinct linked device IDs · {row.unavailable} unavailable/unknown states</p>}
      <p>{row.guidance}</p>
    </article>)}</div>
    <small>No network scan, new subscriptions, pairing, raw payload display or radio commands. A missing platform is not evidence of absent hardware.</small>
  </section>;
}
