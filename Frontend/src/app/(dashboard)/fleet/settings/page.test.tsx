import {
  cleanup,
  fireEvent,
  render,
  screen,
  within,
} from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { apiFetch } from "@/lib/api";
import FleetSettingsPage from "./page";

vi.mock("@/lib/api", () => ({ apiFetch: vi.fn() }));

afterEach(cleanup);

it("saves only the submitted section and keeps changes in the other forms", async () => {
  const endpoint = "/fleet/reminder-settings";
  const current = {
    low_margin_percent: "10",
    fuel_efficiency_tolerance_percent: "20",
    fuel_price_per_litre_alert: "120",
    fuel_cost_per_km_alert: "20",
    route_distance_anomaly_factor: "1.5",
    auto_prepare_settlements: false,
    recipient_roles: ["OWNER"],
    escalation_hours: 24,
    channels: ["IN_APP"],
    dock_free_minutes: 60,
    detention_rate_per_hour: "500.00",
    route_eta_enabled: false,
  };
  vi.mocked(apiFetch).mockImplementation(async (path, options) => {
    if (path !== endpoint) throw new Error(`Unexpected request to ${path}`);
    if (options?.method === "PATCH")
      Object.assign(current, JSON.parse(String(options.body)));
    return Response.json(current);
  });

  render(<FleetSettingsPage />);
  const reminders = within(
    await screen.findByRole("form", { name: "Reminders and follow-ups" }),
  );
  const alerts = within(screen.getByRole("form", { name: "Alert thresholds" }));
  const defaults = within(screen.getByRole("form", { name: "Fleet defaults" }));

  const escalation = reminders.getByRole("spinbutton", {
    name: "Repeat escalation after (hours)",
  }) as HTMLInputElement;
  fireEvent.change(escalation, { target: { value: "36" } });
  fireEvent.change(
    alerts.getByRole("spinbutton", { name: "Low trip margin (%)" }),
    { target: { value: "15" } },
  );
  fireEvent.click(
    defaults.getByRole("switch", {
      name: /Prepare monthly salary drafts automatically/,
    }),
  );
  fireEvent.click(alerts.getByRole("button", { name: "Save changes" }));

  expect(await alerts.findByText("Changes saved.")).toBeTruthy();
  expect(apiFetch).toHaveBeenCalledWith(endpoint, {
    method: "PATCH",
    body: JSON.stringify({ low_margin_percent: "15" }),
  });
  expect(escalation.value).toBe("36");
  expect(reminders.getByText("Unsaved changes")).toBeTruthy();
  expect(defaults.getByText("Unsaved changes")).toBeTruthy();

  fireEvent.click(reminders.getByRole("button", { name: "Save changes" }));
  expect(await reminders.findByText("Changes saved.")).toBeTruthy();
  expect(apiFetch).toHaveBeenCalledWith(endpoint, {
    method: "PATCH",
    body: JSON.stringify({ escalation_hours: 36 }),
  });
  expect(defaults.getByText("Unsaved changes")).toBeTruthy();
});
