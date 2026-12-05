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
import FleetCustomersPage from "./page";

vi.mock("@/lib/api", () => ({ apiFetch: vi.fn() }));

afterEach(cleanup);

it("filters customer accounts and saves zero free minutes with the workspace rate", async () => {
  const endpoint = "/fleet/customers";
  const customer = {
    id: "customer-1",
    name: "Southline Electricals",
    contact_name: "Nisha Patel",
    email: "fleet@example.test",
    phone: "9876543210",
    gstin: "29ABCDE1234F1Z5",
    billing_address: "Bengaluru",
    status: "ACTIVE",
    notes: "",
    dock_free_minutes: 30,
    detention_rate_per_hour: "250.00",
  };
  const formerCustomer = {
    ...customer,
    id: "customer-2",
    name: "Northern Supplies",
    status: "INACTIVE",
  };
  vi.mocked(apiFetch).mockImplementation(async (path, options) => {
    if (path === endpoint) return Response.json([customer, formerCustomer]);
    if (path === `${endpoint}/${customer.id}` && options?.method === "PATCH") {
      Object.assign(customer, JSON.parse(String(options.body)));
      return Response.json(customer);
    }
    throw new Error(`Unexpected request to ${path}`);
  });

  render(<FleetCustomersPage />);
  const directory = within(
    await screen.findByRole("table", { name: "Customer directory" }),
  );
  const statusFilters = within(
    screen.getByRole("group", { name: "Filter customers by status" }),
  );
  fireEvent.click(
    statusFilters.getByRole("button", { name: /^Active customers/ }),
  );
  expect(
    directory.queryByRole("rowheader", { name: /Northern Supplies/ }),
  ).toBeNull();
  expect(directory.getByText(customer.gstin)).toBeTruthy();

  fireEvent.click(
    directory.getByRole("button", {
      name: `View details for ${customer.name}`,
    }),
  );
  const details = within(screen.getByRole("dialog", { name: customer.name }));
  fireEvent.click(
    details.getByRole("button", { name: "Edit waiting charges" }),
  );
  const dialogName = "Edit waiting charges";
  const terms = within(screen.getByRole("dialog", { name: dialogName }));
  fireEvent.change(
    terms.getByRole("spinbutton", { name: "Free waiting time (minutes)" }),
    { target: { value: "0" } },
  );
  fireEvent.change(
    terms.getByRole("spinbutton", { name: "Waiting charge (₹ per hour)" }),
    { target: { value: "" } },
  );
  fireEvent.click(terms.getByRole("button", { name: "Save waiting charges" }));

  expect(
    await screen.findByText("Waiting charges saved for future check-ins."),
  ).toBeTruthy();
  expect(apiFetch).toHaveBeenCalledWith(`${endpoint}/${customer.id}`, {
    method: "PATCH",
    body: JSON.stringify({
      dock_free_minutes: 0,
      detention_rate_per_hour: null,
    }),
  });
  await waitFor(() =>
    expect(screen.queryByRole("dialog", { name: dialogName })).toBeNull(),
  );
  expect(directory.getByText("Free time · 0 min")).toBeTruthy();
  expect(directory.getByText("Charge · Workspace default")).toBeTruthy();
});
