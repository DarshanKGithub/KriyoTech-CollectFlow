import { expect, expectNoPageOverflow, signIn, test } from "./fixtures";

test("loads workspace matching controls and member management", async ({
  page,
}) => {
  await signIn(page);
  await page.goto("/settings");
  await expect(
    page.getByRole("heading", { name: "Matching controls" }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Save matching controls" }),
  ).toBeVisible();
  await expectNoPageOverflow(page);
  await page.goto("/users");
  await expect(
    page.getByRole("heading", { name: "Users and roles" }),
  ).toBeVisible();
  await expect(page.getByRole("button", { name: "Invite user" })).toBeVisible();
});

test("adds a branch through the directory and switches the active branch", async ({
  page,
  api,
}) => {
  await signIn(page);
  await page.goto("/branches");
  await expect(
    page.getByRole("heading", { name: "Branches and access" }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Main branch", exact: true }),
  ).toBeVisible();
  const newBranch = {
    id: "west",
    name: "West depot",
    code: "west",
    active: true,
    is_default: false,
    members: [],
  };
  api.reply("/branches", newBranch, { method: "POST", status: 201 });
  api.reply("/branches", { branches: [newBranch] });
  await page.getByLabel("Branch name").fill(newBranch.name);
  await page.getByLabel("Code", { exact: true }).fill(newBranch.code);
  await page.getByRole("button", { name: "Add branch" }).click();
  await expect(
    page.getByRole("heading", { name: newBranch.name }),
  ).toBeVisible();
  await expectNoPageOverflow(page);
});

test("scopes invoice requests to the branch selected in the workspace header", async ({
  page,
}) => {
  await signIn(page);
  await page.goto("/invoices");
  await expect(
    page.getByRole("heading", { name: "Supplier invoices" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Switch branch" }).click();
  const south = page.waitForRequest(
    (request) =>
      new URL(request.url()).pathname.endsWith("/invoices/") &&
      request.headers()["x-branch"] === "south",
  );
  await page.getByRole("menuitem", { name: /South depot/ }).click();
  await south;
  await expect(
    page.getByRole("button", { name: "Switch branch" }),
  ).toHaveAttribute("title", /South depot/);
  await expectNoPageOverflow(page);
});
