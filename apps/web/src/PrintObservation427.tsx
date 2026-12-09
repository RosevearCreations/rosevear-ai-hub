import { useEffect, useState } from "react";

import { getWorkshopGateway370, type WorkshopGateway370Report } from "./api";

type PrintDevice = WorkshopGateway370Report["devices"][number] & {
  print_job426?: { state: string; elapsed_seconds: number | null; remaining_seconds: number | null };
};

/** Mounted only during explicit owner workshop-pair playback. No camera or printer commands. */
export function PrintObservation427() {
  const [report, setReport] = useState<WorkshopGateway370Report | null>(null);
  const [clock, setClock] = useState(Date.now);
  useEffect(() => {
    const controller = new AbortController();
    let timer: number | undefined;
    async function read() {
      if (controller.signal.aborted || document.hidden) return;
      try {
        const next = await getWorkshopGateway370(controller.signal);
        if (!controller.signal.aborted) { setReport(next); setClock(Date.now()); }
      } catch {
        if (!controller.signal.aborted) setReport(null);
      } finally {
        if (!controller.signal.aborted) timer = window.setTimeout(read, 30000);
      }
    }
    void read();
    const tick = window.setInterval(() => setClock(Date.now()), 1000);
    return () => { controller.abort(); window.clearInterval(tick); window.clearTimeout(timer); };
  }, []);
  const receipt = report?.receipt;
  const fresh = report?.sourceIsLive === true && receipt != null &&
    Number.isFinite(receipt.expiresAtMs) && clock >= receipt.observedAtMs &&
    clock <= (receipt.expiresAtMs ?? 0) && clock - receipt.observedAtMs <= 90000;
  const print = fresh ? report?.devices.find(d => d.kind === "octoprint") as PrintDevice | undefined : undefined;
  const job = print?.print_job426;
  const active = job?.state === "printing" || job?.state === "paused";
  return <section aria-label="Signed print observation">
    <h4>Printer receipt alongside video</h4>
    <p>{job ? "Reported print state: " + job.state : "Printer receipt unavailable or expired"}</p>
    {active && print?.progress_percent != null && <p>Reported progress: {print.progress_percent}%</p>}
    {print?.nozzle_c != null && <p>Nozzle: {print.nozzle_c}°C</p>}
    {print?.bed_c != null && <p>Bed: {print.bed_c}°C</p>}
    {active && job?.remaining_seconds != null && <p>Estimated remaining: {Math.ceil(job.remaining_seconds / 60)} minutes</p>}
    <small>Periodic signed job data and the selected camera views are independent; no physical identity,
      synchronization, print success or safety is certified. No recording or machine commands.</small>
  </section>;
}
