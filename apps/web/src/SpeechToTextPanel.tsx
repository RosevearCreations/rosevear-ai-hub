import { useCallback, useEffect, useRef, useState } from "react";

import { getSpeechStatus, transcribeLocalWav, type SpeechStatusResponse } from "./api";
import { startLocalMicrophone, type MicrophoneSession } from "./audioCapture";

/** Explicit capture only; cancelled or superseded work cannot publish a draft. */
export function SpeechToTextPanel({
  onTranscript,
  disabled,
  onBusyChange,
}: {
  onTranscript: (text: string) => void;
  disabled: boolean;
  onBusyChange?: (busy: boolean) => void;
}) {
  const [engine, setEngine] = useState<SpeechStatusResponse | null>(null);
  const [mode, setMode] = useState<"idle" | "permission" | "recording" | "transcribing">("idle");
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const recorderRef = useRef<MicrophoneSession | null>(null);
  const requestRef = useRef<AbortController | null>(null);
  const statusRef = useRef<AbortController | null>(null);
  const generation = useRef(0);
  const busyRef = useRef(false);
  const disabledRef = useRef(disabled);
  disabledRef.current = disabled;
  const transcriptRef = useRef(onTranscript);
  transcriptRef.current = onTranscript;
  const busyCallback = useRef(onBusyChange);
  busyCallback.current = onBusyChange;

  const release = useCallback(() => {
    generation.current++;
    recorderRef.current?.cancel();
    recorderRef.current = null;
    requestRef.current?.abort();
    requestRef.current = null;
    busyRef.current = false;
  }, []);

  const idle = useCallback(() => {
    busyRef.current = false;
    setMode("idle");
    busyCallback.current?.(false);
  }, []);

  const cancel = useCallback(() => {
    release();
    idle();
    setError("");
    setNotice("Recording or pending transcription discarded.");
  }, [idle, release]);

  const refresh = useCallback(() => {
    statusRef.current?.abort();
    const controller = new AbortController();
    statusRef.current = controller;
    void getSpeechStatus(controller.signal).then(value => {
      if (!controller.signal.aborted) setEngine(value);
    }).catch(() => {
      if (!controller.signal.aborted) setEngine({
        available: false, engine: "whisper.cpp",
        message: "Speech service unavailable.", max_duration_seconds: 30,
      });
    });
  }, []);

  useEffect(() => {
    refresh();
    return () => {
      statusRef.current?.abort();
      release();
    };
  }, [refresh, release]);

  useEffect(() => {
    if (disabled && busyRef.current) cancel();
  }, [disabled, cancel]);

  async function start() {
    if (disabled || !engine?.available || busyRef.current) return;
    busyRef.current = true;
    busyCallback.current?.(true);
    const token = ++generation.current;
    setNotice(""); setError(""); setMode("permission");
    try {
      const session = await startLocalMicrophone(() => {
        if (token !== generation.current) return;
        release(); idle();
        setNotice("20-second limit reached. Audio discarded; record a shorter note and stop to transcribe.");
      }, 20);
      if (token !== generation.current || disabledRef.current) {
        session.cancel();
        return;
      }
      recorderRef.current = session;
      setMode("recording");
    } catch (caught) {
      if (token !== generation.current) return;
      idle();
      setError(caught instanceof Error ? caught.message : "Microphone permission denied.");
    }
  }

  async function finish() {
    const session = recorderRef.current;
    if (!session || disabledRef.current) return;
    recorderRef.current = null;
    const token = generation.current;
    setMode("transcribing");
    const controller = new AbortController();
    requestRef.current = controller;
    try {
      const wav = session.stop();
      const text = await transcribeLocalWav(wav, controller.signal);
      if (token !== generation.current || controller.signal.aborted || disabledRef.current) return;
      transcriptRef.current(text);
      setNotice("Speech captured as a separate draft. Review the words below.");
    } catch (caught) {
      if (token === generation.current && !controller.signal.aborted) {
        setError(caught instanceof Error ? caught.message : "Unable to transcribe audio.");
      }
    } finally {
      if (token === generation.current) {
        requestRef.current = null;
        idle();
      }
    }
  }

  return (
    <div className="speech-panel" aria-label="Local speech to text">
      <div className="speech-actions">
        {mode === "recording" ? <>
          <button type="button" onClick={() => void finish()}>Stop and transcribe</button>
          <button type="button" onClick={cancel}>Discard recording</button>
        </> : mode === "transcribing" ? (
          <button type="button" onClick={cancel}>Cancel transcription</button>
        ) : mode === "permission" ? (
          <button type="button" onClick={cancel}>Cancel microphone request</button>
        ) : (
          <button type="button" onClick={() => void start()} disabled={disabled || !engine?.available}>
            Record locally (20 seconds max)
          </button>
        )}
        <button type="button" onClick={refresh} disabled={mode !== "idle"}>Check speech setup</button>
      </div>
      <small className="speech-info" role="status">
        {mode === "permission" ? "Waiting for microphone permission…" :
          mode === "recording" ? "Microphone recording; stop to transcribe before the time limit." :
          mode === "transcribing" ? "Transcribing with your local Whisper model…" :
          engine?.message ?? "Checking local speech model…"}
      </small>
      {notice && <p className="chat-notice" role="status">{notice}</p>}
      {error && <p className="chat-error" role="alert">{error}</p>}
      <small className="speech-info">
        Microphone access is optional. No cloud speech service. Only Stop and transcribe submits audio to the local Hub.
        Cancel discards the client draft; an already submitted server request may finish locally.
      </small>
    </div>
  );
}
