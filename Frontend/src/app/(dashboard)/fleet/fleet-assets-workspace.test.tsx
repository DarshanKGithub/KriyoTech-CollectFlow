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
import FleetFeatureRoute from "./[feature]/page";

vi.mock("next/navigation", () => ({
  useParams: () => ({ feature: "trucks" }),
  usePathname: () => "/fleet/trucks",
}));
vi.mock("@/lib/api", () => ({ apiFetch: vi.fn() }));

afterEach(cleanup);

it("registers a vehicle and a driver through their respective Fleet directory views", async () => {
  const vehicles = [
    {
      id: "truck-1",
      registration_number: "KA01AB1042",
      status: "ACTIVE",
      make_model: "Tata 407",
    },
  ];
  const drivers = [{ id: "driver-1", name: "Meera Rao", status: "ACTIVE" }];
  const fetch = vi.mocked(apiFetch);
  fetch.mockImplementation(async (path, options) => {
    if (path === "/fleet/vehicles") {
      if (options?.method === "POST") {
        vehicles.push({
          ...JSON.parse(String(options.body)),
          id: "truck-2",
          status: "ACTIVE",
        });
        return Response.json({}, { status: 201 });
      }
      return Response.json(vehicles);
    }
    if (path === "/fleet/drivers") {
      if (options?.method === "POST") {
        drivers.push({
          ...JSON.parse(String(options.body)),
          id: "driver-2",
          status: "ACTIVE",
        });
        return Response.json({}, { status: 201 });
      }
      return Response.json(drivers);
    }
    if (path === "/users") return Response.json([]);
    throw new Error(`Unexpected request to ${path}`);
  });

  render(<FleetFeatureRoute />);
  expect(
    await screen.findByRole("rowheader", { name: /KA01AB1042/ }),
  ).toBeTruthy();
  fireEvent.change(screen.getByRole("textbox", { name: "Search vehicles" }), {
    target: { value: "missing" },
  });
  expect(screen.queryByRole("rowheader", { name: /KA01AB1042/ })).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "Clear search" }));

  const addVehicle = screen.getByRole("button", { name: "Add vehicle" });
  fireEvent.click(addVehicle);
  const dialogName = "Register a vehicle";
  fireEvent.click(
    within(screen.getByRole("dialog", { name: dialogName })).getByRole(
      "button",
      { name: "Cancel" },
    ),
  );
  await waitFor(() =>
    expect(screen.queryByRole("dialog", { name: dialogName })).toBeNull(),
  );

  fireEvent.click(addVehicle);
  const vehicleForm = within(screen.getByRole("dialog", { name: dialogName }));
  fireEvent.change(
    vehicleForm.getByRole("textbox", { name: "Registration number" }),
    { target: { value: "MH01AB6000" } },
  );
  const vehicleType = vehicleForm.getByRole("combobox", {
    name: "Vehicle type",
  });
  fireEvent.keyDown(vehicleType, { key: "ArrowDown" });
  fireEvent.click(await screen.findByRole("option", { name: "Rigid" }));
  fireEvent.click(vehicleForm.getByRole("button", { name: "Save vehicle" }));
  await waitFor(() =>
    expect(screen.queryByRole("dialog", { name: dialogName })).toBeNull(),
  );
  expect(
    await screen.findByRole("rowheader", { name: "MH01AB6000" }),
  ).toBeTruthy();
  const vehiclePost = fetch.mock.calls.find(
    ([path, options]) =>
      path === "/fleet/vehicles" && options?.method === "POST",
  );
  expect(JSON.parse(String(vehiclePost?.[1]?.body))).toMatchObject({
    registration_number: "MH01AB6000",
    vehicle_type: "RIGID",
  });

  fireEvent.click(screen.getByRole("button", { name: "Drivers" }));
  expect(screen.getByRole("rowheader", { name: "Meera Rao" })).toBeTruthy();
  const addDriver = screen.getByRole("button", { name: "Add driver" });
  fireEvent.click(addDriver);
  const driverDialogName = "Add a driver";
  fireEvent.click(
    within(screen.getByRole("dialog", { name: driverDialogName })).getByRole(
      "button",
      { name: "Cancel" },
    ),
  );
  await waitFor(() =>
    expect(screen.queryByRole("dialog", { name: driverDialogName })).toBeNull(),
  );

  fireEvent.click(addDriver);
  const driverForm = within(
    screen.getByRole("dialog", { name: driverDialogName }),
  );
  fireEvent.change(driverForm.getByRole("textbox", { name: "Full name" }), {
    target: { value: "Nisha Patel" },
  });
  fireEvent.click(driverForm.getByRole("button", { name: "Save driver" }));
  await waitFor(() =>
    expect(screen.queryByRole("dialog", { name: driverDialogName })).toBeNull(),
  );
  expect(
    await screen.findByRole("rowheader", { name: "Nisha Patel" }),
  ).toBeTruthy();
});
