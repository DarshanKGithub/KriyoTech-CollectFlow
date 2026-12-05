import {
  cleanup,
  fireEvent,
  render,
  screen,
  within,
} from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { apiFetch } from "@/lib/api";
import LogisticsDocumentsPage from "./page";

vi.mock("@/lib/api", () => ({ apiFetch: vi.fn() }));

afterEach(cleanup);

it("reviews a proof of delivery, validates field edits, and links it to the selected trip", async () => {
  const endpoint = "/fleet/logistics-documents";
  const trip = {
    id: "trip-1",
    trip_number: "TRIP-1042",
    origin: "Bengaluru",
    destination: "Mysuru",
  };
  const row = {
    id: "document-1",
    filename: "delivery-proof.pdf",
    kind: "PROOF_OF_DELIVERY",
    status: "NEEDS_REVIEW",
    trip_id: null,
    trip_number: "",
    order_id: null,
    order_number: "",
    fields: { received_by: "M. Rao" },
    confidence: { received_by: 0.72 },
    warnings: ["Check the receiver name."],
    created_at: "2026-11-18T05:30:00Z",
  };
  vi.mocked(apiFetch).mockImplementation(async (path, options) => {
    if (path === endpoint) return Response.json([row]);
    if (path === "/fleet/trips") return Response.json([trip]);
    if (path === "/fleet/orders") return Response.json([]);
    if (path === `${endpoint}/${row.id}/review` && options?.method === "POST") {
      const { fields } = JSON.parse(String(options.body));
      return Response.json({
        ...row,
        status: "CONFIRMED",
        trip_id: trip.id,
        trip_number: trip.trip_number,
        fields,
      });
    }
    throw new Error(`Unexpected request to ${path}`);
  });

  render(<LogisticsDocumentsPage />);
  const register = within(
    await screen.findByRole("table", { name: "Saved documents" }),
  );
  fireEvent.click(register.getByRole("button", { name: "Review document" }));
  const dialog = within(
    screen.getByRole("dialog", { name: "Review document" }),
  );
  expect(dialog.getByText("72% extraction confidence")).toBeTruthy();
  expect(dialog.getByText("Check the receiver name.")).toBeTruthy();
  fireEvent.mouseDown(dialog.getByRole("combobox", { name: "Trip" }));
  fireEvent.click(await screen.findByRole("option", { name: /TRIP-1042/ }));
  fireEvent.click(dialog.getByText("Edit or add document fields"));
  const fields = dialog.getByRole("textbox", {
    name: "Document fields (JSON)",
  });
  const submit = dialog.getByRole("button", { name: "Confirm document" });
  fireEvent.change(fields, { target: { value: "[]" } });
  fireEvent.click(submit);
  expect(
    dialog.getByText("Enter the document fields as a valid JSON object."),
  ).toBeTruthy();
  expect(
    vi
      .mocked(apiFetch)
      .mock.calls.some(([, options]) => options?.method === "POST"),
  ).toBe(false);

  const corrected = { received_by: "Meera Rao" };
  fireEvent.change(fields, { target: { value: JSON.stringify(corrected) } });
  fireEvent.click(submit);
  await screen.findByText(
    "Document confirmed and attached to the trip as proof of delivery.",
  );
  expect(apiFetch).toHaveBeenCalledWith(`${endpoint}/${row.id}/review`, {
    method: "POST",
    body: JSON.stringify({
      trip_id: trip.id,
      order_id: "",
      fields: corrected,
      confirm: true,
    }),
  });
  expect(register.getByText("Confirmed")).toBeTruthy();
  expect(register.getByText(`Trip ${trip.trip_number}`)).toBeTruthy();
});
