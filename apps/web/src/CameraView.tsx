import { useEffect, useMemo, useRef, useState } from "react";

import { FrigatePanel } from "./FrigatePanel";
import { CameraReliability375 } from "./CameraReliability375";
import { CameraCompatibilityWorkbench } from "./CameraCompatibilityWorkbench";
import { ServerCameraInventory } from "./ServerCameraInventory";
import { CameraBulkRestorePanel } from "./CameraBulkRestorePanel";
import { CameraPlaybackWorkbench } from "./CameraPlaybackWorkbench";
import { CameraWallV2 } from "./CameraWallV2";
import { CameraFleet432 } from "./CameraFleet432";
import { cameraDashboardCurrent432 } from "./cameraPlaybackReview";

import {
  configureCameraStream,
  deleteCameraStream,
  previewCameraDiscovery,
  acceptCameraDiscovery,
  type CameraPreviewResult,
  getCameraDashboard,
  getCameras,
  getGo2RTCStatus,
  probeCameraStream,
  reconcileGo2RTC,
  refreshCameraHealth,
  updateCamera,
  type AuthUser,
  type CameraDashboard,
  type CameraRecord,
  type Go2RTCStatus,
} from "./api";

type LoadState =
  | { kind: "loading" }
  | { kind: "ready"; cameras: CameraRecord[] }
  | { kind: "error"; message: string };

function healthLabel(value: string): string {
  const labels: Record<string, string> = {
    healthy: "Healthy",
    stale: "Stale",
    untested: "Not tested",
    unconfigured: "Not configured",
    disabled: "Disabled",
    unavailable: "Transport unavailable",
    failed: "Failed",
    no_producer: "No active producer",
  };
  return labels[value] ?? value.replaceAll("_", " ");
}

export function CameraView({ currentUser }: { currentUser: AuthUser }) {
  const [state, setState] = useState<LoadState>({ kind: "loading" });
  const [transport, setTransport] = useState<Go2RTCStatus | null>(null);
  const [dashboard, setDashboard] = useState<CameraDashboard | null>(null);
  const [sourceUrls, setSourceUrls] = useState<Record<number, string>>({});
  const [cameraMode, setCameraMode] = useState<"wall" | "acceptance">("wall");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [preview, setPreview] = useState<CameraPreviewResult | null>(null);
  const [selected, setSelected] = useState<string[]>([]);
  const requestGeneration = useRef(0);
  const [clock432, setClock432] = useState(Date.now);
  const currentDashboard = cameraDashboardCurrent432(dashboard, clock432) ? dashboard : null;
  const privateTransport = currentDashboard?.transport_online === true ? transport : null;
  const canAdminister =
    currentUser.role === "owner" || currentUser.role === "administrator";

  async function refresh(signal?: AbortSignal) {
    const generation = ++requestGeneration.current;
    try {
      const [cameras, go2rtc, cameraDashboard] = await Promise.allSettled([
        getCameras(signal),
        getGo2RTCStatus(signal),
        getCameraDashboard(signal),
      ]);
      if (signal?.aborted || generation !== requestGeneration.current) return;
      if (cameras.status === "rejected") throw cameras.reason;
      setState({ kind: "ready", cameras: cameras.value });
      setTransport(go2rtc.status === "fulfilled" ? go2rtc.value : null);
      setDashboard(cameraDashboard.status === "fulfilled" ? cameraDashboard.value : null);
    } catch (caught: unknown) {
      if (signal?.aborted || generation !== requestGeneration.current ||
          (caught instanceof DOMException && caught.name === "AbortError")) return;
      setDashboard(null);
      setTransport(null);
      setState({
        kind: "error",
        message: "Unable to load camera dashboard. Check sign-in and private service availability.",
      });
    }
  }

  useEffect(() => {
    const controller = new AbortController();
    setState({ kind: "loading" });
    setDashboard(null);
    setTransport(null);
    setSourceUrls({});
    void refresh(controller.signal);
    return () => { controller.abort(); requestGeneration.current++; };
  }, [currentUser.id]);

  useEffect(() => {
    const controller = new AbortController();
    const timer = window.setInterval(() => {
      if (!document.hidden) void refresh(controller.signal);
    }, 30_000);
    const tick = window.setInterval(() => setClock432(Date.now()), 1000);
    return () => { controller.abort(); requestGeneration.current++; window.clearInterval(timer); window.clearInterval(tick); };
  }, [currentUser.id]);

  async function run(action: () => Promise<void>) {
    setBusy(true);
    setMessage("");
    try {
      await action();
    } catch {
      setMessage("Camera request failed. Check the local service and permissions; sensitive source details are hidden.");
    } finally {
      setBusy(false);
    }
  }

  async function scan() {
    setPreview(null);
    setSelected([]);
    await run(async () => {
      const result = await previewCameraDiscovery();
      setPreview(result);
      setMessage(
        "Discovery found " + result.candidates.length + " candidate" +
        (result.candidates.length === 1 ? "" : "s") +
        ". Nothing has been registered. Review and select cameras below.",
      );
    });
  }

  async function acceptSelected() {
    if (!preview || selected.length === 0) return;
    // Consume the preview locally first: double-clicks cannot reuse a token.
    const ticket = preview.preview_token;
    const ids = [...selected];
    setPreview(null);
    setSelected([]);
    await run(async () => {
      const result = await acceptCameraDiscovery(ticket, ids);
      setMessage(
        result.created + " camera" + (result.created === 1 ? "" : "s") +
        " registered disabled for review; " + result.already_registered +
        " already registered. No live streams were started.",
      );
      await refresh();
    });
  }

  async function reconcile() {
    await run(async () => {
      const result = await reconcileGo2RTC();
      setMessage(
        "go2rtc synchronized " + result.synchronized + "/" + result.configured +
        " configured stream" + (result.configured === 1 ? "" : "s") + "; " +
        result.failed + " failed, " + result.skipped + " skipped.",
      );
      await refresh();
    });
  }

  async function runHealthChecks() {
    await run(async () => {
      const result = await refreshCameraHealth();
      setMessage(
        "Camera health checked " + result.checked + " stream" +
        (result.checked === 1 ? "" : "s") + ": " + result.healthy +
        " healthy, " + result.failed + " failed, " + result.skipped + " skipped.",
      );
      await refresh();
    });
  }

  async function saveStream(camera: CameraRecord) {
    const sourceUrl = sourceUrls[camera.id]?.trim() ?? "";
    if (!sourceUrl) {
      setMessage("Enter the camera RTSP URL first.");
      return;
    }
    await run(async () => {
      const result = await configureCameraStream(camera.id, sourceUrl);
      setSourceUrls((current) => ({ ...current, [camera.id]: "" }));
      setMessage(result.message);
      await refresh();
    });
  }

  async function probe(camera: CameraRecord) {
    await run(async () => {
      const result = await probeCameraStream(camera.id);
      setMessage(
        camera.display_name + " transport probe: " + result.status + "; " +
        result.producer_count + " producer(s), " + result.consumer_count + " consumer(s).",
      );
      await refresh();
    });
  }

  async function removeStream(camera: CameraRecord) {
    await run(async () => {
      const result = await deleteCameraStream(camera.id);
      setMessage(
        result.deleted
          ? camera.display_name + " RTSP transport configuration removed."
          : camera.display_name + " had no RTSP transport configuration.",
      );
      await refresh();
    });
  }

  async function toggle(camera: CameraRecord) {
    await run(async () => {
      await updateCamera(camera.id, { enabled: !camera.enabled });
      setMessage(camera.display_name + " " + (camera.enabled ? "disabled" : "enabled") + ".");
      await refresh();
    });
  }

  const dashboardByCamera = useMemo(
    () => new Map((dashboard?.cameras ?? []).map((item) => [item.camera_id, item])),
    [dashboard],
  );

  return (
    <section className="camera-view">
      <header className="page-header">
        <div>
          <p className="eyebrow">Cameras · Build 141</p>
          <h1>Camera dashboard</h1>
          <p className="lede">
            Review registered cameras, private playback and current stream health. Preview video only when we choose to start it.
          </p>
        </div>
        <div className="camera-toolbar">
          <button type="button" onClick={() => void refresh()} disabled={busy}>
            Refresh
          </button>
          {canAdminister ? (
            <>
              <button type="button" onClick={() => void runHealthChecks()} disabled={busy}>
                Run health checks
              </button>
              <button type="button" onClick={() => void reconcile()} disabled={busy}>
                Sync go2rtc
              </button>
              <button className="primary-button" type="button" onClick={() => void scan()} disabled={busy}>
                {busy ? "Scanning…" : "Review local cameras"}
              </button>
            </>
          ) : null}
        </div>
      </header>

      {canAdminister && preview ? (
        <section className="panel" aria-label="ONVIF registration review">
          <h2>Build 070 — Review discovered cameras</h2>
          <p>Discovery is read-only. Select only devices you recognize, then explicitly register
            them. New registry entries are disabled; existing devices and streams are unchanged.
            The approval expires after {preview.expires_in_seconds} seconds.</p>
          {preview.truncated ? <p>Some discoveries were excluded by the private-network safety
            policy or bounded review limit. Check existing camera settings separately.</p> : null}
          {preview.candidates.length === 0 ? (
            <p>No safe ONVIF candidates responded. This is not proof that physical cameras are offline:
              ONVIF discovery may be disabled or blocked across network segments.</p>
          ) : (
            <div>
              {preview.candidates.map((candidate) => (
                <label key={candidate.endpoint_uuid} className="camera-discovery-choice">
                  <input
                    type="checkbox"
                    disabled={busy || candidate.registered}
                    checked={selected.includes(candidate.endpoint_uuid)}
                    onChange={(event) => setSelected((current) =>
                      event.target.checked
                        ? [...current, candidate.endpoint_uuid]
                        : current.filter((id) => id !== candidate.endpoint_uuid),
                    )}
                  />
                  <strong>{candidate.display_name}</strong>{" "}
                  ({candidate.host}:{candidate.port})
                  {candidate.registered ? " — Already registered" : " — New, will be disabled"}
                </label>
              ))}
            </div>
          )}
          <button type="button" disabled={busy || selected.length === 0}
            onClick={() => void acceptSelected()}>
            Register {selected.length} selected camera{selected.length === 1 ? "" : "s"} disabled
          </button>{" "}
          <button type="button" disabled={busy} onClick={() => {
            setPreview(null);
            setSelected([]);
          }}>Cancel review</button>
        </section>
      ) : null}

      {dashboard ? (
        <section className="camera-summary" aria-label="Camera health summary">
          <div><span>Total</span><strong>{currentDashboard?.total ?? "Unknown"}</strong></div>
          <div><span>Enabled</span><strong>{currentDashboard?.enabled ?? "Unknown"}</strong></div>
          <div><span>Configured</span><strong>{currentDashboard?.configured ?? "Unknown"}</strong></div>
          <div><span>Healthy</span><strong>{currentDashboard?.healthy ?? "Unknown"}</strong></div>
          <div><span>Needs attention</span><strong>{currentDashboard?.attention ?? "Unknown"}</strong></div>
        </section>
      ) : null}

      <section className="panel camera-transport-card" aria-label="go2rtc transport status">
        <div>
          <h2>Local video transport</h2>
          <p>
            {transport?.online
              ? "go2rtc is online and available to the local dashboard."
              : "go2rtc is offline; camera inventory remains available but live tiles cannot load."}
          </p>
        </div>
        {transport ? (
          <dl className="ha-meta">
            <div><dt>Status</dt><dd>{transport.online ? "Online" : "Offline"}</dd></div>
            <div><dt>Version</dt><dd>{transport.version ?? "Unavailable"}</dd></div>
            <div><dt>API local-only</dt><dd>{transport.local_api_only ? "Yes" : "No"}</dd></div>
            <div><dt>RTSP local-only</dt><dd>{transport.local_rtsp_only ? "Yes" : "No"}</dd></div>
          </dl>
        ) : null}
        {transport?.error ? <p className="auth-error">Transport error reported. Check the local service logs privately.</p> : null}
        {transport && (!transport.local_api_only || !transport.local_rtsp_only) ? (
          <p className="auth-error">
            Live viewing is not considered private until both go2rtc API and RTSP listeners are loopback-only.
          </p>
        ) : null}
      </section>

      {state.kind === "ready" && <CameraFleet432 cameras={state.cameras} dashboard={dashboard} transport={transport} />}
      {state.kind === "ready" ? (
        <section className="camera-mode-switch" aria-label="Private playback workspace">
          <div role="group" aria-label="Camera workspace mode">
            <button type="button" aria-pressed={cameraMode === "wall"}
              onClick={() => setCameraMode("wall")}>Camera wall</button>
            <button type="button" aria-pressed={cameraMode === "acceptance"}
              onClick={() => setCameraMode("acceptance")}>Field playback acceptance</button>
          </div>
          <p>Opening the other workspace closes any active video iframe. Only one workspace can stream at a time.</p>
          {cameraMode === "acceptance" ? (
            <CameraPlaybackWorkbench key={currentUser.id} cameras={state.cameras} dashboard={currentDashboard} transport={privateTransport}
              canAdminister={canAdminister} onRefresh={refresh} />
          ) : (
            <CameraWallV2 cameras={state.cameras} dashboard={currentDashboard} transport={privateTransport} userId={currentUser.id} allowCompare={canAdminister} workshopOwner={currentUser.role === "owner"} />
          )}
        </section>
      ) : null}

      <ServerCameraInventory canAdminister={canAdminister} isOwner={currentUser.role === "owner"} />
      {canAdminister ? <CameraBulkRestorePanel /> : null}
      <CameraCompatibilityWorkbench canAdminister={canAdminister} />
      <FrigatePanel canAdminister={canAdminister} />
      <CameraReliability375 role={currentUser.role} />

      {message ? <p className="runtime-status" role="status">{message}</p> : null}

      {state.kind === "loading" ? (
        <section className="panel" role="status">Loading camera dashboard…</section>
      ) : state.kind === "error" ? (
        <p className="auth-error" role="alert">{state.message}</p>
      ) : state.cameras.length === 0 ? (
        <section className="panel">
          <h2>No cameras discovered yet</h2>
          <p>Owner or Administrator can review compatible ONVIF discoveries on the trusted local network; registration requires explicit selection.</p>
        </section>
      ) : (
        <>
          <section className="camera-config-section">
            <header>
              <h2>Camera configuration</h2>
              <p>Administrative transport details remain separate from the live dashboard.</p>
            </header>
            <div className="ha-entity-list" aria-label="Camera configuration">
              {state.cameras.map((camera) => {
                const health = dashboardByCamera.get(camera.id);
                return (
                  <article className="ha-entity-card" key={camera.id}>
                    <div>
                      <strong>{camera.display_name}</strong>
                      <small>
                        {camera.enabled ? "Enabled" : "Disabled"} · {healthLabel(health?.health ?? "untested")}
                      </small>
                    </div>
                    <dl className="ha-meta">
                      {canAdminister ? <>
                        <div><dt>Address</dt><dd>{camera.host}:{camera.port}</dd></div>
                        <div><dt>Endpoint</dt><dd><code>{camera.endpoint_uuid}</code></dd></div>
                        <div><dt>Service</dt><dd><code>{camera.service_url}</code></dd></div>
                      </> : null}
                      <div><dt>Last seen</dt><dd>{new Date(camera.last_seen_at).toLocaleString()}</dd></div>
                    </dl>

                    {camera.stream ? (
                      <section className="panel camera-stream-panel">
                        <h3>RTSP transport</h3>
                        <dl className="ha-meta">
                          {canAdminister ? <div><dt>Source</dt><dd>{camera.stream.source_scheme}://{camera.stream.source_host}:{camera.stream.source_port}</dd></div> : null}
                          <div><dt>Credentials</dt><dd>{camera.stream.credentials_present ? "Encrypted" : "Not present"}</dd></div>
                          <div><dt>go2rtc name</dt><dd><code>{camera.stream.stream_name}</code></dd></div>
                          {canAdminister ? <div><dt>Local relay</dt><dd><code>{camera.stream.relay_url}</code></dd></div> : null}
                          <div><dt>Health</dt><dd>{healthLabel(health?.health ?? "untested")}</dd></div>
                        </dl>
                        {camera.stream.last_error ? <p className="auth-error">Transport reported an error. Check private service logs locally.</p> : null}
                        {canAdminister ? (
                          <div className="camera-actions">
                            <button type="button" disabled={busy} onClick={() => void probe(camera)}>
                              Test RTSP stream
                            </button>
                            <button type="button" disabled={busy} onClick={() => void removeStream(camera)}>
                              Remove RTSP config
                            </button>
                          </div>
                        ) : null}
                      </section>
                    ) : canAdminister ? (
                      <section className="panel camera-stream-panel">
                        <h3>Configure RTSP transport</h3>
                        <label>
                          RTSP source URL
                          <input
                            type="password"
                            autoComplete="off"
                            placeholder="rtsp://user:password@192.168.x.x/path"
                            value={sourceUrls[camera.id] ?? ""}
                            onChange={(event) => setSourceUrls((current) => ({
                              ...current,
                              [camera.id]: event.target.value,
                            }))}
                          />
                        </label>
                        <p>
                          The credential-bearing source is encrypted in the Hub and never redisplayed.
                        </p>
                        <button type="button" disabled={busy} onClick={() => void saveStream(camera)}>
                          Save encrypted RTSP source
                        </button>
                      </section>
                    ) : null}

                    {camera.scopes.length > 0 ? (
                      <details>
                        <summary>ONVIF scopes</summary>
                        <ul>{camera.scopes.map((scope) => <li key={scope}><code>{scope}</code></li>)}</ul>
                      </details>
                    ) : null}
                    {canAdminister ? (
                      <button type="button" disabled={busy} onClick={() => void toggle(camera)}>
                        {camera.enabled ? "Disable registry entry" : "Enable registry entry"}
                      </button>
                    ) : null}
                  </article>
                );
              })}
            </div>
          </section>
        </>
      )}

      <section className="panel">
        <h2>Build boundary</h2>
        <p>
          Build 034 adds a read-only local Frigate adapter for camera inventory and recent object
          events. It does not add recording control, Frigate configuration writes, PTZ, talkback,
          camera device writes, or public/remote camera exposure. Camera event automations begin in
          Build 035.
        </p>
      </section>
    </section>
  );
}
