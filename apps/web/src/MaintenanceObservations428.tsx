import { useEffect, useRef, useState, type FormEvent } from "react";
import { getMaintenanceObservations428, saveMaintenanceObservations428,
  type MaintenanceObservation428, type MaintenanceObservationReport428,
  type WorkshopMaintenancePlan } from "./api";

type Part = MaintenanceObservation428["consumables"][number];
type Draft = { unit: Part["unit"]; remaining: string; reorder: string };

export function MaintenanceObservations428({ equipmentId, plan, disabled }: {
  equipmentId: number; plan: WorkshopMaintenancePlan; disabled: boolean;
}) {
  const [report, setReport] = useState<MaintenanceObservationReport428 | null>(null);
  const [minutes, setMinutes] = useState("");
  const [threshold, setThreshold] = useState("");
  const [parts, setParts] = useState<Map<string, Draft>>(() => new Map());
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const controller = useRef<AbortController | null>(null);
  function apply(next: MaintenanceObservationReport428) {
    setReport(next);
    setMinutes(next.snapshot?.minutes_since_service?.toString() ?? "");
    setThreshold(next.snapshot?.service_at_minutes?.toString() ?? "");
    setParts(new Map((next.snapshot?.consumables ?? []).map(p =>
      [p.reference, { unit: p.unit, remaining: String(p.remaining), reorder: String(p.reorder_at) }])));
  }
  useEffect(() => {
    const c = new AbortController();
    controller.current = c;
    void getMaintenanceObservations428(equipmentId, c.signal).then(next => {
      if (!c.signal.aborted) apply(next);
    }).catch(() => { if (!c.signal.aborted) setMessage("Manual observation unavailable."); });
    return () => c.abort();
  }, [equipmentId]);
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const signal = controller.current?.signal;
    if (!signal || signal.aborted || disabled || busy || !report) return;
    const entries = plan.parts_refs.flatMap(reference => {
      const p = parts.get(reference);
      return p && (p.remaining !== "" || p.reorder !== "") ? [{ reference, ...p }] : [];
    });
    if ((minutes === "") !== (threshold === "") || entries.some(p => p.remaining === "" || p.reorder === "")) {
      setMessage("Complete both values for each recorded observation."); return;
    }
    setBusy(true); setMessage("");
    try {
      const next = await saveMaintenanceObservations428(equipmentId, {
        expected_revision: plan.revision,
        minutes_since_service: minutes === "" ? null : Number(minutes),
        service_at_minutes: threshold === "" ? null : Number(threshold),
        consumables: entries.map(p => ({ reference: p.reference, unit: p.unit,
          remaining: Number(p.remaining), reorder_at: Number(p.reorder) })),
      }, signal);
      if (!signal.aborted) { apply(next); setMessage("Manual observation saved; stock and safety status unchanged."); }
    } catch { if (!signal.aborted) setMessage("Observation rejected. Review values and refresh the plan."); }
    finally { if (!signal.aborted) setBusy(false); }
  }
  function change(reference: string, patch: Partial<Draft>) {
    setParts(old => new Map(old).set(reference, { ...(old.get(reference) ?? { unit: "piece", remaining: "", reorder: "" }), ...patch }));
  }
  return <section className="panel" aria-label="Usage and consumable observations">
    <h4>Manual usage &amp; consumable alerts</h4>
    <p>Only operator observations, not measured machine hours or business inventory.
      Refresh observations after service or plan changes. Snapshots expire after seven days.
      Replacing a snapshot does not clear a safety hold.</p>
    <p>Observation: {report?.state.replaceAll("_", " ") ?? "loading"}</p>
    {report?.observed_at && <p>Last recorded: {new Date(report.observed_at).toLocaleString()}</p>}
    {report && <ul>{report.alerts.map(a => <li key={a.id}>{a.kind.replaceAll("_", " ")}
      {a.reference ? " · " + a.reference : ""}</li>)}</ul>}
    <form onSubmit={e => void submit(e)} className="workshop-form">
      <label>Manually recorded minutes since last service
        <input type="number" min={0} max={10000000} step={1} value={minutes} onChange={e => setMinutes(e.target.value)} />
      </label>
      <label>Owner service threshold (minutes)
        <input type="number" min={1} max={10000000} step={1} value={threshold} onChange={e => setThreshold(e.target.value)} />
      </label>
      {plan.parts_refs.map(reference => <fieldset key={reference}><legend>{reference}</legend>
        <label>Unit<select value={parts.get(reference)?.unit ?? "piece"}
          onChange={e => change(reference, { unit: e.target.value as Part["unit"] })}>
          {(["piece", "g", "ml", "m"] as const).map(u => <option key={u}>{u}</option>)}
        </select></label>
        <label>Observed remaining<input type="number" min={0} max={10000000} step={1}
          value={parts.get(reference)?.remaining ?? ""} onChange={e => change(reference, { remaining: e.target.value })} /></label>
        <label>Low-stock threshold<input type="number" min={0} max={10000000} step={1}
          value={parts.get(reference)?.reorder ?? ""} onChange={e => change(reference, { reorder: e.target.value })} /></label>
      </fieldset>)}
      <button type="submit" disabled={disabled || busy || !report}>Record manual snapshot</button>
    </form>
    {message && <p role="status">{message}</p>}
  </section>;
}
