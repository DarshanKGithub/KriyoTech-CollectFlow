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
import ShipmentLinksPage from "./page";

vi.mock("@/lib/api", () => ({ apiFetch: vi.fn() }));

const clipboard = Object.getOwnPropertyDescriptor(navigator, "clipboard");
afterEach(() => {
  cleanup();
  if (clipboard) Object.defineProperty(navigator, "clipboard", clipboard);
  else Reflect.deleteProperty(navigator, "clipboard");
});

it("requires consent for notifications, shares a new link, and removes access when revoked", async () => {
  const endpoint = "/fleet/shipment-links";
  const trip = { id: "trip-1", trip_number: "TRIP-1042" };
  const shareUrl = "https://example.test/portal/shipment/test-token";
  const link = {
    id: "link-1",
    trip: trip.trip_number,
    expires_at: "2099-11-25T05:30:00Z",
    revoked: false,
  };
  const links: (typeof link)[] = [];
  const writeText = vi.fn().mockResolvedValue(undefined);
  Object.defineProperty(navigator, "clipboard", {
    value: { writeText },
    configurable: true,
  });
  vi.mocked(apiFetch).mockImplementation(async (path, options) => {
    if (path !== endpoint) throw new Error(`Unexpected request to ${path}`);
    if (options?.method === "POST") {
      links.push(link);
      return Response.json({
        id: link.id,
        url: shareUrl,
        expires_at: link.expires_at,
      });
    }
    if (options?.method === "DELETE") {
      link.revoked = true;
      return Response.json({ revoked: true });
    }
    return Response.json({ links, trips: [trip] });
  });

  render(<ShipmentLinksPage />);
  const create = screen.getByRole("button", {
    name: "Create tracking link",
  }) as HTMLButtonElement;
  await waitFor(() => expect(create.disabled).toBe(false));
  fireEvent.click(create);
  const creation = within(
    screen.getByRole("dialog", { name: "Create tracking link" }),
  );
  fireEvent.mouseDown(creation.getByRole("combobox", { name: /Shipment/ }));
  fireEvent.click(
    await screen.findByRole("option", { name: trip.trip_number }),
  );
  fireEvent.change(creation.getByRole("textbox", { name: "Customer email" }), {
    target: { value: "dispatch@example.test" },
  });
  const submit = creation.getByRole("button", {
    name: "Create link",
  }) as HTMLButtonElement;
  expect(submit.disabled).toBe(true);
  fireEvent.click(
    creation.getByRole("checkbox", {
      name: "The customer agreed to receive shipment updates.",
    }),
  );
  fireEvent.change(
    creation.getByRole("textbox", { name: /How did the customer agree/ }),
    { target: { value: "Confirmed by email" } },
  );
  fireEvent.click(submit);
  expect(apiFetch).toHaveBeenCalledWith(endpoint, {
    method: "POST",
    body: JSON.stringify({
      trip_id: trip.id,
      notify_email: "dispatch@example.test",
      notify_phone: "",
      customer_consented: true,
      consent_note: "Confirmed by email",
    }),
  });

  const share = within(
    await screen.findByRole("dialog", { name: "Share tracking link" }),
  );
  expect(
    (
      share.getByRole("textbox", {
        name: "Customer tracking link",
      }) as HTMLInputElement
    ).value,
  ).toBe(shareUrl);
  fireEvent.click(share.getByRole("button", { name: "Copy link" }));
  await share.findByText("Link copied to clipboard.");
  expect(writeText).toHaveBeenCalledWith(shareUrl);
  fireEvent.click(share.getByRole("button", { name: "Done" }));
  await waitFor(() =>
    expect(
      screen.queryByRole("dialog", { name: "Share tracking link" }),
    ).toBeNull(),
  );

  const register = within(
    await screen.findByRole("table", { name: "Shipment tracking links" }),
  );
  fireEvent.click(register.getByRole("button", { name: "Revoke access" }));
  const revoke = within(
    screen.getByRole("dialog", { name: "Revoke tracking link?" }),
  );
  fireEvent.click(revoke.getByRole("button", { name: "Revoke link" }));
  await screen.findByText("Shipment link revoked.");
  expect(apiFetch).toHaveBeenCalledWith(endpoint, {
    method: "DELETE",
    body: JSON.stringify({ id: link.id }),
  });
  expect(register.getByText("Revoked")).toBeTruthy();
  expect(register.queryByRole("button", { name: "View link" })).toBeNull();
});
