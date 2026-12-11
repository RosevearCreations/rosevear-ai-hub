import { useEffect, useState, type FormEvent } from "react";
import { getCommission430, saveCommission430, type CommissionReport430, type HomeInventory369Report } from "./api";

type Device = HomeInventory369Report["identities"][number];
function Review430({ device, fresh }: { device: Device; fresh: boolean }) {
  const [record, setRecord] = useState<CommissionReport430 | null>(null);
  const [identity, setIdentity] = useState(false);
  const [room, setRoom] = useState(false);
  const [decision, setDecision] = useState<"reviewed" | "investigate">("reviewed");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  useEffect(() => {
    const controller = new AbortController();
    void getCommission430(device.id, controller.signal).then(next => {
      if (!controller.signal.aborted) setRecord(next);
    }).catch(() => { if (!controller.signal.aborted) setMessage("Review unavailable."); });
    return () => controller.abort();
  }, [device.id, device.revision]);
  async function save(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!record || busy || record.source_revision !== device.revision ||
      (decision === "reviewed" && (!fresh || !identity || !room || record.blockers.length))) return;
    setBusy(true); setMessage("");
    try {
      setRecord(await saveCommission430(device.id, {
        expected_revision: device.revision, expected_review_revision: record.review_revision,
        decision, observed_room: device.areaId, identity_reviewed: identity, room_reviewed: room,
        operation_not_authorized: true,
      }));
      setIdentity(false); setRoom(false); setMessage("Local review recorded; no provider changes.");
    } catch { setRecord(null); setMessage("Review rejected. Refresh inventory and reopen this device."); }
    finally { setBusy(false); }
  }
  const effective = fresh && record?.source_revision === device.revision && record.review_effective_for_snapshot;
  return <form className="workshop-form" onSubmit={e => void save(e)}>
    <p>Review: {effective ? "Owner reviewed for this captured snapshot" : "Review required or unavailable"}</p>
    <p>HA area ID: {device.areaId || "Unassigned"} · {device.presence.replaceAll("_", " ")} · {device.claim}</p>
    {record?.blockers.map(reason => <p key={reason}>{reason.replaceAll("_", " ")}</p>)}
    <label>Commissioning review decision<select value={decision} onChange={e => setDecision(e.target.value as typeof decision)}>
      <option value="reviewed">Reviewed source identity and room</option><option value="investigate">Investigate / withdraw review</option>
    </select></label>
    <label><input type="checkbox" checked={identity} onChange={e => setIdentity(e.target.checked)} /> I reviewed the exact device identity.</label>
    <label><input type="checkbox" checked={room} onChange={e => setRoom(e.target.checked)} /> I reviewed its assigned HA room.</label>
    <button type="submit" disabled={!record || busy || record.source_revision !== device.revision ||
      (decision === "reviewed" && (!fresh || !identity || !room || record.blockers.length > 0))}>Record commissioning review</button>
    <details><summary>Recent review decisions</summary><ul>{record?.history.map(item =>
      <li key={item.revision}>{item.decision} · {new Date(item.at).toLocaleString()}</li>)}</ul></details>
    {message && <p role="status">{message}</p>}
  </form>;
}

export function HouseholdCommission430({ report, sourceError }: { report: HomeInventory369Report; sourceError: boolean }) {
  const [clock, setClock] = useState(Date.now);
  const [room, setRoom] = useState("");
  const [selected, setSelected] = useState("");
  useEffect(() => { const timer = window.setInterval(() => setClock(Date.now()), 1000);
    return () => window.clearInterval(timer); }, []);
  const stamp = report.lastCapture?.capturedAt ?? "";
  const captured = Date.parse(stamp && !/(Z|[+-]\d{2}:\d{2})$/.test(stamp) ? stamp + "Z" : stamp);
  const fresh = !sourceError && Number.isFinite(captured) && clock >= captured && clock - captured <= 900000;
  const devices = report.identities.filter(item => item.source === "ha_device");
  const rooms = [...new Set(devices.map(item => item.areaId))].sort();
  const visible = devices.filter(item => item.areaId === room);
  const current = visible.find(item => String(item.id) === selected);
  return <section className="panel" aria-label="Household device commissioning dashboard">
    <h3>Household commissioning dashboard</h3>
    <p>{fresh ? "Recent captured HA inventory (not continuous)" : "Source unavailable or snapshot older than 15 minutes; recheck before review."}</p>
    <p>{devices.length} recorded HA device references · {devices.filter(d => d.presence === "unavailable").length} last reported unavailable · {devices.filter(d => !d.areaId).length} unassigned.</p>
    <p>Counts describe the saved bounded inventory, not live hardware. Room assignment and pairing remain in Home Assistant.</p>
    <label>HA source room<select value={room} onChange={e => { setRoom(e.target.value); setSelected(""); }}>
      <option value="">Unassigned</option>{rooms.filter(Boolean).map(id => <option key={id}>{id}</option>)}
    </select></label>
    <label>Device commissioning review<select value={selected} onChange={e => setSelected(e.target.value)}>
      <option value="">Choose a device</option>{visible.map(d => <option key={d.id} value={d.id}>{d.name} · {d.sourceId}</option>)}
    </select></label>
    {current && <Review430 key={current.id + ":" + current.revision} device={current} fresh={fresh} />}
    <small>Owner review never commissions physical hardware, grants control, changes a source room or sends a service call.</small>
  </section>;
}
