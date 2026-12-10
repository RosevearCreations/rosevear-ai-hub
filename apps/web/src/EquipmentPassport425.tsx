import { useEffect, useRef, useState, type FormEvent } from "react";
import { getEquipmentPassport425, saveEquipmentPassport425,
  type EquipmentPassportInput425, type EquipmentPassportReport425,
  type WorkshopEnrollment371Report } from "./api";

type Mapping = EquipmentPassportInput425["mapping"];
function PassportEditor({ id, report, disabled }: {
  id: number; report: WorkshopEnrollment371Report; disabled: boolean;
}) {
  const [saved, setSaved] = useState<EquipmentPassportReport425 | null>(null);
  const [mapping, setMapping] = useState<Mapping>("none");
  const [interfaceId, setInterfaceId] = useState("");
  const [address, setAddress] = useState("");
  const [manual, setManual] = useState("");
  const [confirmed, setConfirmed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const ref = useRef<AbortController | null>(null);
  function apply(next: EquipmentPassportReport425) {
    setSaved(next); setMapping(next.snapshot?.mapping ?? "none");
    setInterfaceId(next.snapshot?.interface_id ?? "");
    setAddress(next.snapshot?.network_address ?? "");
    setManual(next.snapshot?.manual_reference ?? "");
    setConfirmed(false);
  }
  useEffect(() => {
    const c = new AbortController(); ref.current = c;
    void getEquipmentPassport425(id, c.signal).then(next => {
      if (!c.signal.aborted) apply(next);
    }).catch(() => { if (!c.signal.aborted) setMessage("Passport unavailable."); });
    return () => c.abort();
  }, [id]);
  const usb = mapping === "usb_interface" || mapping === "camera_interface";
  const candidates = (report.identityReview?.interfaces ?? []).filter(row =>
    report.sourceFresh && row.kind === mapping && row.state === "REPEATED_ENUMERATION");
  async function save(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const signal = ref.current?.signal;
    if (!signal || signal.aborted || !saved || !confirmed || busy || (disabled && mapping !== "none")) return;
    setBusy(true); setMessage("");
    try {
      const next = await saveEquipmentPassport425(id, { expected_revision: saved.revision,
        mapping, interface_id: usb ? interfaceId : null, network_address: mapping === "network_manual" ? address : null,
        manual_reference: manual, owner_confirmed: true }, signal);
      if (!signal.aborted) { apply(next); setMessage("Owner-reviewed reference recorded; no device control."); }
    } catch { if (!signal.aborted) { setSaved(null); setMessage("Mapping rejected or changed. Recheck the registry and reopen this passport."); } }
    finally { if (!signal.aborted) setBusy(false); }
  }
  return <form className="workshop-form" onSubmit={e => void save(e)}>
    <p>Last checked passport state: {saved?.state.replaceAll("_", " ") ?? "Unavailable"}. This is not live connectivity.</p>
    <label>Primary asset mapping<select value={mapping} onChange={e => {
      setMapping(e.target.value as Mapping); setInterfaceId(""); setAddress(""); setConfirmed(false);
    }}>
      <option value="none">No primary assignment / remove</option>
      <option value="usb_interface">Windows USB interface</option>
      <option value="camera_interface">Windows camera interface</option>
      <option value="network_manual">Manual private network reference</option>
    </select></label>
    {usb && <label>Stable reported interface<select required value={interfaceId} onChange={e => {
      setInterfaceId(e.target.value); setConfirmed(false);
    }}>
      <option value="">Select a repeated registry observation</option>
      {candidates.map(row => <option key={row.interfaceId} value={row.interfaceId}>{row.label} · {row.interfaceId}</option>)}
    </select></label>}
    {mapping === "network_manual" && <label>Private IPv4 address (not probed)
      <input required maxLength={15} value={address} onChange={e => { setAddress(e.target.value); setConfirmed(false); }} />
    </label>}
    <label>Manual / document reference (filename or label)
      <input maxLength={120} value={manual} onChange={e => { setManual(e.target.value); setConfirmed(false); }} />
    </label>
    <label><input type="checkbox" checked={confirmed} onChange={e => setConfirmed(e.target.checked)} />
      I reviewed the equipment and the reference; this is not physical verification or permission to operate.</label>
    <button type="submit" disabled={!saved || busy || !confirmed || (disabled && mapping !== "none") ||
      (usb && !candidates.some(row => row.interfaceId === interfaceId))}>Save owner-reviewed passport</button>
    <h4>Recent passport history (up to ten)</h4>
    <ul>{saved?.history.map(event => <li key={event.revision}>{event.mapping.replaceAll("_", " ")} · {new Date(event.recorded_at).toLocaleString()} · revision {event.revision}</li>)}</ul>
    {message && <p role="status">{message}</p>}
  </form>;
}
export function EquipmentPassport425({ report }: { report: WorkshopEnrollment371Report }) {
  const [selected, setSelected] = useState("");
  const equipment = report.identityReview?.registeredEquipment ?? [];
  const item = equipment.find(eq => String(eq.equipmentId) === selected);
  return <section className="panel" aria-label="Workshop equipment passports">
    <h3>Equipment passport &amp; asset mapping</h3>
    <p>Use the existing registered equipment. One reviewed primary mapping per machine; USB mappings require two stable observations at save.
      A manual network reference is never scanned. Neither mapping certifies physical identity or safe operation.</p>
    <label>Registered equipment<select value={selected} onChange={e => setSelected(e.target.value)}>
      <option value="">Choose a machine</option>
      {equipment.map(eq => <option key={eq.equipmentId} value={eq.equipmentId}>{eq.name}{eq.disabled ? " (disabled)" : ""}</option>)}
    </select></label>
    {item && <PassportEditor key={item.equipmentId} id={item.equipmentId} report={report} disabled={item.disabled} />}
  </section>;
}
