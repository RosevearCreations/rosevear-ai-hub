import { useEffect, useRef, useState, type FormEvent } from "react";
import { getProjectEvidence429, saveProjectEvidence429,
  type ProjectEvidenceInput429, type ProjectEvidenceReport429, type WorkshopJob } from "./api";

export function ProjectEvidence429({ job }: { job: WorkshopJob }) {
  const [report, setReport] = useState<ProjectEvidenceReport429 | null>(null);
  const [files, setFiles] = useState<ProjectEvidenceInput429["files"]>([]);
  const [observation, setObservation] = useState("");
  const [project, setProject] = useState("");
  const [operation, setOperation] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const ref = useRef<AbortController | null>(null);
  function apply(next: ProjectEvidenceReport429) {
    setReport(next);
    setFiles(next.snapshot?.files ?? []);
    setObservation(next.snapshot?.observation ?? "");
    setProject(next.snapshot?.project_id?.toString() ?? "");
    setOperation(next.snapshot?.operation_id?.toString() ?? "");
  }
  useEffect(() => {
    const c = new AbortController(); ref.current = c;
    void getProjectEvidence429(job.id, c.signal).then(next => {
      if (!c.signal.aborted) apply(next);
    }).catch(() => { if (!c.signal.aborted) setMessage("Project evidence unavailable."); });
    return () => c.abort();
  }, [job.id]);
  async function addFile(file: File | undefined) {
    if (!file || !ref.current || busy || files.length >= 10) return;
    const signal = ref.current.signal;
    if (file.size > 50 * 1024 * 1024 || !crypto.subtle) {
      setMessage("Local hashing requires a secure browser and files no larger than 50 MB."); return;
    }
    if (!/^[A-Za-z0-9][A-Za-z0-9 _().-]{0,119}$/.test(file.name) || file.name.includes("..")) {
      setMessage("Choose a supported filename without special characters."); return;
    }
    setBusy(true);
    try {
      const digest = await crypto.subtle.digest("SHA-256", await file.arrayBuffer());
      if (!signal.aborted) setFiles(old => [...old.filter(f => f.label.toLowerCase() !== file.name.toLowerCase()),
        { label: file.name, sha256: Array.from(new Uint8Array(digest), x => x.toString(16).padStart(2, "0")).join("") }].slice(0, 10));
    } catch { if (!signal.aborted) setMessage("Could not hash this file locally."); }
    finally { if (!signal.aborted) setBusy(false); }
  }
  async function save(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const signal = ref.current?.signal;
    if (!signal || signal.aborted || busy || !report || job.archived) return;
    setBusy(true); setMessage("");
    try {
      const next = await saveProjectEvidence429(job.id, {
        expected_revision: job.revision, files, observation,
        project_id: project ? Number(project) : null, operation_id: operation ? Number(operation) : null,
      }, signal);
      if (!signal.aborted) { apply(next); setMessage("Local evidence recorded; no business write."); }
    } catch { if (!signal.aborted) setMessage("Evidence could not be saved. Verify job revision and optional work-order access."); }
    finally { if (!signal.aborted) setBusy(false); }
  }
  return <section className="panel" aria-label="Project evidence and business reference">
    <h4>Project files &amp; work-order reference</h4>
    <p>CAD, STL and G-code file contents stay on this computer. Only the filename and local SHA-256
      are recorded. Existing job materials, time and private photos remain in the Hub.</p>
    <p>Evidence: {report?.state.replaceAll("_", " ") ?? "loading"} · {report?.photo_count ?? "—"} private photos.
      {report?.business_reference_verified_at_save ? " Devil n Dove reference verified at recording time, not a live status." : " No verified business reference."}</p>
    <form className="workshop-form" onSubmit={e => void save(e)}>
      <label>Hash a local project file (no upload)
        <input type="file" accept=".stl,.step,.stp,.obj,.3mf,.f3d,.dxf,.svg,.gcode,.nc,.blend"
          disabled={busy || job.archived || files.length >= 10}
          onChange={e => { void addFile(e.target.files?.[0]); e.target.value = ""; }} />
      </label>
      <ul>{files.map(file => <li key={file.label}>{file.label} · {file.sha256?.slice(0, 12) ?? "Unverified digest"}
        <button type="button" disabled={busy || job.archived} onClick={() => setFiles(old => old.filter(f => f.label !== file.label))}>Remove reference {file.label}</button>
      </li>)}</ul>
      <label>Manufacturing observation<textarea maxLength={500} value={observation} onChange={e => setObservation(e.target.value)} /></label>
      <label>Devil n Dove project ID (optional)<input type="number" min={1} step={1} value={project} onChange={e => setProject(e.target.value)} /></label>
      <label>Devil n Dove operation ID (optional)<input type="number" min={1} step={1} value={operation} onChange={e => setOperation(e.target.value)} /></label>
      <button type="submit" disabled={busy || !report || job.archived || Boolean(project) !== Boolean(operation)}>Record evidence and verify reference</button>
    </form>
    <small>References do not post work orders, transfer photographs, certify completion or deduct stock.
      A job revision or changed photo set invalidates the last evidence snapshot.</small>
    {message && <p role="status">{message}</p>}
  </section>;
}
