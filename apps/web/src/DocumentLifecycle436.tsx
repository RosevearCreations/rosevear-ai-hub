import { useEffect, useRef, useState } from "react";
import { getDocumentLifecycle436, saveDocumentLifecycle436, importDocumentOCR436,
  type DocumentLifecycleReport436, type KnowledgeDocument } from "./api";

function Editor436({ document, documents, onChanged }: {
  document: KnowledgeDocument; documents: KnowledgeDocument[]; onChanged: () => Promise<void>;
}) {
  const [report, setReport] = useState<DocumentLifecycleReport436 | null>(null);
  const [category, setCategory] = useState("unclassified");
  const [previous, setPrevious] = useState("");
  const [transcript, setTranscript] = useState("");
  const [reviewed, setReviewed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const request = useRef<AbortController | null>(null);
  function apply(value: DocumentLifecycleReport436) {
    setReport(value); setCategory(value.category); setPrevious(String(value.previous_document_id ?? ""));
    setReviewed(false);
  }
  useEffect(() => {
    const controller = new AbortController(); request.current = controller;
    void getDocumentLifecycle436(document.id, controller.signal).then(value => {
      if (!controller.signal.aborted) apply(value);
    }).catch(() => { if (!controller.signal.aborted) setMessage("Document review unavailable."); });
    return () => controller.abort();
  }, [document.id]);
  async function save(ocr: boolean) {
    const signal = request.current?.signal;
    if (!signal || signal.aborted || !report || !reviewed || busy) return;
    setBusy(true); setMessage("");
    try {
      let next;
      if (ocr) {
        const data = JSON.parse(transcript);
        if (data.content_hash !== report.content_hash || !Array.isArray(data.pages)) throw Error("Invalid source");
        next = await importDocumentOCR436(document.id, { content_hash: data.content_hash, pages: data.pages, reviewed: true }, signal);
      } else next = await saveDocumentLifecycle436(document.id, {
        content_hash: report.content_hash, expected_revision: report.revision, category,
        previous_document_id: previous ? Number(previous) : null, reviewed: true,
      }, signal);
      if (!signal.aborted) {
        apply(next); setTranscript("");
        setMessage(ocr ? "Reviewed OCR stored. Use the existing Index action to make text searchable." : "Classification and revision reference saved.");
        await onChanged();
      }
    } catch { if (!signal.aborted) setMessage("Review rejected or refresh failed. Check the selected source, exact hash and page count; reopen before retry."); }
    finally { if (!signal.aborted) setBusy(false); }
  }
  return <div className="workshop-form">
    <p>Source SHA-256: <code>{document.content_hash}</code></p>
    <p>Lifecycle: {report?.category ?? "Loading"} · Index: {report?.index_status ?? "Unknown"}</p>
    <label>Document category<select value={category} onChange={e => { setCategory(e.target.value); setReviewed(false); }}>
      {["unclassified", "manual", "procedure", "safety", "reference", "project"].map(value => <option key={value}>{value}</option>)}
    </select></label>
    <label>Previous revision (same collection)<select value={previous} onChange={e => { setPrevious(e.target.value); setReviewed(false); }}>
      <option value="">No previous source</option>
      {documents.filter(d => d.collection_id === document.collection_id && d.id < document.id).map(d => <option key={d.id} value={d.id}>{d.filename} · #{d.id}</option>)}
    </select></label>
    {report?.previous_document_id && <p>Recorded previous source #{report.previous_document_id}: {report.previous_link_current ? "hash and collection match" : "review required"}. Older versions remain searchable.</p>}
    {report?.ocr_eligible && <>
      <h3>Image-only PDF — reviewed OCR intake</h3>
      <p>Use the documented local OCR helper on page PNGs rendered from the original, compare each page with the scan, then paste the reviewed JSON. {report.page_count} pages required. No automatic page identity verification.</p>
      <label>Reviewed transcript JSON<textarea rows={8} maxLength={240000} value={transcript} onChange={e => { setTranscript(e.target.value); setReviewed(false); }} /></label>
    </>}
    {report?.ocr_imported && <p>Owner-reviewed OCR transcript stored. OCR may contain errors. The source scan remains unchanged.</p>}
    <label><input type="checkbox" checked={reviewed} onChange={e => setReviewed(e.target.checked)} /> I reviewed this exact source and any supplied revision or OCR text.</label>
    <button type="button" disabled={!report || !reviewed || busy} onClick={() => void save(false)}>Save classification and revision</button>
    {report?.ocr_eligible && <button type="button" disabled={!reviewed || busy || !transcript} onClick={() => void save(true)}>Import reviewed OCR text</button>}
    {message && <p role="status">{message}</p>}
  </div>;
}
export function DocumentLifecycle436({ documents, onChanged }: {
  documents: KnowledgeDocument[]; onChanged: () => Promise<void>;
}) {
  const [selected, setSelected] = useState("");
  const document = documents.find(d => String(d.id) === selected);
  return <section className="panel" aria-label="Knowledge document lifecycle">
    <h2>Document lifecycle &amp; scanned manuals</h2>
    <p>Classify local sources, link earlier versions and import reviewed OCR text without modifying original bytes. Use existing document-filtered retrieval and Index.</p>
    <label>Document to review<select value={selected} onChange={e => setSelected(e.target.value)}>
      <option value="">Choose existing document</option>{documents.map(d => <option key={d.id} value={d.id}>{d.filename} · #{d.id}</option>)}
    </select></label>
    {document && <Editor436 key={document.id + ":" + document.content_hash} document={document} documents={documents} onChanged={onChanged} />}
  </section>;
}
