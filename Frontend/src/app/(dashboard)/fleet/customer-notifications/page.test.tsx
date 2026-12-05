import {
  cleanup,
  fireEvent,
  render,
  screen,
  within,
} from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { apiFetch } from "@/lib/api";
import CustomerNotifications from "./page";

vi.mock("@/lib/api", () => ({ apiFetch: vi.fn() }));

afterEach(cleanup);

it("distinguishes provider acceptance from sent updates and requires verification before a retry", async () => {
  const endpoint = "/fleet/customer-notifications";
  const failed = {
    id: "notice-1",
    channel: "WHATSAPP",
    status: "FAILED",
    event: "status:DELIVERED",
    attempts: 2,
    last_error: "WhatsApp reported delivery failure.",
    provider_reference: "msg-102",
    trip_number: "TRIP-1042",
    order_number: "ORD-1042",
    updated_at: "2026-11-18T05:30:00Z",
  };
  const accepted = {
    ...failed,
    id: "notice-2",
    channel: "EMAIL",
    status: "ACCEPTED",
    event: "status:IN_TRANSIT",
    trip_number: "TRIP-2042",
    order_number: "ORD-2042",
    last_error: "",
    provider_reference: "msg-204",
  };
  vi.mocked(apiFetch).mockImplementation(async (path, options) => {
    if (path !== endpoint) throw new Error(`Unexpected request to ${path}`);
    if (options?.method === "POST") {
      failed.status = "PENDING";
      return Response.json({ status: failed.status });
    }
    return Response.json({
      email_configured: true,
      whatsapp_configured: true,
      google_routes_configured: false,
      notices: [failed, accepted],
    });
  });

  render(<CustomerNotifications />);
  await screen.findByRole("table", { name: "Shipment updates" });
  const register = () =>
    within(screen.getByRole("table", { name: "Shipment updates" }));
  const filters = within(
    screen.getByRole("group", { name: "Filter shipment updates by outcome" }),
  );
  fireEvent.click(filters.getByRole("button", { name: /^Sent/ }));
  expect(screen.getByText("No matching updates")).toBeTruthy();
  fireEvent.click(filters.getByRole("button", { name: /^Provider accepted/ }));
  expect(register().getByText("Provider accepted")).toBeTruthy();
  expect(register().queryByRole("button", { name: "Review retry" })).toBeNull();

  fireEvent.click(filters.getByRole("button", { name: /^Failed/ }));
  fireEvent.click(register().getByRole("button", { name: "Review retry" }));
  const dialog = within(
    screen.getByRole("dialog", { name: "Review delivery retry" }),
  );
  const submit = dialog.getByRole("button", {
    name: "Queue retry",
  }) as HTMLButtonElement;
  fireEvent.change(dialog.getByRole("textbox", { name: "Reason for retry" }), {
    target: { value: "  Checked delivery logs  " },
  });
  expect(submit.disabled).toBe(true);
  fireEvent.click(
    dialog.getByRole("checkbox", { name: /I checked the provider logs/ }),
  );
  expect(submit.disabled).toBe(false);
  fireEvent.click(submit);

  expect(
    await screen.findByText("Another delivery attempt has been queued."),
  ).toBeTruthy();
  expect(apiFetch).toHaveBeenCalledWith(endpoint, {
    method: "POST",
    body: JSON.stringify({
      notice_id: failed.id,
      reason: "Checked delivery logs",
      provider_checked: true,
    }),
  });
  fireEvent.click(await screen.findByRole("button", { name: "Clear filters" }));
  expect(await screen.findByText("Queued")).toBeTruthy();
});
