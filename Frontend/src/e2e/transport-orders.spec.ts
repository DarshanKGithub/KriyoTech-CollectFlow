import { expect, expectNoPageOverflow, signIn, test } from "./fixtures";

test("opens an accepted quotation from Transport Orders and tracks its booking", async ({
  page,
  api,
  isMobile,
}) => {
  const customer = {
    id: "77c74580-709c-4912-99d4-af4eeeed895b",
    name: "Harbour Logistics",
    status: "ACTIVE",
  };
  const quotation = {
    id: "90a85f44-d2c3-47a4-9496-7c20c13643ed",
    reference: "QT-90A85F44D2C347A494967C20C13643ED",
    title: "Weekly freight",
    company_name: customer.name,
    status: "ACCEPTED",
    state: "ACCEPTED",
    valid_until: "2030-01-20",
    total: "1250.75",
    branch_name: "Main",
    lines: [
      {
        description: "Freight",
        quantity: "1",
        unit_price: "1250.75",
        amount: "1250.75",
      },
    ],
  };
  const order = {
    id: "822008a4-18c5-468b-bb26-790cad5428cc",
    order_number: `ORD-${quotation.reference}`,
    customer,
    origin: "Mumbai",
    destination: "Pune",
    status: "OPEN",
    trip_id: null,
    quotation_reference: quotation.reference,
    agreed_amount: quotation.total,
  };
  const quotationPath = `/commercial/quotations/${quotation.id}`;
  api.reply("/fleet/customers", [customer]);
  api.reply("/commercial/quotations", {
    results: [quotation],
    count: 1,
    next: null,
    previous: null,
  });
  api.reply(quotationPath, quotation);
  await signIn(page);

  async function openSidebarLink(name: string) {
    if (isMobile)
      await page.getByRole("button", { name: "Open navigation menu" }).click();
    await page
      .getByRole("navigation", { name: "Workspace navigation" })
      .getByRole("link", { name, exact: true })
      .click();
  }

  await openSidebarLink("Transport Orders");
  await expect(
    page.getByRole("heading", { name: "Transport orders" }),
  ).toBeVisible();
  await page.getByRole("link", { name: "Create from quotation" }).click();
  await expect(page.getByLabel("Quotation status")).toHaveValue("ACCEPTED");
  await page
    .getByRole("button", { name: `View quotation ${quotation.title}` })
    .click();
  const dialog = page.getByRole("dialog");
  await dialog.getByRole("link", { name: "Create transport order" }).click();
  await expect(dialog.getByLabel("Order number")).toHaveValue(
    order.order_number,
  );
  await expect(
    dialog.getByRole("combobox", { name: "Customer", exact: true }),
  ).toHaveValue(customer.name);
  await expect(dialog.getByLabel("Agreed freight (₹)")).toHaveValue(
    /1,250\.75/,
  );
  await dialog.getByLabel("Pickup location").fill(order.origin);
  await dialog.getByLabel("Delivery location").fill(order.destination);
  await expectNoPageOverflow(page);
  api.reply(`${quotationPath}/order`, order, { method: "POST", status: 201 });
  api.reply("/fleet/orders", [order]);
  const [submit] = await Promise.all([
    page.waitForRequest(
      (request) =>
        request.method() === "POST" &&
        request.url().endsWith(`${quotationPath}/order`),
    ),
    dialog.getByRole("button", { name: "Create order", exact: true }).click(),
  ]);
  expect(submit.postDataJSON()).toMatchObject({
    customer_id: customer.id,
    origin: "Mumbai",
    destination: "Pune",
  });
  await expect(page).toHaveURL(new RegExp(`order=${order.id}$`));
  const row = page
    .getByRole("listitem")
    .filter({ has: page.getByRole("heading", { name: order.order_number }) });
  await expect(row.getByText("Open", { exact: true })).toBeVisible();
  await expect(
    row.getByText(`Quotation ${quotation.reference}`, { exact: true }),
  ).toBeVisible();

  const tripId = "a5700867-7aa0-4fd9-ae1e-36f57b6d25da";
  api.reply("/fleet/orders", [
    { ...order, status: "IN_TRANSIT", trip_id: tripId },
  ]);
  await page.getByRole("button", { name: "Refresh", exact: true }).click();
  await expect(row.getByText("In transit", { exact: true })).toBeVisible();
  api.reply("/fleet/orders", [
    { ...order, status: "DELIVERED", trip_id: tripId },
  ]);
  api.reply(quotationPath, {
    ...quotation,
    transport_order: {
      id: order.id,
      order_number: order.order_number,
      status: "DELIVERED",
    },
  });
  await openSidebarLink("Quotations & Contracts");
  await page
    .getByRole("button", { name: `View quotation ${quotation.title}` })
    .click();
  await dialog.getByRole("link", { name: "Track transport order" }).click();
  await expect(row.getByText("Delivered", { exact: true })).toBeVisible();
  await expectNoPageOverflow(page);
});
