import { useEffect, useRef, useState } from "react";
import { getAcceptance444, type Acceptance444 } from "./api";

export const ownerSteps444 = [
  ["Installed version and database", "Open System > Release acceptance and installed adoption. Compare the loaded API/UI source and database revision against independently GREEN main. If different, request a supervised current-data migration plan; never restore an old database over new records."],
  ["Independent backup", "Open Backup recovery. Create or reuse a fresh verified encrypted backup and restore only to an isolated scratch destination on a separate trusted computer or medium. Retain archive and passphrase separately; record integrity, date and recovery time without sharing secrets."],
  ["Safe Windows restart and both computers", "Only during an agreed idle window, review Boot Recovery and scheduled-task evidence, then arrange a supervised restart if still required. From the second trusted device check private HTTPS before sign-in and the existing HA, MQTT, Ollama and camera services. Do not restart workshop equipment."],
  ["Owner experience and accessibility", "Use the normal private Hub on desktop and phone; verify sign-in, keyboard navigation, focus, voice consent, one cited manual answer and read-only camera/printer views. Record a failure by version and step. Never start a machine from an AI answer."],
  ["Controlled payment or messaging approval, only if requested", "Use the business application's isolated test mode and a consenting test recipient. Review sender/tenant and test-mode confirmation. Do not create keys again, enter live card details or send actual customer messages. If technical prerequisites are missing, leave with engineering."],
] as const;

export const engineering444 = [
  ["Three-Master operational integration — Build 422", "AI Data Platform and Comms Hub must establish scoped identities, durable committed acknowledgements and independent readback. A signed snapshot is not live delivery."],
  ["Release security", "Resolve remaining development-tool advisories, independently check Windows and Rust dependencies, runtime exposure and resource performance; verify protected exact-main CI."],
  ["iCamp and Yard Workers", "Reconcile existing imports without duplicating images, publish verified map bindings, import through native isolated adapters and run the complete guest/customer and crew browser journeys."],
  ["Rosie Dazzlers and Devil n Dove", "Reconcile reviewed media and original records, prepare isolated staff/customer workspaces and verify artist, detailer and sandbox financial workflows."],
] as const;

export const journeys444 = [
  ["AI Data Platform", "Open the application registry and compare actual versions, signed evidence and unresolved incidents. Assign or edit the source-owned task with an expected result and evidence reference. Do not mark unknown connections green."],
  ["Rosevear Comms Hub", "Open authorized test outbox; inspect consent and message version, submit only an approved controlled test, inspect provider receipt and distinct delivery/reply, acknowledge the case and retry only through its existing idempotent policy."],
  ["Rosevear AI Hub", "Open System for installed version, backups and health; use the incident workbench to refresh, scan signed observations, acknowledge an actual incident and verify a newer healthy sample. Do not claim remote closure."],
  ["iCamp", "In the isolated campground staff workspace select dates, guest and rig dimensions, check site fit, availability and quote, record test deposit, confirm reservation, inspect guest view and test a cancellation."],
  ["Yard Workers", "In the isolated company select today's assigned mowing visit, review property boundaries and safety, record arrival, before/after evidence, time and materials, submit completion, inspect customer sign-off and invoice."],
  ["Rosie Dazzlers", "In isolated Detailer Today select assigned vehicle, confirm access and safety, capture before/after, complete package checklist, obtain approval for extras, confirm handover, test balance and tip without real payment."],
  ["Devil n Dove", "In private workshop create an art project or soap batch with material identity, quantity, cost and photos; record yield, inspection, draft stock and price, then review before any publication or test sale."],
] as const;

export function AcceptanceWorkbench444() {
  const [snapshot, setSnapshot] = useState<Acceptance444 | null>(null);
  const [status, setStatus] = useState("");
  const [busy, setBusy] = useState(false);
  const active = useRef<AbortController | null>(null);
  useEffect(() => () => active.current?.abort(), []);
  async function refresh() {
    active.current?.abort();
    const c = new AbortController();
    active.current = c;
    setBusy(true); setStatus(""); setSnapshot(null);
    try {
      const value = await getAcceptance444(c.signal);
      if (!c.signal.aborted) setSnapshot(value);
    } catch {
      if (!c.signal.aborted) setStatus("Readback unavailable. Acceptance remains unverified.");
    } finally {
      if (!c.signal.aborted) setBusy(false);
    }
  }
  return <section className="panel" aria-labelledby="acceptance444-title">
    <h2 id="acceptance444-title">Outstanding owner actions &amp; completion audit</h2>
    <p>Start here. Source release, local observations, independent operational acceptance and customer journeys are separate. The list below is a review guide, not a declaration that every item is still missing on your computer.</p>
    <button type="button" disabled={busy} onClick={() => void refresh()}>{busy ? "Reading evidence…" : "Refresh acceptance evidence"}</button>
    {status && <p role="alert">{status}</p>}
    {snapshot && <div role="status">
      <p>Readback {new Date(snapshot.sampled_at_utc).toLocaleString()}</p>
      <p>Loaded API marker: <code>{snapshot.loaded_package_sha ?? "UNKNOWN"}</code> — local marker only, not independently verified main.</p>
      <p>Backup archive filenames: {snapshot.backup.archive_count ?? "unknown"}; evidence filenames: {snapshot.backup.evidence_file_count ?? "unknown"}. Integrity and off-machine restore not verified here.</p>
      <p>Accepted signed snapshots: {snapshot.signed_snapshot_count} / {snapshot.expected_source_count}. This counts source observations only, not operational completion.</p>
      <p>Live connections independently verified by this workbench: {snapshot.independently_verified_live_connections} / {snapshot.expected_source_count}. Actual connections remain unverified here.</p>
      <ul>{snapshot.apps.map(app => <li key={app.app_id}>{app.app_id}: {app.signed_snapshot_accepted ? "signed snapshot accepted" : "no accepted signed snapshot"}; {app.source_state}; live integration not verified here.</li>)}</ul>
    </div>}
    <h3>Owner review — check current evidence before repeating</h3>
    <ol>{ownerSteps444.map(([title, body]) => <li key={title}><strong>{title}.</strong> {body}</li>)}</ol>
    <details><summary>Engineering responsibility ({engineering444.length} workstreams)</summary>
      <ul>{engineering444.map(([title, body]) => <li key={title}><strong>{title}.</strong> {body}</li>)}</ul>
    </details>
    <details><summary>Previously owner-attested or superseded — do not repeat routinely</summary>
      <ul><li>Original owner MFA and two-computer enrollment were previously owner-attested; not freshly certified by this panel. Revisit only with a specific discrepancy.</li><li>Historical original-database restore is not a current validation step; verify a fresh isolated restore instead.</li><li>Do not re-upload already reconciled sample data or repeat a completed validation just because an older screen remains visible.</li></ul>
    </details>
    <details><summary>Operator handbook — seven application practice journeys</summary>
      <p>Use existing authorized roles and isolated demo data. If an action or menu is unavailable, record the gap; do not substitute a live customer, payment or machine action.</p>
      <ol>{journeys444.map(([title, body]) => <li key={title}><strong>{title}.</strong> {body}</li>)}</ol>
    </details>
    <p>Record results in the existing source-owned tracker with the current release, scenario, expected and actual outcome, and redacted evidence. No checkmark here can certify an independent receipt. Historical validation screens remain available as reference; existing controls and permissions are unchanged.</p>
    <p><a href="https://github.com/RosevearCreations/rosevear-ai-hub/issues/947" target="_blank" rel="noreferrer">Hub completion roadmap</a> · <a href="https://github.com/RosevearCreations/ai-data-platform/issues/1119" target="_blank" rel="noreferrer">Seven-application coordination tracker</a></p>
  </section>;
}
