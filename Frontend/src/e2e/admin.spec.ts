import {
  expect,
  expectNoPageOverflow,
  signIn,
  staffEmail,
  submitLogin,
  test,
} from "./fixtures";

test("requires a valid verification code before issuing a staff session", async ({
  page,
}) => {
  await page.goto("/admin-login");
  await expect(page).toHaveURL(/\/login$/);
  await submitLogin(page, staffEmail);
  await expect(page).toHaveURL(/\/admin-mfa$/);
  await page.getByLabel("Six-digit code").fill("654321");
  await page.getByRole("button", { name: "Verify and continue" }).click();
  await expect(
    page.getByText("Invalid two-factor authentication code."),
  ).toBeVisible();
  await page.getByLabel("Six-digit code").fill("123456");
  await page.getByRole("button", { name: "Verify and continue" }).click();
  await expect(
    page.getByRole("heading", { name: "Your business, at a glance." }),
  ).toBeVisible();
});

test("keeps the admin dashboard and company navigation usable", async ({
  page,
  isMobile,
}) => {
  await signIn(page, "staff");
  await expect(
    page.getByText("Total companies", { exact: true }),
  ).toBeVisible();
  await expectNoPageOverflow(page);
  if (isMobile)
    await page.getByRole("button", { name: "Open navigation" }).click();
  await page
    .getByRole("navigation", { name: "Admin navigation" })
    .getByRole("link", { name: "Companies" })
    .click();
  await expect(
    page.getByRole("heading", { name: "Companies", exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("link", { name: "Example Logistics", exact: true }),
  ).toBeVisible();
  await expectNoPageOverflow(page);
});

test("opens staff billing, audit, and branding pages", async ({ page }) => {
  test.slow();
  await signIn(page, "staff");
  for (const [path, title] of [
    ["/admin-console/plans", "Plans & features"],
    ["/admin-console/subscriptions", "Subscriptions"],
    ["/admin-console/payments", "Payments"],
    ["/admin-console/audit-logs", "Admin audit log"],
    ["/admin-console/white-label", "White Label Configuration"],
  ]) {
    await page.goto(path);
    await expect(
      page.getByRole("heading", { name: title, exact: true }).first(),
    ).toBeVisible();
    if (path.endsWith("/payments"))
      await expect(page.getByRole("grid")).toHaveCount(3);
    await expectNoPageOverflow(page);
  }
  await page.getByLabel("Company", { exact: true }).selectOption("company-1");
  await expect(page.getByRole("tab", { name: "Branding" })).toBeVisible();
  await expect(page.getByText("Company Name", { exact: true })).toBeVisible();
  await expectNoPageOverflow(page);
});

test("finds the chatbot and manages its plan entitlement", async ({
  page,
  api,
}) => {
  const plan = {
    id: "starter",
    slug: "starter",
    name: "Starter",
    description: "",
    is_active: true,
    is_public: true,
    monthly_price: 249900,
    quarterly_price: 749700,
    annual_price: 2499000,
    invoice_limit: 200,
    user_limit: 10,
    trial_days: 14,
  };
  const feature = {
    key: "ai_copilot",
    name: "AI Operations Copilot & Chatbot",
    description: "Workspace chat powered by NVIDIA.",
    solution_name: "Transport",
    monthly_price: 79900,
  };
  const catalog = (enabled: boolean) => ({
    features: [feature],
    plan_entitlements: [
      {
        plan_id: plan.id,
        feature_key: feature.key,
        enabled,
        limit_value: null,
      },
    ],
  });
  api.reply("/admin/plans", [plan]);
  api.reply("/admin/features", catalog(true));
  await signIn(page, "staff");
  await page.goto("/admin-console/plans");
  await expect(
    page.getByText("AI Assistant Chatbot", { exact: true }),
  ).toBeVisible();
  await page.getByRole("tab", { name: /^Starter / }).click();
  const details = page.getByRole("dialog", { name: "Starter plan" });
  await details
    .getByRole("textbox", { name: "Search features" })
    .fill("chatbot");
  const toggle = details.getByRole("switch", {
    name: `${feature.name} access`,
  });
  await expect(toggle).toBeChecked();
  await expect(
    page.getByText(/role and branch permissions apply/i),
  ).toBeVisible();
  const path = "/admin/plans/starter/features";
  api.reply(path, { enabled: false }, { method: "PATCH" });
  api.reply("/admin/features", catalog(false));
  const [request] = await Promise.all([
    page.waitForRequest(
      (request) => request.method() === "PATCH" && request.url().endsWith(path),
    ),
    toggle.click(),
  ]);
  expect(request.postDataJSON()).toEqual({
    feature_key: feature.key,
    enabled: false,
  });
  await expect(toggle).not.toBeChecked();
  await details.getByRole("button", { name: "Close", exact: true }).click();
  await expect(
    page.getByText("AI Assistant Chatbot", { exact: true }),
  ).toHaveCount(0);
  await expectNoPageOverflow(page);
});
