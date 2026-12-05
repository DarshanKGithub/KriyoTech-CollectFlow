import {
  cleanup,
  fireEvent,
  render,
  screen,
  within,
} from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { apiFetch } from "@/lib/api";
import ArAutomationPage from "./page";

vi.mock("@/lib/api", () => ({ apiFetch: vi.fn() }));
vi.mock("@/components/ready-to-bill-queue", () => ({
  ReadyToBillQueue: () => null,
}));

afterEach(() => {
  cleanup();
  window.history.replaceState(null, "", window.location.pathname);
});

it("opens trip services from a dispatch link and saves the selected contract rate for its order", async () => {
  const customer = { id: "customer-1", name: "Southline Electricals" };
  const order = {
    id: "order-1",
    order_number: "ORD-1042",
    customer,
    status: "ASSIGNED",
    trip_id: "trip-1",
  };
  const trip = {
    id: "trip-1",
    trip_number: "TRIP-1042",
    status: "IN_PROGRESS",
    manifest_items: [{ order_id: order.id }],
  };
  const rate = {
    id: 17,
    code: "UNLOAD",
    name: "Unloading",
    unit: "pallet",
    unit_rate: "120.00",
  };
  const contract = {
    id: 1,
    customer: customer.id,
    reference: "AGR-001",
    starts_on: "2025-01-01",
    ends_on: null,
    freight_rate: "1000.00",
    payment_days: 30,
    rates: [rate],
  };
  const endpoint = `/fleet/ar/trips/${trip.id}/services`;
  let recorded = false;
  vi.mocked(apiFetch).mockImplementation(async (path, options) => {
    if (path === "/fleet/customers") return Response.json([customer]);
    if (path === "/fleet/ar/contracts") return Response.json([contract]);
    if (path === "/fleet/orders") return Response.json([order]);
    if (path === "/fleet/trips") return Response.json([trip]);
    if (path === endpoint && options?.method === "PUT") {
      recorded = true;
      return Response.json({});
    }
    if (path === endpoint)
      return Response.json(
        recorded
          ? [
              {
                id: 3,
                service: rate.name,
                unit: rate.unit,
                quantity: "2.000",
                note: "Rear loading bay",
              },
            ]
          : [],
      );
    throw new Error(`Unexpected request to ${path}`);
  });
  window.history.replaceState(
    null,
    "",
    `?trip=${trip.id}&order=${order.id}#trip-services`,
  );

  render(<ArAutomationPage />);
  const form = within(
    await screen.findByRole("region", { name: "Record trip services" }),
  );
  expect(
    (form.getByRole("combobox", { name: "Trip" }) as HTMLSelectElement).value,
  ).toBe(trip.id);
  expect(
    (form.getByRole("combobox", { name: "Order" }) as HTMLSelectElement).value,
  ).toBe(order.id);
  fireEvent.change(form.getByRole("combobox", { name: "Service" }), {
    target: { value: String(rate.id) },
  });
  fireEvent.change(form.getByRole("spinbutton", { name: /Quantity/ }), {
    target: { value: "2" },
  });
  fireEvent.change(
    form.getByRole("textbox", { name: "Service note (optional)" }),
    { target: { value: "Rear loading bay" } },
  );
  fireEvent.click(form.getByRole("button", { name: "Save service" }));

  const recordedServices = within(
    screen.getByRole("region", { name: "Recorded services" }),
  );
  expect(await recordedServices.findByText("2.000 pallet")).toBeTruthy();
  expect(apiFetch).toHaveBeenCalledWith(endpoint, {
    method: "PUT",
    body: JSON.stringify({
      order_id: order.id,
      rate_id: String(rate.id),
      quantity: "2",
      note: "Rear loading bay",
    }),
  });
});
