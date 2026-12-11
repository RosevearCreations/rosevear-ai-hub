import { useEffect, useState } from "react";
import type { CameraDashboard, CameraRecord, Go2RTCStatus } from "./api";
import { assessPrivatePlayback, cameraDashboardCurrent432 } from "./cameraPlaybackReview";
export function CameraFleet432({ cameras, dashboard, transport }: {
  cameras: CameraRecord[]; dashboard: CameraDashboard | null; transport: Go2RTCStatus | null;
}) {
  const [now, setNow] = useState(Date.now);
  useEffect(() => { const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer); }, []);
  const fresh = cameraDashboardCurrent432(dashboard, now);
  const safe = fresh && dashboard?.transport_online === true ? transport : null;
  const rows = cameras.map(camera => {
    const matches = dashboard?.cameras.filter(row => row.camera_id === camera.id) ?? [];
    const health = fresh && matches.length === 1 ? matches[0] : undefined;
    const review = assessPrivatePlayback(camera, health, safe, window.location.hostname,
      dashboard?.stale_after_seconds ?? 300, now);
    return { id: camera.id, name: camera.display_name,
      state: !camera.enabled || !camera.stream?.enabled ? "Disabled or not configured" :
        !fresh || !health ? "Health evidence unavailable" : review.ready ? "Eligible for private preview" : "Review required",
      reason: review.reason };
  });
  return <section className="panel" aria-label="Camera fleet health and private access">
    <h2>Fleet health &amp; private access</h2>
    <p>{cameras.length} registered references · {rows.filter(row => row.state === "Eligible for private preview").length} eligible for private preview · {rows.filter(row => row.state === "Review required" || row.state === "Health evidence unavailable").length} require review.</p>
    <p>{fresh ? "Recent dashboard read" : "Dashboard read unavailable or expired"} · {safe?.online && safe.local_api_only && safe.local_rtsp_only ? "Private transport reported available" : "Private transport not verified"}.</p>
    <p>Eligibility is not moving-video confirmation. Use Refresh or authorized Run health checks; no streams open from this summary.</p>
    <table><thead><tr><th>Camera</th><th>Access readiness</th><th>Diagnostic</th></tr></thead>
      <tbody>{rows.map(row => <tr key={row.id}><th scope="row">{row.name}</th><td>{row.state}</td><td>{row.reason}</td></tr>)}</tbody></table>
  </section>;
}
