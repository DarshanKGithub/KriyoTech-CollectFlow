import { expect, expectNoPageOverflow, signIn, test } from "./fixtures";

const lead = {
  id: "475ac376-971d-41d1-8c44-7681d0b77297",
  branch_name: "Main",
  stage: "QUALIFIED",
  title: "Coastal dispatch",
  company_name: "Harbour & Co",
  contact_name: "",
  email: "",
  phone: "",
  notes: "",
};
const quote = {
  id: "efb4e070-f4b1-460b-a5ea-89df0956d632",
  reference: "QT-EFB4E070F4B1460BA5EA89DF0956D632",
  lead: lead.id,
  branch_name: "Main",
  company_name: lead.company_name,
  title: "Weekly dispatch",
  status: "DRAFT",
  state: "DRAFT",
  valid_until: "2030-01-20",
  total: "250.00",
  terms: "",
  contact_name: "",
  email: "",
  created_at: "2026-11-30T10:00:00Z",
  updated_at: "2026-11-30T10:00:00Z",
  sent_at: null,
  decided_at: null,
  lines: [
    {
      description: "Dispatch",
      quantity: "2.000",
      unit_price: "125.00",
      amount: "250.00",
    },
  ],
};
const quotePath = `/commercial/quotations/${quote.id}`;
const result = (results: unknown[]) => ({
  count: results.length,
  next: null,
  previous: null,
  results,
});

test("creates a lead and tracks its quotation from both sidebar entries", async ({
  page,
  api,
  isMobile,
}) => {
  api.reply("/commercial/leads", { ...result([]), stage_counts: {} });
  api.reply("/commercial/quotations", result([]));
  await signIn(page);

  const sidebar = page.getByRole("navigation", {
    name: "Workspace navigation",
  });
  async function openSidebarLink(name: string) {
    if (isMobile)
      await page.getByRole("button", { name: "Open navigation menu" }).click();
    await sidebar.getByRole("link", { name, exact: true }).click();
  }

  await openSidebarLink("CRM & Sales");
  await page.getByRole("button", { name: "New lead" }).click();
  await page.getByLabel("Opportunity title").fill(lead.title);
  await page.getByLabel("Company name").fill(lead.company_name);
  await page.getByLabel("Stage", { exact: true }).selectOption("QUALIFIED");
  api.reply("/commercial/leads", lead, { method: "POST", status: 201 });
  api.reply("/commercial/leads", {
    ...result([lead]),
    stage_counts: { QUALIFIED: 1 },
  });
  api.reply(`/commercial/leads/${lead.id}`, lead);
  const saveLead = page.waitForRequest(
    (request) =>
      request.method() === "POST" &&
      request.url().endsWith("/commercial/leads"),
  );
  await page.getByRole("button", { name: "Save lead" }).click();
  expect((await saveLead).postDataJSON()).toMatchObject({
    title: lead.title,
    stage: "QUALIFIED",
  });
  await expect(page.getByRole("heading", { name: lead.title })).toBeVisible();
  await expectNoPageOverflow(page);

  await page.getByRole("link", { name: "Create quotation" }).click();
  const dialog = page.getByRole("dialog");
  await expect(
    dialog.getByText(lead.company_name, { exact: false }),
  ).toBeVisible();
  await dialog.getByLabel("Quotation title").fill(quote.title);
  await dialog.getByLabel("Valid until").fill(quote.valid_until);
  await dialog.getByLabel("Description 1").fill("Dispatch");
  await dialog.getByLabel("Quantity 1").fill("2");
  await dialog.getByLabel("Unit price (INR) 1").fill("125");
  api.reply("/commercial/quotations", quote, { method: "POST", status: 201 });
  const saveQuote = page.waitForRequest(
    (request) =>
      request.method() === "POST" &&
      request.url().endsWith("/commercial/quotations"),
  );
  await dialog.getByRole("button", { name: "Save draft" }).click();
  expect((await saveQuote).postDataJSON()).toMatchObject({
    lead: lead.id,
    lines: [{ description: "Dispatch", quantity: "2", unit_price: "125" }],
  });
  await expect(
    dialog.getByRole("heading", { name: quote.title }),
  ).toBeVisible();

  const sent = {
    ...quote,
    status: "SENT",
    state: "SENT",
    sent_at: "2026-11-30T10:05:00Z",
  };
  api.reply(`${quotePath}/status`, sent, { method: "POST" });
  await dialog.getByRole("button", { name: "Mark as sent" }).click();
  await dialog.getByRole("button", { name: "Confirm status change" }).click();
  const accepted = {
    ...sent,
    status: "ACCEPTED",
    state: "ACCEPTED",
    decided_at: "2026-11-30T10:15:00Z",
  };
  await dialog.getByRole("button", { name: "Record acceptance" }).click();
  api.reply(`${quotePath}/status`, accepted, { method: "POST" });
  await dialog.getByRole("button", { name: "Confirm status change" }).click();
  await expect(dialog.getByText("Accepted", { exact: true })).toBeVisible();
  await dialog.getByRole("button", { name: "Close" }).click();

  await openSidebarLink("CRM & Sales");
  api.reply("/commercial/quotations", result([accepted]));
  api.reply(quotePath, accepted);
  await openSidebarLink("Quotations & Contracts");
  await expect(page).toHaveURL(/\/quotations$/);
  const quoteCard = page
    .getByRole("article")
    .filter({ hasText: quote.reference });
  await expect(quoteCard.getByText("Accepted", { exact: true })).toBeVisible();
  await quoteCard
    .getByRole("button", { name: `View quotation ${quote.title}` })
    .click();
  await expect(
    dialog.getByRole("heading", { name: quote.title }),
  ).toBeVisible();
  await expect(
    dialog.getByRole("button", { name: "Download PDF" }),
  ).toBeVisible();
  await expectNoPageOverflow(page);
});
