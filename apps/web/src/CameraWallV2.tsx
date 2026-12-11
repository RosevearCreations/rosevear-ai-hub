import { useCallback, useEffect, useMemo, useState } from "react";

import {
  getCameraWallPreferences, getDeviceRegistryReviews, saveCameraWallPreferences,
  type CameraDashboard, type CameraRecord, type CameraWallPreferences,
  type DeviceRegistryAnnotation, type Go2RTCStatus,
} from "./api";
import { assessPrivatePlayback, cameraBinding, cameraDashboardCurrent432 } from "./cameraPlaybackReview";
import { cameraWallHealthReview } from "./cameraWallHealthReview";
import { PrintObservation427 } from "./PrintObservation427";

const defaults: CameraWallPreferences = { favorite_camera_ids: [], compact: false, revision: 0 };
const healthNames: Record<string, string> = {
  healthy: "Healthy", disabled: "Disabled", stale: "Stale — recheck",
  untested: "Not tested", unconfigured: "Not configured", failed: "Failed",
  unavailable: "Unavailable", no_producer: "No active producer",
};

export function cameraRoom(camera: CameraRecord, annotations: DeviceRegistryAnnotation[]): string {
  const note = annotations.find((item) => item.source === "camera" && item.source_id === String(camera.id));
  // Only reviewed Hub annotations, never a guessed association with an HA room.
  return note?.room_label?.trim() || "Unassigned cameras";
}

type PreviewSelection = { id: number; binding: string; userId: number };

export function CameraWallV2({ cameras, dashboard, transport, userId, allowCompare = false, workshopOwner = false }: {
  cameras: CameraRecord[];
  dashboard: CameraDashboard | null;
  transport: Go2RTCStatus | null;
  userId: number;
  allowCompare?: boolean;
  workshopOwner?: boolean;
}) {
  const [annotations, setAnnotations] = useState<DeviceRegistryAnnotation[]>([]);
  const [roomsVerified, setRoomsVerified] = useState(false);
  const [saved, setSaved] = useState<CameraWallPreferences>(defaults);
  const [favorites, setFavorites] = useState<number[]>([]);
  const [compact, setCompact] = useState(false);
  const [preferencesVerified, setPreferencesVerified] = useState(false);
  const [favoriteOnly, setFavoriteOnly] = useState(false);
  const [attentionOnly, setAttentionOnly] = useState(false);
  const [followUps, setFollowUps] = useState<number[]>([]);
  const [roomFilter, setRoomFilter] = useState("all");
  const [primary, setPrimary] = useState<PreviewSelection | null>(null);
  const [comparison, setComparison] = useState<PreviewSelection | null>(null);
  const [clock, setClock] = useState(Date.now);
  const [nozzle, setNozzle] = useState<PreviewSelection | null>(null);
  const [overview, setOverview] = useState<PreviewSelection | null>(null);
  const stopPreviews = useCallback(() => { setPrimary(null); setComparison(null); }, []);
  const activeId = primary?.id ?? null;

  useEffect(() => {
    const timer = window.setInterval(() => setClock(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, []);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    setRoomsVerified(false);
    setPreferencesVerified(false);
    setAnnotations([]);
    setSaved(defaults);
    setFavorites([]);
    setCompact(false);
    stopPreviews();
    setRoomFilter("all");
    setFavoriteOnly(false);
    setAttentionOnly(false);
    setFollowUps([]);
    setNozzle(null);
    setOverview(null);
    void getDeviceRegistryReviews(controller.signal).then((result) => {
      if (!controller.signal.aborted) {
        setAnnotations(result.annotations);
        setRoomsVerified(true);
      }
    }).catch(() => { if (!controller.signal.aborted) setRoomsVerified(false); });
    void getCameraWallPreferences(controller.signal).then((result) => {
      if (!controller.signal.aborted) {
        setSaved(result);
        setFavorites(result.favorite_camera_ids);
        setCompact(result.compact);
        setPreferencesVerified(true);
      }
    }).catch(() => { if (!controller.signal.aborted) setNotice("Private layout could not be loaded. Saving is unavailable."); });
    return () => controller.abort();
  }, [userId, stopPreviews]);

  useEffect(() => {
    const stopWhenHidden = () => { if (document.hidden) stopPreviews(); };
    document.addEventListener("visibilitychange", stopWhenHidden);
    return () => document.removeEventListener("visibilitychange", stopWhenHidden);
  }, [stopPreviews]);

  const healthById = useMemo(() => new Map((dashboard?.cameras ?? []).map((item) => [item.camera_id, item])), [dashboard]);
  const groups = useMemo(() => {
    const map = new Map<string, CameraRecord[]>();
    for (const camera of cameras) {
      const room = roomsVerified ? cameraRoom(camera, annotations) : "Room assignments unavailable";
      map.set(room, [...(map.get(room) ?? []), camera]);
    }
    return [...map.entries()].sort(([a], [b]) => a.localeCompare(b));
  }, [cameras, annotations, roomsVerified]);
  const visible = groups.map(([room, entries]) => [room, entries.filter((camera) =>
    (!favoriteOnly || favorites.includes(camera.id)) &&
    (!attentionOnly || cameraWallHealthReview(healthById.get(camera.id), clock, dashboard?.stale_after_seconds ?? 300).attention))] as const)
    .filter(([room, entries]) => (roomFilter === "all" || room === roomFilter) && entries.length > 0);
  const active = cameras.find((camera) => camera.id === activeId);
  const activeHealth = active ? healthById.get(active.id) : undefined;
  // A failed dashboard transport observation is a playback HOLD even when a
  // previous go2rtc status read still said online.
  const safeTransport = cameraDashboardCurrent432(dashboard, clock) && dashboard?.transport_online === true ? transport : null;
  const activePlayback = active ? assessPrivatePlayback(
    active, activeHealth, safeTransport, window.location.hostname, dashboard?.stale_after_seconds ?? 300, clock,
  ) : null;
  const activeReady = !!active && !!activePlayback?.ready &&
    primary?.userId === userId && primary.binding === cameraBinding(active) && !document.hidden;
  const secondary = cameras.find((camera) => camera.id === comparison?.id);
  const secondaryPlayback = secondary ? assessPrivatePlayback(
    secondary, healthById.get(secondary.id), safeTransport, window.location.hostname,
    dashboard?.stale_after_seconds ?? 300, clock,
  ) : null;
  const secondaryReady = allowCompare && activeReady && !!secondary &&
    secondary.id !== activeId && comparison?.userId === userId &&
    comparison.binding === cameraBinding(secondary) && !!secondaryPlayback?.ready;

  useEffect(() => {
    if (primary && !activeReady) stopPreviews();
    else if (comparison && !secondaryReady) setComparison(null);
  }, [primary, comparison, activeReady, secondaryReady, stopPreviews]);

  // Session mappings require an exact current camera binding and owner account.
  // They never enroll a camera, edit a device or survive an account change.
  function selectedCamera(selection: PreviewSelection | null) {
    return workshopOwner && selection?.userId === userId
      ? cameras.find(c => c.id === selection.id && cameraBinding(c) === selection.binding)
      : undefined;
  }
  const nozzleCamera = selectedCamera(nozzle);
  const overviewCamera = selectedCamera(overview);
  const pairReady = !!nozzleCamera && !!overviewCamera && nozzleCamera.id !== overviewCamera.id &&
    allowCompare && !document.hidden && [nozzleCamera, overviewCamera].every(c =>
      assessPrivatePlayback(c, healthById.get(c.id), safeTransport, window.location.hostname,
        dashboard?.stale_after_seconds ?? 300, clock).ready);
  const printPairActive = workshopOwner && activeReady && secondaryReady &&
    activeId === nozzleCamera?.id && comparison?.id === overviewCamera?.id;
  function chooseWorkshopCamera(id: string, kind: "nozzle" | "overview") {
    stopPreviews();
    const c = cameras.find(item => String(item.id) === id && item.enabled);
    const selection = c && workshopOwner ? { id: c.id, binding: cameraBinding(c), userId } : null;
    if (kind === "nozzle") setNozzle(selection);
    else setOverview(selection);
  }
  function startWorkshopPair() {
    if (!pairReady || !nozzle || !overview || !workshopOwner) return;
    setClock(Date.now());
    setPrimary(nozzle);
    setComparison(overview);
  }
  useEffect(() => {
    if (!workshopOwner && (nozzle || overview)) {
      stopPreviews();
      setNozzle(null);
      setOverview(null);
    }
  }, [workshopOwner, nozzle, overview, stopPreviews]);

  function selectPrimary(camera: CameraRecord) {
    if (camera.id === activeId) { stopPreviews(); return; }
    setClock(Date.now());
    setComparison(null);
    setPrimary({ id: camera.id, binding: cameraBinding(camera), userId });
  }

  function selectComparison(camera: CameraRecord) {
    if (!allowCompare || !activeReady || camera.id === activeId) return;
    if (camera.id === comparison?.id) { setComparison(null); return; }
    if (comparison) return;
    setClock(Date.now());
    setComparison({ id: camera.id, binding: cameraBinding(camera), userId });
  }

  async function saveLayout() {
    if (!preferencesVerified || busy) return;
    stopPreviews();
    setBusy(true);
    setNotice("");
    try {
      // No stream URLs, tokens, camera credentials, selected playback or notes are sent.
      const result = await saveCameraWallPreferences({
        favorite_camera_ids: favorites.filter((id) => cameras.some((camera) => camera.id === id)).slice(0, 24),
        compact, revision: saved.revision,
      });
      setSaved(result);
      setFavorites(result.favorite_camera_ids);
      setNotice("Private layout saved to this signed-in Hub account. Video remains stopped.");
    } catch {
      setNotice("Layout could not be saved. Reload to check sign-in, migration or another edit.");
    } finally {
      setBusy(false);
    }
  }

  return <section className="camera-wall-v2" aria-label="Camera Wall V2">
    <header className="camera-wall-heading">
      <div>
        <p className="eyebrow">Build 141 · Private camera wall</p>
        <h2>Room and site camera groups</h2>
        <p>Camera health is an observation, not proof of moving video. Start a single private preview, then an owner or administrator may explicitly add one comparison camera.</p>
        <p>Build 214 · Health and playback follow-up is read-only. Last-good frames are unverified unless separately provided by a trusted source.</p>
      </div>
      <details className="camera-acceptance-help">
        <summary><span aria-hidden="true">ⓘ</span> Camera wall help</summary>
        <ol>
          <li>Assign room labels in Devices → Device 360. Unassigned cameras remain grouped separately.</li>
          <li>Choose a room or favorites; only IDs and density are saved to your signed-in account.</li>
          <li>Inspect health, select a camera, then start one private preview on the Windows Hub browser.</li>
          <li>Comparison is optional, limited to two cameras, and never starts automatically. Stop previews before leaving; stale evidence, identity changes and hiding the tab stop affected playback.</li>
          <li>If playback fails, check go2rtc loopback-only status, a fresh probe, local browser and source certificate/transport settings. Never expose RTSP addresses or ports publicly.</li>
        </ol>
      </details>
    </header>
    {workshopOwner && <section className="panel" aria-label="Workshop print observation setup">
      <h3>Workshop print observation</h3>
      <p>Assign the registered nozzle and overview cameras for this session. Verify the physical views
        yourself. Only existing private local playback is used; no USB feeds are automatically enrolled.</p>
      <label>Nozzle camera
        <select value={nozzleCamera ? String(nozzleCamera.id) : ""} onChange={e => chooseWorkshopCamera(e.target.value, "nozzle")}>
          <option value="">Choose a registered camera</option>
          {cameras.filter(c => c.enabled && c.id !== overviewCamera?.id).map(c =>
            <option key={c.id} value={c.id}>{c.display_name}</option>)}
        </select>
      </label>
      <label>Overview camera
        <select value={overviewCamera ? String(overviewCamera.id) : ""} onChange={e => chooseWorkshopCamera(e.target.value, "overview")}>
          <option value="">Choose a registered camera</option>
          {cameras.filter(c => c.enabled && c.id !== nozzleCamera?.id).map(c =>
            <option key={c.id} value={c.id}>{c.display_name}</option>)}
        </select>
      </label>
      <button type="button" disabled={!pairReady || printPairActive} onClick={startWorkshopPair}>Start workshop pair</button>
      <button type="button" onClick={() => { stopPreviews(); setNozzle(null); setOverview(null); }}>Clear workshop assignment</button>
      <p>{pairReady ? "Both private previews eligible; moving video unverified." :
        "Select two distinct registered cameras with current private playback evidence."}</p>
      {printPairActive && <PrintObservation427 key={userId} />}
    </section>}
    <div className="camera-wall-controls">
      <label>Room or site
        <select value={roomFilter} onChange={(e) => { setRoomFilter(e.target.value); stopPreviews(); }}>
          <option value="all">All groups</option>
          {groups.map(([room]) => <option key={room} value={room}>{room}</option>)}
        </select>
      </label>
      <label className="camera-wall-check"><input type="checkbox" checked={favoriteOnly} onChange={(e) => { setFavoriteOnly(e.target.checked); stopPreviews(); }} /> Favorites only</label>
      <label className="camera-wall-check"><input type="checkbox" checked={attentionOnly} onChange={(e) => { setAttentionOnly(e.target.checked); stopPreviews(); }} /> Needs attention only</label>
      <label className="camera-wall-check"><input type="checkbox" checked={compact} onChange={(e) => setCompact(e.target.checked)} /> Compact cards</label>
      <button type="button" disabled={!preferencesVerified || busy || (saved.compact === compact && JSON.stringify(saved.favorite_camera_ids) === JSON.stringify(favorites))} onClick={() => void saveLayout()}>
        {busy ? "Saving…" : "Save private layout"}
      </button>
    </div>
    {!roomsVerified && <p className="camera-wall-caution">Room annotations unavailable or loading; camera identities remain separate and unassigned.</p>}
    {!preferencesVerified && <p className="camera-wall-caution">Personal layout not yet verified; saved preferences are unavailable.</p>}
    {notice && <p role="status">{notice}</p>}
    <section aria-label="Private camera owner follow-up summary">
      <h3>Owner follow-up · {followUps.length} flagged this session</h3>
      <p>Flags are private to this open view and are not saved as an acceptance receipt. Use Field playback acceptance for durable owner evidence; no still images or streams are captured here.</p>
      {followUps.length > 0 && <button type="button" onClick={() => setFollowUps([])}>Clear session follow-ups</button>}
    </section>
    {cameras.length === 0 ? <p>No approved registered cameras yet. Review discovery first; no streams have started.</p> : visible.length === 0 ? <p>No cameras match this view. Clear Favorites only or choose All groups.</p> : null}
    {visible.map(([room, entries]) => <section key={room} className="camera-wall-group" aria-label={`${room} camera group`}>
      <h3>{room} <small>({entries.length})</small></h3>
      <div className={`camera-wall-grid${compact ? " is-compact" : ""}`}>
        {entries.map((camera) => {
          const health = healthById.get(camera.id);
          const playback = assessPrivatePlayback(camera, health, safeTransport, window.location.hostname, dashboard?.stale_after_seconds ?? 300, clock);
          const review = cameraWallHealthReview(health, clock, dashboard?.stale_after_seconds ?? 300);
          const isActive = camera.id === activeId && activeReady;
          return <article key={camera.id} className="camera-wall-card">
            <div className="camera-wall-card-title">
              <strong>{camera.display_name}</strong>
              <span className={`camera-health camera-health-${health?.health ?? "untested"}`}>
                {healthNames[health?.health ?? "untested"] ?? "Not verified"}
              </span>
            </div>
            <div className="camera-wall-still" aria-label="Still preview unavailable">Still image unavailable — no snapshot has been requested</div>
            <p>{!camera.enabled ? "Registry disabled" : playback.ready ? "Private preview eligible" : playback.reason}</p>
            <p className="camera-wall-observed">Last probe: {health?.last_probe_at ? new Date(health.last_probe_at).toLocaleString() : "Never"}</p>
            <p className="camera-wall-observed">{review.status} · {review.probe}</p>
            <p className="camera-wall-observed">Last-good frame: {review.lastGood}</p>
            <p>{review.next}</p>
            <div className="camera-wall-card-actions">
              <button type="button" disabled={!playback.ready} aria-pressed={isActive}
                onClick={() => selectPrimary(camera)}>
                {isActive ? "Stop preview" : "Start private preview"}
              </button>
              {allowCompare && activeReady && camera.id !== activeId && <button type="button"
                disabled={!playback.ready || (!!comparison && comparison.id !== camera.id)}
                aria-pressed={secondaryReady && comparison?.id === camera.id}
                onClick={() => selectComparison(camera)}>
                {comparison?.id === camera.id ? "Stop comparison" : "Add private comparison"}
              </button>}
              <button type="button" disabled={!preferencesVerified || (favorites.length >= 24 && !favorites.includes(camera.id))}
                aria-pressed={favorites.includes(camera.id)}
                onClick={() => setFavorites((old) => old.includes(camera.id) ? old.filter((id) => id !== camera.id) : [...old, camera.id])}>
                {favorites.includes(camera.id) ? "★ Saved favorite" : "☆ Favorite"}
              </button>
              <button type="button" aria-pressed={followUps.includes(camera.id)}
                onClick={() => setFollowUps((old) => old.includes(camera.id) ? old.filter((id) => id !== camera.id) : [...old, camera.id])}>
                {followUps.includes(camera.id) ? "Remove follow-up flag" : "Flag for manual follow-up"}
              </button>
            </div>
          </article>;
        })}
      </div>
    </section>)}
    {activeReady && activePlayback?.viewerUrl && active ? <section className="camera-wall-focus" aria-label="Selected large private playback">
      <div><h3>{active.display_name} — {printPairActive ? "nozzle observation" : "selected private view"}</h3><button type="button" onClick={() => stopPreviews()}>Stop large preview</button></div>
      <iframe key={active.id} title={`${active.display_name} live view`} src={activePlayback.viewerUrl}
        loading="lazy" sandbox="allow-scripts allow-same-origin" referrerPolicy="no-referrer"
        onError={() => { stopPreviews(); setNotice("Private playback did not load. Check browser certificate and local transport; no address was displayed."); }} />
      {secondaryReady && secondaryPlayback?.viewerUrl && secondary && <div>
        <h3>{secondary.display_name} — {printPairActive ? "overview observation" : "comparison"}</h3>
        <button type="button" onClick={() => setComparison(null)}>Stop comparison preview</button>
        <iframe key={secondary.id} title={`${secondary.display_name} comparison view`} src={secondaryPlayback.viewerUrl}
          loading="lazy" sandbox="allow-scripts allow-same-origin" referrerPolicy="no-referrer"
          onError={() => { setComparison(null); setNotice("Comparison playback did not load. Recheck the private source before retrying."); }} />
      </div>}
      <p>Moving video still requires human confirmation. Use the session follow-up flags for suspected print problems;
        no image analysis, recording, automatic print-failure diagnosis, or machine commands are enabled.
        No background wall streams or auto-reconnect.</p>
    </section> : null}
  </section>;
}
