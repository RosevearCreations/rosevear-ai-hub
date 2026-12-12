import { useState } from "react";
import { SpeechToTextPanel } from "./SpeechToTextPanel";
import { useLocalTextToSpeech } from "./localTextToSpeech";

const LIMIT = 6000;

export function WorkshopVoiceNotes438() {
  const [consent, setConsent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [draft, setDraft] = useState("");
  const [transcript, setTranscript] = useState("");
  const [notice, setNotice] = useState("");
  const tts = useLocalTextToSpeech();
  const speaking = tts.activeMessageId !== null;
  function clear() {
    tts.stop(); setConsent(false); setBusy(false); setDraft(""); setTranscript(""); setNotice("");
  }
  function append() {
    const next = [draft.trim(), transcript.trim()].filter(Boolean).join("\n");
    if (next.length > LIMIT) {
      setNotice("Note limit reached. Shorten your draft or transcript before adding.");
      return;
    }
    setDraft(next); setTranscript(""); setNotice("Transcript added to your editable note.");
  }
  function save() {
    const url = URL.createObjectURL(new Blob([draft], { type: "text/plain;charset=utf-8" }));
    const anchor = document.createElement("a");
    anchor.href = url; anchor.download = "workshop-note.txt";
    document.body.appendChild(anchor);
    anchor.click(); anchor.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    setNotice("Text download requested. The browser manages the saved file.");
  }
  return <section className="panel" aria-label="Private workshop voice notes">
    <h2>Workshop voice notes</h2>
    <p>Dictate observations without typing, or use the keyboard. Notes are drafts only, not machine commands or job updates.</p>
    <label><input type="checkbox" checked={consent} disabled={busy || speaking}
      onChange={e => { setConsent(e.target.checked); setTranscript(""); }} /> Enable optional microphone for this note session</label>
    {consent && <SpeechToTextPanel disabled={speaking || !!transcript.trim()}
      onBusyChange={setBusy} onTranscript={text => { setTranscript(text.slice(0, LIMIT)); setNotice(text.length > LIMIT ? "Transcript truncated at 6000 characters; review before adding." : "Review your transcript before adding."); }} />}
    <label>Review and correct transcript<textarea rows={3} maxLength={LIMIT} value={transcript}
      disabled={busy || speaking} onChange={e => setTranscript(e.target.value)} /></label>
    <button type="button" disabled={busy || speaking || !transcript.trim()} onClick={append}>Add reviewed transcript to note</button>
    <button type="button" disabled={busy || speaking || !transcript} onClick={() => setTranscript("")}>Discard transcript</button>
    <label>Editable workshop note<textarea rows={6} maxLength={LIMIT} value={draft}
      disabled={busy || speaking} onChange={e => setDraft(e.target.value)} /></label>
    <p>{draft.length}/{LIMIT} characters. Drafts disappear on leaving this screen; download to keep a copy.</p>
    <button type="button" disabled={busy || speaking || !draft.trim() || !tts.available} onClick={() => void tts.speak(438, draft)}>
      {draft.trim().length > 600 ? "Speak note excerpt locally" : "Speak note locally"}
    </button>
    <button type="button" disabled={!speaking} onClick={tts.stop}>Stop note playback</button>
    <p role="status">{tts.availabilityMessage}{speaking ? tts.playing ? " Playing note." : " Preparing audio." : ""}</p>
    {tts.error && <p role="alert">{tts.error}</p>}
    <button type="button" disabled={busy || speaking || !draft.trim()} onClick={save}>Download note as text</button>
    <button type="button" onClick={clear}>Clear note and stop voice</button>
    {notice && <p role="status">{notice}</p>}
    <p>No automatic recording, cloud speech, chat submission, equipment control or database storage. Do not dictate secrets or use a microphone while it is unsafe to do so.</p>
  </section>;
}
