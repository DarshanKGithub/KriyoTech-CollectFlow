import { expect, expectNoPageOverflow, signIn, test } from "./fixtures";

test("opens Control Tower from the sidebar and loads its live operations section", async ({
  page,
  isMobile,
}) => {
  await signIn(page);
  if (isMobile)
    await page.getByRole("button", { name: "Open navigation menu" }).click();
  await page
    .getByRole("navigation", { name: "Workspace navigation" })
    .getByRole("link", { name: "Control Tower", exact: true })
    .click();
  await expect(
    page.getByRole("heading", { name: "Control Tower", exact: true }),
  ).toBeVisible();
  await expectNoPageOverflow(page);
  await page
    .getByRole("navigation", { name: "Control Tower sections" })
    .getByRole("link", { name: /Live Operations/ })
    .click();
  await expect(page).toHaveURL(/\/control-tower\/live-tracking$/);
  await expect(
    page.getByRole("heading", { name: "Live operations", level: 1 }),
  ).toBeVisible();
});

test("opens Fleet from the signed-in dashboard and switches between vehicle and driver registers", async ({
  page,
  isMobile,
}) => {
  await signIn(page);
  await expectNoPageOverflow(page);
  if (isMobile)
    await page.getByRole("button", { name: "Open navigation menu" }).click();
  await page
    .getByRole("navigation", { name: "Workspace navigation" })
    .getByRole("link", { name: "Transportation", exact: true })
    .click();
  await expect(
    page.getByRole("heading", { name: "Fleet control center" }),
  ).toBeVisible();
  await expect(
    page.getByRole("region", { name: "Fleet performance snapshot" }),
  ).toBeVisible();
  await expect(
    page.getByRole("region", { name: "Fleet alerts" }),
  ).toBeVisible();
  await expectNoPageOverflow(page);
  await page
    .getByRole("navigation", { name: "Fleet workspace modules" })
    .getByRole("link", { name: "Fleet assets" })
    .click();
  await expect(page).toHaveURL(/\/fleet\/trucks$/);
  await expect(
    page.getByRole("heading", { name: "Vehicle register" }),
  ).toBeVisible();
  await expect(page.getByText("KA01AB1234", { exact: true })).toBeVisible();
  await page
    .getByRole("group", { name: "Fleet directory view" })
    .getByRole("button", { name: "Drivers" })
    .click();
  await expect(
    page.getByRole("heading", { name: "Driver register" }),
  ).toBeVisible();
  await expect(page.getByText("Example Driver", { exact: true })).toBeVisible();
  await expectNoPageOverflow(page);
});

test("shows fleet trip filters and the receipt and vehicle document workflows", async ({
  page,
  api,
}) => {
  api.reply("/fleet/vehicle-documents", []);
  await signIn(page);
  await page.goto("/fleet/trips");
  await expect(
    page.getByRole("heading", { name: "Trip register", exact: true, level: 1 }),
  ).toBeVisible();
  await page.getByRole("textbox", { name: "Find a trip" }).fill("missing-trip");
  await expect(page.getByText("No matching trips")).toBeVisible();
  await page.getByRole("button", { name: "Clear filters" }).click();
  await expect(page.getByText("No trips yet")).toBeVisible();

  await page.goto("/fleet/truck-documents");
  await expect(
    page.getByRole("heading", { name: "Vehicle Documents" }),
  ).toBeVisible();
  await expect(page.getByRole("link", { name: "KA01AB1234" })).toBeVisible();

  await page.goto("/fleet/lrs");
  await expect(
    page.getByRole("heading", { name: "LR management" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Issue lorry receipt" }).click();
  await expect(
    page.getByRole("dialog", { name: "Issue lorry receipt" }),
  ).toBeVisible();
  await expectNoPageOverflow(page);
});

test("opens live operations without a page-wide horizontal scroll", async ({
  page,
}) => {
  await signIn(page);
  await page.goto("/fleet/live-tracking");
  await expect(
    page.getByRole("heading", { name: "Live operations", level: 1 }),
  ).toBeVisible();
  await expectNoPageOverflow(page);
});
