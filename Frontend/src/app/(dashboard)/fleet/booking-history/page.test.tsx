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
import BookingHistory from "./page";

vi.mock("@/lib/api", () => ({ apiFetch: vi.fn() }));

afterEach(cleanup);

it("filters bookings by status and records a cancellation reason for the selected booking", async () => {
  const endpoint = "/fleet/booking-history";
  const booked = {
    id: "booked-1",
    status: "BOOKED",
    order: "ORD-1042",
    customer: "Southline Electricals",
    truck: "KA01AB1042",
    proposed_amount: "1200.00",
    accepted_amount: "1100.00",
    trip: "TRIP-1042",
    notes: "Pickup at the rear loading bay.",
    updated_at: "2026-11-18T05:30:00Z",
  };
  const waiting = {
    ...booked,
    id: "offer-2",
    status: "OFFERED",
    order: "ORD-2042",
    customer: "Northern Supplies",
    trip: null,
    accepted_amount: null,
  };
  const cancelEndpoint = `${endpoint}/${booked.id}/cancel`;
  vi.mocked(apiFetch).mockImplementation(async (path, options) => {
    if (path === endpoint) return Response.json([booked, waiting]);
    if (path === cancelEndpoint && options?.method === "POST") {
      booked.status = "CANCELLED";
      return Response.json({ status: booked.status });
    }
    throw new Error(`Unexpected request to ${path}`);
  });

  render(<BookingHistory />);
  await screen.findByRole("heading", { name: booked.customer });
  const filters = within(
    screen.getByRole("group", { name: "Filter bookings by status" }),
  );
  fireEvent.click(filters.getByRole("button", { name: /^Booked/ }));
  expect(screen.queryByRole("heading", { name: waiting.customer })).toBeNull();
  expect(screen.getByText("₹1,100.00")).toBeTruthy();

  fireEvent.click(screen.getByLabelText(`Booking details for ${booked.order}`));
  fireEvent.click(
    screen.getByRole("button", { name: "Cancel unstarted booking" }),
  );
  const dialogName = "Cancel booking?";
  const dialog = within(screen.getByRole("dialog", { name: dialogName }));
  expect(
    (
      dialog.getByRole("button", {
        name: "Cancel booking",
      }) as HTMLButtonElement
    ).disabled,
  ).toBe(true);
  fireEvent.change(
    dialog.getByRole("textbox", { name: "Cancellation reason" }),
    { target: { value: "  Customer rescheduled  " } },
  );
  fireEvent.click(dialog.getByRole("button", { name: "Cancel booking" }));

  expect(
    await screen.findByText("Booking cancelled. The order is open again."),
  ).toBeTruthy();
  expect(apiFetch).toHaveBeenCalledWith(cancelEndpoint, {
    method: "POST",
    body: JSON.stringify({ reason: "Customer rescheduled" }),
  });
  await waitFor(() =>
    expect(screen.queryByRole("dialog", { name: dialogName })).toBeNull(),
  );
  fireEvent.click(filters.getByRole("button", { name: /^Cancelled/ }));
  expect(screen.getByText("TRIP-1042 · Cancelled trip")).toBeTruthy();
});
