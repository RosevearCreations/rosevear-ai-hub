import { useEffect, useRef, useState } from "react";
import { getWorkspace440, readWorkspace440, type WorkspaceApp440, type WorkspaceRead440 } from "./api";

export function FourBusinessWorkspace440({ onHub }: { onHub: () => void }) {
  const [apps, setApps] = useState<WorkspaceApp440[]>([]);
  const [read, setRead] = useState<WorkspaceRead440 | null>(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const current = useRef<AbortController | null>(null);
  function start() {
    current.current?.abort();
    const c = new AbortController(); current.current = c;
    setBusy(true); setRead(null); setMessage("");
    return c;
  }
  async function refresh() {
    const c = start(); setApps([]);
    try {
      const data = await getWorkspace440(c.signal);
      if (!c.signal.aborted) setApps(data.apps);
    } catch { if (!c.signal.aborted) setMessage("Workspace status unavailable."); }
    finally { if (!c.signal.aborted) setBusy(false); }
  }
  useEffect(() => { void refresh(); return () => current.current?.abort(); }, []);
  async function sample(app: string, resource: string) {
    const c = start();
    try {
      const data = await readWorkspace440(app, resource, c.signal);
      if (c.signal.aborted) return;
      if (data.app_id !== app || data.resource !== resource || !Number.isInteger(data.sample_count) || data.sample_count < 0 || data.sample_count > 10) throw Error("Scope mismatch");
      setRead(data);
    } catch { if (!c.signal.aborted) setMessage("Read failed or scope unavailable; not verified."); }
    finally { if (!c.signal.aborted) setBusy(false); }
  }
  function safeLink(value: string | null) {
    if (!value) return null;
    try { const u = new URL(value); return u.protocol === "https:" && !u.username && !u.password && !u.search && !u.hash && u.pathname === "/" ? u.href : null; }
    catch { return null; }
  }
  return <section className="panel" aria-label="Seven application read-only workspace">
    <h2>Four-business workspace &amp; seven-app navigation</h2>
    <p>Three Masters, four independent businesses. Links open the original application and require its own login. No shared login or tenant credentials are transferred.</p>
    <button type="button" onClick={() => void refresh()} disabled={busy}>Refresh workspace status</button>
    <div className="dashboard-grid">
      {apps.map(app => {
        const link = safeLink(app.url);
        return <article className="panel" key={app.id}>
          <h3>{app.name}</h3>
          {app.id === "rosevear-ai-hub" ? <button type="button" onClick={onHub}>Open Hub system</button> :
            link ? <a href={link} target="_blank" rel="noopener noreferrer">Open original application</a> : <p>Navigation address not configured.</p>}
          <p>{app.signed_snapshot ? "Signed aggregate snapshot accepted; not live transport proof." : "No accepted signed aggregate snapshot."}</p>
          <small>{app.source_state}</small>
          {app.id === "icamp" && <p>Business-record access held: existing gateway contract has no approved campground resource. Open iCamp directly.</p>}
          {app.resources.length > 0 && <><p>{app.configured ? "Connector configured; live read not yet checked." : "Connector not configured."}</p>
            {app.resources.map(resource => <button type="button" key={resource} disabled={busy || !app.configured} onClick={() => void sample(app.id, resource)}>Check {resource} read</button>)}</>}
        </article>;
      })}
    </div>
    {read && <p role="status">Successful bounded read: {read.app_id} / {read.resource}, {read.sample_count} records in sample{read.has_more ? " (more pages)" : ""}, observed {new Date(read.observed_at).toLocaleString()}. Not a total, tenant-isolation certification or current connection guarantee.</p>}
    {message && <p role="alert">{message}</p>}
    <p>No source records or credentials returned by this workspace. No actions, polling, cross-app identity changes or write privileges. Signed status and successful sample reads do not certify live integration or tenant isolation.</p>
  </section>;
}
