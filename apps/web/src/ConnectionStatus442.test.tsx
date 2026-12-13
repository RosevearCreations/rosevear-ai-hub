import { afterEach, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { ConnectionStatus442 } from "./ConnectionStatus442";

afterEach(() => { cleanup(); vi.restoreAllMocks(); });

it("announces browser offline and reconnect without claiming Hub availability", () => {
  const online = vi.spyOn(navigator, "onLine", "get").mockReturnValue(true);
  render(<ConnectionStatus442 />);
  expect(screen.getByRole("status")).toHaveTextContent("Hub availability is checked separately");
  online.mockReturnValue(false);
  fireEvent(window, new Event("offline"));
  expect(screen.getByRole("status")).toHaveTextContent("Existing displayed data may be stale");
  online.mockReturnValue(true);
  fireEvent(window, new Event("online"));
  expect(screen.getByRole("status")).toHaveTextContent("Hub availability is checked separately");
});
