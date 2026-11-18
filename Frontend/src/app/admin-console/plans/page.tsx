"use client";
import { FeatureCatalogPricing, GroupedFeatureAccess, type CatalogFeature } from "@/components/admin/feature-catalog";
import { PageSkeleton } from "@/components/content-skeleton";
import { UiAlert, UiBox, UiButton, UiForm, UiH1, UiH2, UiInput, UiLabel, UiSection, UiSmall, UiSpan, UiStrong, UiText } from "@/components/admin/admin-ui";
import { FormEvent, useCallback, useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";
import { Check, ChevronRight, CircleDollarSign, FileText, Layers3, Package, Plus, UsersRound } from "lucide-react";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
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
const rupees = (paise: number | null) => paise == null ? "Custom" : new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 0 }).format(paise / 100);
export default function PlansPage() {
    const [plans, setPlans] = useState<Plan[]>([]);
    const [catalog, setCatalog] = useState<Catalog>({ features: [], plan_entitlements: [] });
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
    const load = useCallback(async () => { const [p, f] = await Promise.all([apiFetch("/admin/plans"), apiFetch("/admin/features")]); if (p.ok) {
        const data = await p.json();
        setPlans(data);
        setSelected(current => current || (data.length ? data[0].id : ""));
    } if (f.ok)
        setCatalog(await f.json()); }, []);
    useEffect(() => { void load().catch(() => setMessage("Could not load plans and features. Please refresh to retry.")).finally(() => setInitialLoading(false)); }, [load]);
    async function createPlan(e: FormEvent<HTMLFormElement>) { e.preventDefault(); const form = new FormData(e.currentTarget); const price = (key: string) => { const v = String(form.get(key) || "").trim(); return v === "" ? null : Math.round(Number(v) * 100); }; const payload = { name: form.get("name"), slug: form.get("slug"), description: form.get("description"), monthly_price: price("monthly"), quarterly_price: price("quarterly"), annual_price: price("annual"), invoice_limit: form.get("invoice_limit") ? Number(form.get("invoice_limit")) : null, user_limit: form.get("user_limit") ? Number(form.get("user_limit")) : null, trial_days: Number(form.get("trial_days") || 0) }; const r = await apiFetch("/admin/plans", { method: "POST", body: JSON.stringify(payload) }); const data = await r.json(); if (!r.ok) {
        setMessage(JSON.stringify(data));
        return;
    } setMessage("Plan created."); setCreateOpen(false); await load(); }
    async function toggleFeature(featureKey: string, enabled: boolean) {
        if (featureBusy) return;
        setFeatureBusy(true);
        try {
            const response = await apiFetch(`/admin/plans/${selected}/features`, { method: "PATCH", body: JSON.stringify({ feature_key: featureKey, enabled }) });
            if (!response.ok) throw new Error("Could not update this entitlement.");
            await load(); setMessage("Plan feature access updated.");
        } catch { setMessage("Could not update this entitlement. Please retry."); }
        finally { setFeatureBusy(false); }
    }
    async function saveLimits(event: FormEvent<HTMLFormElement>) {
        event.preventDefault();
        if (!activePlan) return;
        const toLimit = (value: string) => value.trim() === "" ? null : Number(value);
        const nextInvoiceLimit = toLimit(invoiceLimit);
        const nextUserLimit = toLimit(userLimit);
        const nextTrialDays = Number(trialDays);
        if ([nextInvoiceLimit, nextUserLimit].some(value => value !== null && (!Number.isInteger(value) || value < 0)) || !Number.isInteger(nextTrialDays) || nextTrialDays < 0) {
            setLimitsMessage("Enter whole numbers zero or greater. Invoice and team limits can be left blank for no limit.");
            return;
        }
        setLimitsBusy(true);
        setLimitsMessage("");
        try {
            const response = await apiFetch(`/admin/plans/${activePlan.id}`, { method: "PATCH", body: JSON.stringify({ invoice_limit: nextInvoiceLimit, user_limit: nextUserLimit, trial_days: nextTrialDays }) });
            const data = await response.json();
            if (!response.ok) throw new Error(typeof data === "string" ? data : JSON.stringify(data));
            await load();
            setLimitsOpen(false);
            setMessage(`${activePlan.name} usage limits updated.`);
        } catch (error) {
            setLimitsMessage(error instanceof Error ? error.message : "Could not update the plan limits.");
        } finally {
            setLimitsBusy(false);
        }
    }
    const activePlan = plans.find(p => p.id === selected);
    const enabledFeatureCount = catalog.features.filter(feature => Boolean(catalog.plan_entitlements.find(row => row.plan_id === selected && row.feature_key === feature.key)?.enabled)).length;
    if (initialLoading) return <PageSkeleton variant="cards" label="Loading plans and features" />;
    return <UiBox className="mx-auto w-full max-w-[1480px]">
      <UiBox className="flex flex-wrap items-end justify-between gap-4">
        <UiBox>
          <UiText className="text-[10px] font-bold uppercase tracking-[.15em] text-forest">Commercial configuration</UiText>
          <UiH1 className="mt-1.5 text-3xl font-bold">Plans & features</UiH1>
          <UiText className="mt-1.5 max-w-3xl text-sm leading-6 text-slate-500">Set subscription prices and limits, then choose which tools each plan includes.</UiText>
        </UiBox>
        <UiButton type="button" onClick={() => setCreateOpen(!createOpen)} className="inline-flex items-center gap-2 rounded-lg bg-forest px-4 py-2.5 text-sm font-semibold text-white">
          {createOpen ? "Close form" : <><Plus size={16}/>Create plan</>}
        </UiButton>
      </UiBox>

      {message && <UiAlert role="status" className="mt-4 border-emerald-200 bg-emerald-50 text-sm text-emerald-900">{message}</UiAlert>}

      <UiBox aria-label="Plan summary" className="mt-5 grid gap-3 sm:grid-cols-3">
        {[
          { label: "Plans", value: plans.length, detail: "Available in your catalog", icon: Package },
          { label: "Active plans", value: plans.filter(plan => plan.is_active).length, detail: "Can be assigned to companies", icon: Check },
          { label: "Features", value: catalog.features.length, detail: "Across all solutions", icon: Layers3 },
        ].map(item => <UiSection key={item.label} className="flex items-center gap-3 p-4">
          <UiBox className="grid size-10 shrink-0 place-items-center rounded-xl bg-mint text-forest"><item.icon size={18}/></UiBox>
          <UiBox><UiText className="text-xs font-medium text-slate-500">{item.label}</UiText><UiStrong className="mt-0.5 block text-xl leading-none tabular-nums">{item.value}</UiStrong><UiSmall className="mt-1 block text-[10px] text-slate-500">{item.detail}</UiSmall></UiBox>
        </UiSection>)}
      </UiBox>

      {createOpen && <UiForm onSubmit={createPlan} className="mt-4 rounded-2xl border border-line bg-white p-5 shadow-sm">
        <UiBox className="flex items-start gap-3"><UiBox className="grid size-9 shrink-0 place-items-center rounded-lg bg-mint text-forest"><Plus size={17}/></UiBox><UiBox><UiH2 className="font-bold">Create a plan</UiH2><UiText className="mt-1 text-xs text-slate-500">Set the plan name, billing prices, and default usage limits.</UiText></UiBox></UiBox>
        <UiBox className="mt-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {[ ["name", "Plan name"], ["slug", "Plan code"], ["description", "Description"], ["monthly", "Monthly price (₹)"], ["quarterly", "Quarterly price (₹)"], ["annual", "Annual price (₹)"], ["invoice_limit", "Monthly invoice limit"], ["user_limit", "User limit"], ["trial_days", "Trial days"] ].map(([name, label]) => <UiLabel key={name} className="text-xs font-semibold text-slate-600">{label}<UiInput name={name} required={name === "name" || name === "slug"} type={["monthly", "quarterly", "annual", "invoice_limit", "user_limit", "trial_days"].includes(name) ? "number" : "text"} min="0" step={["monthly", "quarterly", "annual"].includes(name) ? "0.01" : "1"} className="mt-1.5 min-h-10 w-full rounded-lg border border-line px-3 text-sm font-normal"/></UiLabel>)}
        </UiBox>
        <UiButton className="mt-4 rounded-lg bg-forest px-4 py-2.5 text-sm font-semibold text-white">Save plan</UiButton>
      </UiForm>}

      <UiBox className="mt-6 flex flex-wrap items-end justify-between gap-3">
        <UiBox><UiH2 className="text-lg font-bold">Choose a plan to manage</UiH2><UiText className="mt-1 text-xs text-slate-500">Select a plan to review its price, usage limits, and included features.</UiText></UiBox>
        <UiBox className="flex flex-wrap items-center gap-3"><UiText className="text-xs text-slate-500">{plans.length} {plans.length === 1 ? "plan" : "plans"}</UiText><FeatureCatalogPricing features={catalog.features} onSaved={load}/></UiBox>
      </UiBox>

      {!plans.length ? <UiSection className="mt-3 border-dashed p-8 text-center"><UiBox className="mx-auto grid size-11 place-items-center rounded-xl bg-mint text-forest"><Package size={20}/></UiBox><UiH2 className="mt-3 font-bold">No plans yet</UiH2><UiText className="mt-1 text-sm text-slate-500">Create your first plan to start configuring company access.</UiText></UiSection> : <UiBox role="tablist" aria-label="Subscription plans" className="mt-3 grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
        {plans.map(plan => {
          const isSelected = selected === plan.id;
          const enabledCount = catalog.plan_entitlements.filter(item => item.plan_id === plan.id && item.enabled).length;
          return <button key={plan.id} type="button" role="tab" aria-selected={isSelected} onClick={() => { setSelected(plan.id); setPlanDetailsOpen(true); }} disabled={featureBusy} className={`group flex min-h-[154px] w-full min-w-0 flex-col items-stretch justify-start whitespace-normal rounded-xl border p-4 text-left transition hover:-translate-y-0.5 hover:shadow-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-forest disabled:cursor-wait disabled:opacity-60 ${isSelected ? "border-forest bg-emerald-50/50 ring-1 ring-forest" : "border-line bg-white"}`}>
            <UiSpan className="flex w-full min-w-0 items-start justify-between gap-3"><UiSpan className="block min-w-0 flex-1"><UiStrong className="block truncate text-base font-bold">{plan.name}</UiStrong><UiSmall className="mt-1 block truncate text-[11px] text-slate-500">{plan.slug}</UiSmall></UiSpan><UiSpan className={`shrink-0 rounded-full px-2.5 py-1 text-[9px] font-bold uppercase tracking-wide ${plan.is_active ? "bg-emerald-100 text-emerald-800" : "bg-slate-100 text-slate-500"}`}>{plan.is_active ? "Active" : "Archived"}</UiSpan></UiSpan>
            <UiSpan className="mt-4 flex items-end justify-between gap-2 border-t border-line pt-3"><UiSpan><UiSmall className="block text-[10px] text-slate-500">Monthly</UiSmall><UiStrong className="mt-0.5 block text-lg font-bold tabular-nums">{rupees(plan.monthly_price)}<UiSmall className="ml-1 text-[10px] font-normal text-slate-500">/ mo</UiSmall></UiStrong></UiSpan><UiSpan className={`inline-flex items-center gap-1 text-[11px] font-semibold ${isSelected ? "text-forest" : "text-slate-500"}`}>{enabledCount} features<ChevronRight size={14}/></UiSpan></UiSpan>
            <UiSpan className="mt-3 flex flex-wrap gap-x-3 gap-y-1 text-[10px] text-slate-500"><UiSpan className="inline-flex items-center gap-1"><FileText size={12}/>{plan.invoice_limit ?? "Custom"} invoices</UiSpan><UiSpan className="inline-flex items-center gap-1"><UsersRound size={12}/>{plan.user_limit ?? "Custom"} users</UiSpan></UiSpan>
          </button>;
        })}
      </UiBox>}

      <Dialog open={planDetailsOpen && Boolean(activePlan)} onOpenChange={setPlanDetailsOpen}>
      <DialogContent className="flex max-h-[90dvh] w-[calc(100%-2rem)] max-w-5xl flex-col gap-0 overflow-hidden p-0">
        <DialogHeader className="shrink-0 border-b border-line px-5 py-4 pr-12 text-left">
          <DialogTitle>{activePlan ? `${activePlan.name} plan` : "Plan details"}</DialogTitle>
          <DialogDescription className="mt-1 text-xs">Review prices, included features, and usage limits for this plan.</DialogDescription>
        </DialogHeader>
        <div className="min-h-0 flex-1 overflow-y-auto">
      <UiSection className="overflow-hidden rounded-none border-0 p-0 shadow-none">
        {activePlan ? <>
          <UiBox className="flex flex-wrap items-start justify-between gap-4 border-b border-line bg-white p-5">
            <UiBox className="min-w-0"><UiText className="text-[10px] font-bold uppercase tracking-[.14em] text-forest">Selected plan</UiText><UiBox className="mt-1 flex flex-wrap items-center gap-2"><UiH2 className="text-xl font-bold">{activePlan.name}</UiH2><UiSpan className={`rounded-full px-2.5 py-1 text-[9px] font-bold uppercase tracking-wide ${activePlan.is_active ? "bg-emerald-100 text-emerald-800" : "bg-slate-100 text-slate-500"}`}>{activePlan.is_active ? "Active" : "Archived"}</UiSpan></UiBox>{activePlan.description && <UiText className="mt-1 max-w-2xl text-sm text-slate-600">{activePlan.description}</UiText>}<UiText className="mt-2 text-xs text-slate-500">Feature access is the default for companies on this plan. Company-specific overrides take priority and refresh within 10 seconds.</UiText></UiBox>
            <UiBox className="flex flex-wrap gap-2">
              {[ { label: "Monthly", value: rupees(activePlan.monthly_price) }, { label: "Quarterly", value: rupees(activePlan.quarterly_price) }, { label: "Annual", value: rupees(activePlan.annual_price) } ].map(price => <UiBox key={price.label} className="min-w-[92px] rounded-lg border border-line bg-slate-50 px-3 py-2"><UiSmall className="block text-[10px] text-slate-500">{price.label}</UiSmall><UiStrong className="mt-1 block text-sm font-bold tabular-nums">{price.value}</UiStrong></UiBox>)}
            </UiBox>
          </UiBox>
          <UiBox className="grid gap-0 xl:grid-cols-[minmax(0,1fr)_250px]">
            <UiBox className="p-5"><UiBox className="flex flex-wrap items-end justify-between gap-3"><UiBox><UiH2 className="font-bold">Included features</UiH2><UiText className="mt-1 text-xs text-slate-500">Turn a feature on or off for all companies using this plan.</UiText></UiBox><UiText className="rounded-full bg-mint px-3 py-1 text-xs font-semibold text-forest">{enabledFeatureCount} of {catalog.features.length} enabled</UiText></UiBox>
              {catalog.features.length ? <GroupedFeatureAccess features={catalog.features.map(feature => ({ ...feature, enabled: Boolean(catalog.plan_entitlements.find(row => row.plan_id === selected && row.feature_key === feature.key)?.enabled ?? (feature.key.startsWith("fleet_") && feature.key !== "fleet_management" ? catalog.plan_entitlements.find(row => row.plan_id === selected && row.feature_key === "fleet_management")?.enabled : feature.key === "settlement_review" ? catalog.plan_entitlements.find(row => row.plan_id === selected && row.feature_key === "payment_tracking")?.enabled : false)) }))} busy={featureBusy} onToggle={(key, enabled) => void toggleFeature(key, enabled)}/> : <UiText className="mt-5 rounded-xl border border-dashed border-line p-6 text-center text-sm text-slate-500">No features in the catalog yet.</UiText>}
            </UiBox>
            <UiBox className="border-t border-line bg-slate-50/70 p-5 xl:border-l xl:border-t-0">
              <UiBox className="flex items-start justify-between gap-2"><UiBox><UiH2 className="font-bold">Usage limits</UiH2><UiText className="mt-1 text-xs text-slate-500">Included in this plan</UiText></UiBox><button type="button" onClick={() => { setInvoiceLimit(activePlan.invoice_limit?.toString() ?? ""); setUserLimit(activePlan.user_limit?.toString() ?? ""); setTrialDays(activePlan.trial_days.toString()); setLimitsMessage(""); setLimitsOpen(true); }} className="shrink-0 rounded-lg border border-line bg-white px-2.5 py-1.5 text-xs font-semibold text-forest hover:bg-mint focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-forest">Edit limits</button></UiBox>
              <UiBox className="mt-4 space-y-3"><UiBox className="flex items-center justify-between gap-2 rounded-lg border border-line bg-white p-3"><UiSpan className="inline-flex items-center gap-2 text-xs text-slate-600"><FileText size={14}/>Invoices / month</UiSpan><UiStrong className="text-sm tabular-nums">{activePlan.invoice_limit ?? "Custom"}</UiStrong></UiBox><UiBox className="flex items-center justify-between gap-2 rounded-lg border border-line bg-white p-3"><UiSpan className="inline-flex items-center gap-2 text-xs text-slate-600"><UsersRound size={14}/>Team members</UiSpan><UiStrong className="text-sm tabular-nums">{activePlan.user_limit ?? "Custom"}</UiStrong></UiBox><UiBox className="flex items-center justify-between gap-2 rounded-lg border border-line bg-white p-3"><UiSpan className="inline-flex items-center gap-2 text-xs text-slate-600"><CircleDollarSign size={14}/>Trial period</UiSpan><UiStrong className="text-sm tabular-nums">{activePlan.trial_days} days</UiStrong></UiBox></UiBox>
              <UiText className="mt-4 text-[10px] leading-4 text-slate-500">Feature prices below are catalog estimates. Checkout uses the base subscription price shown above.</UiText>
            </UiBox>
          </UiBox>
        </> : <UiBox className="p-7 text-center"><UiH2 className="font-bold">Select a plan</UiH2><UiText className="mt-1 text-sm text-slate-500">Choose a plan above to view its settings.</UiText></UiBox>}
      </UiSection>
        </div>
      </DialogContent>
      </Dialog>
      <Dialog open={limitsOpen} onOpenChange={next => { if (!limitsBusy) setLimitsOpen(next); }}>
        <DialogContent className="w-[calc(100%-2rem)] sm:max-w-md">
          <DialogHeader className="pr-8 text-left">
            <DialogTitle>Edit {activePlan?.name ?? "plan"} usage limits</DialogTitle>
            <DialogDescription>Set monthly invoices and the maximum team size for this plan.</DialogDescription>
          </DialogHeader>
          <form onSubmit={event => void saveLimits(event)} className="space-y-4">
            <label className="block text-xs font-semibold text-slate-700">Invoices per month<input type="number" min="0" step="1" inputMode="numeric" value={invoiceLimit} onChange={event => setInvoiceLimit(event.target.value)} placeholder="No limit" className="mt-1.5 min-h-10 w-full rounded-lg border border-line bg-white px-3 text-sm font-normal"/><span className="mt-1 block text-[10px] font-normal text-slate-500">Leave blank for no invoice limit.</span></label>
            <label className="block text-xs font-semibold text-slate-700">Team members<input type="number" min="0" step="1" inputMode="numeric" value={userLimit} onChange={event => setUserLimit(event.target.value)} placeholder="No limit" className="mt-1.5 min-h-10 w-full rounded-lg border border-line bg-white px-3 text-sm font-normal"/><span className="mt-1 block text-[10px] font-normal text-slate-500">Leave blank for no team-member limit.</span></label>
            <label className="block text-xs font-semibold text-slate-700">Trial period (days)<input type="number" min="0" step="1" inputMode="numeric" required value={trialDays} onChange={event => setTrialDays(event.target.value)} className="mt-1.5 min-h-10 w-full rounded-lg border border-line bg-white px-3 text-sm font-normal"/><span className="mt-1 block text-[10px] font-normal text-slate-500">Use 0 for no trial period.</span></label>
            {limitsMessage && <UiAlert role="alert" className="border-rose-200 bg-rose-50 text-xs text-rose-800">{limitsMessage}</UiAlert>}
            <UiBox className="flex justify-end gap-2 border-t border-line pt-4"><button type="button" disabled={limitsBusy} onClick={() => setLimitsOpen(false)} className="rounded-lg border border-line px-3 py-2 text-xs font-semibold disabled:opacity-60">Cancel</button><button type="submit" disabled={limitsBusy} className="rounded-lg bg-forest px-3 py-2 text-xs font-semibold text-white disabled:opacity-60">{limitsBusy ? "Saving…" : "Save limits"}</button></UiBox>
          </form>
        </DialogContent>
      </Dialog>
    </UiBox>;
}
