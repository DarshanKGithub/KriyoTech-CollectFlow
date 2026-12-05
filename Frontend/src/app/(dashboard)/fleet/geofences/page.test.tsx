import {
  cleanup,
  fireEvent,
  render,
  screen,
  within,
} from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { apiFetch } from "@/lib/api";
import FleetGeofencesPage from "./page";

vi.mock("@/lib/api", () => ({ apiFetch: vi.fn() }));
vi.mock("./geofence-map-editor", () => ({
  GeofenceMapEditor: () => <div>Boundary map</div>,
}));

afterEach(cleanup);

it("preserves polygon vertices and sends the current boundary version when saving edits", async () => {
  const vertices = [
    [73.85, 18.52],
    [73.86, 18.52],
    [73.86, 18.53],
  ];
  const fence = {
    id: "site-1",
    name: "Pune distribution centre",
    site_type: "WAREHOUSE",
    shape: "POLYGON",
    active: true,
    current_version: 3,
    dwell_alert_minutes: 60,
    geometry: { type: "Polygon", coordinates: [[...vertices, vertices[0]]] },
  };
  const endpoint = "/fleet/geofences";
  const patch = `${endpoint}/${fence.id}`;
  vi.mocked(apiFetch).mockImplementation(async (path, options) => {
    if (path === `${endpoint}?include_inactive=true`)
      return Response.json({ geofences: [fence], has_more: false });
    if (path === "/fleet/geofence-events?limit=50")
      return Response.json({ events: [] });
    if (path === patch && options?.method === "PATCH") {
      fence.current_version += 1;
      return Response.json(fence);
    }
    throw new Error(`Unexpected request to ${path}`);
  });

  render(<FleetGeofencesPage />);
  const register = within(
    screen.getByRole("region", { name: "Site register" }),
  );
  expect(await register.findByText("Polygon · 3 vertices")).toBeTruthy();
  fireEvent.click(register.getByRole("button", { name: "Edit boundary" }));
  const editor = within(
    screen.getByRole("region", { name: `Edit ${fence.name} boundary` }),
  );
  const reason = "Confirmed the facility perimeter.";
  fireEvent.change(
    editor.getByRole("textbox", { name: "Reason for boundary change" }),
    { target: { value: reason } },
  );
  fireEvent.click(
    editor.getByRole("button", { name: "Save new boundary version" }),
  );

  expect(
    await screen.findByText(`Updated ${fence.name} as version 4.`),
  ).toBeTruthy();
  const call = vi
    .mocked(apiFetch)
    .mock.calls.find(
      ([path, options]) => path === patch && options?.method === "PATCH",
    );
  expect(JSON.parse(String(call?.[1]?.body))).toMatchObject({
    expected_version: 3,
    shape: "POLYGON",
    reason,
    geometry: { type: "Polygon", coordinates: [vertices] },
  });
  expect(await register.findByText("Warehouse · Boundary v4")).toBeTruthy();
});
