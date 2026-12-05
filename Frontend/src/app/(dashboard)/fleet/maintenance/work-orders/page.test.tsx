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
import MaintenanceWorkOrdersPage from "./page";

vi.mock("@/lib/api", () => ({ apiFetch: vi.fn() }));

afterEach(cleanup);

it("applies the status and search to the server and saves a draft workshop window", async () => {
  const endpoint = "/fleet/maintenance/work-orders";
  const schedule = `${endpoint}/draft-1/schedule`;
  const workshop = "Central Workshop";
  const starts = "2026-11-20T09:00";
  const ends = "2026-11-20T11:00";
  const order = {
    id: "draft-1",
    truck: "KA01AB1042",
    description: "Routine oil service",
    category: "Routine service",
    status: "DRAFT",
    source_service_date: "2026-08-10",
    due_odometer_km: "40000",
    trigger_odometer_km: "40050",
    starts_at: null as string | null,
    ends_at: null as string | null,
    workshop: "",
    notes: "",
    cancellation_reason: "",
    completed_service_id: null,
  };
  vi.mocked(apiFetch).mockImplementation(async (path, options) => {
    if (path === schedule && options?.method === "POST") {
      Object.assign(order, JSON.parse(String(options.body)));
      return Response.json(order);
    }
    if (path.startsWith(`${endpoint}?`)) {
      return Response.json({
        count: 1,
        next: null,
        previous: null,
        results: [order],
        permissions: { edit: true, approve: false, complete: true },
      });
    }
    throw new Error(`Unexpected request to ${path}`);
  });

  render(<MaintenanceWorkOrdersPage />);
  expect(
    await screen.findByRole("heading", { name: order.truck }),
  ).toBeTruthy();
  fireEvent.click(
    within(screen.getByRole("group", { name: "Filter by status" })).getByRole(
      "button",
      { name: "Draft" },
    ),
  );
  fireEvent.change(
    screen.getByRole("searchbox", { name: "Search work orders" }),
    { target: { value: "oil service" } },
  );
  fireEvent.click(screen.getByRole("button", { name: "Search" }));
  expect(apiFetch).toHaveBeenCalledWith(
    `${endpoint}?page=1&status=DRAFT&q=oil+service`,
    { cache: "no-store" },
  );

  fireEvent.click(
    await screen.findByRole("button", { name: "Set workshop window" }),
  );
  const dialogName = "Set workshop window";
  const dialog = within(screen.getByRole("dialog", { name: dialogName }));
  expect(
    dialog.getByText(`${order.truck} · ${order.description}`),
  ).toBeTruthy();
  fireEvent.change(dialog.getByLabelText("Workshop"), {
    target: { value: workshop },
  });
  fireEvent.change(dialog.getByLabelText("Start"), {
    target: { value: starts },
  });
  fireEvent.change(dialog.getByLabelText("End"), { target: { value: ends } });
  fireEvent.click(dialog.getByRole("button", { name: dialogName }));

  expect(
    await screen.findByText("Workshop window saved for review."),
  ).toBeTruthy();
  expect(apiFetch).toHaveBeenCalledWith(schedule, {
    method: "POST",
    body: JSON.stringify({
      workshop,
      starts_at: new Date(starts).toISOString(),
      ends_at: new Date(ends).toISOString(),
      notes: "",
    }),
  });
  await waitFor(() =>
    expect(screen.queryByRole("dialog", { name: dialogName })).toBeNull(),
  );
  expect(await screen.findByText(workshop)).toBeTruthy();
  expect(screen.queryByRole("button", { name: "Approve booking" })).toBeNull();
});
