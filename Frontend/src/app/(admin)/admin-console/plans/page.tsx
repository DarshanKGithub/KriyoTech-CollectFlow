"use client";
import { ProviderMessage } from "@/components/provider-message";
import { useLanguage, translateLabel } from "@/components/language-provider";
import {
  FeatureCatalogPricing,
  GroupedFeatureAccess,
  type CatalogFeature,
} from "@/components/admin/feature-catalog";
import { PageSkeleton } from "@/components/content-skeleton";
import {
  UiAlert,
  UiBox,
  UiButton,
  UiForm,
  UiH1,
  UiH2,
  UiInput,
  UiLabel,
  UiSection,
  UiSmall,
  UiSpan,
  UiStrong,
  UiText,
  UiTable,
  UiTableHead,
  UiTableBody,
  UiTableRow,
  UiTh,
  UiTd,
} from "@/components/admin/admin-ui";
import { FormEvent, useCallback, useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";
import {
  Check,
  ChevronRight,
  CircleDollarSign,
  FileText,
  Layers3,
  Package,
  Plus,
  UsersRound,
  Shield,
  Zap,
  Brain,
  Truck,
  UserCheck,
  CreditCard,
  Settings,
} from "lucide-react";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";

type Plan = {
  id: string;
  name: string;
  slug: string;
  description: string;
  is_active: boolean;
  is_public: boolean;
  monthly_price: number | null;
  quarterly_price: number | null;
  annual_price: number | null;
  invoice_limit: number | null;
  user_limit: number | null;
  trial_days: number;
};
type Feature = CatalogFeature;
type Catalog = {
  features: Feature[];
  plan_entitlements: {
    plan_id: string;
    feature_key: string;
    enabled: boolean;
    limit_value: number | null;
  }[];
};
const rupees = (paise: number | null) =>
  paise == null
    ? "Custom"
    : new Intl.NumberFormat("en-IN", {
        style: "currency",
        currency: "INR",
        maximumFractionDigits: 0,
      }).format(paise / 100);

const PLAN_ORDER = ["trial", "starter", "standard", "enterprise"];
const PLAN_HIGHLIGHTS: Record<
  string,
  { icon: React.ElementType; title: string; features: string[] }
> = {
  trial: {
    icon: Shield,
    title: "Free trial",
    features: [
      "Core AP automation",
      "PO/GRN matching",
      "Basic fleet master access",
      "14-day trial",
    ],
  },
  starter: {
    icon: Truck,
    title: "Starter",
    features: [
      "Full InvoiceFlow core",
      "Fleet tracking, fuel, maintenance",
      "Payment tracking, bank recon",
      "E-way bill, E-invoice",
      "200 invoices / 10 users / 14-day trial",
    ],
  },
  standard: {
    icon: Zap,
    title: "Standard",
    features: [
      "Full dispatch, trips, docks",
      "Driver finance (salaries/billing/freight)",
      "FASTag, fuel card, UPI, bank payouts",
      "Multi-level approvals, SSO, API",
      "1,000 invoices / 30 users",
    ],
  },
  enterprise: {
    icon: Brain,
    title: "Enterprise",
    features: [
      "AI route and fuel tools",
      "Tyre & workshop management",
      "Incident & safety tracking",
      "WhatsApp bots, driver scorecards",
      "White-label, ERP, priority support",
      "5,000 invoices / 100 users",
    ],
  },
};

const SOLUTION_GROUPS = [
  { key: "InvoiceFlow", label: "InvoiceFlow (AP)", icon: FileText },
  { key: "Transport", label: "Transport (Fleet)", icon: Truck },
  { key: "DriverFinance", label: "DriverFinance", icon: UserCheck },
  { key: "Finance", label: "Finance & Payments", icon: CreditCard },
  { key: "Procure", label: "Procurement", icon: Package },
  { key: "Reconcile", label: "Reconcile", icon: Shield },
  { key: "Other", label: "Other", icon: Settings },
] as const;

export default function PlansPage() {
  const { t } = useLanguage();
  const [plans, setPlans] = useState<Plan[]>([]);
  const [catalog, setCatalog] = useState<Catalog>({
    features: [],
    plan_entitlements: [],
  });
  const [selected, setSelected] = useState("");
  const [message, setMessage] = useState("");
  const [initialLoading, setInitialLoading] = useState(true);
  const [createOpen, setCreateOpen] = useState(false);
  const [featureBusy, setFeatureBusy] = useState(false);
  const [planDetailsOpen, setPlanDetailsOpen] = useState(false);
  const [limitsOpen, setLimitsOpen] = useState(false);
  const [limitsBusy, setLimitsBusy] = useState(false);
  const [limitsMessage, setLimitsMessage] = useState("");
  const [invoiceLimit, setInvoiceLimit] = useState("");
  const [userLimit, setUserLimit] = useState("");
  const [trialDays, setTrialDays] = useState("");

  const load = useCallback(async () => {
    const [p, f] = await Promise.all([
      apiFetch("/admin/plans"),
      apiFetch("/admin/features"),
    ]);
    if (p.ok) {
      const data = await p.json();
      setPlans(data);
      setSelected((current) => current || (data.length ? data[0].id : ""));
    }
    if (f.ok) setCatalog(await f.json());
  }, []);

  useEffect(() => {
    void load()
      .catch(() =>
        setMessage(
          "Could not load plans and features. Please refresh to retry.",
        ),
      )
      .finally(() => setInitialLoading(false));
  }, [load]);

  async function createPlan(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    const price = (key: string) => {
      const v = String(form.get(key) || "").trim();
      return v === "" ? null : Math.round(Number(v) * 100);
    };
    const payload = {
      name: form.get("name"),
      slug: form.get("slug"),
      description: form.get("description"),
      monthly_price: price("monthly"),
      quarterly_price: price("quarterly"),
      annual_price: price("annual"),
      invoice_limit: form.get("invoice_limit")
        ? Number(form.get("invoice_limit"))
        : null,
      user_limit: form.get("user_limit")
        ? Number(form.get("user_limit"))
        : null,
      trial_days: Number(form.get("trial_days") || 0),
    };
    const r = await apiFetch("/admin/plans", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    const data = await r.json();
    if (!r.ok) {
      setMessage(JSON.stringify(data));
      return;
    }
    setMessage("Plan created.");
    setCreateOpen(false);
    await load();
  }

  async function toggleFeature(featureKey: string, enabled: boolean) {
    if (featureBusy) return;
    setFeatureBusy(true);
    try {
      const response = await apiFetch(`/admin/plans/${selected}/features`, {
        method: "PATCH",
        body: JSON.stringify({ feature_key: featureKey, enabled }),
      });
      if (!response.ok) throw new Error("Could not update this entitlement.");
      await load();
      setMessage("Plan feature access updated.");
    } catch {
      setMessage("Could not update this entitlement. Please retry.");
    } finally {
      setFeatureBusy(false);
    }
  }

  async function saveLimits(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!activePlan) return;
    const toLimit = (value: string) =>
      value.trim() === "" ? null : Number(value);
    const nextInvoiceLimit = toLimit(invoiceLimit);
    const nextUserLimit = toLimit(userLimit);
    const nextTrialDays = Number(trialDays);
    if (
      [nextInvoiceLimit, nextUserLimit].some(
        (v) => v !== null && (!Number.isInteger(v) || v < 0),
      ) ||
      !Number.isInteger(nextTrialDays) ||
      nextTrialDays < 0
    ) {
      setLimitsMessage(
        "Enter whole numbers zero or greater. Invoice and team limits can be left blank for no limit.",
      );
      return;
    }
    setLimitsBusy(true);
    setLimitsMessage("");
    try {
      const response = await apiFetch(`/admin/plans/${activePlan.id}`, {
        method: "PATCH",
        body: JSON.stringify({
          invoice_limit: nextInvoiceLimit,
          user_limit: nextUserLimit,
          trial_days: nextTrialDays,
        }),
      });
      const data = await response.json();
      if (!response.ok)
        throw new Error(typeof data === "string" ? data : JSON.stringify(data));
      await load();
      setLimitsOpen(false);
      setMessage(`${activePlan.name} usage limits updated.`);
    } catch (error) {
      setLimitsMessage(
        error instanceof Error
          ? error.message
          : "Could not update the plan limits.",
      );
    } finally {
      setLimitsBusy(false);
    }
  }

  const activePlan = plans.find((p) => p.id === selected);
  const enabledFeatureCount = catalog.features.filter((feature) =>
    Boolean(
      catalog.plan_entitlements.find(
        (row) => row.plan_id === selected && row.feature_key === feature.key,
      )?.enabled,
    ),
  ).length;
  const activePlans = plans
    .filter((p) => p.is_active)
    .sort((a, b) => PLAN_ORDER.indexOf(a.slug) - PLAN_ORDER.indexOf(b.slug));

  if (initialLoading)
    return (
      <PageSkeleton variant="cards" label={t("Loading plans and features")} />
    );

  return (
    <UiBox className="mx-auto w-full max-w-[1480px]">
      <UiBox className="flex flex-wrap items-end justify-between gap-4">
        <UiBox>
          <UiText className="text-[10px] font-bold uppercase tracking-[.15em] text-forest">
            {t("Commercial configuration")}
          </UiText>
          <UiH1 className="mt-1.5 text-3xl font-bold">
            {t("Plans & features")}
          </UiH1>
          <UiText className="mt-1.5 max-w-3xl text-sm leading-6 text-slate-500">
            {t(
              "Compare subscription plans and manage which features each plan includes.",
            )}
          </UiText>
        </UiBox>
        <UiButton
          type="button"
          onClick={() => setCreateOpen(!createOpen)}
          className="inline-flex items-center gap-2 rounded-lg bg-forest px-4 py-2.5 text-sm font-semibold text-white"
        >
          {createOpen ? (
            t("Close form")
          ) : (
            <>
              <Plus size={16} />
              {t("Create plan")}
            </>
          )}
        </UiButton>
      </UiBox>

      {message && (
        <UiAlert
          role="status"
          className="mt-4 border-emerald-200 bg-emerald-50 text-sm text-emerald-900"
        >
          <ProviderMessage message={message} />
        </UiAlert>
      )}

      {/* Plan Comparison Cards */}
      <UiSection className="mt-6" aria-label="Plan comparison">
        <UiH2 className="text-lg font-bold mb-4">{t("Plan comparison")}</UiH2>
        <div className="overflow-x-auto">
          <UiTable className="w-full">
            <UiTableHead>
              <UiTableRow className="bg-slate-50">
                <UiTh className="w-[200px] text-left">{t("Feature")}</UiTh>
                {activePlans.map((plan) => (
                  <UiTh key={plan.id} className="text-center">
                    {plan.name}
                  </UiTh>
                ))}
              </UiTableRow>
            </UiTableHead>
            <UiTableBody>
              {/* Price Row */}
              <UiTableRow>
                <UiTd className="font-medium text-slate-700">
                  {t("Monthly price")}
                </UiTd>
                {activePlans.map((plan) => (
                  <UiTd
                    key={`${plan.id}-price`}
                    className="text-center font-bold text-lg"
                  >
                    {rupees(plan.monthly_price)}
                  </UiTd>
                ))}
              </UiTableRow>
              <UiTableRow>
                <UiTd className="font-medium text-slate-700">
                  {t("Quarterly")}
                </UiTd>
                {activePlans.map((plan) => (
                  <UiTd
                    key={`${plan.id}-quarterly`}
                    className="text-center text-sm text-slate-600"
                  >
                    {rupees(plan.quarterly_price)}
                  </UiTd>
                ))}
              </UiTableRow>
              <UiTableRow>
                <UiTd className="font-medium text-slate-700">
                  {t("Annual (10× monthly)")}
                </UiTd>
                {activePlans.map((plan) => (
                  <UiTd
                    key={`${plan.id}-annual`}
                    className="text-center text-sm text-slate-600"
                  >
                    {rupees(plan.annual_price)}
                  </UiTd>
                ))}
              </UiTableRow>
              {/* Limits */}
              <UiTableRow>
                <UiTd className="font-medium text-slate-700">
                  {t("Invoices / month")}
                </UiTd>
                {activePlans.map((plan) => (
                  <UiTd key={`${plan.id}-invoices`} className="text-center">
                    {plan.invoice_limit ?? t("Custom")}
                  </UiTd>
                ))}
              </UiTableRow>
              <UiTableRow>
                <UiTd className="font-medium text-slate-700">
                  {t("Team members")}
                </UiTd>
                {activePlans.map((plan) => (
                  <UiTd key={`${plan.id}-users`} className="text-center">
                    {plan.user_limit ?? t("Custom")}
                  </UiTd>
                ))}
              </UiTableRow>
              <UiTableRow>
                <UiTd className="font-medium text-slate-700">
                  {t("Trial period")}
                </UiTd>
                {activePlans.map((plan) => (
                  <UiTd key={`${plan.id}-trial`} className="text-center">
                    {plan.trial_days > 0
                      ? `${plan.trial_days} ${t("days")}`
                      : t("None")}
                  </UiTd>
                ))}
              </UiTableRow>
              {/* Highlights */}
              <UiTableRow>
                <UiTd className="font-medium text-slate-700">
                  {t("Key highlights")}
                </UiTd>
                {activePlans.map((plan) => {
                  const highlights = PLAN_HIGHLIGHTS[plan.slug]?.features ?? [];
                  const chatbotEnabled = catalog.plan_entitlements.some(
                    (row) =>
                      row.plan_id === plan.id &&
                      row.feature_key === "ai_copilot" &&
                      row.enabled,
                  );
                  return (
                    <UiTd key={`${plan.id}-highlights`} className="text-left">
                      <div className="space-y-1">
                        {[
                          ...highlights,
                          ...(chatbotEnabled ? ["AI Assistant Chatbot"] : []),
                        ].map((label) => (
                          <div
                            key={label}
                            className="flex items-center gap-1.5 text-xs text-slate-600"
                          >
                            <Check size={12} className="text-forest" />
                            {t(label)}
                          </div>
                        ))}
                      </div>
                    </UiTd>
                  );
                })}
              </UiTableRow>
            </UiTableBody>
          </UiTable>
        </div>
      </UiSection>

      {/* Feature Matrix by Solution */}
      <UiSection className="mt-6" aria-label="Feature matrix">
        <UiBox className="flex items-end justify-between gap-3">
          <UiBox>
            <UiH2 className="text-lg font-bold">
              {t("Feature matrix by solution")}
            </UiH2>
            <UiText className="mt-1 text-xs text-slate-500">
              {t("Select a plan to manage its feature entitlements.")}
            </UiText>
          </UiBox>
          <FeatureCatalogPricing features={catalog.features} onSaved={load} />
        </UiBox>

        <div
          className="mt-4"
          role="tablist"
          aria-label={t("Subscription plans")}
        >
          {activePlans.map((plan) => {
            const isSelected = selected === plan.id;
            const enabledCount = catalog.plan_entitlements.filter(
              (item) => item.plan_id === plan.id && item.enabled,
            ).length;
            return (
              <button
                key={plan.id}
                type="button"
                role="tab"
                aria-selected={isSelected}
                onClick={() => {
                  setSelected(plan.id);
                  setPlanDetailsOpen(true);
                }}
                disabled={featureBusy}
                className={`group flex min-h-[120px] w-full min-w-0 flex-col items-stretch justify-start whitespace-normal rounded-xl border p-4 text-left transition hover:-translate-y-0.5 hover:shadow-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-forest disabled:cursor-wait disabled:opacity-60 ${isSelected ? "border-forest bg-emerald-50/50 ring-1 ring-forest" : "border-line bg-white"}`}
              >
                <div className="flex w-full min-w-0 items-start justify-between gap-3">
                  <div className="block min-w-0 flex-1">
                    <div className="flex items-center gap-2">
                      <UiStrong className="block truncate text-base font-bold">
                        {plan.name}
                      </UiStrong>
                      <UiSpan
                        className={`shrink-0 rounded-full px-2 py-1 text-[8px] font-bold uppercase tracking-wide ${plan.is_active ? "bg-emerald-100 text-emerald-800" : "bg-slate-100 text-slate-500"}`}
                      >
                        {plan.is_active ? t("Active") : t("Archived")}
                      </UiSpan>
                    </div>
                    <UiSmall className="mt-1 block truncate text-[11px] text-slate-500">
                      {plan.slug}
                    </UiSmall>
                  </div>
                </div>
                <div className="mt-3 flex items-end justify-between gap-2 border-t border-line pt-3">
                  <div>
                    <UiSmall className="block text-[10px] text-slate-500">
                      {t("Monthly")}
                    </UiSmall>
                    <UiStrong className="mt-0.5 block text-lg font-bold tabular-nums">
                      {rupees(plan.monthly_price)}
                      <UiSmall className="ml-1 text-[10px] font-normal text-slate-500">
                        / mo
                      </UiSmall>
                    </UiStrong>
                  </div>
                  <div
                    className={`inline-flex items-center gap-1 text-[11px] font-semibold ${isSelected ? "text-forest" : "text-slate-500"}`}
                  >
                    {enabledCount} {t("features")}
                    <ChevronRight size={14} />
                  </div>
                </div>
                <div className="mt-2 flex flex-wrap gap-x-3 gap-y-1 text-[10px] text-slate-500">
                  <span className="inline-flex items-center gap-1">
                    <FileText size={12} />
                    {plan.invoice_limit ?? t("Custom")} {t("invoices")}
                  </span>
                  <span className="inline-flex items-center gap-1">
                    <UsersRound size={12} />
                    {plan.user_limit ?? t("Custom")} {t("users")}
                  </span>
                  <span className="inline-flex items-center gap-1">
                    <Layers3 size={12} />
                    {enabledCount} {t("features")}
                  </span>
                </div>
              </button>
            );
          })}
        </div>
      </UiSection>

      {/* Create Plan Form */}
      {createOpen && (
        <UiForm
          onSubmit={createPlan}
          className="mt-4 rounded-2xl border border-line bg-white p-5 shadow-sm"
        >
          <UiBox className="flex items-start gap-3">
            <UiBox className="grid size-9 shrink-0 place-items-center rounded-lg bg-mint text-forest">
              <Plus size={17} />
            </UiBox>
            <UiBox>
              <UiH2 className="font-bold">{t("Create a plan")}</UiH2>
              <UiText className="mt-1 text-xs text-slate-500">
                {t(
                  "Set the plan name, billing prices, and default usage limits.",
                )}
              </UiText>
            </UiBox>
          </UiBox>
          <UiBox className="mt-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
            {[
              ["name", "Plan name"],
              ["slug", "Plan code"],
              ["description", "Description"],
              ["monthly", "Monthly price (₹)"],
              ["quarterly", "Quarterly price (₹)"],
              ["annual", "Annual price (₹)"],
              ["invoice_limit", "Monthly invoice limit"],
              ["user_limit", "User limit"],
              ["trial_days", "Trial days"],
            ].map(([name, label]) => (
              <UiLabel
                key={name}
                className="text-xs font-semibold text-slate-600"
              >
                {label}
                <UiInput
                  name={name}
                  required={name === "name" || name === "slug"}
                  type={
                    [
                      "monthly",
                      "quarterly",
                      "annual",
                      "invoice_limit",
                      "user_limit",
                      "trial_days",
                    ].includes(name)
                      ? "number"
                      : "text"
                  }
                  min="0"
                  step={
                    ["monthly", "quarterly", "annual"].includes(name)
                      ? "0.01"
                      : "1"
                  }
                  className="mt-1.5 min-h-10 w-full rounded-lg border border-line px-3 text-sm font-normal"
                />
              </UiLabel>
            ))}
          </UiBox>
          <UiButton className="mt-4 rounded-lg bg-forest px-4 py-2.5 text-sm font-semibold text-white">
            {t("Save plan")}
          </UiButton>
        </UiForm>
      )}

      {/* Plan Details Dialog */}
      <Dialog
        open={planDetailsOpen && Boolean(activePlan)}
        onOpenChange={setPlanDetailsOpen}
      >
        <DialogContent className="flex max-h-[90dvh] w-[calc(100%-2rem)] max-w-5xl flex-col gap-0 overflow-hidden p-0">
          <DialogHeader className="shrink-0 border-b border-line px-5 py-4 pr-12 text-left">
            <DialogTitle>
              {activePlan
                ? t("{value1} plan", { value1: String(activePlan.name) })
                : t("Plan details")}
            </DialogTitle>
            <DialogDescription className="mt-1 text-xs">
              {t(
                "Review prices, included features, and usage limits for this plan.",
              )}
            </DialogDescription>
          </DialogHeader>
          <div className="min-h-0 flex-1 overflow-y-auto">
            <UiSection className="overflow-hidden rounded-none border-0 p-0 shadow-none">
              {activePlan ? (
                <>
                  <UiBox className="flex flex-wrap items-start justify-between gap-4 border-b border-line bg-white p-5">
                    <UiBox className="min-w-0">
                      <UiText className="text-[10px] font-bold uppercase tracking-[.14em] text-forest">
                        {t("Selected plan")}
                      </UiText>
                      <UiBox className="mt-1 flex flex-wrap items-center gap-2">
                        <UiH2 className="text-xl font-bold">
                          {activePlan.name}
                        </UiH2>
                        <UiSpan
                          className={`rounded-full px-2.5 py-1 text-[9px] font-bold uppercase tracking-wide ${activePlan.is_active ? "bg-emerald-100 text-emerald-800" : "bg-slate-100 text-slate-500"}`}
                        >
                          {activePlan.is_active ? t("Active") : t("Archived")}
                        </UiSpan>
                      </UiBox>
                      {activePlan.description && (
                        <UiText className="mt-1 max-w-2xl text-sm text-slate-600">
                          {activePlan.description}
                        </UiText>
                      )}
                      <UiText className="mt-2 text-xs text-slate-500">
                        {t(
                          "Feature access is the default for companies on this plan. Company-specific overrides take priority and refresh within 10 seconds.",
                        )}
                      </UiText>
                    </UiBox>
                    <UiBox className="flex flex-wrap gap-2">
                      {[
                        {
                          label: "Monthly",
                          value: rupees(activePlan.monthly_price),
                        },
                        {
                          label: "Quarterly",
                          value: rupees(activePlan.quarterly_price),
                        },
                        {
                          label: "Annual",
                          value: rupees(activePlan.annual_price),
                        },
                      ].map((price) => (
                        <UiBox
                          key={price.label}
                          className="min-w-[92px] rounded-lg border border-line bg-slate-50 px-3 py-2"
                        >
                          <UiSmall className="block text-[10px] text-slate-500">
                            {price.label}
                          </UiSmall>
                          <UiStrong className="mt-1 block text-sm font-bold tabular-nums">
                            {price.value}
                          </UiStrong>
                        </UiBox>
                      ))}
                    </UiBox>
                  </UiBox>
                  <UiBox className="grid gap-0 xl:grid-cols-[minmax(0,1fr)_250px]">
                    <UiBox className="p-5">
                      <UiBox className="flex flex-wrap items-end justify-between gap-3">
                        <UiBox>
                          <UiH2 className="font-bold">
                            {t("Included features")}
                          </UiH2>
                          <UiText className="mt-1 text-xs text-slate-500">
                            {t(
                              "Turn a feature on or off for all companies using this plan.",
                            )}
                          </UiText>
                        </UiBox>
                        <UiText className="rounded-full bg-mint px-3 py-1 text-xs font-semibold text-forest">
                          {enabledFeatureCount}
                          {t(" of ")}
                          {catalog.features.length}
                          {t(" enabled")}
                        </UiText>
                      </UiBox>
                      {catalog.features.length ? (
                        <GroupedFeatureAccess
                          features={catalog.features.map((feature) => ({
                            ...feature,
                            enabled: Boolean(
                              catalog.plan_entitlements.find(
                                (row) =>
                                  row.plan_id === selected &&
                                  row.feature_key === feature.key,
                              )?.enabled ??
                              (feature.key.startsWith("fleet_") &&
                              feature.key !== "fleet_management"
                                ? catalog.plan_entitlements.find(
                                    (row) =>
                                      row.plan_id === selected &&
                                      row.feature_key === "fleet_management",
                                  )?.enabled
                                : feature.key === "settlement_review"
                                  ? catalog.plan_entitlements.find(
                                      (row) =>
                                        row.plan_id === selected &&
                                        row.feature_key === "payment_tracking",
                                    )?.enabled
                                  : false),
                            ),
                          }))}
                          busy={featureBusy}
                          onToggle={(key, enabled) =>
                            void toggleFeature(key, enabled)
                          }
                        />
                      ) : (
                        <UiText className="mt-5 rounded-xl border border-dashed border-line p-6 text-center text-sm text-slate-500">
                          {t("No features in the catalog yet.")}
                        </UiText>
                      )}
                    </UiBox>
                    <UiBox className="border-t border-line bg-slate-50/70 p-5 xl:border-l xl:border-t-0">
                      <UiBox className="flex items-start justify-between gap-2">
                        <UiBox>
                          <UiH2 className="font-bold">{t("Usage limits")}</UiH2>
                          <UiText className="mt-1 text-xs text-slate-500">
                            {t("Included in this plan")}
                          </UiText>
                        </UiBox>
                        <button
                          type="button"
                          onClick={() => {
                            setInvoiceLimit(
                              activePlan.invoice_limit?.toString() ?? "",
                            );
                            setUserLimit(
                              activePlan.user_limit?.toString() ?? "",
                            );
                            setTrialDays(activePlan.trial_days.toString());
                            setLimitsMessage("");
                            setLimitsOpen(true);
                          }}
                          className="shrink-0 rounded-lg border border-line bg-white px-2.5 py-1.5 text-xs font-semibold text-forest hover:bg-mint focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-forest"
                        >
                          {t("Edit limits")}
                        </button>
                      </UiBox>
                      <UiBox className="mt-4 space-y-3">
                        <UiBox className="flex items-center justify-between gap-2 rounded-lg border border-line bg-white p-3">
                          <UiSpan className="inline-flex items-center gap-2 text-xs text-slate-600">
                            <FileText size={14} />
                            {t("Invoices / month")}
                          </UiSpan>
                          <UiStrong className="text-sm tabular-nums">
                            {activePlan.invoice_limit ?? t("Custom")}
                          </UiStrong>
                        </UiBox>
                        <UiBox className="flex items-center justify-between gap-2 rounded-lg border border-line bg-white p-3">
                          <UiSpan className="inline-flex items-center gap-2 text-xs text-slate-600">
                            <UsersRound size={14} />
                            {t("Team members")}
                          </UiSpan>
                          <UiStrong className="text-sm tabular-nums">
                            {activePlan.user_limit ?? t("Custom")}
                          </UiStrong>
                        </UiBox>
                        <UiBox className="flex items-center justify-between gap-2 rounded-lg border border-line bg-white p-3">
                          <UiSpan className="inline-flex items-center gap-2 text-xs text-slate-600">
                            <CircleDollarSign size={14} />
                            {t("Trial period")}
                          </UiSpan>
                          <UiStrong className="text-sm tabular-nums">
                            {activePlan.trial_days}
                            {t(" days")}
                          </UiStrong>
                        </UiBox>
                      </UiBox>
                      <UiText className="mt-4 text-[10px] leading-4 text-slate-500">
                        {t(
                          "Feature prices below are catalog estimates. Checkout uses the base subscription price shown above.",
                        )}
                      </UiText>
                    </UiBox>
                  </UiBox>
                </>
              ) : (
                <UiBox className="p-7 text-center">
                  <UiH2 className="font-bold">{t("Select a plan")}</UiH2>
                  <UiText className="mt-1 text-sm text-slate-500">
                    {t("Choose a plan above to view its settings.")}
                  </UiText>
                </UiBox>
              )}
            </UiSection>
          </div>
        </DialogContent>
      </Dialog>

      {/* Edit Limits Dialog */}
      <Dialog
        open={limitsOpen}
        onOpenChange={(next) => {
          if (!limitsBusy) setLimitsOpen(next);
        }}
      >
        <DialogContent className="w-[calc(100%-2rem)] sm:max-w-md">
          <DialogHeader className="pr-8 text-left">
            <DialogTitle>
              {t("Edit ")}
              {activePlan?.name ?? t("plan")}
              {t(" usage limits")}
            </DialogTitle>
            <DialogDescription>
              {t(
                "Set monthly invoices and the maximum team size for this plan.",
              )}
            </DialogDescription>
          </DialogHeader>
          <form
            onSubmit={(event) => void saveLimits(event)}
            className="space-y-4"
          >
            <label className="block text-xs font-semibold text-slate-700">
              {t("Invoices per month")}
              <input
                type="number"
                min="0"
                step="1"
                inputMode="numeric"
                value={invoiceLimit}
                onChange={(event) => setInvoiceLimit(event.target.value)}
                placeholder={t("No limit")}
                className="mt-1.5 min-h-10 w-full rounded-lg border border-line bg-white px-3 text-sm font-normal"
              />
              <span className="mt-1 block text-[10px] font-normal text-slate-500">
                {t("Leave blank for no invoice limit.")}
              </span>
            </label>
            <label className="block text-xs font-semibold text-slate-700">
              {t("Team members")}
              <input
                type="number"
                min="0"
                step="1"
                inputMode="numeric"
                value={userLimit}
                onChange={(event) => setUserLimit(event.target.value)}
                placeholder={t("No limit")}
                className="mt-1.5 min-h-10 w-full rounded-lg border border-line bg-white px-3 text-sm font-normal"
              />
              <span className="mt-1 block text-[10px] font-normal text-slate-500">
                {t("Leave blank for no team-member limit.")}
              </span>
            </label>
            <label className="block text-xs font-semibold text-slate-700">
              {t("Trial period (days)")}
              <input
                type="number"
                min="0"
                step="1"
                inputMode="numeric"
                required
                value={trialDays}
                onChange={(event) => setTrialDays(event.target.value)}
                className="mt-1.5 min-h-10 w-full rounded-lg border border-line bg-white px-3 text-sm font-normal"
              />
              <span className="mt-1 block text-[10px] font-normal text-slate-500">
                {t("Use 0 for no trial period.")}
              </span>
            </label>
            {limitsMessage && (
              <UiAlert
                role="alert"
                className="border-rose-200 bg-rose-50 text-xs text-rose-800"
              >
                <ProviderMessage message={limitsMessage} />
              </UiAlert>
            )}
            <UiBox className="flex justify-end gap-2 border-t border-line pt-4">
              <button
                type="button"
                disabled={limitsBusy}
                onClick={() => setLimitsOpen(false)}
                className="rounded-lg border border-line px-3 py-2 text-xs font-semibold disabled:opacity-60"
              >
                {t("Cancel")}
              </button>
              <button
                type="submit"
                disabled={limitsBusy}
                className="rounded-lg bg-forest px-3 py-2 text-xs font-semibold text-white disabled:opacity-60"
              >
                {limitsBusy ? t("Saving…") : t("Save limits")}
              </button>
            </UiBox>
          </form>
        </DialogContent>
      </Dialog>
    </UiBox>
  );
}
