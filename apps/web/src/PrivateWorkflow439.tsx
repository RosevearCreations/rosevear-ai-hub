import { useEffect, useRef, useState } from "react";
import {
  getKnowledgeCollections, getKnowledgeDocuments, getOllamaModels, getTools,
  knowledgeEvidenceUrl, runWorkflowStep439,
  type KnowledgeDocument, type KnowledgeCollection, type OllamaModel,
  type ToolDescriptor, type WorkflowStepResult439, type WorkflowTool439,
} from "./api";

export function PrivateWorkflow439() {
  const [collections, setCollections] = useState<KnowledgeCollection[]>([]);
  const [documents, setDocuments] = useState<KnowledgeDocument[]>([]);
  const [models, setModels] = useState<OllamaModel[]>([]);
  const [tools, setTools] = useState<ToolDescriptor[]>([]);
  const [selected, setSelected] = useState("");
  const [question, setQuestion] = useState("");
  const [template, setTemplate] = useState("evidence");
  const [model, setModel] = useState("");
  const [approved, setApproved] = useState(false);
  const [busy, setBusy] = useState(false);
  const [results, setResults] = useState<WorkflowStepResult439[]>([]);
  const [notice, setNotice] = useState("");
  const [runId, setRunId] = useState("");
  const active = useRef<AbortController | null>(null);
  useEffect(() => {
    const controller = new AbortController();
    void Promise.all([getKnowledgeCollections(controller.signal), getKnowledgeDocuments(controller.signal), getTools(controller.signal)])
      .then(([c, d, t]) => { if (!controller.signal.aborted) { setCollections(c); setDocuments(d); setTools(t); } })
      .catch(() => { if (!controller.signal.aborted) setNotice("Private source or tool registry unavailable."); });
    void getOllamaModels(controller.signal).then(response => {
      if (!controller.signal.aborted) setModels(response.models);
    }).catch(() => undefined);
    return () => { controller.abort(); active.current?.abort(); };
  }, []);
  const sources = documents.filter(d => d.status === "indexed" && collections.some(c => c.id === d.collection_id && c.local_only));
  const source = sources.find(d => String(d.id) === selected);
  const steps: WorkflowTool439[] = template === "answer" ? ["knowledge.search", "knowledge.answer"] : ["knowledge.search"];
  const isEnabled = (key: WorkflowTool439) => tools.some(t => t.tool_key === key && t.enabled && t.risk_level === 0 && t.built_in);
  const valid = !!source && question.trim().length >= 3 && steps.every(isEnabled) && (template !== "answer" || !!model);
  function reset() { setApproved(false); setResults([]); setRunId(""); setNotice(""); }
  function cancel() {
    active.current?.abort(); active.current = null; setBusy(false); setApproved(false);
    setNotice("Cancelled locally. No further steps will start; an in-flight read may still finish on the server.");
  }
  async function run() {
    if (!source || !valid || !approved || active.current) return;
    const controller = new AbortController(); active.current = controller;
    setBusy(true); setApproved(false); setResults([]); setNotice("");
    try {
      const id = crypto.randomUUID(); setRunId(id);
      for (const key of steps) {
        if (controller.signal.aborted) return;
        const response = await runWorkflowStep439({
          run_id: id, tool_key: key, collection_id: source.collection_id, document_id: source.id,
          content_hash: source.content_hash, query: question.trim(), model: key === "knowledge.answer" ? model : "", approved: true,
        }, controller.signal);
        if (controller.signal.aborted) return;
        setResults(current => [...current, response]);
        if (!["evidence_found", "grounded"].includes(response.state)) {
          setNotice("Stopped: insufficient or rejected evidence. Review the source before retrying."); return;
        }
      }
      setNotice("Read workflow finished. Review the evidence; no actions were executed.");
    } catch {
      if (!controller.signal.aborted) setNotice("Read step failed or was blocked; no subsequent steps started.");
    } finally {
      if (active.current === controller) { active.current = null; setBusy(false); }
    }
  }
  return <section className="panel" aria-label="Private AI workflow studio">
    <h2>Private AI workflow studio</h2>
    <p>Prepare a bounded local read workflow for workshop planning. Generated text is never used as a tool command.</p>
    <label>Workflow template<select disabled={busy} value={template} onChange={e => { setTemplate(e.target.value); reset(); }}>
      <option value="evidence">Find source evidence</option><option value="answer">Find evidence and draft cited answer</option>
    </select></label>
    <label>Private indexed source<select disabled={busy} value={selected} onChange={e => { setSelected(e.target.value); reset(); }}>
      <option value="">Select exact document</option>{sources.map(d => <option key={d.id} value={d.id}>{d.filename} · #{d.id}</option>)}
    </select></label>
    <label>Workflow question<textarea disabled={busy} maxLength={500} value={question} onChange={e => { setQuestion(e.target.value); reset(); }} /></label>
    {template === "answer" && <label>Local Ollama model<select disabled={busy} value={model} onChange={e => { setModel(e.target.value); reset(); }}>
      <option value="">Choose local model</option>{models.map(m => <option key={m.name}>{m.name}</option>)}
    </select></label>}
    <h3>Review exact plan</h3>
    <ol>{steps.map(key => <li key={key}>{key} — {isEnabled(key) ? "registered read enabled" : "unavailable or disabled"}</li>)}</ol>
    {source && <p>Document #{source.id}, collection #{source.collection_id}. Both steps use the selected source and same question; answer retrieves evidence again.</p>}
    <label><input type="checkbox" disabled={busy || !valid} checked={approved} onChange={e => setApproved(e.target.checked)} /> Approve these exact local read steps</label>
    <button type="button" disabled={busy || !approved || !valid} onClick={() => void run()}>Run approved read workflow</button>
    <button type="button" disabled={!busy} onClick={cancel}>Cancel remaining steps</button>
    {runId && <p>Audit correlation: <code>{runId}</code></p>}
    {notice && <p role="status">{notice}</p>}
    {results.map(result => <article key={result.tool_key}>
      <h3>{result.tool_key} — {result.state}</h3>
      {"hits" in result.output ? result.output.hits.map(hit => <div key={hit.chunk_id}>
        <p>{hit.filename} · {hit.page !== null ? "page " + hit.page : hit.location_label ?? "location unavailable"}</p>
        <p>{hit.text}</p><a href={knowledgeEvidenceUrl(hit.evidence_path)} target="_blank" rel="noreferrer">Source evidence</a>
      </div>) : <><p style={{whiteSpace: "pre-wrap"}}>{result.output.answer}</p>
        {result.output.citations.map(c => <p key={c.citation_id}><a href={knowledgeEvidenceUrl(c.evidence_path)} target="_blank" rel="noreferrer">{c.source_name} · {c.page !== null ? "page " + c.page : c.location_label ?? "location unavailable"}</a></p>)}</>}
    </article>)}
    <p>Draft-only. No external sends, scheduled jobs, device control or business writes. Results are not saved here; audit stores step status and source IDs, not questions or answer text.</p>
  </section>;
}
