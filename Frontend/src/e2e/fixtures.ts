import { expect, test as base, type Page } from "@playwright/test";

export const ownerEmail = "owner@example.invalid";
export const staffEmail = "staff@example.invalid";
export const password = "BrowserTest!2026";

const workspace = {
  tenant: "Example Logistics",
  workspace_key: "example-logistics",
  role: "OWNER",
};
const features = Object.fromEntries(
  [
    "invoice_upload",
    "approval_workflow",
    "payment_tracking",
    "po_grn_matching",
    "advanced_reports",
    "api_access",
    "ai_copilot",
    "control_tower",
    "fleet_management",
    "fleet_assets",
    "fleet_tracking",
    "fleet_dispatch",
    "fleet_trips",
    "fleet_orders",
    "fleet_reports",
    "fleet_documents",
    "fleet_exceptions",
    "fleet_fuel",
    "fleet_maintenance",
    "fleet_customer_billing",
    "fleet_driver_finance",
    "fleet_portal",
  ].map((key) => [key, { enabled: true }]),
);
const branches = [
  {
    id: "main",
    name: "Main branch",
    code: "main",
    active: true,
    is_default: true,
    members: [],
  },
  {
    id: "south",
    name: "South depot",
    code: "south",
    active: true,
    is_default: false,
    members: [],
  },
];
const fleet = {
  active_vehicles: 1,
  active_drivers: 1,
  trips_in_progress: 0,
  trips_awaiting_review: 0,
  open_follow_ups: 0,
  approved_trip_margin: "0.00",
  driver_salary_remaining: "0.00",
};
const vehicle = {
  id: "vehicle-1",
  registration_number: "KA01AB1234",
  make_model: "Tata 407",
  status: "ACTIVE",
  powertrain_type: "DIESEL",
  capacity_tonnes: "4.00",
};
const driver = {
  id: "driver-1",
  name: "Example Driver",
  status: "ACTIVE",
  phone: "",
};
const staff = {
  email: staffEmail,
  role: "SUPER_ADMIN",
  is_platform: true,
  razorpay_configured: false,
};
const companies = {
  results: [
    {
      id: "company-1",
      name: "Example Logistics",
      workspace_key: workspace.workspace_key,
      owner_email: ownerEmail,
      subscription_status: "ACTIVE",
      created_at: "2026-01-10T00:00:00Z",
    },
  ],
  count: 1,
};

type Reply = { data: unknown; status?: number };
type FixtureApi = {
  reply: (
    path: string,
    data: unknown,
    options?: { method?: string; status?: number },
  ) => void;
};

export const test = base.extend<{ api: FixtureApi }>({
  api: [
    async ({ page }, use) => {
      const replies = new Map<string, Reply>();
      await page.route("https://fonts.googleapis.com/**", (route) =>
        route.abort(),
      );
      const reads: Record<string, unknown> = {
        "/auth/workspaces": [workspace],
        "/auth/me": {
          ...workspace,
          email: ownerEmail,
          name: "Example Owner",
          entitlements: { features },
        },
        "/dashboard/summary": {
          by_status: {},
          monthly_volume: 0,
          pending_approvals: 0,
          exceptions: 0,
        },
        "/branches": { branches },
        "/users": [],
        "/invoices": { count: 0, results: [] },
        "/matching/settings": {},
        "/settings": {
          automatic_invoice_workflow_enabled: false,
          extraction_provider: "manual",
        },
        "/fleet/dashboard": fleet,
        "/fleet/live-locations": { trips: [] },
        "/fleet/vehicles": [vehicle],
        "/fleet/drivers": [driver],
        "/fleet/trips": [],
        "/fleet/orders": [],
        "/fleet/alerts": { results: [] },
        "/fleet/lorry-receipts": {
          results: [],
          total: 0,
          page: 1,
          page_size: 25,
          total_pages: 0,
        },
        "/admin/auth/me": staff,
        "/admin/dashboard/summary": {
          companies: 1,
          active: 1,
          trial: 0,
          past_due: 0,
          suspended: 0,
          financial_access: true,
          mrr_paise: 0,
          paid_this_month_paise: 0,
          failed_payments: 0,
          two_factor_enforced: true,
        },
        "/admin/companies": companies,
        "/admin/plans": [],
        "/admin/features": { features: [], plan_entitlements: [] },
        "/admin/subscriptions": [],
        "/admin/payments": { results: [] },
        "/admin/refunds": [],
        "/admin/razorpay/events": [],
        "/admin/audit-logs": [],
        "/admin/whitelabel/companies": {
          results: [{ id: "company-1", name: workspace.tenant }],
        },
        "/admin/whitelabel/company-1": {
          tenant: "company-1",
          company_name: workspace.tenant,
          primary_color: "#1F3D2B",
          secondary_color: "#4A6B3D",
          domain_verifications: [],
          enabled_modules: [],
          hidden_modules: [],
        },
        "/whitelabel/theme": {},
      };
      await page.route("**/api/v1/**", async (route) => {
        const request = route.request();
        const path = new URL(request.url()).pathname
          .replace(/^\/api\/v1/, "")
          .replace(/\/$/, "");
        const method = request.method();
        const headers = {
          "access-control-allow-origin": "*",
          "access-control-allow-headers":
            "authorization, content-type, x-workspace, x-branch, x-kriyopay-partner",
          "access-control-allow-methods": "GET, POST, PATCH, OPTIONS",
        };
        if (method === "OPTIONS") {
          await route.fulfill({ status: 204, headers });
          return;
        }
        const override = replies.get(`${method} ${path}`);
        const respond = (data: unknown, status = 200) =>
          route.fulfill({ json: data, status, headers });
        if (override) return respond(override.data, override.status);
        if (path === "/auth/login" && method === "POST") {
          const body = request.postDataJSON();
          if (body.password !== password)
            return respond({ detail: "Invalid credentials." }, 401);
          if (body.email === staffEmail) {
            return respond({
              account_type: "ADMIN",
              mfa_required: true,
              mfa_pending_token: "pending-mfa",
              role: staff.role,
            });
          }
          return respond({
            account_type: "WORKSPACE",
            access: "workspace-access",
            refresh: "workspace-refresh",
          });
        }
        if (path === "/admin/auth/mfa/verify" && method === "POST") {
          return request.postDataJSON().code === "123456"
            ? respond({ access: "staff-access", refresh: "staff-refresh" })
            : respond(
                { detail: "Invalid two-factor authentication code." },
                401,
              );
        }
        if (method === "GET" && path in reads) return respond(reads[path]);
        return respond({ detail: "No fixture for this request." }, 404);
      });
      await use({
        reply(path, data, { method = "GET", status } = {}) {
          replies.set(`${method} ${path}`, { data, status });
        },
      });
    },
    { auto: true },
  ],
});

export async function submitLogin(
  page: Page,
  email: string,
  credential = password,
) {
  await page.getByLabel("Work email").fill(email);
  await page.getByLabel("Password", { exact: true }).fill(credential);
  await page.getByRole("button", { name: "Sign in to your workspace" }).click();
}

export async function signIn(page: Page, as: "owner" | "staff" = "owner") {
  await page.goto("/login");
  await submitLogin(page, as === "staff" ? staffEmail : ownerEmail);
  if (as === "staff") {
    await expect(page).toHaveURL(/\/admin-mfa$/);
    await page.getByLabel("Six-digit code").fill("123456");
    await page.getByRole("button", { name: "Verify and continue" }).click();
    await expect(
      page.getByRole("heading", { name: "Your business, at a glance." }),
    ).toBeVisible();
  } else {
    await expect(
      page.getByRole("heading", { name: "Workspace overview" }),
    ).toBeVisible();
  }
}

export async function expectNoPageOverflow(page: Page) {
  await expect
    .poll(() =>
      page.evaluate(
        () =>
          document.documentElement.scrollWidth -
          document.documentElement.clientWidth,
      ),
    )
    .toBeLessThanOrEqual(1);
}

export { expect };
