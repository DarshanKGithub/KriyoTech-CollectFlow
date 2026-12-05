import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { WorkspaceAccessContext } from "@/components/workspace-access-context";
import { apiFetch } from "@/lib/api";
import TripAlertsPage from "./page";

vi.mock("@/lib/api", () => ({
  apiFetch: vi.fn(),
  accessToken: () => "test-token",
}));
afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

it("loads the alert feed and links filtered alerts to destinations the user can open", async () => {
  vi.mocked(apiFetch).mockResolvedValue(
    Response.json({
      alerts: [
        {
          id: "trip",
          kind: "MISSING_DELIVERY_PROOF",
          trip_id: "trip-1",
          trip_number: "TR 10/4",
          message: "Delivery proof is missing.",
        },
        {
          id: "truck",
          kind: "TRUCK_MAINTENANCE_DUE",
          vehicle_id: "truck-1",
          truck: "KA01AB1042",
          message: "Scheduled service is due.",
        },
      ],
    }),
  );
  render(
    <WorkspaceAccessContext.Provider
      value={{
        role: "OWNER",
        entitlements: {
          features: {
            fleet_management: { enabled: true },
            fleet_exceptions: { enabled: true },
            fleet_trips: { enabled: true },
            fleet_assets: { enabled: true },
            fleet_maintenance: { enabled: false },
          },
        },
      }}
    >
      <TripAlertsPage />
    </WorkspaceAccessContext.Provider>,
  );

  const tripLink = await screen.findByRole("link", {
    name: /Open trip register for/,
  });
  expect(tripLink.getAttribute("href")).toBe("/fleet/trips?q=TR%2010%2F4");
  expect(vi.mocked(apiFetch).mock.calls.map(([path]) => path)).toEqual([
    "/fleet/alerts",
  ]);

  fireEvent.click(screen.getByRole("button", { name: /Truck alerts/ }));
  expect(
    screen.queryByRole("heading", { name: "Delivery proof missing" }),
  ).toBeNull();
  expect(
    screen.getByRole("link", { name: /Open trucks for/ }).getAttribute("href"),
  ).toBe("/fleet/trucks");
  expect(screen.queryByRole("link", { name: /Open maintenance/ })).toBeNull();
});
