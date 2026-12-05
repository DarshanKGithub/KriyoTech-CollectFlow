import { expect, expectNoPageOverflow, test } from "./fixtures";

test("moves from signup to company setup and selects a plan", async ({
  page,
  api,
}) => {
  api.reply(
    "/onboarding/workspace",
    { workspace_key: "example-logistics" },
    { method: "POST", status: 201 },
  );
  api.reply("/onboarding/plan", {
    plans: [
      {
        id: "starter",
        name: "Starter",
        monthly_price: 249900,
        trial_days: 14,
        features: [],
      },
    ],
  });
  api.reply("/onboarding/plan", {}, { method: "POST" });
  api.reply("/onboarding/branch", { branches: [] });

  await page.goto("/signup");
  await expect(page).toHaveURL(/\/onboarding$/);
  await expect(
    page.getByRole("heading", { name: "Create your workspace" }),
  ).toBeVisible();
  await expect(
    page.getByRole("tablist", { name: "Onboarding steps" }).getByRole("tab"),
  ).toHaveCount(4);
  await page.getByLabel("Company name").fill("Example Logistics");
  await page.getByLabel("Your name").fill("Example Owner");
  await page.getByLabel("Email address").fill("owner@example.invalid");
  await page.getByLabel(/^Password/).fill("BrowserTest!2026");
  await page.getByRole("button", { name: "Create workspace" }).click();
  await expect(page.getByText("Starter", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Select plan" }).click();
  await expect(
    page.getByRole("heading", { name: "Configure branches" }),
  ).toBeVisible();
  await expectNoPageOverflow(page);
});
