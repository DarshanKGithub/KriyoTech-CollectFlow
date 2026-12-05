import {
  cleanup,
  fireEvent,
  render,
  screen,
  within,
} from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { CreateTripWorkspace } from "./create-trip-workspace";

afterEach(cleanup);

it("previews a linked order's route and submits the selected resources and any route override", async () => {
  const capture = vi.fn();
  render(
    <CreateTripWorkspace
      vehicles={[
        { id: "truck-1", registration_number: "KA01AB1042", status: "ACTIVE" },
      ]}
      drivers={[{ id: "driver-1", name: "Meera Rao", status: "ACTIVE" }]}
      orders={[
        {
          id: "order-1",
          order_number: "ORD-1042",
          customer: { name: "Example Customer" },
          origin: "Mumbai",
          destination: "Pune",
        },
      ]}
      loading={false}
      saving={false}
      message=""
      onRefresh={async () => {}}
      onSubmit={(event) => {
        event.preventDefault();
        capture(Object.fromEntries(new FormData(event.currentTarget)));
      }}
    />,
  );

  async function choose(label: string, option: string | RegExp) {
    const field = screen.getByRole("combobox", { name: label });
    fireEvent.keyDown(field, { key: "ArrowDown" });
    fireEvent.click(await screen.findByRole("option", { name: option }));
  }

  await choose("Transport order", /ORD-1042/);
  await choose("Truck", "KA01AB1042");
  await choose("Driver", "Meera Rao");
  fireEvent.change(screen.getByRole("textbox", { name: "Trip number" }), {
    target: { value: "TRIP-1042" },
  });
  fireEvent.change(screen.getByRole("textbox", { name: /Pickup location/ }), {
    target: { value: "Navi Mumbai" },
  });

  const preview = within(screen.getByRole("region", { name: "Trip preview" }));
  expect(preview.getByText("Navi Mumbai")).toBeTruthy();
  expect(preview.getByText("Pune")).toBeTruthy();
  expect(preview.getByText("KA01AB1042")).toBeTruthy();
  expect(preview.getByText("Meera Rao")).toBeTruthy();

  fireEvent.click(screen.getByRole("button", { name: "Create trip" }));
  expect(capture).toHaveBeenCalledWith(
    expect.objectContaining({
      trip_number: "TRIP-1042",
      transport_order_id: "order-1",
      vehicle_id: "truck-1",
      driver_id: "driver-1",
      origin: "Navi Mumbai",
      destination: "",
    }),
  );
});
