import { useEffect, useRef, useState } from "react";
import { actIncident441, getIncidentBoard441, scanIncidents441, type IncidentBoard441 } from "./api";

const procedures: Record<string, string> = {
  "ai-data-platform": "Inspect exact release and source-owned telemetry; reconcile the correlation reference in AI Data Platform.",
  "rosevear-ai-hub": "Inspect Windows service, release and backup evidence. Use the existing supervised recovery console; do not restart from this screen.",
  "rosevear-comms-hub": "Inspect authenticated outbox, delivery receipts and operator acknowledgement in Comms Hub; avoid resending uncertain messages.",
};

export function IncidentWorkbench441() {
  const [board, setBoard] = useState<IncidentBoard441 | null>(null);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [handoff, setHandoff] = useState("");
  const active = useRef<AbortController | null>(null);
  async function invoke(fn: (signal: AbortSignal) => Promise<IncidentBoard441>) {
    active.current?.abort();
    const c = new AbortController(); active.current = c;
    setBusy(true); setNotice(""); setHandoff("");
    try {
      const result = await fn(c.signal);
      if (!c.signal.aborted) setBoard(result);
    } catch {
      if (!c.signal.aborted) { setBoard(null); setNotice("Incident read or revision failed. Refresh before retrying."); }
    } finally { if (!c.signal.aborted) setBusy(false); }
  }
  useEffect(() => { void invoke(getIncidentBoard441); return () => active.current?.abort(); }, []);
  return <section className="panel" aria-label="Cross-master incident workbench">
    <h2>Cross-Master incident, notification &amp; recovery workbench</h2>
    <p>Review signed aggregate source observations. Missing evidence is UNKNOWN, not an outage. A scan records actual degraded or unhealthy source claims, once per open episode, and creates a generic local inbox alert.</p>
    <button type="button" disabled={busy} onClick={() => void invoke(getIncidentBoard441)}>Refresh incident evidence</button>
    <button type="button" disabled={busy} onClick={() => void invoke(scanIncidents441)}>Scan and record source incidents</button>
    {notice && <p role="alert">{notice}</p>}
    {board?.masters.map(row => <article className="panel" key={row.app_id}>
      <h3>{row.app_id}</h3>
      <p>Signed source state: {row.source_state} {row.source_observed_ms === null ? "" : new Date(row.source_observed_ms).toLocaleString()}</p>
      <p>{procedures[row.app_id]}</p>
      {row.incident ? <>
        <p>Local correlation: <code>{row.incident.correlation_id}</code></p>
        <p>Review state: {row.incident.status === "source_recovered" ? "Newer healthy signed source recorded; cross-master closure unverified" : row.incident.status}</p>
        <button type="button" disabled={busy || row.incident.status !== "open"} onClick={() => void invoke(signal => actIncident441(row.app_id, row.incident!.revision, "acknowledge", signal))}>Acknowledge incident</button>
        <button type="button" disabled={busy || row.incident.status !== "acknowledged" || row.source_state !== "HEALTHY"} onClick={() => void invoke(signal => actIncident441(row.app_id, row.incident!.revision, "verify_source_recovery", signal))}>Verify newer source recovery</button>
        <button type="button" disabled={busy} onClick={() => setHandoff("Incident reference: " + row.incident!.correlation_id + "\nSource: " + row.app_id + "\nReview state: " + row.incident!.status + "\nRequest source-owned correlation and operator review; no delivery or closure verified.")}>Prepare manual Master handoff</button>
      </> : <p>No recorded incident; this does not prove service health.</p>}
    </article>)}
    {handoff && <label>Manual handoff draft — copy into the appropriate Master using its own login<textarea readOnly rows={5} value={handoff} /></label>}
    <p>AI Data Platform correlation acknowledgement, Comms Hub delivery and independent cross-master closure: not verified. Local recovery evidence is not physical recovery or transport certification. No automated sends or restarts.</p>
  </section>;
}
