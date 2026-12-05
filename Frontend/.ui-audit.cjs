const { createHmac } = require("node:crypto");
const { mkdirSync } = require("node:fs");
const { chromium, devices, expect } = require("@playwright/test");

const root = "../.dev-runtime/frontend-ui-audit";
mkdirSync(root, { recursive: true });
const baseURL = "http://127.0.0.1:3117";
const desktop = { viewport: { width: 1440, height: 960 } };
const mobile = devices["Pixel 5"];

function verificationCode() {
  const counter = Buffer.alloc(8);
  counter.writeBigUInt64BE(BigInt(Math.floor(Date.now() / 30000)));
  const digest = createHmac("sha1", Buffer.from("48656c6c6f21deadbeef", "hex"))
    .update(counter)
    .digest();
  const offset = digest[digest.length - 1] & 15;
  return String((digest.readUInt32BE(offset) & 0x7fffffff) % 1000000).padStart(
    6,
    "0",
  );
}

async function signIn(page, staff) {
  await page.goto("/login", { waitUntil: "networkidle", timeout: 90000 });
  await page
    .getByLabel("Work email")
    .fill(staff ? "admin@workspace-ui.invalid" : "owner@kriyopay.demo");
  await page
    .getByLabel("Password", { exact: true })
    .fill(staff ? "LocalUiAudit!2026" : "KriyoDemo!2026");
  await page.getByRole("button", { name: "Sign in to your workspace" }).click();
  if (!staff) {
    await page.waitForURL(`${baseURL}/`, { timeout: 90000 });
    return;
  }
  await page.waitForURL("**/admin-mfa", { timeout: 90000 });
  await page.getByLabel("Six-digit code").fill(verificationCode());
  await page.getByRole("button", { name: "Verify and continue" }).click();
  await page.waitForURL("**/admin-console", { timeout: 90000 });
}

async function inspect(page, device, path, ready) {
  await page.goto(path, { waitUntil: "domcontentloaded", timeout: 90000 });
  await expect(
    page
      .getByRole("heading", { level: 1, ...(ready ? { name: ready } : {}) })
      .first(),
  ).toBeVisible({ timeout: 30000 });
  await page.evaluate(() => document.fonts.ready);
  const data = await page.evaluate(() => {
    const viewport = document.documentElement.clientWidth;
    const horizontal = [
      ...document.querySelectorAll("main h1, main form, header button"),
    ]
      .filter((node) => node.getBoundingClientRect().width > 0)
      .filter((node) => node.getBoundingClientRect().right > viewport + 1)
      .map(
        (node) =>
          node.tagName +
          ":" +
          (node.getAttribute("aria-label") || node.textContent)
            .trim()
            .slice(0, 50),
      );
    return {
      width: viewport,
      scrollWidth: document.documentElement.scrollWidth,
      headings: [...document.querySelectorAll("h1")].map((node) =>
        node.textContent.trim(),
      ),
      alerts: [...document.querySelectorAll('main [role="alert"]')]
        .map((node) => node.textContent.trim())
        .filter(Boolean),
      horizontal,
    };
  });
  console.log(device, path, JSON.stringify(data));
  const name = path === "/" ? "dashboard" : path.slice(1).replaceAll("/", "-");
  if (
    [
      "dashboard",
      "fleet",
      "fleet-trucks",
      "fleet-live-tracking",
      "admin-console",
      "admin-console-companies",
    ].includes(name)
  ) {
    await page.screenshot({
      path: `${root}/${device}-${name}.jpg`,
      type: "jpeg",
      quality: 75,
      timeout: 15000,
    });
  }
}

(async () => {
  const browser = await chromium.launch({
    executablePath: "C:/Program Files/Google/Chrome/Application/chrome.exe",
  });
  try {
    for (const [device, settings] of [
      ["desktop", desktop],
      ["mobile", mobile],
    ]) {
      const owner = await browser.newPage({ baseURL, ...settings });
      owner.on("pageerror", (error) =>
        console.error(device, "tenant", error.message),
      );
      owner.on("response", (res) => {
        if (res.url().includes(":8117/api/v1") && res.status() >= 400)
          console.error(device, res.status(), new URL(res.url()).pathname);
      });
      await signIn(owner, false);
      for (const [path, ready] of [
        ["/", "Workspace overview"],
        ["/fleet", null],
        ["/fleet/trucks", null],
        ["/fleet/trips", null],
        ["/fleet/create-trip", null],
        ["/fleet/live-tracking", null],
        ["/invoices", null],
        ["/settings", null],
      ]) {
        await inspect(owner, device, path, ready);
      }
      await owner.close();
      const admin = await browser.newPage({ baseURL, ...settings });
      admin.on("pageerror", (error) =>
        console.error(device, "staff", error.message),
      );
      admin.on("response", (res) => {
        if (res.url().includes(":8117/api/v1") && res.status() >= 400)
          console.error(device, res.status(), new URL(res.url()).pathname);
      });
      await signIn(admin, true);
      for (const [path, ready] of [
        ["/admin-console", "Your business, at a glance."],
        ["/admin-console/companies", null],
        ["/admin-console/plans", null],
        ["/admin-console/payments", null],
        ["/admin-console/white-label", null],
      ]) {
        await inspect(admin, device, path, ready);
      }
      await admin.close();
    }
  } finally {
    await browser.close();
  }
})().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
