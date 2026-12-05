import { afterEach, expect, it, vi } from "vitest";
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { apiFetch } from "@/lib/api";
import FuelExplanationsPage from "./page";

vi.mock("@/lib/api", () => ({ apiFetch: vi.fn() }));
afterEach(() => {
  cleanup();
  vi.clearAllMocks();
  window.history.replaceState({}, "", "/");
});

it("carries fuel report dates into the route comparison and exposes unsupported attribution", async () => {
  window.history.replaceState(
    {},
    "",
    "/fleet/fuel/explanations?from=2026-01-06&to=2026-01-10",
  );
  const period = {
    net_spend: "1000.00",
    average_price: "90.00",
    loaded_km: "100.00",
    empty_km: "20.00",
    unknown_load_km: "0.00",
    measured_km: "0.00",
    measured_intervals: 0,
    trips_without_odometer: 0,
    pending_entries: 1,
    evidence: [],
    by_load: { empty: { km_per_litre: null }, loaded: { km_per_litre: null } },
  };
  vi.mocked(apiFetch).mockImplementation(async (path) =>
    Response.json({
      count: 1,
      next: null,
      previous: null,
      undated_approved_entries: 0,
      totals: { previous: "1000.00", current: "1200.00", change: "200.00" },
      periods: {
        days: 5,
        previous: { from: "2026-01-01", to: "2026-01-05" },
        current: { from: "2026-01-06", to: "2026-01-10" },
      },
      results: [
        {
          key: [path],
          label: path.includes("group=route")
            ? "Bengaluru → Chennai"
            : "KA01AB8123",
          previous: period,
          current: { ...period, net_spend: "1200.00", empty_km: "40.00" },
          spend_change: "200.00",
          change_percent: "20.00",
          effects: {
            loaded_distance: null,
            empty_distance: null,
            price: "100.00",
            efficiency: null,
            refunds: "0.00",
            without_unit_price: "0.00",
            unattributed: "100.00",
          },
        },
      ],
    }),
  );
  render(<FuelExplanationsPage />);
  await screen.findByText("KA01AB8123");
  fireEvent.click(screen.getByRole("button", { name: "By route" }));
  const route = await screen.findByText("Bengaluru → Chennai");
  fireEvent.click(route.closest("summary")!);
  expect(screen.getByText("Empty distance 20 km → 40 km")).toBeTruthy();
  expect(screen.getAllByText("Insufficient data")).toHaveLength(3);
  expect(screen.getByText("Unattributed change")).toBeTruthy();
  await waitFor(() =>
    expect(
      vi
        .mocked(apiFetch)
        .mock.calls.some(
          ([path]) =>
            path.includes("group=route") &&
            path.includes("from=2026-01-06") &&
            path.includes("to=2026-01-10"),
        ),
    ).toBe(true),
  );
});
