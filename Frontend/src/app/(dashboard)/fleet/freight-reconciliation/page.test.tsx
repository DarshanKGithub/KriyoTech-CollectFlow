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
import FreightReconciliationPage from "./page";

vi.mock("@/lib/api", () => ({ apiFetch: vi.fn() }));

afterEach(cleanup);

it("opens the imported batch and reconciles a fuel row to the selected trip", async () => {
  const endpoint = "/fleet/freight-imports";
  const action = "/fleet/freight-import-rows/row-1/reconcile";
  const trip = {
    id: "trip-1",
    trip_number: "TRIP-1042",
    origin: "Bengaluru",
    destination: "Mysuru",
  };
  const file = new File(["vehicle,amount\nKA01AB1042,1200\n"], "fuel.csv", {
    type: "text/csv",
  });
  const row = {
    id: "row-1",
    filename: file.name,
    row_number: 2,
    trip_id: null,
    trip_number: "",
    kind: "EXPENSE",
    category: "FUEL",
    description: "Diesel purchase",
    amount: "1200.00",
    is_refund: false,
    quantity_litres: "13.00",
    fuel_fill_type: "FULL",
    odometer_km: "35000.0",
    payment_reference: "FUEL-352",
    incurred_at: "2026-11-18",
    status: "NEEDS_REVIEW",
    review_note:
      "Vehicle identified; choose the correct trip for this truck before reconciliation.",
    raw_data: { vehicle_registration: "KA01AB1042" },
  };
  vi.mocked(apiFetch).mockImplementation(async (path, options) => {
    if (path === "/fleet/trips") return Response.json([trip]);
    if (path === endpoint && options?.method === "POST")
      return Response.json({ rows: [row] });
    if (path === endpoint) return Response.json({ rows: [] });
    if (path === action)
      return Response.json({
        ...row,
        status: "RECONCILED",
        trip_id: trip.id,
        trip_number: trip.trip_number,
      });
    throw new Error(`Unexpected request to ${path}`);
  });

  render(<FreightReconciliationPage />);
  await screen.findByText("No freight rows to show");
  fireEvent.change(screen.getByLabelText("Freight file"), {
    target: { files: [file] },
  });
  expect(await screen.findByText("Current import · fuel.csv")).toBeTruthy();
  const upload = vi
    .mocked(apiFetch)
    .mock.calls.find(
      ([path, options]) => path === endpoint && options?.method === "POST",
    );
  expect((upload?.[1]?.body as FormData).get("file")).toBe(file);

  fireEvent.click(screen.getByRole("button", { name: "Review row" }));
  const dialogName = "Review freight row";
  const dialog = within(screen.getByRole("dialog", { name: dialogName }));
  fireEvent.change(dialog.getByRole("combobox", { name: "Trip" }), {
    target: { value: trip.id },
  });
  fireEvent.click(
    dialog.getByRole("button", { name: "Match and create draft" }),
  );

  expect(
    await screen.findByText(
      "Trip ledger draft created. It still needs approval.",
    ),
  ).toBeTruthy();
  const request = vi
    .mocked(apiFetch)
    .mock.calls.find(([path]) => path === action);
  expect(request?.[1]?.method).toBe("POST");
  expect(JSON.parse(String(request?.[1]?.body))).toMatchObject({
    trip_id: trip.id,
    kind: "EXPENSE",
    category: "FUEL",
    amount: "1200.00",
    incurred_at: "2026-11-18",
    quantity_litres: "13.00",
    fuel_fill_type: "FULL",
    odometer_km: "35000.0",
    payment_reference: "FUEL-352",
  });
  await waitFor(() =>
    expect(screen.queryByRole("dialog", { name: dialogName })).toBeNull(),
  );
  const register = within(
    await screen.findByRole("table", { name: "Imported rows" }),
  );
  expect(register.getByText("Draft created")).toBeTruthy();
  expect(register.getByText(trip.trip_number)).toBeTruthy();
});
