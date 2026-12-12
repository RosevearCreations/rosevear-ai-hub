import { afterEach, describe, expect, test, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { SpeechToTextPanel } from "./SpeechToTextPanel";
import { WorkshopVoiceNotes438 } from "./WorkshopVoiceNotes438";
import { startLocalMicrophone } from "./audioCapture";
import { getSpeechStatus, transcribeLocalWav } from "./api";

vi.mock("./audioCapture", () => ({ startLocalMicrophone: vi.fn() }));
vi.mock("./api", () => ({
  getSpeechStatus: vi.fn(),
  transcribeLocalWav: vi.fn(),
  getLocalTtsStatus: vi.fn(async () => ({ available: false, message: "No voice" })),
  synthesizeLocalSpeech: vi.fn(),
}));
const available = { available: true, engine: "whisper.cpp" as const, message: "Ready", max_duration_seconds: 30 };
afterEach(() => { cleanup(); vi.resetAllMocks(); });

describe("Build 438 private voice notes", () => {
  test("typing works without consent or recording; transcript requires deliberate add", () => {
    render(<WorkshopVoiceNotes438 />);
    expect(screen.queryByText("Record locally (20 seconds max)")).not.toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Editable workshop note"), { target: { value: "Silver pendant" } });
    fireEvent.change(screen.getByLabelText("Review and correct transcript"), { target: { value: "Polish next" } });
    expect(screen.getByLabelText("Editable workshop note")).toHaveValue("Silver pendant");
    fireEvent.click(screen.getByText("Add reviewed transcript to note"));
    expect(screen.getByLabelText("Editable workshop note")).toHaveValue("Silver pendant\nPolish next");
    expect(startLocalMicrophone).not.toHaveBeenCalled();
    expect(transcribeLocalWav).not.toHaveBeenCalled();
    fireEvent.click(screen.getByText("Clear note and stop voice"));
    expect(screen.getByLabelText("Editable workshop note")).toHaveValue("");
  });

  test("permission cancellation stops a late microphone grant", async () => {
    vi.mocked(getSpeechStatus).mockResolvedValue(available);
    let grant!: (session: {stop: () => Blob; cancel: () => void}) => void;
    vi.mocked(startLocalMicrophone).mockImplementation(() => new Promise(resolve => { grant = resolve; }));
    const callback = vi.fn();
    render(<SpeechToTextPanel disabled={false} onTranscript={callback} />);
    const record = screen.getByText("Record locally (20 seconds max)");
    await waitFor(() => expect(record).toBeEnabled());
    fireEvent.click(record);
    fireEvent.click(screen.getByText("Cancel microphone request"));
    const cancel = vi.fn();
    grant({ stop: () => new Blob(), cancel });
    await waitFor(() => expect(cancel).toHaveBeenCalledOnce());
    expect(callback).not.toHaveBeenCalled();
    expect(transcribeLocalWav).not.toHaveBeenCalled();
  });

  test("cancelled transcription cannot publish a late result", async () => {
    vi.mocked(getSpeechStatus).mockResolvedValue(available);
    vi.mocked(startLocalMicrophone).mockResolvedValue({ stop: () => new Blob(), cancel: vi.fn() });
    let complete!: (text: string) => void;
    vi.mocked(transcribeLocalWav).mockImplementation(() => new Promise(resolve => { complete = resolve; }));
    const callback = vi.fn();
    render(<SpeechToTextPanel disabled={false} onTranscript={callback} />);
    const record = screen.getByText("Record locally (20 seconds max)");
    await waitFor(() => expect(record).toBeEnabled());
    fireEvent.click(record);
    fireEvent.click(await screen.findByText("Stop and transcribe"));
    fireEvent.click(screen.getByText("Cancel transcription"));
    complete("Late private text");
    await waitFor(() => expect(screen.getByText("Record locally (20 seconds max)")).toBeEnabled());
    expect(callback).not.toHaveBeenCalled();
  });
});
