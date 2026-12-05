import { test, expect, ownerEmail, submitLogin } from "./fixtures";

test.describe("Authentication Flow", () => {
  test.beforeEach(async ({ page }) => {
    await page.goto("/login");
  });

  test("displays the full login form without horizontal clipping", async ({
    page,
  }) => {
    const formControls = [
      page.getByLabel("Work email"),
      page.getByLabel("Password", { exact: true }),
      page.getByRole("button", { name: "Sign in to your workspace" }),
    ];
    const login = page.locator(".login-page");
    const viewportWidth = await page.evaluate(
      () => document.documentElement.clientWidth,
    );
    const loginBounds = await login.boundingBox();
    expect(loginBounds).not.toBeNull();
    // Desktop WebKit reserves space for the vertical scrollbar inside the viewport.
    expect(loginBounds!.width).toBeGreaterThanOrEqual(viewportWidth - 16);
    expect(loginBounds!.width).toBeLessThanOrEqual(viewportWidth + 1);

    for (const control of formControls) {
      await expect(control).toBeVisible();
      const bounds = (await control.boundingBox())!;
      expect(bounds.x).toBeGreaterThanOrEqual(loginBounds!.x);
      expect(bounds.x + bounds.width).toBeLessThanOrEqual(
        loginBounds!.x + loginBounds!.width,
      );
    }

    const story = page.getByRole("region", { name: /Every trip/i });
    if (viewportWidth > 780) await expect(story).toBeVisible();
    else await expect(story).toBeHidden();
  });

  test("should show error for invalid credentials", async ({ page }) => {
    await page.getByLabel("Work email").fill("invalid@example.invalid");
    await page.getByLabel("Password", { exact: true }).fill("wrongpassword");
    const login = page.waitForResponse(
      (response) =>
        new URL(response.url()).pathname === "/api/v1/auth/login" &&
        response.request().method() === "POST",
    );
    await page
      .getByRole("button", { name: "Sign in to your workspace" })
      .click();
    expect((await login).status()).toBe(401);
    await expect(
      page.getByText("Email or password is incorrect for this workspace."),
    ).toBeVisible();
  });

  test("should show forgot password link", async ({ page }) => {
    await expect(page.locator("text=Forgot password")).toBeVisible();
  });
});

test.describe("Workspace Selection", () => {
  test("prompts for a workspace when the account belongs to multiple companies", async ({
    page,
    api,
  }) => {
    api.reply("/auth/workspaces", [
      {
        tenant: "Example Logistics",
        workspace_key: "example-logistics",
        role: "OWNER",
      },
      {
        tenant: "Other Logistics",
        workspace_key: "other-logistics",
        role: "FINANCE",
      },
    ]);
    await page.goto("/login");
    await submitLogin(page, ownerEmail);
    await expect(
      page.getByText("Select the company you want to work with."),
    ).toBeVisible();
    await page.getByRole("button", { name: /Other Logistics/ }).click();
    await expect(
      page.getByRole("heading", { name: "Workspace overview" }),
    ).toBeVisible();
    await expect
      .poll(() =>
        page.evaluate(() => localStorage.getItem("kriyopay_workspace")),
      )
      .toBe("other-logistics");
  });
});
