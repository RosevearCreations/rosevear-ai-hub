import { useEffect, useRef, useState } from "react";
import { knowledgeEvidenceUrl, searchWorkshop437, type KnowledgeDocument, type KnowledgeSearchResponse } from "./api";

function Journey({ source }: { source: KnowledgeDocument }) {
  const [equipment, setEquipment] = useState("");
  const [symptom, setSymptom] = useState("");
  const [confirmed, setConfirmed] = useState(false);
  const [result, setResult] = useState<KnowledgeSearchResponse | null>(null);
  const [outcome, setOutcome] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const active = useRef<AbortController | null>(null);
  useEffect(() => () => active.current?.abort(), []);
  function reset() {
    setResult(null); setOutcome(""); setConfirmed(false); setError("");
  }
  async function retrieve() {
    if (!confirmed || !equipment.trim() || symptom.trim().length < 3 || busy) return;
    active.current?.abort();
    const request = new AbortController();
    active.current = request;
    setBusy(true); setError(""); setResult(null); setOutcome("");
    try {
      const response = await searchWorkshop437(source, equipment.trim(), symptom.trim(), request.signal);
      if (!request.signal.aborted) setResult(response);
    } catch {
      if (!request.signal.aborted) setError("Evidence unavailable. Confirm that the selected source is indexed, classified and approved in the knowledge project review.");
    } finally {
      if (!request.signal.aborted) setBusy(false);
    }
  }
  return <div className="workshop-form">
    <h3>1. Identify equipment and symptom</h3>
    <p>Selected source: {source.filename} · #{source.id}</p>
    <label>Exact equipment model and revision<input maxLength={120} value={equipment} disabled={busy} onChange={e => { setEquipment(e.target.value); reset(); }} /></label>
    <label>Symptom or error code (search terms)<input maxLength={300} value={symptom} disabled={busy} onChange={e => { setSymptom(e.target.value); reset(); }} /></label>
    <label><input type="checkbox" checked={confirmed} disabled={busy} onChange={e => { setConfirmed(e.target.checked); setResult(null); setOutcome(""); }} /> I checked the source against the exact equipment and revision.</label>
    <p>Stop if there is smoke, unexpected motion, electrical damage or other unsafe conditions. Follow the manufacturer's safety procedure and seek qualified help. Do not bypass interlocks.</p>
    <h3>2. Retrieve cited evidence</h3>
    <button type="button" disabled={busy || !confirmed || !equipment.trim() || symptom.trim().length < 3} onClick={() => void retrieve()}>{busy ? "Searching…" : "Find source passages"}</button>
    {error && <p role="alert">{error}</p>}
    {result && <div aria-live="polite">
      <p>Keyword matches are excerpts, not a verified diagnosis or repair instruction. Review the original manual, diagrams and any OCR against the scan.</p>
      {result.hits.length === 0 ? <p>No matching evidence. Try a specific error code or review a different approved source. Do not guess.</p> :
        result.hits.map(hit => <article key={hit.chunk_id}>
          <h4>{hit.filename} — {hit.page !== null ? `page ${hit.page}` : hit.location_label ?? "section/page not recorded"}</h4>
          <p style={{whiteSpace: "pre-wrap"}}>{hit.text}</p>
          <a href={knowledgeEvidenceUrl(hit.evidence_path)} target="_blank" rel="noreferrer">Open source evidence #{hit.chunk_id}</a>
        </article>)}
      <h3>3. Record your assessment (this session only)</h3>
      <label>Review outcome<select value={outcome} onChange={e => setOutcome(e.target.value)}>
        <option value="">Choose outcome</option>
        {result.hits.length > 0 && <option value="reviewed">Relevant source found — verify original before acting</option>}
        <option value="uncertain">Uncertain or conflicting — consult manufacturer</option>
        <option value="stop">Unsafe or unresolved — stop and seek qualified help</option>
      </select></label>
      {outcome && <p role="status">Assessment selected. No machine action, message or repair was executed or saved.</p>}
    </div>}
  </div>;
}

export function WorkshopJourney437({ documents }: { documents: KnowledgeDocument[] }) {
  const [selected, setSelected] = useState("");
  const source = documents.find(d => String(d.id) === selected && d.status === "indexed");
  return <section className="panel" aria-label="Cited workshop troubleshooting">
    <h2>Cited workshop assistant</h2>
    <p>Choose one indexed manual, procedure or workshop note. Classification and owner approval are required before evidence retrieval. No AI-generated repair steps or machine control.</p>
    <label>Source<select value={selected} onChange={e => setSelected(e.target.value)}>
      <option value="">Select indexed source</option>
      {documents.filter(d => d.status === "indexed").map(d => <option key={d.id} value={d.id}>{d.filename} · #{d.id}</option>)}
    </select></label>
    {source && <Journey key={source.id + ":" + source.collection_id + ":" + source.content_hash + ":" + source.indexed_at} source={source} />}
  </section>;
}
