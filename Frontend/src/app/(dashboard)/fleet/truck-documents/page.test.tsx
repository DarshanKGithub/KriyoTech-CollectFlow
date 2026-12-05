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
import TruckDocumentsPage from "./page";
import TruckDocumentDetailPage from "./[vehicleId]/page";

vi.mock("@/lib/api", () => ({ apiFetch: vi.fn() }));

afterEach(cleanup);

it("links registered vehicles to their document pages and scopes the open register to one vehicle", async () => {
  const vehicle = {
    id: "truck-1",
    registration_number: "KA01AB1042",
    make_model: "Tata 407",
  };
  const secondVehicle = { id: "truck-2", registration_number: "KA01AB2071" };
  const vehicleWithoutDocuments = {
    id: "truck-3",
    registration_number: "KA01AB3090",
  };
  const baseDocument = {
    vehicle_id: vehicle.id,
    registration_number: vehicle.registration_number,
    document_number: "",
    issued_on: null,
    notes: "",
  };
  const documents = [
    {
      ...baseDocument,
      id: "doc-1",
      kind_label: "Permit",
      filename: "permit.pdf",
      expires_on: null,
      days_until_expiry: null,
      status: "NO_EXPIRY",
    },
    {
      ...baseDocument,
      id: "doc-2",
      kind_label: "Insurance",
      filename: "insurance.pdf",
      expires_on: "2026-11-01",
      days_until_expiry: -17,
      status: "EXPIRED",
    },
    {
      ...baseDocument,
      id: "doc-3",
      vehicle_id: secondVehicle.id,
      registration_number: secondVehicle.registration_number,
      kind_label: "Road tax",
      filename: "tax.pdf",
      expires_on: null,
      days_until_expiry: null,
      status: "NO_EXPIRY",
    },
  ];
  const detailEndpoint = `/fleet/vehicle-documents?vehicle_id=${vehicle.id}`;
  vi.mocked(apiFetch).mockImplementation(async (path) => {
    if (path === "/fleet/vehicles")
      return Response.json([vehicle, secondVehicle, vehicleWithoutDocuments]);
    if (path === "/fleet/vehicle-documents" || path === detailEndpoint)
      return Response.json(documents);
    throw new Error(`Unexpected request to ${path}`);
  });

  const directory = render(<TruckDocumentsPage />);
  const truck = await screen.findByRole("link", {
    name: /KA01AB1042.*2 documents/,
  });
  expect(truck.getAttribute("href")).toBe("/fleet/truck-documents/truck-1");
  expect(
    screen
      .getByRole("link", { name: /KA01AB2071.*1 document/ })
      .getAttribute("href"),
  ).toBe("/fleet/truck-documents/truck-2");
  expect(
    screen
      .getByRole("link", { name: /KA01AB3090.*0 documents/ })
      .getAttribute("href"),
  ).toBe("/fleet/truck-documents/truck-3");
  expect(screen.queryByRole("table")).toBeNull();
  directory.unmount();

  render(
    await TruckDocumentDetailPage({
      params: Promise.resolve({ vehicleId: vehicle.id }),
    }),
  );
  const register = within(
    await screen.findByRole("table", { name: "Saved documents" }),
  );
  expect(apiFetch).toHaveBeenCalledWith(detailEndpoint);
  expect(
    screen.getByRole("heading", {
      name: vehicle.registration_number,
      level: 1,
    }),
  ).toBeTruthy();
  expect(
    screen.getByRole("link", { name: "All vehicles" }).getAttribute("href"),
  ).toBe("/fleet/truck-documents");
  expect(
    register.getAllByRole("rowheader").map((cell) => cell.textContent),
  ).toEqual(["Insurance", "Permit"]);

  const status = screen.getByRole("combobox", {
    name: "Filter by document status",
  });
  fireEvent.click(screen.getByRole("button", { name: /^Expired/ }));
  expect((status as HTMLSelectElement).value).toBe("EXPIRED");
  expect(register.queryByRole("rowheader", { name: "Permit" })).toBeNull();

  fireEvent.change(status, { target: { value: "NO_EXPIRY" } });
  expect(register.getByRole("rowheader", { name: "Permit" })).toBeTruthy();
  expect(register.queryByRole("rowheader", { name: "Insurance" })).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "Clear filters" }));
  expect(register.getByRole("rowheader", { name: "Insurance" })).toBeTruthy();

  fireEvent.click(screen.getByRole("button", { name: "Add document" }));
  const dialogName = "Add a vehicle document";
  const dialog = within(screen.getByRole("dialog", { name: dialogName }));
  expect(dialog.getByText(vehicle.registration_number)).toBeTruthy();
  const upload = dialog.getByLabelText(/Document file/) as HTMLInputElement;
  const save = dialog.getByRole("button", {
    name: "Save document",
  }) as HTMLButtonElement;
  expect(save.form).toBe(upload.form);
  expect(upload.required).toBe(true);
  expect(new FormData(save.form!).get("vehicle_id")).toBe(vehicle.id);

  fireEvent.click(dialog.getByRole("button", { name: "Cancel" }));
  await waitFor(() =>
    expect(screen.queryByRole("dialog", { name: dialogName })).toBeNull(),
  );
});
