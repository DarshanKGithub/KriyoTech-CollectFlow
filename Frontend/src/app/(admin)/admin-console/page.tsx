"use client";
import { ProviderMessage } from "@/components/provider-message";
import { useLanguage, translateLabel } from "@/components/language-provider";
import Link from "next/link";
import dynamic from "next/dynamic";
import { useCallback, useEffect, useState } from "react";
import {
  ArrowUpRight,
  ArrowRight,
  Building2,
  CreditCard,
  ShieldCheck,
  UsersRound,
  Plus,
  RefreshCw,
  CircleAlert,
  Check,
  Wallet,
  Package,
  ChevronRight,
  CircleHelp,
} from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useAdminIdentity } from "@/components/admin/admin-context";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  CardDescription,
} from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { Separator } from "@/components/ui/separator";
const SubscriptionChart = dynamic(
  () =>
    import("@/components/admin/subscription-chart").then(
      (module) => module.SubscriptionChart,
    ),
  { ssr: false, loading: () => <Skeleton className="m-5 h-52" /> },
);
type Overview = {
  companies: number;
  active: number;
  trial: number;
  past_due: number;
  suspended: number;
  mrr_paise?: number;
  paid_this_month_paise?: number;
  failed_payments?: number;
  gateway_configured: boolean;
  two_factor_enforced: boolean;
  financial_access: boolean;
};
type Company = {
  id: string;
  name: string;
  workspace_key: string;
  subscription_status: string | null;
  owner_email: string | null;
};
const money = (value: number) =>
  new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 2,
  }).format(value / 100);
export default function AdminDashboardPage() {
  const { t } = useLanguage();
  const staff = useAdminIdentity(),
    canOnboard = Boolean(
      staff && ["SUPER_ADMIN", "ADMIN"].includes(staff.role),
    );
  const [data, setData] = useState<Overview | null>(null),
    [error, setError] = useState(""),
    [refreshing, setRefreshing] = useState(false),
    [loadedAt, setLoadedAt] = useState("");
  const [companies, setCompanies] = useState<Company[]>([]),
    [companyError, setCompanyError] = useState("");
  const load = useCallback(async () => {
    setRefreshing(true);
    setError("");
    try {
      const response = await apiFetch("/admin/dashboard/summary");
      if (!response.ok)
        throw new Error("Could not load the platform overview. Please retry.");
      setData(await response.json());
      setLoadedAt(
        new Date().toLocaleTimeString("en-IN", {
          hour: "2-digit",
          minute: "2-digit",
        }),
      );
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setRefreshing(false);
    }
  }, []);
  const loadCompanies = useCallback(async () => {
    if (!canOnboard) return;
    try {
      const response = await apiFetch("/admin/companies");
      if (!response.ok) throw new Error("Company portfolio is unavailable.");
      const body = await response.json();
      setCompanies((body.results || []).slice(0, 5));
      setCompanyError("");
    } catch (e) {
      setCompanyError((e as Error).message);
    }
  }, [canOnboard]);
  useEffect(() => {
    void load();
  }, [load]);
  useEffect(() => {
    void loadCompanies();
  }, [loadCompanies]);
  const refresh = () => {
    void load();
    void loadCompanies();
  };
  const metrics = data
    ? [
        {
          label: "Total companies",
          value: data.companies,
          detail: "Registered customer workspaces",
          icon: Building2,
          href: "/admin-console/companies",
        },
        {
          label: "Active subscriptions",
          value: data.active,
          detail: String(data.trial) + " subscription records on trial",
          icon: UsersRound,
          href: "/admin-console/subscriptions",
        },
        ...(data.financial_access
          ? [
              {
                label: "Monthly recurring revenue",
                value: money(data.mrr_paise ?? 0),
                detail: "Recorded active-plan monthly equivalent",
                icon: Wallet,
                href: "/admin-console/subscriptions",
              },
              {
                label: "Collected this month",
                value: money(data.paid_this_month_paise ?? 0),
                detail: "Paid platform billing records",
                icon: CreditCard,
                href: "/admin-console/payments",
              },
            ]
          : [
              {
                label: "Trial subscriptions",
                value: data.trial,
                detail: "Subscription records in trial",
                icon: Package,
                href: "/admin-console/subscriptions",
              },
              {
                label: "Suspended subscriptions",
                value: data.suspended,
                detail: "Workspace access is restricted",
                icon: ShieldCheck,
                href: "/admin-console/subscriptions",
              },
            ]),
      ]
    : [];
  const issues = data
    ? [
        {
          label: "Past-due subscriptions",
          count: data.past_due,
          description: "Review collection and billing status",
          href: "/admin-console/subscriptions",
        },
        {
          label: "Suspended subscriptions",
          count: data.suspended,
          description: "Check account access and next steps",
          href: "/admin-console/subscriptions",
        },
        ...(data.financial_access
          ? [
              {
                label: "Failed payment records",
                count: data.failed_payments ?? 0,
                description: "Inspect payment history before retrying",
                href: "/admin-console/payments",
              },
            ]
          : []),
      ]
    : [];
  const issueCount = issues.reduce((sum, item) => sum + item.count, 0);
  const subscriptions = data
    ? [data.active, data.trial, data.past_due, data.suspended]
    : [];
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="mb-2 flex items-center gap-2">
            <span className="h-1.5 w-1.5 rounded-full bg-forest" />
            <p className="text-[10px] font-semibold uppercase tracking-[.16em] text-forest">
              {t("Platform overview")}
            </p>
          </div>
          <h1 className="text-[28px] font-semibold tracking-tight md:text-[30px]">
            {t("Your business, at a glance.")}
          </h1>
          <p className="mt-2 text-[13px] text-muted-foreground">
            {t(
              "Customer accounts, subscription health and platform billing in one place.",
            )}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            className="bg-white"
            disabled={refreshing}
            onClick={refresh}
          >
            <RefreshCw size={14} className={refreshing ? "animate-spin" : ""} />
            {t("Refresh")}
          </Button>
          {canOnboard && (
            <Button asChild>
              <Link href="/admin-console/companies?create=1">
                <Plus size={15} />
                {t("Add company")}
              </Link>
            </Button>
          )}
        </div>
      </div>
      {error && (
        <div
          role="alert"
          className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-800"
        >
          <ProviderMessage message={error} />
          {data && t(" Previously loaded figures may be out of date.")}
          <Button variant="ghost" size="sm" onClick={refresh}>
            {t("Retry")}
          </Button>
        </div>
      )}
      {!data && !error ? (
        <>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            {[0, 1, 2, 3].map((i) => (
              <Skeleton key={i} className="h-[146px] rounded-xl" />
            ))}
          </div>
          <Skeleton className="h-80 rounded-xl" />
        </>
      ) : (
        data && (
          <>
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
              {metrics.map((item) => (
                <Card
                  key={item.label}
                  className="overflow-hidden rounded-xl border-border shadow-[0_2px_8px_rgba(31,61,43,.025)]"
                >
                  <CardContent className="p-5">
                    <div className="flex items-center justify-between">
                      <p className="text-xs font-medium text-muted-foreground">
                        {translateLabel(item.label, t)}
                      </p>
                      <span className="grid size-8 place-items-center rounded-lg border border-emerald-100 bg-emerald-50/60 text-forest">
                        <item.icon size={16} />
                      </span>
                    </div>
                    <p className="mt-4 text-[29px] font-semibold leading-none tracking-tight tabular-nums">
                      {item.value}
                    </p>
                    <p className="mt-3 text-[10px] leading-4 text-muted-foreground">
                      {translateLabel(item.detail, t)}
                    </p>
                  </CardContent>
                </Card>
              ))}
            </div>
            <div className="grid gap-5 xl:grid-cols-[minmax(0,1.65fr)_minmax(290px,1fr)]">
              <Card className="min-w-0 rounded-xl shadow-sm">
                <CardHeader className="flex flex-row items-center justify-between space-y-0 border-b px-5 py-4">
                  <div>
                    <CardTitle className="text-sm font-semibold">
                      {t("Subscription health")}
                    </CardTitle>
                    <CardDescription className="mt-1 text-[11px]">
                      {t("Current counts for reported subscription statuses")}
                    </CardDescription>
                  </div>
                  <Badge variant="secondary" className="font-normal">
                    {t("Live records")}
                  </Badge>
                </CardHeader>
                <CardContent className="px-3 pb-2 pt-4">
                  {subscriptions.some((value) => value > 0) ? (
                    <SubscriptionChart values={subscriptions} />
                  ) : (
                    <div className="flex h-[238px] flex-col items-center justify-center gap-2 text-muted-foreground">
                      <UsersRound size={26} />
                      <p className="text-sm">
                        {t("No subscription records in these statuses.")}
                      </p>
                      <p className="text-xs">
                        {t("New company subscriptions will appear here.")}
                      </p>
                    </div>
                  )}
                </CardContent>
                <div className="flex items-center justify-between border-t px-5 py-3 text-[11px] text-muted-foreground">
                  <span>
                    {t(
                      "Counts are subscription records, not unique companies.",
                    )}
                  </span>
                  <Link
                    href="/admin-console/subscriptions"
                    className="flex items-center gap-1 font-medium text-forest"
                  >
                    {t("View subscriptions")}
                    <ArrowUpRight size={13} />
                  </Link>
                </div>
              </Card>
              <Card className="rounded-xl shadow-sm">
                <CardHeader className="border-b px-5 py-4">
                  <div className="flex items-center justify-between">
                    <CardTitle className="text-sm font-semibold">
                      {t("Needs attention")}
                    </CardTitle>
                    <Badge
                      variant="outline"
                      className={
                        issueCount
                          ? "border-amber-200 bg-amber-50 text-amber-800"
                          : "border-emerald-200 bg-emerald-50 text-forest"
                      }
                    >
                      {issueCount}
                      {t(" records")}
                    </Badge>
                  </div>
                  <CardDescription className="text-[11px]">
                    {t("A short list of billing and access priorities")}
                  </CardDescription>
                </CardHeader>
                <CardContent className="p-0">
                  {issues.map((item) => (
                    <Link
                      key={item.label}
                      href={item.href}
                      className="flex items-center gap-3 border-b px-5 py-4 transition-colors last:border-0 hover:bg-secondary/70"
                    >
                      <span
                        className={
                          item.count
                            ? "grid size-8 shrink-0 place-items-center rounded-lg bg-amber-50 text-amber-700"
                            : "grid size-8 shrink-0 place-items-center rounded-lg bg-secondary text-muted-foreground"
                        }
                      >
                        {item.count ? (
                          <CircleAlert size={16} />
                        ) : (
                          <Check size={16} />
                        )}
                      </span>
                      <span className="min-w-0 flex-1">
                        <span className="block text-xs font-semibold">
                          {translateLabel(item.label, t)}
                        </span>
                        <span className="mt-1 block text-[10px] leading-4 text-muted-foreground">
                          {translateLabel(item.description, t)}
                        </span>
                      </span>
                      <span className="text-lg font-semibold tabular-nums">
                        {item.count}
                      </span>
                      <ChevronRight
                        size={13}
                        className="text-muted-foreground"
                      />
                    </Link>
                  ))}
                  <div className="border-t bg-secondary/40 px-5 py-3 text-[10px] leading-4 text-muted-foreground">
                    {t(
                      "These categories can overlap. Review each record before taking action.",
                    )}
                  </div>
                </CardContent>
              </Card>
            </div>
            <div className="grid gap-5 xl:grid-cols-[minmax(0,1.65fr)_minmax(290px,1fr)]">
              {canOnboard ? (
                <Card className="min-w-0 overflow-hidden rounded-xl shadow-sm">
                  <CardHeader className="flex flex-row items-center justify-between space-y-0 border-b px-5 py-4">
                    <div>
                      <CardTitle className="text-sm font-semibold">
                        {t("Company portfolio")}
                      </CardTitle>
                      <CardDescription className="mt-1 text-[11px]">
                        {t("A quick look at your customer workspaces")}
                      </CardDescription>
                    </div>
                    <Button
                      asChild
                      variant="ghost"
                      size="sm"
                      className="text-forest"
                    >
                      <Link href="/admin-console/companies">
                        {t("View all")}
                        <ArrowRight size={13} />
                      </Link>
                    </Button>
                  </CardHeader>
                  <CardContent className="p-0">
                    {companyError ? (
                      <div role="alert" className="p-5 text-xs text-red-700">
                        <ProviderMessage message={companyError} />
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => void loadCompanies()}
                        >
                          {t("Retry")}
                        </Button>
                      </div>
                    ) : companies.length ? (
                      companies.map((company) => (
                        <Link
                          key={company.id}
                          href={"/admin-console/companies/" + company.id}
                          className="flex items-center gap-3 border-b px-5 py-3.5 last:border-0 hover:bg-secondary/60"
                        >
                          <span className="grid size-9 shrink-0 place-items-center rounded-lg border bg-secondary/60 text-xs font-semibold text-forest">
                            {company.name.slice(0, 2).toUpperCase()}
                          </span>
                          <span className="min-w-0 flex-1">
                            <span className="block truncate text-xs font-semibold">
                              {company.name}
                            </span>
                            <span className="mt-0.5 block truncate text-[10px] text-muted-foreground">
                              {company.owner_email || t("Owner access pending")}
                            </span>
                          </span>
                          <Badge
                            variant="secondary"
                            className="text-[9px] font-medium"
                          >
                            {(
                              company.subscription_status || "No subscription"
                            ).replaceAll("_", " ")}
                          </Badge>
                          <ChevronRight
                            size={13}
                            className="text-muted-foreground"
                          />
                        </Link>
                      ))
                    ) : (
                      <div className="flex min-h-44 flex-col items-center justify-center p-6 text-center">
                        <Building2 className="mb-3 text-muted-foreground" />
                        <p className="text-sm font-medium">
                          {t("Your first company starts here")}
                        </p>
                        <p className="mt-1 text-xs text-muted-foreground">
                          {t("Create a workspace and invite its owner.")}
                        </p>
                        <Button asChild size="sm" className="mt-4">
                          <Link href="/admin-console/companies?create=1">
                            <Plus size={13} />
                            {t("Add company")}
                          </Link>
                        </Button>
                      </div>
                    )}
                  </CardContent>
                </Card>
              ) : (
                <Card className="rounded-xl shadow-sm">
                  <CardHeader>
                    <CardTitle className="text-sm">
                      {t("Your admin workspace")}
                    </CardTitle>
                    <CardDescription className="text-xs">
                      {t(
                        "Use your authorized tools to review platform records.",
                      )}
                    </CardDescription>
                  </CardHeader>
                  <CardContent className="space-y-3">
                    <Button
                      asChild
                      variant="outline"
                      className="w-full justify-between"
                    >
                      <Link href="/admin-console/subscriptions">
                        {t("Subscription records")}
                        <ArrowUpRight size={14} />
                      </Link>
                    </Button>
                    <Button
                      asChild
                      variant="outline"
                      className="w-full justify-between"
                    >
                      <Link href="/admin-console/usage">
                        {t("Usage and limits")}
                        <ArrowUpRight size={14} />
                      </Link>
                    </Button>
                  </CardContent>
                </Card>
              )}
              <Card className="rounded-xl shadow-sm">
                <CardHeader className="border-b px-5 py-4">
                  <CardTitle className="flex items-center gap-2 text-sm font-semibold">
                    <ShieldCheck size={15} className="text-forest" />
                    {t("Platform readiness")}
                  </CardTitle>
                  <CardDescription className="text-[11px]">
                    {t("Configuration, not a live availability monitor")}
                  </CardDescription>
                </CardHeader>
                <CardContent className="px-5 py-3">
                  <div className="flex items-center justify-between py-3">
                    <span className="text-xs">{t("Razorpay connection")}</span>
                    <Badge
                      variant="outline"
                      className={
                        data.gateway_configured
                          ? "border-emerald-200 bg-emerald-50 text-forest"
                          : "border-amber-200 bg-amber-50 text-amber-800"
                      }
                    >
                      {data.gateway_configured
                        ? t("Configured")
                        : t("Not configured")}
                    </Badge>
                  </div>
                  <Separator />
                  <div className="flex items-center justify-between py-3">
                    <span className="text-xs">
                      {t("Staff two-factor policy")}
                    </span>
                    <Badge
                      variant="outline"
                      className={
                        data.two_factor_enforced
                          ? "text-forest"
                          : "text-amber-800"
                      }
                    >
                      {data.two_factor_enforced
                        ? t("Enforced")
                        : t("Not enforced")}
                    </Badge>
                  </div>
                  <Separator />
                  <div className="flex items-start gap-2 py-3 text-[10px] leading-5 text-muted-foreground">
                    <CircleHelp size={14} className="mt-0.5 shrink-0" />
                    {t(
                      "Revenue figures describe platform subscriptions. Client payments and merchant settlements remain separate.",
                    )}
                  </div>
                </CardContent>
              </Card>
            </div>
            <div className="flex flex-wrap items-center justify-between gap-2 text-[10px] text-muted-foreground">
              <span className="flex items-center gap-1.5">
                <ShieldCheck size={12} />
                {t("Read from current platform records · No sample figures")}
              </span>
              <span>
                {t("Last refreshed ")}
                {loadedAt || "—"}
              </span>
            </div>
          </>
        )
      )}
    </div>
  );
}
