import { useEffect, useState } from "react";
import type { HomeAssistantBrowserResponse } from "./api";
import { environmentReadings434 } from "./environmentMonitorModel434";

export function EnvironmentalMonitor434({ browser, observedAt }: {
  browser: HomeAssistantBrowserResponse | null; observedAt: number | null;
}) {
  const [clock, setClock] = useState(Date.now);
  const [group, setGroup] = useState("all");
  useEffect(() => {
    const timer = window.setInterval(() => setClock(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, []);
  const now = Math.max(clock, Date.now());
  const view = environmentReadings434(browser?.entities ?? [], observedAt, now);
  const visible = view.rows.filter(row => group === "all" || row.group === group);
  return <section className="panel" aria-label="Environmental utility and network monitoring">
    <h2>Environmental, utility &amp; network monitoring</h2>
    <p>{browser && view.recent ? "Recent Home Assistant read; source updates must be within 15 minutes." : "Read unavailable or expired. Refresh the Devices page."}</p>
    <p>Source-reported sensors only, not continuous measurements, safety certification, interval usage or estimated bills. No aggregation across meters or unit conversion.</p>
    <label>Monitoring category<select value={group} onChange={e => setGroup(e.target.value)}>
      <option value="all">All supported sensors</option><option value="environment">Environment</option>
      <option value="utility">Utilities</option><option value="network">Network and connectivity</option>
    </select></label>
    <p>{visible.length} displayed of {view.total} supported source rows (maximum 200).</p>
    {visible.length ? <table><thead><tr><th>Sensor / room</th><th>Reading</th><th>Evidence</th></tr></thead>
      <tbody>{visible.map((row, index) => <tr key={row.id + ":" + index}>
        <th scope="row">{row.name}<small> · {row.area} · {row.kind.replaceAll("_", " ")}</small></th>
        <td>{row.value === null ? "Unknown" : String(row.value) + (row.unit ? " " + row.unit : "")}</td>
        <td>{row.reason} · {row.meaning}{row.updated !== null ? " · Source update " + new Date(row.updated).toLocaleString() : ""}</td>
      </tr>)}</tbody></table> : <p>No supported sensor references in this read; actual equipment availability is unknown.</p>}
    <small>For existing Hub service connection checks, use System → Integration health. Network sensor states are not independent connectivity verification. No automatic probes or controls.</small>
  </section>;
}
