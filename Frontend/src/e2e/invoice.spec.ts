import { expect, expectNoPageOverflow, signIn, test } from "./fixtures";

test.beforeEach(async ({ page }) => {
  await signIn(page);
  await page.goto("/invoices");
});

test("loads the invoice list and sends the selected status and search filters", async ({
  page,
}) => {
  await expect(
    page.getByRole("heading", { name: "Supplier invoices" }),
  ).toBeVisible();
  await page.getByLabel("Status", { exact: true }).selectOption("APPROVED");
  const search = page.waitForRequest((request) => {
    const url = new URL(request.url());
    return (
      url.pathname.endsWith("/invoices/") &&
      url.searchParams.get("search") === "invoice-42"
    );
  });
  await page
    .getByRole("textbox", { name: "Search invoices" })
    .fill("invoice-42");
  expect(new URL((await search).url()).searchParams.get("status")).toBe(
    "APPROVED",
  );
  await expect(page.getByText("0 matching invoices")).toBeVisible();
  await expectNoPageOverflow(page);
});

test("rejects unsupported files and submits an accepted PDF", async ({
  page,
  api,
}) => {
  api.reply(
    "/invoices",
    { id: "uploaded-invoice" },
    { method: "POST", status: 201 },
  );
  await page
    .locator("main > header")
    .getByRole("button", { name: "Upload invoice" })
    .click();
  const dialog = page.getByRole("dialog", { name: "Upload an invoice" });
  const file = dialog.locator('input[type="file"]');
  await file.setInputFiles({
    name: "supplier.exe",
    mimeType: "application/octet-stream",
    buffer: Buffer.from("invalid"),
  });
  await expect(
    dialog.getByText("Choose a PDF, JPG, PNG, HEIC or HEIF invoice."),
  ).toBeVisible();
  await expect(
    dialog.getByRole("button", { name: "Upload invoice" }),
  ).toBeDisabled();
  await file.setInputFiles({
    name: "supplier.pdf",
    mimeType: "application/pdf",
    buffer: Buffer.from("%PDF-1.4"),
  });
  await dialog.getByRole("button", { name: "Upload invoice" }).click();
  await expect(dialog).toBeHidden();
  await expect(
    page.getByText(/Invoice uploaded\. Automatic extraction is disabled/),
  ).toBeVisible();
});
