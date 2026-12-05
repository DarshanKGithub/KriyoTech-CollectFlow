import { expect, expectNoPageOverflow, signIn, test } from "./fixtures";

test("opens the chatbot from the sidebar, follows up, and retries a failed reply", async ({
  page,
  api,
  isMobile,
}) => {
  await signIn(page);
  if (isMobile)
    await page.getByRole("button", { name: "Open navigation menu" }).click();
  const sidebar = page.getByRole("navigation", {
    name: "Workspace navigation",
  });
  await sidebar.getByRole("link", { name: "Chatbot", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "AI Assistant Chatbot" }),
  ).toBeVisible();

  const path = "/fleet/ai/chat";
  const firstQuestion = "Where do I create a lead?";
  const firstAnswer = "Open CRM & Sales and select New lead.";
  const followUp = "Can I make a quotation from that lead?";
  const secondAnswer = "Yes. Open that lead and select Create quotation.";
  const conversation = page.getByRole("log", { name: "Conversation" });
  const message = page.getByLabel("Message", { exact: true });
  const send = page.getByRole("button", { name: "Send", exact: true });
  api.reply(path, { answer: firstAnswer }, { method: "POST" });
  await message.fill(firstQuestion);
  await send.click();
  await expect(conversation.getByText(firstAnswer)).toBeVisible();

  api.reply(
    path,
    { error: "NVIDIA could not answer this message. Please retry." },
    { method: "POST", status: 502 },
  );
  await message.fill(followUp);
  const [request] = await Promise.all([
    page.waitForRequest(
      (request) => request.method() === "POST" && request.url().endsWith(path),
    ),
    send.click(),
  ]);
  expect(request.postDataJSON().messages).toEqual([
    { role: "user", content: firstQuestion },
    { role: "assistant", content: firstAnswer },
    { role: "user", content: followUp },
  ]);
  await expect(conversation.getByRole("alert")).toContainText(
    "NVIDIA could not answer",
  );
  await message.fill("A separate follow-up draft");
  api.reply(path, { answer: secondAnswer }, { method: "POST" });
  await conversation.getByRole("button", { name: "Retry message" }).click();
  await expect(conversation.getByText(secondAnswer)).toBeVisible();
  await expect(message).toHaveValue("A separate follow-up draft");
  await expect(conversation.getByText(followUp, { exact: true })).toHaveCount(
    1,
  );
  await expectNoPageOverflow(page);
  await page.getByRole("button", { name: "New chat" }).click();
  await expect(conversation.getByText(secondAnswer)).toHaveCount(0);
  await expect(message).toBeFocused();
});

test("shows live order, trip and availability results and clears them on a branch change", async ({
  page,
  api,
  isMobile,
}) => {
  await signIn(page);
  if (isMobile)
    await page.getByRole("button", { name: "Open navigation menu" }).click();
  const sidebar = page.getByRole("navigation", {
    name: "Workspace navigation",
  });
  await sidebar.getByRole("link", { name: "Chatbot", exact: true }).click();

  const path = "/fleet/ai/chat";
  const checked = "2026-11-30T10:00:00Z";
  const row = { description: "Mumbai → Pune", times: [] };
  const results = [
    {
      title: "Transport orders",
      href: "/fleet/orders",
      checked_at: checked,
      total: 1,
      search: "ORD-101",
      statuses: [],
      rows: [
        {
          ...row,
          reference: "ORD-101",
          status: "In transit",
          href: "/fleet/orders?order=first-order",
        },
      ],
    },
    {
      title: "Trips",
      href: "/fleet/trips",
      checked_at: checked,
      total: 1,
      search: "ORD-101",
      statuses: [],
      rows: [{ ...row, reference: "TRIP-45", status: "In progress" }],
    },
    {
      title: "Fleet availability",
      href: "/fleet/trucks",
      checked_at: checked,
      total: 1,
      search: "",
      statuses: ["Available"],
      rows: [
        {
          ...row,
          reference: "MH12AB1234",
          status: "Available",
          description: "Rigid",
        },
      ],
    },
  ];
  const context =
    '{"lookups":[{"dataset":"orders","search":"ORD-101","statuses":[]}]}';
  api.reply(
    path,
    { answer: "Workspace results", sources: results, context },
    { method: "POST" },
  );
  const message = page.getByLabel("Message", { exact: true });
  const send = page.getByRole("button", { name: "Send", exact: true });
  await message.fill("Show ORD-101, its trip, and available trucks");
  await send.click();

  const orders = page.getByRole("region", {
    name: "Transport orders",
    exact: true,
  });
  await expect(orders.getByRole("link", { name: "ORD-101" })).toHaveAttribute(
    "href",
    "/fleet/orders?order=first-order",
  );
  await expect(orders.getByText("In transit", { exact: true })).toBeVisible();
  await expect(
    page
      .getByRole("region", { name: "Trips", exact: true })
      .getByText("TRIP-45"),
  ).toBeVisible();
  await expect(
    page
      .getByRole("region", { name: "Fleet availability", exact: true })
      .getByText("MH12AB1234"),
  ).toBeVisible();
  await expectNoPageOverflow(page);

  api.reply(
    path,
    {
      answer: "Workspace results",
      sources: [{ title: "Fleet availability", restricted: true }],
      context,
    },
    { method: "POST" },
  );
  await message.fill("Refresh availability");
  const [request] = await Promise.all([
    page.waitForRequest(
      (request) => request.method() === "POST" && request.url().endsWith(path),
    ),
    send.click(),
  ]);
  expect(request.postDataJSON().messages[1]).toEqual({
    role: "assistant",
    content: context,
  });
  expect(JSON.stringify(request.postDataJSON())).not.toContain("MH12AB1234");
  await expect(
    page.getByText("This workspace does not have access to this data."),
  ).toBeVisible();
  await page.getByRole("button", { name: "Switch branch" }).click();
  await page.getByRole("menuitem", { name: /South depot/ }).click();
  await expect(orders).toHaveCount(0);
  await expect(page.getByText("MH12AB1234")).toHaveCount(0);
  await message.fill("Show transport orders in this branch");
  const [branchRequest] = await Promise.all([
    page.waitForRequest(
      (request) => request.method() === "POST" && request.url().endsWith(path),
    ),
    send.click(),
  ]);
  expect(branchRequest.headers()["x-branch"]).toBe("south");
  expect(branchRequest.postDataJSON().messages).toEqual([
    { role: "user", content: "Show transport orders in this branch" },
  ]);
});

test("opens the bottom-right emoji chatbot, sends a message, and preserves the chat when reopened", async ({
  page,
  api,
  isMobile,
}) => {
  api.reply("/auth/me", {
    tenant: "Example Logistics",
    workspace_key: "example-logistics",
    role: "OWNER",
    name: "Example Owner",
    entitlements: {
      features: {
        ai_copilot: { enabled: true },
        fleet_assets: { enabled: true },
        fleet_orders: { enabled: true },
        fleet_trips: { enabled: false },
      },
    },
  });
  await signIn(page);
  const workspaceUrl = page.url();
  const launcher = page.getByRole("button", {
    name: "Open chatbot",
    exact: true,
  });
  await expect(launcher).toHaveText("🤖");
  const bounds = await launcher.boundingBox();
  const viewport = page.viewportSize();
  expect(bounds).not.toBeNull();
  expect(viewport).not.toBeNull();
  if (!bounds || !viewport)
    throw new Error("Chatbot launcher position could not be measured");
  expect(viewport.width - (bounds.x + bounds.width)).toBeLessThan(32);
  expect(viewport.height - (bounds.y + bounds.height)).toBeLessThan(32);

  await launcher.click();
  const chat = page.getByRole("dialog", { name: "AI Assistant Chatbot" });
  await expect(chat).toBeVisible();
  await expect(
    chat.getByRole("button", {
      name: /Fleet availability.*Which trucks are available now/,
    }),
  ).toBeVisible();
  await expect(
    chat.getByRole("button", { name: /KriyoPay help/ }),
  ).toBeVisible();
  await expect(
    chat.getByRole("button", { name: /Show trips in progress/ }),
  ).toHaveCount(0);
  const answer = "Check the Transport Orders register.";
  api.reply("/fleet/ai/chat", { answer }, { method: "POST" });
  const composer = chat.getByLabel("Message", { exact: true });
  await composer.fill("Where do I check order status?");
  if (isMobile)
    await chat.getByRole("button", { name: "Send", exact: true }).click();
  else await composer.press("Enter");
  await expect(chat.getByText(answer)).toBeVisible();
  await expect(page).toHaveURL(workspaceUrl);
  await expectNoPageOverflow(page);
  await chat.getByRole("button", { name: "Close chatbot" }).click();
  await expect(chat).not.toBeVisible();
  await launcher.click();
  await expect(chat.getByText(answer)).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(chat).not.toBeVisible();
});

test("keeps chatbot entry points discoverable when the workspace feature is disabled", async ({
  page,
  api,
  isMobile,
}) => {
  api.reply("/auth/me", {
    tenant: "Example Logistics",
    workspace_key: "example-logistics",
    role: "OWNER",
    name: "Example Owner",
    entitlements: { features: { ai_copilot: { enabled: false } } },
  });
  await signIn(page);
  await page.getByRole("button", { name: "Open chatbot", exact: true }).click();
  const chat = page.getByRole("dialog", { name: "AI Assistant Chatbot" });
  await expect(
    chat.getByText("Chatbot is disabled for this workspace"),
  ).toBeVisible();
  await expect(
    chat.getByRole("button", { name: "Send", exact: true }),
  ).toHaveCount(0);
  await chat.getByRole("button", { name: "Close chatbot" }).click();
  if (isMobile)
    await page.getByRole("button", { name: "Open navigation menu" }).click();
  await page
    .getByRole("navigation", { name: "Workspace navigation" })
    .getByRole("link", { name: "Chatbot", exact: true })
    .click();
  await expect(
    page.getByRole("heading", { name: "AI Assistant Chatbot" }),
  ).toBeVisible();
  await expect(
    page.getByText("Chatbot is disabled for this workspace"),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Send", exact: true }),
  ).toHaveCount(0);
});
