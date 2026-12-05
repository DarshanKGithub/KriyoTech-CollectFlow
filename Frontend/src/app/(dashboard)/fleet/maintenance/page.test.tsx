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
import TruckMaintenancePage from "./page";

vi.mock("@/lib/api", () => ({ apiFetch: vi.fn() }));

afterEach(() => {
  cleanup();
  window.history.replaceState(null, "", window.location.pathname);
});

it("opens the service record linked from a work order and saves repair notes when returning the truck to service", async () => {
  const baseRecord = {
    vehicle_id: "truck-1",
    registration_number: "KA01AB1042",
    service_date: "2025-06-19",
    odometer_km: "36000",
    cost: "1500.00",
    vendor: "",
    next_due_date: null,
    next_due_odometer_km: null,
    receipt_filename: null,
    notes: "",
    breakdown_at: null as string | null,
    returned_to_service_at: null as string | null,
    downtime_hours: null,
    failure_code: "",
  };
  const repair = {
    ...baseRecord,
    id: "repair-1",
    category_label: "Repair",
    description: "Brake pad replacement",
    breakdown_at: "2025-06-19T06:00:00Z",
  };
  const other = {
    ...baseRecord,
    id: "repair-2",
    category_label: "Tyres",
    description: "Tyre rotation",
  };
  const endpoint = "/fleet/maintenance/repair-1/return-to-service";
  vi.mocked(apiFetch).mockImplementation(async (path) => {
    if (path === "/fleet/vehicles")
      return Response.json([
        {
          id: repair.vehicle_id,
          registration_number: repair.registration_number,
        },
      ]);
    if (path === "/fleet/maintenance") return Response.json([repair, other]);
    if (path === endpoint) {
      repair.returned_to_service_at = "2025-06-19T09:00:00Z";
      return Response.json(repair);
    }
    throw new Error(`Unexpected request to ${path}`);
  });
  window.history.replaceState(null, "", "?service=repair-1");

  render(<TruckMaintenancePage />);
  const history = within(
    await screen.findByRole("table", { name: "Service and repair history" }),
  );
  expect(history.getByText(repair.description)).toBeTruthy();
  expect(history.queryByText(other.description)).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "Clear filters" }));
  expect(history.getByText(other.description)).toBeTruthy();

  const queueName = "Trucks awaiting repair";
  const queue = within(screen.getByRole("region", { name: queueName }));
  const action = queue.getByRole("button", {
    name: "Back in service",
  }) as HTMLButtonElement;
  expect(action.disabled).toBe(true);
  const reason = "Brake pads fitted and checked.";
  fireEvent.change(
    queue.getByRole("textbox", {
      name: `Repair notes for ${repair.registration_number}`,
    }),
    { target: { value: reason } },
  );
  fireEvent.click(action);

  await screen.findByText("Truck return to service recorded.");
  expect(apiFetch).toHaveBeenCalledWith(endpoint, {
    method: "POST",
    body: JSON.stringify({ reason }),
  });
  await waitFor(() =>
    expect(screen.queryByRole("region", { name: queueName })).toBeNull(),
  );
});
