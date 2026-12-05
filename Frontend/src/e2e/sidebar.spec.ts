import { expect, expectNoPageOverflow, signIn, test } from "./fixtures";

test("lists every sidebar area and opens the Warehouse and Accounting registers", async ({
  page,
  api,
  isMobile,
}) => {
  const result = (row: Record<string, string>) => ({
    count: 1,
    next: null,
    previous: null,
    results: [{ id: "sample", ...row }],
  });
  api.reply(
    "/warehouse/balances",
    result({
      stock_item__code: "FILTER-1",
      stock_item__name: "Oil filter",
      quantity_available: "8.000000",
    }),
  );
  api.reply(
    "/warehouse/items",
    result({ code: "FILTER-1", name: "Oil filter" }),
  );
  api.reply(
    "/accounting/accounts",
    result({ code: "1000", name: "Cash on hand" }),
  );
  api.reply(
    "/accounting/journal",
    result({
      entry_number: "JE-001",
      description: "Opening balance",
      total_debit: "100.00",
      total_credit: "100.00",
    }),
  );
  await signIn(page);

  const sidebar = page.getByRole("navigation", {
    name: "Workspace navigation",
  });
  async function openSidebar() {
    if (isMobile)
      await page.getByRole("button", { name: "Open navigation menu" }).click();
  }
  await openSidebar();
  for (const name of [
    "Dashboard",
    "Control Tower",
    "CRM & Sales",
    "Quotations & Contracts",
    "Transport Orders",
    "Transportation",
    "Trips & Dispatch",
    "Live Tracking",
    "Fleet Management",
    "Driver Management",
    "Vendor Management",
    "Warehouse",
    "Procurement",
    "Invoices & Billing",
    "Expenses & Advances",
    "Settlements",
    "Accounting",
    "Banking & Payments",
    "Profitability",
    "Documents",
    "Compliance",
    "HR & Payroll",
    "Approvals",
    "Reports & Analytics",
    "AI Assistant",
    "Master Data",
    "Integrations",
    "Settings",
    "Audit Logs",
  ]) {
    await expect(
      sidebar.getByRole("link", { name, exact: true }),
    ).toBeVisible();
  }

  await sidebar.getByRole("link", { name: "Warehouse", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Warehouse", exact: true }),
  ).toBeVisible();
  await expect(page.getByRole("cell", { name: "8.000000" })).toBeVisible();
  await page.getByRole("button", { name: "Items", exact: true }).click();
  await expect(page.getByRole("cell", { name: "Oil filter" })).toBeVisible();
  await expectNoPageOverflow(page);

  await openSidebar();
  await sidebar.getByRole("link", { name: "Accounting", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Accounting", exact: true }),
  ).toBeVisible();
  await expect(page.getByRole("cell", { name: "Cash on hand" })).toBeVisible();
  await page
    .getByRole("button", { name: "Journal entries", exact: true })
    .click();
  await expect(page.getByRole("cell", { name: "JE-001" })).toBeVisible();
  await expectNoPageOverflow(page);
});
