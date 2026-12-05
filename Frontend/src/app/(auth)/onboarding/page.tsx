"use client";
import { useLanguage } from "@/components/language-provider";
import { ProductName } from "@/components/partner-brand";
import {
  UiAlert,
  UiBox,
  UiButton,
  UiForm,
  UiH1,
  UiInput,
  UiLabel,
  UiMain,
  UiSection,
  UiSelect,
  UiSpan,
  UiText,
  UiTabs,
  UiTabList,
  UiTab,
  UiTabPanel,
  UiTextarea,
} from "@/components/product-ui";
import { AppLink as Link } from "@/components/product-ui";
import { FormEvent, useState, useCallback, useEffect } from "react";
import { apiFetch } from "@/lib/api";
import {
  Building2,
  CreditCard,
  MapPin,
  CheckCircle,
  ArrowRight,
} from "lucide-react";

const STEPS = [
  { key: "workspace", label: "Company", icon: Building2 },
  { key: "plan", label: "Plan", icon: CreditCard },
  { key: "branch", label: "Branches", icon: MapPin },
  { key: "complete", label: "Finish", icon: CheckCircle },
];

export default function OnboardingPage() {
  const { t } = useLanguage();
  const [mounted, setMounted] = useState(false);
  const [step, setStep] = useState<(typeof STEPS)[number]["key"]>("workspace");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [workspaceKey, setWorkspaceKey] = useState("");
  const [plans, setPlans] = useState<Array<any>>([]);
  const [selectedPlan, setSelectedPlan] = useState("");
  const [billingCycle, setBillingCycle] = useState("MONTHLY");
  const [branches, setBranches] = useState<Array<any>>([]);
  const [newBranch, setNewBranch] = useState({ name: "", code: "" });

  useEffect(() => {
    setMounted(true);
  }, []);

  // Form data
  const [formData, setFormData] = useState({
    company_name: "",
    admin_email: "",
    admin_name: "",
    admin_password: "",
    timezone: "Asia/Kolkata",
    currency: "INR",
    gstin: "",
    address: "",
  });

  const handleInputChange = (field: string, value: string) => {
    setFormData((prev) => ({ ...prev, [field]: value }));
  };

  const validateStep = (): boolean => {
    if (step === "workspace") {
      if (!formData.company_name.trim()) {
        setError(t("Company name is required"));
        return false;
      }
      if (!formData.admin_email.trim()) {
        setError(t("Admin email is required"));
        return false;
      }
      if (!formData.admin_name.trim()) {
        setError(t("Admin name is required"));
        return false;
      }
      if (formData.admin_password.length < 10) {
        setError(t("Password must be at least 10 characters"));
        return false;
      }
    }
    if (step === "plan" && !selectedPlan) {
      setError(t("Please select a plan"));
      return false;
    }
    return true;
  };

  const nextStep = async () => {
    if (!validateStep()) return;
    setBusy(true);
    setError("");

    try {
      if (step === "workspace") {
        const res = await apiFetch("/onboarding/workspace", {
          method: "POST",
          body: JSON.stringify({
            company_name: formData.company_name,
            admin_email: formData.admin_email,
            admin_name: formData.admin_name,
            admin_password: formData.admin_password,
          }),
        });
        const data = await res.json();
        if (!res.ok)
          throw new Error(data.error || "Failed to create workspace");
        setWorkspaceKey(data.workspace_key);
        setSuccess(t("Workspace created! Now select your plan."));
        setStep("plan");
        await loadPlans(data.workspace_key);
      } else if (step === "plan") {
        const res = await apiFetch("/onboarding/plan", {
          method: "POST",
          body: JSON.stringify({
            workspace_key: workspaceKey,
            plan_id: selectedPlan,
            billing_cycle: billingCycle,
          }),
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data.error || "Failed to select plan");
        setSuccess(t("Plan selected! Configure branches or continue."));
        setStep("branch");
        await loadBranches();
      } else if (step === "branch") {
        setStep("complete");
      } else if (step === "complete") {
        const res = await apiFetch("/onboarding/complete", {
          method: "POST",
          body: JSON.stringify({
            workspace_key: workspaceKey,
            timezone: formData.timezone,
            currency: formData.currency,
            gstin: formData.gstin,
            address: formData.address,
          }),
        });
        const data = await res.json();
        if (!res.ok)
          throw new Error(data.error || "Failed to complete onboarding");
        setSuccess(t("Welcome to KriyoPay! Redirecting to login..."));
        setTimeout(() => (window.location.href = "/login"), 2000);
      }
    } catch (e: any) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  const prevStep = () => {
    setError("");
    setStep((s) => {
      const order = ["workspace", "plan", "branch", "complete"];
      const idx = order.indexOf(s);
      return order[Math.max(0, idx - 1)];
    });
  };

  const loadPlans = async (key: string) => {
    if (!key) return;
    const res = await apiFetch(
      `/onboarding/plan?workspace_key=${encodeURIComponent(key)}`,
    );
    if (res.ok) {
      const data = await res.json();
      setPlans(data.plans);
      if (data.plans.length > 0) setSelectedPlan(data.plans[0].id);
    }
  };

  const loadBranches = async () => {
    if (!workspaceKey) return;
    const res = await apiFetch(
      `/onboarding/branch?workspace_key=${workspaceKey}`,
    );
    if (res.ok) {
      const data = await res.json();
      setBranches(data.branches);
    }
  };

  const addBranch = async () => {
    if (!newBranch.name.trim() || !newBranch.code.trim()) return;
    setBusy(true);
    try {
      const res = await apiFetch("/onboarding/branch", {
        method: "POST",
        body: JSON.stringify({
          workspace_key: workspaceKey,
          name: newBranch.name,
          code: newBranch.code,
        }),
      });
      if (res.ok) {
        await loadBranches();
        setNewBranch({ name: "", code: "" });
        setSuccess(t("Branch added!"));
      } else {
        const data = await res.json();
        throw new Error(data.error || "Failed to add branch");
      }
    } catch (e: any) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <UiMain className="min-h-screen bg-[#F5F7F5] px-5 py-10">
      <UiBox className="max-w-2xl mx-auto">
        {mounted && (
          <UiTabs value={step}>
            <UiBox
              className="mb-8"
              role="navigation"
              aria-label={t("Onboarding progress")}
            >
              <UiTabList
                className="flex h-auto flex-wrap justify-start"
                aria-label={t("Onboarding steps")}
              >
                {STEPS.map((s, i) => (
                  <UiTab
                    key={s.key}
                    value={s.key}
                    disabled
                    aria-current={
                      i === STEPS.findIndex((st) => st.key === step)
                        ? "step"
                        : undefined
                    }
                  >
                    <UiBox className="flex items-center gap-2">
                      <s.icon
                        size={18}
                        className={
                          i < STEPS.findIndex((st) => st.key === step)
                            ? "text-forest"
                            : i === STEPS.findIndex((st) => st.key === step)
                              ? "text-forest"
                              : "text-slate-400"
                        }
                      />
                      <UiSpan className="text-sm font-medium">
                        {t(s.label)}
                      </UiSpan>
                    </UiBox>
                  </UiTab>
                ))}
              </UiTabList>
            </UiBox>
            {/* Step Content */}
            <UiSection className="rounded-2xl border border-line bg-white p-6 shadow-card">
              {error && (
                <UiAlert
                  role="alert"
                  className="mb-4 text-sm bg-rose-50 border-rose-200 text-rose-800"
                >
                  {error}
                </UiAlert>
              )}
              {success && (
                <UiAlert
                  role="status"
                  className="mb-4 text-sm bg-emerald-50 border-emerald-200 text-emerald-800"
                >
                  {success}
                </UiAlert>
              )}

              {/* Step 0: Workspace */}
              <UiTabPanel value="workspace">
                <UiH1 className="text-2xl font-bold">
                  {t("Create your workspace")}
                </UiH1>
                <UiText className="mt-2 text-sm text-slate-500">
                  {t("Enter your company details and create an admin account.")}
                </UiText>

                <UiForm
                  onSubmit={(e) => {
                    e.preventDefault();
                    nextStep();
                  }}
                  className="mt-6 space-y-4"
                >
                  <UiLabel className="block text-xs font-semibold">
                    {t("Company name")}
                    <UiInput
                      value={formData.company_name}
                      onChange={(e) =>
                        handleInputChange("company_name", e.target.value)
                      }
                      placeholder={t("Acme Logistics Pvt Ltd")}
                      className="mt-1.5 min-h-11 w-full rounded-lg border border-line px-3 text-sm"
                      required
                    />
                  </UiLabel>

                  <UiLabel className="block text-xs font-semibold">
                    {t("Your name")}
                    <UiInput
                      value={formData.admin_name}
                      onChange={(e) =>
                        handleInputChange("admin_name", e.target.value)
                      }
                      placeholder={t("Rajesh Kumar")}
                      className="mt-1.5 min-h-11 w-full rounded-lg border border-line px-3 text-sm"
                      required
                    />
                  </UiLabel>

                  <UiLabel className="block text-xs font-semibold">
                    {t("Email address")}
                    <UiInput
                      type="email"
                      value={formData.admin_email}
                      onChange={(e) =>
                        handleInputChange("admin_email", e.target.value)
                      }
                      placeholder="rajesh@acme.com"
                      className="mt-1.5 min-h-11 w-full rounded-lg border border-line px-3 text-sm"
                      required
                    />
                  </UiLabel>

                  <UiLabel className="block text-xs font-semibold">
                    {t("Password")}
                    <UiInput
                      type="password"
                      value={formData.admin_password}
                      onChange={(e) =>
                        handleInputChange("admin_password", e.target.value)
                      }
                      minLength={10}
                      className="mt-1.5 min-h-11 w-full rounded-lg border border-line px-3 text-sm"
                      required
                    />
                    <UiSpan className="mt-1 block text-xs text-slate-500">
                      {t("At least 10 characters")}
                    </UiSpan>
                  </UiLabel>

                  <UiButton
                    disabled={busy}
                    type="submit"
                    className="w-full rounded-lg bg-forest py-3 text-sm font-semibold text-white disabled:opacity-60"
                  >
                    {busy ? t("Creating…") : t("Create workspace")}
                    <ArrowRight className="ml-2 h-4 w-4" />
                  </UiButton>
                </UiForm>
              </UiTabPanel>

              {/* Step 1: Plan Selection */}
              <UiTabPanel value="plan">
                <UiH1 className="text-2xl font-bold">
                  {t("Select your plan")}
                </UiH1>
                <UiText className="mt-2 text-sm text-slate-500">
                  {t(
                    "Choose the plan that fits your needs. All plans include a 14-day free trial.",
                  )}
                </UiText>

                <UiBox className="mt-6 space-y-4">
                  {plans.map((plan) => (
                    <UiBox
                      key={plan.id}
                      onClick={() => setSelectedPlan(plan.id)}
                      className={`rounded-xl border-2 transition p-4 cursor-pointer ${selectedPlan === plan.id ? "border-forest bg-mint" : "border-line hover:border-forest/50"}`}
                    >
                      <UiBox className="flex items-start justify-between gap-4">
                        <UiBox className="flex-1">
                          <UiBox className="flex items-center gap-2">
                            <UiSpan className="text-lg font-bold">
                              {plan.name}
                            </UiSpan>
                            {plan.trial_days && (
                              <UiSpan className="text-xs bg-amber-100 text-amber-800 px-2 py-0.5 rounded">
                                {t("Free trial")} {plan.trial_days}
                                {t(" days")}
                              </UiSpan>
                            )}
                          </UiBox>
                          <UiText className="mt-1 text-sm text-slate-600">
                            {plan.description}
                          </UiText>
                          <UiBox className="mt-2 flex flex-wrap gap-2 text-xs text-slate-500">
                            <UiSpan>
                              {plan.invoice_limit
                                ? `${plan.invoice_limit} invoices/mo`
                                : t("Unlimited invoices")}
                            </UiSpan>
                            <UiSpan>
                              {plan.user_limit
                                ? `${plan.user_limit} users`
                                : t("Unlimited users")}
                            </UiSpan>
                            <UiSpan>
                              {plan.storage_limit_mb
                                ? `${plan.storage_limit_mb} MB storage`
                                : t("Unlimited storage")}
                            </UiSpan>
                          </UiBox>
                        </UiBox>
                        <UiBox className="text-right">
                          <UiSpan className="text-2xl font-bold text-forest">
                            {plan.monthly_price
                              ? `₹${(plan.monthly_price / 100).toLocaleString()}`
                              : t("Contact sales")}
                          </UiSpan>
                          <UiText className="text-xs text-slate-500">
                            /month
                          </UiText>
                        </UiBox>
                      </UiBox>

                      {plan.features.length > 0 && (
                        <UiBox className="mt-3 pt-3 border-t border-line">
                          <UiText className="text-xs font-semibold text-slate-500">
                            {t("Included features")}
                          </UiText>
                          <UiBox className="mt-2 flex flex-wrap gap-2">
                            {plan.features.map(
                              (f: { key: string; name: string }) => (
                                <UiSpan
                                  key={f.key}
                                  className="text-xs bg-slate-100 text-slate-700 px-2 py-1 rounded"
                                >
                                  {f.name}
                                </UiSpan>
                              ),
                            )}
                          </UiBox>
                        </UiBox>
                      )}
                    </UiBox>
                  ))}

                  {!plans.length && (
                    <UiText className="text-center text-slate-500 py-8">
                      {t("Loading plans…")}
                    </UiText>
                  )}
                </UiBox>

                <UiBox className="mt-6">
                  <UiLabel className="block text-xs font-semibold mb-2">
                    {t("Billing cycle")}
                  </UiLabel>
                  <UiSelect
                    value={billingCycle}
                    onChange={(e) => setBillingCycle(e.target.value)}
                    className="w-full max-w-xs min-h-11 rounded-lg border border-line px-3 text-sm"
                  >
                    <option value="MONTHLY">{t("Monthly")}</option>
                    <option value="QUARTERLY">
                      {t("Quarterly")} ({t("10% off")})
                    </option>
                    <option value="ANNUAL">
                      {t("Annually")} ({t("17% off")})
                    </option>
                  </UiSelect>
                </UiBox>

                <UiBox className="mt-6 flex gap-3">
                  <UiButton
                    onClick={prevStep}
                    disabled={busy}
                    className="flex-1 rounded-lg border border-line px-4 py-3 text-sm font-semibold disabled:opacity-60"
                  >
                    {t("Back")}
                  </UiButton>
                  <UiButton
                    onClick={nextStep}
                    disabled={busy || !selectedPlan}
                    className="flex-1 rounded-lg bg-forest px-4 py-3 text-sm font-semibold text-white disabled:opacity-60"
                  >
                    {busy ? t("Saving…") : t("Select plan")}
                    <ArrowRight className="ml-2 h-4 w-4" />
                  </UiButton>
                </UiBox>
              </UiTabPanel>

              {/* Step 2: Branches */}
              <UiTabPanel value="branch">
                <UiH1 className="text-2xl font-bold">
                  {t("Configure branches")}
                </UiH1>
                <UiText className="mt-2 text-sm text-slate-500">
                  {t(
                    "Add branches for your company. You can always add more later.",
                  )}
                </UiText>

                <UiBox className="mt-6 space-y-4">
                  {branches.map((b) => (
                    <UiBox
                      key={b.id}
                      className="flex items-center justify-between p-3 rounded-lg border border-line bg-white"
                    >
                      <UiBox className="flex items-center gap-3">
                        {b.is_default && (
                          <UiSpan className="text-xs bg-forest/10 text-forest px-2 py-1 rounded">
                            {t("Default")}
                          </UiSpan>
                        )}
                        <UiBox>
                          <UiSpan className="font-medium">{b.name}</UiSpan>
                          <UiText className="text-xs text-slate-500">
                            Code: {b.code.toUpperCase()}
                          </UiText>
                        </UiBox>
                      </UiBox>
                    </UiBox>
                  ))}

                  <UiBox className="rounded-xl border-2 border-dashed border-line p-4">
                    <UiText className="text-sm font-medium">
                      {t("Add another branch")}
                    </UiText>
                    <UiBox className="mt-3 grid gap-2 sm:grid-cols-2">
                      <UiInput
                        value={newBranch.name}
                        onChange={(e) =>
                          setNewBranch((prev) => ({
                            ...prev,
                            name: e.target.value,
                          }))
                        }
                        placeholder={t("Branch name (e.g., Mumbai Warehouse)")}
                        className="rounded-lg border border-line px-3 py-2 text-sm"
                      />
                      <UiInput
                        value={newBranch.code}
                        onChange={(e) =>
                          setNewBranch((prev) => ({
                            ...prev,
                            code: e.target.value,
                          }))
                        }
                        placeholder={t("Code (e.g., mwh)")}
                        className="rounded-lg border border-line px-3 py-2 text-sm text-lowercase"
                        maxLength={20}
                      />
                    </UiBox>
                    <UiButton
                      onClick={addBranch}
                      disabled={
                        busy || !newBranch.name.trim() || !newBranch.code.trim()
                      }
                      className="mt-3 w-fit rounded-lg bg-forest px-4 py-2 text-sm font-semibold text-white disabled:opacity-60"
                    >
                      {busy ? t("Adding…") : t("Add branch")}
                    </UiButton>
                  </UiBox>
                </UiBox>

                <UiBox className="mt-6 flex gap-3">
                  <UiButton
                    onClick={prevStep}
                    disabled={busy}
                    className="flex-1 rounded-lg border border-line px-4 py-3 text-sm font-semibold disabled:opacity-60"
                  >
                    {t("Back")}
                  </UiButton>
                  <UiButton
                    onClick={nextStep}
                    disabled={busy}
                    className="flex-1 rounded-lg bg-forest px-4 py-3 text-sm font-semibold text-white disabled:opacity-60"
                  >
                    {busy ? t("Saving…") : t("Continue")}
                    <ArrowRight className="ml-2 h-4 w-4" />
                  </UiButton>
                </UiBox>
              </UiTabPanel>

              {/* Step 3: Complete */}
              <UiTabPanel value="complete">
                <UiH1 className="text-2xl font-bold">
                  {t("Finalize setup")}
                </UiH1>
                <UiText className="mt-2 text-sm text-slate-500">
                  {t(
                    "Optional: Add company details for invoices and compliance.",
                  )}
                </UiText>

                <UiForm
                  onSubmit={(e) => {
                    e.preventDefault();
                    nextStep();
                  }}
                  className="mt-6 space-y-4"
                >
                  <UiBox className="grid gap-4 sm:grid-cols-2">
                    <UiLabel className="block text-xs font-semibold">
                      {t("Timezone")}
                      <UiSelect
                        value={formData.timezone}
                        onChange={(e) =>
                          handleInputChange("timezone", e.target.value)
                        }
                        className="mt-1.5 min-h-11 w-full rounded-lg border border-line px-3 text-sm"
                      >
                        <option value="Asia/Kolkata">Asia/Kolkata (IST)</option>
                        <option value="Asia/Dubai">Asia/Dubai (GST)</option>
                        <option value="Asia/Singapore">
                          Asia/Singapore (SGT)
                        </option>
                        <option value="UTC">UTC</option>
                      </UiSelect>
                    </UiLabel>

                    <UiLabel className="block text-xs font-semibold">
                      {t("Currency")}
                      <UiSelect
                        value={formData.currency}
                        onChange={(e) =>
                          handleInputChange("currency", e.target.value)
                        }
                        className="mt-1.5 min-h-11 w-full rounded-lg border border-line px-3 text-sm"
                      >
                        <option value="INR">INR (₹)</option>
                        <option value="USD">USD ($)</option>
                        <option value="AED">AED (د.إ)</option>
                        <option value="SGD">SGD (S$)</option>
                      </UiSelect>
                    </UiLabel>
                  </UiBox>

                  <UiLabel className="block text-xs font-semibold">
                    {t("GSTIN (optional)")}
                    <UiInput
                      value={formData.gstin}
                      onChange={(e) =>
                        handleInputChange("gstin", e.target.value)
                      }
                      placeholder="29AAACA0000A1Z5"
                      className="mt-1.5 min-h-11 w-full rounded-lg border border-line px-3 text-sm uppercase"
                      maxLength={15}
                    />
                  </UiLabel>

                  <UiLabel className="block text-xs font-semibold">
                    {t("Company address (optional)")}
                    <UiTextarea
                      value={formData.address}
                      onChange={(e) =>
                        handleInputChange("address", e.target.value)
                      }
                      placeholder={t(
                        "123 Business Park, Bangalore, Karnataka 560001",
                      )}
                      className="mt-1.5 min-h-11 w-full rounded-lg border border-line px-3 text-sm"
                      rows={3}
                    />
                  </UiLabel>

                  <UiBox className="mt-6 flex gap-3">
                    <UiButton
                      onClick={prevStep}
                      disabled={busy}
                      className="flex-1 rounded-lg border border-line px-4 py-3 text-sm font-semibold disabled:opacity-60"
                    >
                      {t("Back")}
                    </UiButton>
                    <UiButton
                      type="submit"
                      disabled={busy}
                      className="flex-1 rounded-lg bg-forest px-4 py-3 text-sm font-semibold text-white disabled:opacity-60"
                    >
                      {busy ? t("Completing…") : t("Finish onboarding")}
                      <ArrowRight className="ml-2 h-4 w-4" />
                    </UiButton>
                  </UiBox>
                </UiForm>
              </UiTabPanel>
            </UiSection>
          </UiTabs>
        )}

        {/* Already have account? */}
        <UiBox className="mt-6 text-center text-sm text-slate-500">
          <UiText>{t("Already have a workspace?")} </UiText>
          <Link
            href="/login"
            className="text-forest font-semibold hover:underline"
          >
            {t("Sign in")}
          </Link>
          <UiText>{" | "}</UiText>
          <Link
            href="/invite/accept"
            className="text-forest font-semibold hover:underline"
          >
            {t("Accept invitation")}
          </Link>
        </UiBox>
      </UiBox>
    </UiMain>
  );
}
