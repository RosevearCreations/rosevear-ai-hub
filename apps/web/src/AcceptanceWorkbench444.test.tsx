import { afterEach, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { AcceptanceWorkbench444 } from "./AcceptanceWorkbench444";
import * as api from "./api";

afterEach(() => { cleanup(); vi.restoreAllMocks(); });

it("requires explicit refresh and never equates source or backup counts with completion", async () => {
  const read = vi.spyOn(api, "getAcceptance444").mockResolvedValue({
    sampled_at_utc: "2026-12-13T00:00:00Z", loaded_package_sha: null,
    loaded_identity_scope: "local_marker_only_not_independent_production_proof",
    backup: { archive_count: 3, evidence_file_count: 2, archive_integrity: "not_checked", off_machine_restore: "not_verified" },
    apps: [], signed_snapshot_count: 7, expected_source_count: 7,
    independently_verified_live_connections: 0, live_connection_scope: "not_verified_by_this_workbench",
    release_ci_verified: false, operational_acceptance_verified: false,
  });
  render(<AcceptanceWorkbench444 />);
  expect(read).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button", { name: "Refresh acceptance evidence" }));
  expect(await screen.findByText(/Accepted signed snapshots: 7 \/ 7/)).toBeInTheDocument();
  expect(screen.getByText(/Live connections independently verified by this workbench: 0 \/ 7/)).toBeInTheDocument();
  expect(screen.getByText(/Integrity and off-machine restore not verified here/)).toBeInTheDocument();
  expect(screen.getByText(/never restore an old database over new records/)).toBeInTheDocument();
});
