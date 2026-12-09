import { act, cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { WorkshopGateway370 } from "./WorkshopGateway370";
import { getWorkshopGateway370, type WorkshopGateway370Report } from "./api";

vi.mock("./api", () => ({ getWorkshopGateway370: vi.fn() }));
const read = vi.mocked(getWorkshopGateway370);

function observation(now: number, lifetime: number): WorkshopGateway370Report {
  return {
    schema: "rosevear.hub.workshop-report.v370", state: "SOURCE_RECEIVED",
    sourceIsLive: true, physicalDevicesVerified: false, commandsSent: 0,
    sourceReverified405: false, observationContinuity405: "OBSERVATION_RESUMED_AFTER_GAP",
    observedGapSeconds405: 70,
    receipt: { collectorId: "printer-pc", observedAtMs: now,
      expiresAtMs: now + lifetime, receivedAt: new Date(now).toISOString(), ageSeconds: 0 },
    devices: [{ kind: "octoprint", device_id: "local-test", label: "Test controller",
      presence: "reported_printing", proof: "octoprint_loopback", progress_percent: 42 }],
  };
}

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.restoreAllMocks();
  vi.resetAllMocks();
});

test("Build 405 hides expired telemetry and accepts a fresh observation on the next read", async () => {
  vi.useFakeTimers();
  vi.spyOn(document, "hidden", "get").mockReturnValue(false);
  const now = Date.now();
  read.mockResolvedValueOnce(observation(now, 2000))
    .mockResolvedValueOnce(observation(now + 30000, 60000));
  await act(async () => { render(<WorkshopGateway370 role="owner" />); });
  expect(screen.getByText("Test controller")).toBeInTheDocument();
  await act(async () => { await vi.advanceTimersByTimeAsync(3000); });
  expect(screen.queryByText("Test controller")).not.toBeInTheDocument();
  expect(screen.getByText(/HOLD STALE REPORT/)).toBeInTheDocument();
  await act(async () => { await vi.advanceTimersByTimeAsync(27000); });
  expect(screen.getByText("Test controller")).toBeInTheDocument();
  expect(screen.getByText(/OBSERVATION RESUMED AFTER GAP/)).toBeInTheDocument();
  expect(read).toHaveBeenCalledTimes(2);
});

test("Build 426 shows signed print estimates only while the receipt is current", async () => {
  vi.useFakeTimers();
  vi.spyOn(document, "hidden", "get").mockReturnValue(false);
  const now = Date.now();
  const sample = observation(now, 2000);
  Object.assign(sample.devices[0], {
    print_job426: { state: "printing", file_reference: "a".repeat(64),
      elapsed_seconds: 120, remaining_seconds: 360 },
  });
  read.mockResolvedValue(sample);
  await act(async () => { render(<WorkshopGateway370 role="owner" />); });
  expect(screen.getByRole("progressbar")).toHaveValue(42);
  expect(screen.getByText(/Estimated remaining: 0h 6m/)).toBeInTheDocument();
  await act(async () => { await vi.advanceTimersByTimeAsync(3000); });
  expect(screen.queryByRole("progressbar")).not.toBeInTheDocument();
  expect(screen.getByText("Job state unavailable or expired")).toBeInTheDocument();
});
