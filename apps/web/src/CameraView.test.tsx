import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, test, vi } from "vitest";

import { CameraView } from "./CameraView";
import type { AuthUser, CameraRecord } from "./api";

const owner: AuthUser = {
  id: 1,
  username: "owner",
  role: "owner",
  enabled: true,
  created_at: "2026-10-09T00:00:00Z",
};

function camera(overrides: Partial<CameraRecord> = {}): CameraRecord {
  return {
    id: 1,
    endpoint_uuid: "camera-1",
    display_name: "Front Door",
    host: "192.168.68.55",
    port: 80,
    service_url: "http://192.168.68.55/onvif/device_service",
    discovery_source: "onvif_ws_discovery",
    onvif_types: ["dn:NetworkVideoTransmitter"],
    scopes: ["onvif://www.onvif.org/name/Front%20Door"],
    enabled: true,
    last_seen_at: "2026-10-09T10:00:00Z",
    created_at: "2026-10-09T10:00:00Z",
    updated_at: "2026-10-09T10:00:00Z",
    stream: null,
    ...overrides,
  };
}

function dashboard(cameraId = 1, health = "unconfigured", viewerUrl: string | null = null) {
  const freshProbe = new Date().toISOString();
  return {
    generated_at: new Date().toISOString(),
    stale_after_seconds: 300,
    transport_online: true,
    transport_version: "1.9.14",
    total: 1,
    enabled: 1,
    configured: viewerUrl ? 1 : 0,
    healthy: health === "healthy" ? 1 : 0,
    attention: health === "healthy" ? 0 : 1,
    cameras: [{
      camera_id: cameraId,
      display_name: "Front Door",
      enabled: true,
      configured: Boolean(viewerUrl),
      health,
      last_seen_at: "2026-10-09T10:00:00Z",
      last_probe_at: health === "healthy" ? freshProbe : null,
      last_probe_status: health === "healthy" ? "online" : null,
      last_error: null,
      source_host: viewerUrl ? "192.168.68.55" : null,
      stream_name: viewerUrl ? "camera-" + cameraId : null,
      viewer_url: viewerUrl,
    }],
  };
}

const transportStatus = {
  configured: true,
  online: true,
  version: "1.9.14",
  api_base_url: "http://127.0.0.1:1984",
  rtsp_listen: "127.0.0.1:8554",
  local_api_only: true,
  local_rtsp_only: true,
  error: null,
};

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("CameraView", () => {
  test("previews ONVIF without database writes and explicitly accepts selected disabled cameras", async () => {
    let scans = 0;
    let accepts = 0;
    vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith("/api/v1/cameras") && (!init?.method || init.method === "GET")) {
        return { ok: true, json: async () => [camera()] };
      }
      if (url.endsWith("/api/v1/cameras/go2rtc/status")) {
        return { ok: true, json: async () => transportStatus };
      }
      if (url.endsWith("/api/v1/cameras/dashboard")) {
        return { ok: true, json: async () => dashboard() };
      }
      if (url.endsWith("/api/v1/cameras/discovery/preview")) {
        scans += 1;
        return {
          ok: true,
          json: async () => ({
            preview_token: "opaque-test-ticket",
            expires_in_seconds: 300,
            truncated: false,
            candidates: [{
              endpoint_uuid: "new-camera-2", display_name: "Garage",
              host: "192.168.68.56", port: 80, registered: false,
            }],
          }),
        };
      }
      if (url.endsWith("/api/v1/cameras/discovery/accept")) {
        accepts += 1;
        expect(init?.method).toBe("POST");
        expect(JSON.parse(String(init?.body)).endpoint_uuids).toEqual(["new-camera-2"]);
        return {
          ok: true,
          json: async () => ({ created: 1, already_registered: 0, cameras: [] }),
        };
      }
      return { ok: false, status: 404, json: async () => ({}) };
    }));

    render(<CameraView currentUser={owner} />);

    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "Camera dashboard" })).toBeInTheDocument();
      expect(screen.getAllByText("Front Door").length).toBeGreaterThan(0);
      expect(screen.getByText("192.168.68.55:80")).toBeInTheDocument();
      expect(screen.getByText("Needs attention")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: "Review local cameras" }));

    await waitFor(() => {
      expect(scans).toBe(1);
      expect(screen.getByText(/Nothing has been registered/)).toBeInTheDocument();
      expect(screen.getByText(/Garage/)).toBeInTheDocument();
    });
    expect(accepts).toBe(0);
    const button = screen.getByRole("button", { name: /Register 0 selected cameras disabled/ });
    expect(button).toBeDisabled();
    fireEvent.click(screen.getByRole("checkbox", { name: /Garage/ }));
    fireEvent.click(screen.getByRole("button", { name: "Register 1 selected camera disabled" }));
    await waitFor(() => {
      expect(accepts).toBe(1);
      expect(screen.getByText(/registered disabled for review/)).toBeInTheDocument();
    });
  });

  test("only starts a private live tile after an explicit click", async () => {
    const configuredCamera = camera({
      stream: {
        id: 1,
        stream_name: "camera-1",
        source_scheme: "rtsp",
        source_host: "192.168.68.55",
        source_port: 554,
        credentials_present: true,
        enabled: true,
        encrypted: true,
        relay_url: "rtsp://127.0.0.1:8554/camera-1",
        last_sync_at: "2026-10-09T10:00:00Z",
        last_probe_at: "2026-10-09T10:01:00Z",
        last_probe_status: "online",
        last_error: null,
        created_at: "2026-10-09T10:00:00Z",
        updated_at: "2026-10-09T10:00:00Z",
      },
    });
    const viewerUrl = "http://127.0.0.1:1984/stream.html?src=camera-1&mode=webrtc,mse,hls,mjpeg";

    vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/api/v1/cameras")) {
        return { ok: true, json: async () => [configuredCamera] };
      }
      if (url.endsWith("/api/v1/cameras/go2rtc/status")) {
        return { ok: true, json: async () => transportStatus };
      }
      if (url.endsWith("/api/v1/cameras/dashboard")) {
        return { ok: true, json: async () => dashboard(1, "healthy", viewerUrl) };
      }
      if (url.endsWith("/api/v1/device-registry/reviews")) {
        return { ok: true, json: async () => ({ annotations: [], matches: [] }) };
      }
      if (url.endsWith("/api/v1/camera-wall/preferences")) {
        return { ok: true, json: async () => ({ favorite_camera_ids: [], compact: false, revision: 0 }) };
      }
      return { ok: false, status: 404, json: async () => ({}) };
    }));

    render(<CameraView currentUser={owner} />);

    await waitFor(() => {
      expect(screen.getByRole("button", { name: "Start private preview" })).toBeEnabled();
      expect(screen.queryByText("Room annotations unavailable or loading; camera identities remain separate and unassigned.")).not.toBeInTheDocument();
      expect(screen.queryByText("Personal layout not yet verified; saved preferences are unavailable.")).not.toBeInTheDocument();
    });
    const start = screen.getByRole("button", { name: "Start private preview" });
    expect(screen.queryByTitle("Front Door live view")).not.toBeInTheDocument();
    fireEvent.click(start);
    const frame = await screen.findByTitle("Front Door live view");
    expect(frame).toHaveAttribute("src", viewerUrl);
    expect(screen.getAllByText("Healthy").length).toBeGreaterThan(0);
    fireEvent.click(screen.getByRole("button", { name: "Stop preview" }));
    expect(screen.queryByTitle("Front Door live view")).not.toBeInTheDocument();
  });

  test("owner can run fleet health checks", async () => {
    let checks = 0;
    vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/api/v1/cameras")) {
        return { ok: true, json: async () => [camera()] };
      }
      if (url.endsWith("/api/v1/cameras/go2rtc/status")) {
        return { ok: true, json: async () => transportStatus };
      }
      if (url.endsWith("/api/v1/cameras/dashboard")) {
        return { ok: true, json: async () => dashboard() };
      }
      if (url.endsWith("/api/v1/cameras/health/refresh")) {
        checks += 1;
        return {
          ok: true,
          json: async () => ({ checked: 1, healthy: 1, failed: 0, skipped: 0, cameras: [] }),
        };
      }
      return { ok: false, status: 404, json: async () => ({}) };
    }));

    render(<CameraView currentUser={owner} />);

    fireEvent.click(await screen.findByRole("button", { name: "Run health checks" }));
    await waitFor(() => {
      expect(checks).toBe(1);
      expect(screen.getByText(/Camera health checked 1 stream/)).toBeInTheDocument();
    });
  });

  test("owner can submit an encrypted RTSP source without redisplay", async () => {
    let configured = 0;
    const garage = camera({
      id: 2,
      endpoint_uuid: "camera-2",
      display_name: "Garage",
      host: "192.168.68.56",
      service_url: "http://192.168.68.56/onvif/device_service",
      scopes: [],
    });
    vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith("/api/v1/cameras") && (!init?.method || init.method === "GET")) {
        return { ok: true, json: async () => [garage] };
      }
      if (url.endsWith("/api/v1/cameras/go2rtc/status")) {
        return { ok: true, json: async () => transportStatus };
      }
      if (url.endsWith("/api/v1/cameras/dashboard")) {
        return { ok: true, json: async () => dashboard(2) };
      }
      if (url.endsWith("/api/v1/cameras/2/stream") && init?.method === "PUT") {
        configured += 1;
        return {
          ok: true,
          json: async () => ({
            synced: true,
            message: "Encrypted stream source saved and synchronized to go2rtc runtime.",
            stream: {
              id: 1,
              stream_name: "camera-2",
              source_scheme: "rtsp",
              source_host: "192.168.68.56",
              source_port: 554,
              credentials_present: true,
              enabled: true,
              encrypted: true,
              relay_url: "rtsp://127.0.0.1:8554/camera-2",
              last_sync_at: "2026-10-09T10:00:00Z",
              last_probe_at: null,
              last_probe_status: null,
              last_error: null,
              created_at: "2026-10-09T10:00:00Z",
              updated_at: "2026-10-09T10:00:00Z",
            },
          }),
        };
      }
      return { ok: false, status: 404, json: async () => ({}) };
    }));

    render(<CameraView currentUser={owner} />);

    const input = await screen.findByLabelText("RTSP source URL");
    fireEvent.change(input, {
      target: { value: "rtsp://user:password@192.168.68.56/live" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save encrypted RTSP source" }));

    await waitFor(() => {
      expect(configured).toBe(1);
      expect(screen.getByText(/Encrypted stream source saved/)).toBeInTheDocument();
    });
    expect(screen.queryByText(/camera-password/)).not.toBeInTheDocument();
  });
});
