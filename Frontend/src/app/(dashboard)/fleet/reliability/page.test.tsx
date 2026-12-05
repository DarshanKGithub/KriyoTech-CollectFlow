import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { apiFetch } from "@/lib/api";
import Reliability from "./page";

vi.mock("@/lib/api", () => ({ apiFetch: vi.fn() }));

afterEach(cleanup);

it("keeps dispatch risks distinct from fuel review flags and saves the selected truck profile", async () => {
  const base = {
    vehicle_type: "RIGID",
    capacity: "4.000",
    capacity_unit: "TONNE",
    maintenance_cost: "1500.00",
    cost_per_km: null,
    downtime_hours: 0,
    failure_counts: {},
    basis: "Based on recorded maintenance and odometer readings.",
    odometer_integrity: {
      status: "CONSISTENT",
      event_count: 1,
      latest_reading_km: "1000",
      issues: [],
    },
    fuel_efficiency: {
      status: "INSUFFICIENT_DATA",
      latest_efficiency_km_per_litre: null,
      intervals: [],
    },
  };
  const dispatchRisk = {
    ...base,
    vehicle_id: "truck-1",
    registration_number: "KA01AB1042",
    assignment_risk_reasons: ["Truck has an open breakdown."],
  };
  const fuelReview = {
    ...base,
    vehicle_id: "truck-2",
    registration_number: "KA01AB2042",
    assignment_risk_reasons: [],
    fuel_efficiency: { ...base.fuel_efficiency, status: "REVIEW_REQUIRED" },
  };
  const patch = `/fleet/vehicles/${dispatchRisk.vehicle_id}`;
  vi.mocked(apiFetch).mockImplementation(async (path, options) => {
    if (path === "/fleet/reliability")
      return Response.json({ vehicles: [dispatchRisk, fuelReview] });
    if (path === patch && options?.method === "PATCH") {
      Object.assign(dispatchRisk, JSON.parse(String(options.body)));
      return Response.json(dispatchRisk);
    }
    throw new Error(`Unexpected request to ${path}`);
  });

  render(<Reliability />);
  expect(
    await screen.findByRole("heading", {
      name: fuelReview.registration_number,
    }),
  ).toBeTruthy();
  const filters = within(
    screen.getByRole("group", { name: "Truck health filters" }),
  );
  fireEvent.click(filters.getByRole("button", { name: /^Dispatch risks/ }));
  expect(
    screen.queryByRole("heading", { name: fuelReview.registration_number }),
  ).toBeNull();
  expect(screen.getByText("Truck has an open breakdown.")).toBeTruthy();

  fireEvent.click(screen.getByRole("button", { name: "Assignment profile" }));
  const dialogName = "Truck assignment profile";
  const dialog = within(screen.getByRole("dialog", { name: dialogName }));
  expect(dialog.getByText(dispatchRisk.registration_number)).toBeTruthy();
  fireEvent.change(dialog.getByRole("spinbutton", { name: /Load capacity/ }), {
    target: { value: "4.5" },
  });
  fireEvent.click(dialog.getByRole("button", { name: "Save profile" }));
  expect(
    await screen.findByText("Truck assignment profile saved."),
  ).toBeTruthy();

  const call = vi
    .mocked(apiFetch)
    .mock.calls.find(
      ([path, options]) => path === patch && options?.method === "PATCH",
    );
  expect(JSON.parse(String(call?.[1]?.body))).toEqual({
    vehicle_type: "RIGID",
    capacity: "4.5",
    capacity_unit: "TONNE",
  });
  await waitFor(() =>
    expect(screen.queryByRole("dialog", { name: dialogName })).toBeNull(),
  );
});
