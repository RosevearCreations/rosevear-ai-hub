import { useEffect, useState } from "react";

import { getWorkshopGateway370, type AuthRole, type WorkshopGateway370Report } from "./api";

type FleetReport423 = WorkshopGateway370Report & {
  originalHost423?: { state: string; diskFreePercent: number | null;
    memoryUsedPercent: number | null; bootAtMs: number | null };
  printerHost423?: { disk_free_percent: number | null; memory_used_percent: number | null;
    boot_at_ms: number | null; print_spooler: string } | null;
  printerVersion423?: string;
};

type PrintDevice426 = WorkshopGateway370Report["devices"][number] & {
  print_job426?: { state: string; file_reference: string | null;
    elapsed_seconds: number | null; remaining_seconds: number | null } | null;
};

function duration426(seconds: number | null | undefined) {
  if (seconds == null) return "Unknown";
  return Math.floor(seconds / 3600) + "h " + Math.floor(seconds % 3600 / 60) + "m";
}

export function WorkshopGateway370({ role }: { role: AuthRole }) {
  const [report, setReport] = useState<FleetReport423 | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const [refreshVersion, setRefreshVersion] = useState(0);
  const [clock, setClock] = useState(Date.now);
  const [readAt, setReadAt] = useState(0);

  useEffect(() => {
    if (role !== "owner") {
      setReport(null);
      setError("");
      setBusy(false);
      return;
    }
    const controller = new AbortController();
    let timer: number | undefined;
    async function refresh() {
      if (controller.signal.aborted) return;
      if (document.hidden) {
        timer = window.setTimeout(refresh, 30000);
        return;
      }
      setBusy(true);
      try {
        const next = await getWorkshopGateway370(controller.signal);
        if (!controller.signal.aborted) {
          setReport(next);
          setError("");
          setClock(Date.now());
          setReadAt(Date.now());
        }
      } catch {
        if (!controller.signal.aborted) {
          setReport(null);
          setError("Printer PC gateway readback unavailable. Current observations are unknown.");
        }
      } finally {
        if (!controller.signal.aborted) {
          setBusy(false);
          timer = window.setTimeout(refresh, 30000);
        }
      }
    }
    const tick = window.setInterval(() => setClock(Date.now()), 1000);
    void refresh();
    return () => {
      controller.abort();
      window.clearTimeout(timer);
      window.clearInterval(tick);
    };
  }, [role, refreshVersion]);

  const receipt = report?.receipt;
  const fresh = report?.sourceIsLive === true && receipt != null &&
    Number.isFinite(receipt.expiresAtMs) && clock >= receipt.observedAtMs &&
    clock <= (receipt.expiresAtMs ?? 0) && clock - receipt.observedAtMs <= 90000;
  const printer = fresh ? report?.printerHost423 : null;
  const original = clock >= readAt && clock - readAt <= 90000 ? report?.originalHost423 : null;
  const devices = fresh ? report?.devices ?? [] : [];
  const print = devices.find(item => item.kind === "octoprint") as PrintDevice426 | undefined;
  const job = print?.print_job426;
  const active = job?.state === "printing" || job?.state === "paused";
  const displayState = report?.sourceIsLive && !fresh ? "HOLD_STALE_REPORT" : report?.state;
  const continuity = fresh ? report?.observationContinuity405 : "OBSERVATION_MISSING_OR_EXPIRED";

  if (role !== "owner") return null;
  return <section className="panel" id="workshop-gateway370"
    aria-label="Read-only printer PC workshop observations">
    <header className="device-registry-heading">
      <div>
        <p className="eyebrow">Build 405 · Printer PC observation monitoring</p>
        <h2>Workshop PC — ports and machines</h2>
        <p>Signed Windows serial/print queue inventory, optional local OctoPrint telemetry,
          and explicit equipment awaiting verification. No machinery controls.</p>
      </div>
      <button type="button" disabled={busy} onClick={() => setRefreshVersion(n => n + 1)}>
        {busy ? "Checking…" : "Refresh"}
      </button>
    </header>
    {error && <p role="alert" className="auth-error">{error}</p>}
    {!report ? <p role="status">No gateway data yet.</p> : <>
      <p role="status"><strong>{displayState?.replaceAll("_", " ")}</strong>
        {report.receipt ? " · Source " + report.receipt.collectorId
          + " · Last receipt " + new Date(report.receipt.receivedAt).toLocaleString()
          + " · " + Math.max(0, Math.floor((clock - report.receipt.observedAtMs) / 1000)) + "s old" : " · Collector not enrolled."}
      </p>
      <p>Observation continuity: {continuity?.replaceAll("_", " ") ?? "UNKNOWN"}.
        {fresh && report.observedGapSeconds405 != null ? " Interval between receipts: " + report.observedGapSeconds405 + "s." : ""}
        {" "}An observation gap is not measured PC or printer downtime. The prior signature admission is not reverified by this display.
        The visible owner view refreshes every 30 seconds; no machine is contacted by the browser.</p>
      <p>Windows port enumeration means the interface was listed, not that a device is
        physically verified, safe, printing, or available to another application.
        Laser, 3D printer, scanner, Cricut and cameras remain unverified unless an
        appropriate supported read-only source reports them.</p>
      <section aria-label="3D printer job monitor" className="panel">
        <h3>3D printer job monitor</h3>
        <p role="status">{job ? "Reported job state: " + job.state : "Job state unavailable or expired"}</p>
        {active && print?.progress_percent != null && <div>
          <label htmlFor="print-progress426">Reported print progress: {print.progress_percent}%</label>
          <progress id="print-progress426" max={100} value={print.progress_percent} />
        </div>}
        <p>Elapsed: {active ? duration426(job?.elapsed_seconds) : "Unknown"} ·
          Estimated remaining: {active ? duration426(job?.remaining_seconds) : "Unknown"}</p>
        <p>Nozzle: {print?.nozzle_c != null ? print.nozzle_c + "°C" : "Unknown"} ·
          Bed: {print?.bed_c != null ? print.bed_c + "°C" : "Unknown"}</p>
        {active && job?.file_reference && <p>Private file reference: {job.file_reference.slice(0, 12)}
          {" "}(same file can be printed again; not a unique print run).</p>}
        <small>Read-only periodic signed observations. Estimates are supplied by OctoPrint, not a completion guarantee.
          A missing or expired receipt is unknown, not idle. No printer commands are available.</small>
      </section>
      <h3>Two-computer resource diagnostics</h3>
      <p>Original Hub: {original?.state === "LOCAL_READ_ONLY"
        ? "local observation (not independently authenticated)" : "local status unavailable"}.
        Disk free {original?.diskFreePercent ?? "unknown"}{original?.diskFreePercent != null ? "%" : ""};
        memory used {original?.memoryUsedPercent ?? "unknown"}{original?.memoryUsedPercent != null ? "%" : ""}.</p>
      <p>Printer PC: {printer ? "admitted signed observation" : "diagnostics unavailable or expired"}.
        Disk free {printer?.disk_free_percent ?? "unknown"}{printer?.disk_free_percent != null ? "%" : ""};
        memory used {printer?.memory_used_percent ?? "unknown"}{printer?.memory_used_percent != null ? "%" : ""};
        print spooler {printer?.print_spooler ?? "unknown"}.
        Collector version {fresh ? report.printerVersion423 ?? "UNKNOWN" : "UNKNOWN"}.</p>
      <p>If diagnostics are unavailable, inspect the existing collector and private receipt channel;
        do not create another scheduled task. Low disk space requires owner review before cleanup.</p>
      <div className="dashboard-grid">
        <article className="panel"><h3>Serial ports</h3><p>{fresh ? devices.filter(x => x.kind === "serial").length : "Unknown"}</p></article>
        <article className="panel"><h3>Printer queues</h3><p>{fresh ? devices.filter(x => x.kind === "printer_queue").length : "Unknown"}</p></article>
        <article className="panel"><h3>Local print APIs</h3><p>{fresh ? devices.filter(x => x.kind === "octoprint").length : "Unknown"}</p></article>
        <article className="panel"><h3>Unverified equipment notes</h3><p>{fresh ? devices.filter(x => x.kind === "manual_note").length : "Unknown"}</p></article>
      </div>
      <div role="region" aria-label="Workshop equipment source list">
        {devices.length === 0 && <p>No current Windows printer-PC observations. Equipment availability is unknown.</p>}
        {devices.map(item => <article className="panel" key={item.kind + ":" + item.device_id}>
          <h3>{item.label}</h3>
          <p>{item.kind.replaceAll("_", " ")} · {item.device_id} ·
            {" " + item.presence.replaceAll("_", " ")} · Source {item.proof.replaceAll("_", " ")}
            {item.progress_percent != null ? " · Print " + item.progress_percent + "%" : ""}
            {item.nozzle_c != null ? " · Nozzle " + item.nozzle_c + "°C" : ""}
            {item.bed_c != null ? " · Bed " + item.bed_c + "°C" : ""}</p>
        </article>)}
      </div>
    </>}
  </section>;
}
