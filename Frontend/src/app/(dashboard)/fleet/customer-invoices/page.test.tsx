import {
  cleanup,
  fireEvent,
  render,
  screen,
  within,
} from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { apiFetch } from "@/lib/api";
import TransportCustomerInvoicesPage from "./page";

vi.mock("@/lib/api", () => ({ apiFetch: vi.fn() }));
vi.mock("@/components/live-data", () => ({ LiveData: () => null }));

afterEach(cleanup);

it("keeps the payment and its request key after a failed response and updates the balance on retry", async () => {
  const endpoint = "/fleet/customer-invoices";
  const invoice = {
    id: "invoice-1",
    invoice_number: "TR-1042",
    customer: { id: "customer-1", name: "Southline Electricals" },
    order: { id: "order-1", order_number: "ORD-1042" },
    trip: { id: "trip-1", trip_number: "TRIP-1042" },
    invoice_date: "2026-11-18",
    due_date: null,
    amount: "120.00",
    paid_amount: "0.00",
    outstanding_amount: "120.00",
    status: "ISSUED",
    collections: [],
  };
  const requests: string[] = [];
  vi.mocked(apiFetch).mockImplementation(async (path, options) => {
    if (path === "/fleet/orders" || path === "/fleet/trips")
      return Response.json([]);
    if (path === `${endpoint}/collection-accounts`)
      return Response.json([
        { id: "bank-1", name: "Operating account", currency: "INR" },
      ]);
    if (path === endpoint) return Response.json([invoice]);
    if (
      path === `${endpoint}/${invoice.id}/collections` &&
      options?.method === "POST"
    ) {
      requests.push(String(options.body));
      if (requests.length === 1) throw new Error("Connection lost.");
      Object.assign(invoice, {
        status: "PARTIALLY_PAID",
        paid_amount: "35.00",
        outstanding_amount: "85.00",
        collections: [
          {
            id: "payment-1",
            amount: "35.00",
            received_date: "2026-11-18",
            method: "BANK",
            reference: "TXN-352",
            source_account: "bank-1",
            currency: "INR",
          },
        ],
      });
      return Response.json(invoice);
    }
    throw new Error(`Unexpected request to ${path}`);
  });

  render(<TransportCustomerInvoicesPage />);
  const register = within(
    screen.getByRole("region", { name: "Invoice register" }),
  );
  fireEvent.click(
    await register.findByRole("button", { name: "Record payment" }),
  );
  const payment = within(
    register.getByRole("form", {
      name: `Record payment for ${invoice.invoice_number}`,
    }),
  );
  fireEvent.change(
    payment.getByRole("spinbutton", { name: "Received amount (₹)" }),
    { target: { value: "35.00" } },
  );
  fireEvent.change(
    payment.getByRole("combobox", { name: "Receiving bank account" }),
    { target: { value: "bank-1" } },
  );
  fireEvent.change(
    payment.getByRole("textbox", { name: "Payment reference" }),
    { target: { value: "TXN-352" } },
  );
  const submit = payment.getByRole("button", { name: "Record collection" });
  fireEvent.click(submit);
  expect(await payment.findByText("Connection lost.")).toBeTruthy();
  fireEvent.click(submit);

  expect(await screen.findByText("Customer collection recorded.")).toBeTruthy();
  expect(requests).toHaveLength(2);
  expect(requests[0]).toBe(requests[1]);
  expect(JSON.parse(requests[0])).toMatchObject({
    amount: "35.00",
    method: "BANK",
    source_account_id: "bank-1",
    currency: "INR",
    reference: "TXN-352",
    idempotency_key: expect.any(String),
  });
  expect(await register.findByText("₹85.00")).toBeTruthy();
  fireEvent.click(register.getByRole("button", { name: "Invoice details" }));
  expect(register.getByText(/Operating account · TXN-352/)).toBeTruthy();
});

it("creates and issues a draft from an eligible delivered order", async () => {
  const endpoint = "/fleet/customer-invoices";
  const order = {
    id: "order-2",
    order_number: "ORD-2042",
    customer: { id: "customer-1", name: "Southline Electricals" },
    trip_id: "trip-2",
    origin: "Bengaluru",
    destination: "Mysuru",
    status: "DELIVERED",
    agreed_amount: "240.00",
  };
  const invoice = {
    id: "invoice-2",
    invoice_number: "TR-ORD-2042",
    customer: order.customer,
    order,
    trip: { id: order.trip_id, trip_number: "TRIP-2042" },
    invoice_date: "2026-11-18",
    due_date: "2026-11-30",
    amount: "240.00",
    paid_amount: "0.00",
    outstanding_amount: "240.00",
    status: "DRAFT",
    collections: [],
  };
  const invoices: (typeof invoice)[] = [];
  vi.mocked(apiFetch).mockImplementation(async (path, options) => {
    if (path === "/fleet/orders") return Response.json([order]);
    if (path === "/fleet/trips")
      return Response.json([
        {
          ...invoice.trip,
          delivery_at: "2026-11-18T10:00:00Z",
          delivery_proof_name: "pod.pdf",
        },
      ]);
    if (path === `${endpoint}/collection-accounts`) return Response.json([]);
    if (path === endpoint && options?.method === "POST") {
      invoices.push(invoice);
      return Response.json(invoice);
    }
    if (path === endpoint) return Response.json(invoices);
    if (
      path === `${endpoint}/${invoice.id}/issue` &&
      options?.method === "POST"
    ) {
      invoice.status = "ISSUED";
      return Response.json(invoice);
    }
    throw new Error(`Unexpected request to ${path}`);
  });

  render(<TransportCustomerInvoicesPage />);
  fireEvent.click(await screen.findByText("Manual invoice entry"));
  fireEvent.click(screen.getByRole("button", { name: "Create draft invoice" }));
  const draft = within(
    screen.getByRole("dialog", { name: "Create draft invoice" }),
  );
  expect(
    (
      draft.getByRole("textbox", {
        name: "Customer invoice number",
      }) as HTMLInputElement
    ).value,
  ).toBe(invoice.invoice_number);
  fireEvent.change(draft.getByLabelText("Payment due date"), {
    target: { value: invoice.due_date },
  });
  fireEvent.click(draft.getByRole("button", { name: "Create draft" }));
  expect(
    await screen.findByRole("heading", { name: invoice.invoice_number }),
  ).toBeTruthy();
  expect(apiFetch).toHaveBeenCalledWith(endpoint, {
    method: "POST",
    body: JSON.stringify({
      trip_id: order.trip_id,
      order_id: order.id,
      invoice_number: invoice.invoice_number,
      due_date: invoice.due_date,
    }),
  });

  fireEvent.click(await screen.findByRole("button", { name: "Issue invoice" }));
  expect(
    await screen.findByRole("button", { name: "Record payment" }),
  ).toBeTruthy();
  expect(apiFetch).toHaveBeenCalledWith(`${endpoint}/${invoice.id}/issue`, {
    method: "POST",
    body: "{}",
  });
});
