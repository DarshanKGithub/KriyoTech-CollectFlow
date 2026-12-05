"use client";
import { useLanguage } from "@/components/language-provider";
import { ProductName } from "@/components/partner-brand";
import { useContext, useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";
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
  UiSelect,
  UiSpan,
  UiStrong,
  UiText,
  UiTabs,
  UiTabList,
  UiTab,
  UiTabPanel,
} from "@/components/product-ui";
import { Badge as UiBadge } from "@/components/ui/badge";
import { AppLink as Link } from "@/components/product-ui";
import {
  Download,
  Globe,
  Mail,
  Palette,
  ShieldCheck,
  Loader2,
  X,
  Save,
  Eye,
} from "lucide-react";
import { AdminIdentityContext } from "@/components/admin/admin-context";

interface WhiteLabelConfig {
  id: string;
  tenant: string;
  primary_color: string;
  secondary_color: string;
  logo_light_url: string | null;
  logo_dark_url: string | null;
  favicon_url: string | null;
  company_name: string;
  login_background_url: string | null;
  custom_domain: string | null;
  domain_verified: boolean;
  domain_verified_at: string | null;
  email_from_name: string;
  email_from_address: string;
  email_reply_to: string | null;
  smtp_host: string | null;
  smtp_port: number;
  smtp_user: string | null;
  smtp_password?: string;
  smtp_use_tls: boolean;
  enabled_modules: string[];
  hidden_modules: string[];
  terms_url: string | null;
  privacy_url: string | null;
  support_email: string | null;
  support_phone: string | null;
  domain_verifications: DomainVerification[];
  created_at: string;
  updated_at: string;
}

interface DomainVerification {
  id: string;
  domain: string;
  verification_type: string;
  expected_value: string;
  verified: boolean;
  verified_at: string | null;
  attempts: number;
  last_checked: string | null;
  created_at: string;
}

type Company = { id: string; name: string };
type BrandFile = "logo_light" | "logo_dark" | "favicon" | "login_background";

export default function WhiteLabelPage() {
  const { t } = useLanguage();
  const staff = useContext(AdminIdentityContext);
  const [companies, setCompanies] = useState<Company[]>([]);
  const [loadingCompanies, setLoadingCompanies] = useState(true);
  const [tenantId, setTenantId] = useState("");
  const [config, setConfig] = useState<WhiteLabelConfig | null>(null);
  const [domainDraft, setDomainDraft] = useState("");
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [activeTab, setActiveTab] = useState("branding");
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [previewOpen, setPreviewOpen] = useState(false);
  const endpoint = "/admin/whitelabel/" + encodeURIComponent(tenantId);
  const verifications = config?.domain_verifications ?? [];

  useEffect(() => {
    const controller = new AbortController();
    async function loadCompanies() {
      try {
        const response = await apiFetch("/admin/whitelabel/companies", {
          signal: controller.signal,
        });
        if (!response.ok) throw new Error("Could not load companies.");
        const data = await response.json();
        if (!controller.signal.aborted) setCompanies(data.results);
      } catch (error) {
        if (!controller.signal.aborted)
          setError(
            error instanceof Error
              ? error.message
              : "Could not load companies.",
          );
      } finally {
        if (!controller.signal.aborted) setLoadingCompanies(false);
      }
    }
    void loadCompanies();
    return () => controller.abort();
  }, []);

  useEffect(() => {
    if (!tenantId) {
      setLoading(false);
      return;
    }
    const controller = new AbortController();
    async function loadCompany() {
      setLoading(true);
      try {
        const response = await apiFetch(endpoint, {
          signal: controller.signal,
        });
        if (!response.ok)
          throw new Error("Could not load white label configuration.");
        const data: WhiteLabelConfig = await response.json();
        if (!controller.signal.aborted) {
          setConfig(data);
          setDomainDraft(data.custom_domain ?? "");
        }
      } catch (error) {
        if (!controller.signal.aborted)
          setError(
            error instanceof Error
              ? error.message
              : "Could not load white label configuration.",
          );
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    }
    void loadCompany();
    return () => controller.abort();
  }, [endpoint, tenantId]);

  async function saveConfig(
    body: BodyInit,
    message = "Configuration saved successfully",
  ) {
    if (!tenantId) return;
    setSaving(true);
    setError("");
    setSuccess("");
    try {
      const response = await apiFetch(endpoint, { method: "PATCH", body });
      const data = await response.json();
      if (!response.ok) {
        const fieldError = Object.values(data).find(
          (value) => Array.isArray(value) && value.length,
        );
        throw new Error(
          data.detail ||
            data.error ||
            (Array.isArray(fieldError)
              ? fieldError[0]
              : "Could not save configuration."),
        );
      }
      setConfig(data);
      setSuccess(message);
    } catch (error) {
      setError(
        error instanceof Error
          ? error.message
          : "Could not save configuration.",
      );
    } finally {
      setSaving(false);
    }
  }

  function handleSubmit(section: "branding" | "email" | "modules" | "legal") {
    if (!config) return;
    const fields = {
      branding: ["company_name", "primary_color", "secondary_color"],
      email: [
        "email_from_name",
        "email_from_address",
        "email_reply_to",
        "smtp_host",
        "smtp_port",
        "smtp_user",
        "smtp_use_tls",
        "smtp_password",
      ],
      modules: ["enabled_modules", "hidden_modules"],
      legal: ["terms_url", "privacy_url", "support_email", "support_phone"],
    } satisfies Record<typeof section, (keyof WhiteLabelConfig)[]>;
    const payload = Object.fromEntries(
      fields[section]
        .filter(
          (field) => field !== "smtp_password" || Boolean(config.smtp_password),
        )
        .map((field) => [field, config[field]]),
    );
    void saveConfig(JSON.stringify(payload));
  }

  async function initiateDomainVerification() {
    if (!tenantId || !domainDraft.trim()) return;
    setSaving(true);
    setError("");
    setSuccess("");
    try {
      const response = await apiFetch(endpoint + "/domain", {
        method: "POST",
        body: JSON.stringify({ domain: domainDraft }),
      });
      const data = await response.json();
      if (!response.ok)
        throw new Error(
          data.error || data.detail || "Could not start domain verification.",
        );
      const updated = await apiFetch(endpoint);
      if (updated.ok) {
        const next: WhiteLabelConfig = await updated.json();
        setConfig(next);
        setDomainDraft(next.custom_domain ?? "");
      }
      setSuccess(
        "Domain verification initiated. Add the CNAME record and wait for verification.",
      );
    } catch (error) {
      setError(
        error instanceof Error
          ? error.message
          : "Could not start domain verification.",
      );
    } finally {
      setSaving(false);
    }
  }

  function handleFileUpload(
    field: BrandFile,
    event: React.ChangeEvent<HTMLInputElement>,
  ) {
    const file = event.target.files?.[0];
    if (!file) return;
    const body = new FormData();
    body.append(field, file);
    event.target.value = "";
    void saveConfig(body, "File uploaded successfully");
  }

  function downloadConfig() {
    if (!config) return;
    const exportConfig = { ...config };
    delete exportConfig.smtp_password;
    const dataStr = JSON.stringify(exportConfig, null, 2);
    const blob = new Blob([dataStr], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `whitelabel-config-${config.tenant}-${new Date().toISOString().split("T")[0]}.json`;
    a.click();
    URL.revokeObjectURL(url);
  }

  function openPreview() {
    setPreviewOpen(true);
  }

  function closePreview() {
    setPreviewOpen(false);
  }

  return (
    <UiSection className="w-full min-w-0 space-y-6">
      <UiBox className="flex flex-wrap items-center justify-between gap-3">
        <UiBox>
          <UiText className="text-xs font-bold uppercase tracking-[.14em] text-forest">
            {t("Configuration")}
          </UiText>
          <UiH1 className="mt-2 text-2xl font-bold">
            {t("White Label Configuration")}
          </UiH1>
          <UiText className="mt-1 text-sm text-slate-500">
            {t(
              "Manage branding, domains, emails and features for this workspace",
            )}
          </UiText>
        </UiBox>
        {config && (
          <UiBox className="flex items-center gap-2">
            <UiButton
              onClick={downloadConfig}
              className="rounded-lg border border-line px-3 py-2 text-sm font-semibold"
            >
              <Download size={16} className="mr-2" />
              {t("Export Config")}
            </UiButton>
          </UiBox>
        )}
      </UiBox>

      <UiBox className="max-w-md">
        <UiLabel
          htmlFor="whitelabel-company"
          className="block text-sm font-semibold"
        >
          {t("Company")}
        </UiLabel>
        <UiSelect
          id="whitelabel-company"
          className="mt-1.5 block min-h-11 w-full rounded-lg border border-line bg-white px-3"
          value={tenantId}
          disabled={saving || loadingCompanies}
          onChange={(event) => {
            setConfig(null);
            setDomainDraft("");
            setError("");
            setSuccess("");
            setPreviewOpen(false);
            setActiveTab("branding");
            setTenantId(event.target.value);
          }}
        >
          <option value="">
            {loadingCompanies ? t("Loading companies…") : t("Choose a company")}
          </option>
          {companies.map((company) => (
            <option key={company.id} value={company.id}>
              {company.name}
            </option>
          ))}
        </UiSelect>
      </UiBox>
      {error && (
        <UiAlert
          role="alert"
          className="rounded-lg bg-rose-50 p-3 text-sm text-rose-700"
        >
          {t(error)}
        </UiAlert>
      )}
      {success && (
        <UiAlert
          role="status"
          className="rounded-lg bg-emerald-50 p-3 text-sm text-emerald-700"
        >
          {t(success)}
        </UiAlert>
      )}
      {loading && (
        <UiText role="status" className="text-sm text-slate-600">
          {t("Loading configuration…")}
        </UiText>
      )}

      {config && (
        <UiTabs
          value={activeTab}
          onValueChange={setActiveTab}
          className="w-full min-w-0"
        >
          <UiTabList
            aria-label={t("White Label Configuration")}
            className="mb-6 flex h-auto w-full flex-wrap justify-start gap-1"
          >
            {[
              { value: "branding", label: t("Branding"), icon: Palette },
              { value: "domain", label: t("Custom Domain"), icon: Globe },
              { value: "email", label: t("Email Settings"), icon: Mail },
              {
                value: "modules",
                label: t("Feature Modules"),
                icon: ShieldCheck,
              },
              {
                value: "legal",
                label: t("Legal & Support"),
                icon: ShieldCheck,
              },
            ].map((tab) => (
              <UiTab
                key={tab.value}
                value={tab.value}
                className="flex items-center gap-2"
              >
                <tab.icon size={16} />
                <span>{tab.label}</span>
              </UiTab>
            ))}
          </UiTabList>

          {/* Branding Tab */}
          <UiTabPanel value="branding">
            <UiForm
              onSubmit={(e) => {
                e.preventDefault();
                handleSubmit("branding");
              }}
              className="space-y-6"
            >
              <UiSection className="rounded-xl border border-line bg-white p-5">
                <UiH2 className="text-sm font-bold">
                  {t("Visual Identity")}
                </UiH2>
                <UiText className="mt-1 text-sm text-slate-500">
                  {t(
                    "Upload logos and set brand colors. Light logo for light mode, dark logo for dark mode.",
                  )}
                </UiText>

                <UiBox className="mt-4 grid gap-4 md:grid-cols-2">
                  <UiLabel className="block text-xs font-semibold">
                    {t("Company Name")}
                    <UiInput
                      value={config?.company_name || ""}
                      onChange={(e) =>
                        setConfig((prev) =>
                          prev
                            ? { ...prev, company_name: e.target.value }
                            : null,
                        )
                      }
                      className="mt-1.5 min-h-11 w-full rounded-lg border border-line px-3 text-sm"
                      placeholder={t("Acme Logistics Pvt Ltd")}
                    />
                  </UiLabel>

                  <UiLabel className="block text-xs font-semibold">
                    {t("Primary Color")}
                    <UiInput
                      type="color"
                      value={config?.primary_color || "#1F3D2B"}
                      onChange={(e) =>
                        setConfig((prev) =>
                          prev
                            ? { ...prev, primary_color: e.target.value }
                            : null,
                        )
                      }
                      className="mt-1.5 min-h-11 w-full rounded-lg border border-line px-3 text-sm"
                    />
                  </UiLabel>

                  <UiLabel className="block text-xs font-semibold">
                    {t("Secondary Color")}
                    <UiInput
                      type="color"
                      value={config?.secondary_color || "#4A6B3D"}
                      onChange={(e) =>
                        setConfig((prev) =>
                          prev
                            ? { ...prev, secondary_color: e.target.value }
                            : null,
                        )
                      }
                      className="mt-1.5 min-h-11 w-full rounded-lg border border-line px-3 text-sm"
                    />
                  </UiLabel>
                </UiBox>

                <UiBox className="mt-4 grid gap-4 md:grid-cols-2">
                  <UiLabel className="block text-xs font-semibold">
                    {t("Light Logo")}
                    <UiInput
                      type="file"
                      accept="image/*"
                      onChange={(e) => handleFileUpload("logo_light", e)}
                      className="mt-1.5 min-h-11 w-full rounded-lg border border-line px-3 text-sm"
                    />
                    {config?.logo_light_url && (
                      <UiBox className="mt-2 flex items-center gap-2">
                        <img
                          src={config.logo_light_url}
                          alt="Light logo"
                          className="h-12 w-auto rounded border border-line"
                        />
                        <UiButton
                          type="button"
                          disabled={saving}
                          onClick={() =>
                            void saveConfig(
                              JSON.stringify({ logo_light: null }),
                              "File removed successfully",
                            )
                          }
                          className="text-rose-600 border-rose-600 px-2 py-1 text-xs"
                        >
                          <X size={14} className="mr-1" /> {t("Remove")}
                        </UiButton>
                      </UiBox>
                    )}
                  </UiLabel>

                  <UiLabel className="block text-xs font-semibold">
                    {t("Dark Logo")}
                    <UiInput
                      type="file"
                      accept="image/*"
                      onChange={(e) => handleFileUpload("logo_dark", e)}
                      className="mt-1.5 min-h-11 w-full rounded-lg border border-line px-3 text-sm"
                    />
                    {config?.logo_dark_url && (
                      <UiBox className="mt-2 flex items-center gap-2">
                        <img
                          src={config.logo_dark_url}
                          alt="Dark logo"
                          className="h-12 w-auto rounded border border-line"
                        />
                        <UiButton
                          type="button"
                          disabled={saving}
                          onClick={() =>
                            void saveConfig(
                              JSON.stringify({ logo_dark: null }),
                              "File removed successfully",
                            )
                          }
                          className="text-rose-600 border-rose-600 px-2 py-1 text-xs"
                        >
                          <X size={14} className="mr-1" /> {t("Remove")}
                        </UiButton>
                      </UiBox>
                    )}
                  </UiLabel>
                </UiBox>

                <UiBox className="mt-4 grid gap-4 md:grid-cols-2">
                  <UiLabel className="block text-xs font-semibold">
                    {t("Favicon")}
                    <UiInput
                      type="file"
                      accept="image/*"
                      onChange={(e) => handleFileUpload("favicon", e)}
                      className="mt-1.5 min-h-11 w-full rounded-lg border border-line px-3 text-sm"
                    />
                    {config?.favicon_url && (
                      <UiBox className="mt-2 flex items-center gap-2">
                        <img
                          src={config.favicon_url}
                          alt="Favicon"
                          className="h-8 w-8 rounded border border-line"
                        />
                        <UiButton
                          type="button"
                          disabled={saving}
                          onClick={() =>
                            void saveConfig(
                              JSON.stringify({ favicon: null }),
                              "File removed successfully",
                            )
                          }
                          className="text-rose-600 border-rose-600 px-2 py-1 text-xs"
                        >
                          <X size={14} className="mr-1" /> {t("Remove")}
                        </UiButton>
                      </UiBox>
                    )}
                  </UiLabel>

                  <UiLabel className="block text-xs font-semibold">
                    {t("Login Background")}
                    <UiInput
                      type="file"
                      accept="image/*"
                      onChange={(e) => handleFileUpload("login_background", e)}
                      className="mt-1.5 min-h-11 w-full rounded-lg border border-line px-3 text-sm"
                    />
                    {config?.login_background_url && (
                      <UiBox className="mt-2 flex items-center gap-2">
                        <img
                          src={config.login_background_url}
                          alt="Login background"
                          className="h-16 w-auto rounded border border-line"
                        />
                        <UiButton
                          type="button"
                          disabled={saving}
                          onClick={() =>
                            void saveConfig(
                              JSON.stringify({ login_background: null }),
                              "File removed successfully",
                            )
                          }
                          className="text-rose-600 border-rose-600 px-2 py-1 text-xs"
                        >
                          <X size={14} className="mr-1" /> {t("Remove")}
                        </UiButton>
                      </UiBox>
                    )}
                  </UiLabel>
                </UiBox>
              </UiSection>

              <UiBox className="mt-6 flex flex-wrap gap-3">
                <UiButton
                  type="submit"
                  disabled={saving}
                  className="rounded-lg bg-forest px-6 py-3 text-sm font-semibold text-white disabled:opacity-60"
                >
                  {saving ? (
                    <Loader2 size={16} className="mr-2 animate-spin" />
                  ) : (
                    <Save size={16} className="mr-2" />
                  )}{" "}
                  {saving ? t("Saving...") : t("Save Branding")}
                </UiButton>
                <UiButton
                  type="button"
                  onClick={() => openPreview()}
                  disabled={saving}
                  className="rounded-lg border border-line px-6 py-3 text-sm font-semibold text-slate-700 disabled:opacity-60"
                >
                  <Eye size={16} className="mr-2" /> {t("Preview")}
                </UiButton>
              </UiBox>
            </UiForm>
          </UiTabPanel>

          {/* Domain Tab */}
          <UiTabPanel value="domain">
            <UiForm
              onSubmit={(e) => {
                e.preventDefault();
                void initiateDomainVerification();
              }}
              className="space-y-6"
            >
              <UiSection className="rounded-xl border border-line bg-white p-5">
                <UiH2 className="text-sm font-bold">{t("Custom Domain")}</UiH2>
                <UiText className="mt-1 text-sm text-slate-500">
                  {t(
                    "Set a custom domain for this workspace. Requires CNAME verification and SSL provisioning.",
                  )}
                </UiText>

                <UiLabel className="mt-4 block text-xs font-semibold">
                  {t("Custom Domain")}
                  <UiInput
                    value={domainDraft}
                    onChange={(e) => setDomainDraft(e.target.value)}
                    readOnly={staff?.role !== "SUPER_ADMIN"}
                    placeholder={t("e.g., app.partner.com")}
                    className="mt-1.5 min-h-11 w-full max-w-md rounded-lg border border-line px-3 text-sm"
                  />
                  <UiText className="mt-1 text-xs text-slate-500">
                    {t("Add a CNAME record pointing to {target}", {
                      target: "app.kriyopay.com",
                    })}
                  </UiText>
                </UiLabel>

                {config?.custom_domain && (
                  <UiBox className="mt-4 p-4 rounded-lg border border-line bg-slate-50">
                    <UiBox className="flex items-center justify-between">
                      <UiBox>
                        <UiText className="font-medium">
                          {config.custom_domain}
                        </UiText>
                        <UiText className="text-xs text-slate-500">
                          {config.domain_verified ? (
                            <span className="text-emerald-600">
                              {t("Verified")}
                            </span>
                          ) : (
                            <span className="text-amber-600">
                              {t("Pending Verification")}
                            </span>
                          )}
                        </UiText>
                      </UiBox>
                    </UiBox>
                  </UiBox>
                )}

                {!config?.custom_domain && (
                  <UiAlert
                    role="info"
                    className="mt-4 text-sm text-blue-700 bg-blue-50 border-blue-200 p-3"
                  >
                    {t(
                      "Add a custom domain to enable branded access for your partners and customers.",
                    )}
                  </UiAlert>
                )}
              </UiSection>

              <UiBox className="mt-6">
                <UiH2 className="text-sm font-bold">
                  {t("Domain Verification History")}
                </UiH2>
                <UiBox className="mt-4 overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead>
                      <tr className="text-left text-xs font-semibold text-slate-500 border-b border-line">
                        <th className="pb-2 pr-4">{t("Domain")}</th>
                        <th className="pb-2 pr-4">{t("Type")}</th>
                        <th className="pb-2 pr-4">{t("Status")}</th>
                        <th className="pb-2 pr-4">{t("Verified At")}</th>
                        <th className="pb-2 pr-4">{t("Attempts")}</th>
                        <th className="pb-2 pr-4">{t("Last Checked")}</th>
                      </tr>
                    </thead>
                    <tbody>
                      {verifications.map((v) => (
                        <tr key={v.id} className="border-t border-line">
                          <td className="py-3 pr-4 font-mono">{v.domain}</td>
                          <td className="py-3 pr-4">{v.verification_type}</td>
                          <td className="py-3 pr-4">
                            <UiBadge
                              variant={v.verified ? "default" : "secondary"}
                            >
                              {v.verified ? t("Verified") : t("Pending")}
                            </UiBadge>
                          </td>
                          <td className="py-3 pr-4">
                            {v.verified_at
                              ? new Date(v.verified_at).toLocaleString()
                              : "-"}
                          </td>
                          <td className="py-3 pr-4">{v.attempts}</td>
                          <td className="py-3 pr-4">
                            {v.last_checked
                              ? new Date(v.last_checked).toLocaleString()
                              : "-"}
                          </td>
                        </tr>
                      ))}
                      {verifications.length === 0 && (
                        <tr>
                          <td
                            colSpan={6}
                            className="py-8 text-center text-slate-500"
                          >
                            {t("No verification records yet")}
                          </td>
                        </tr>
                      )}
                    </tbody>
                  </table>
                </UiBox>
              </UiBox>

              {staff?.role === "SUPER_ADMIN" && (
                <UiButton
                  type="submit"
                  disabled={saving || !domainDraft.trim()}
                  className="rounded-lg bg-forest px-6 py-3 text-sm font-semibold text-white disabled:opacity-60"
                >
                  {saving ? t("Saving...") : t("Verify domain")}
                </UiButton>
              )}
            </UiForm>
          </UiTabPanel>

          {/* Email Tab */}
          <UiTabPanel value="email">
            <UiForm
              onSubmit={(e) => {
                e.preventDefault();
                handleSubmit("email");
              }}
              className="space-y-6"
            >
              <UiSection className="rounded-xl border border-line bg-white p-5">
                <UiH2 className="text-sm font-bold">
                  {t("Email Configuration")}
                </UiH2>
                <UiText className="mt-1 text-sm text-slate-500">
                  {t(
                    "Configure sender identity and SMTP settings. Use KriyoPay defaults or provide your own SMTP.",
                  )}
                </UiText>

                <UiBox className="mt-4 grid gap-4 md:grid-cols-2">
                  <UiLabel className="block text-xs font-semibold">
                    {t("From Name")}
                    <UiInput
                      value={config?.email_from_name || ""}
                      onChange={(e) =>
                        setConfig((prev) =>
                          prev
                            ? { ...prev, email_from_name: e.target.value }
                            : null,
                        )
                      }
                      className="mt-1.5 min-h-11 w-full rounded-lg border border-line px-3 text-sm"
                      placeholder={t("KriyoPay Finance")}
                    />
                  </UiLabel>

                  <UiLabel className="block text-xs font-semibold">
                    {t("From Address")}
                    <UiInput
                      type="email"
                      value={config?.email_from_address || ""}
                      onChange={(e) =>
                        setConfig((prev) =>
                          prev
                            ? { ...prev, email_from_address: e.target.value }
                            : null,
                        )
                      }
                      className="mt-1.5 min-h-11 w-full rounded-lg border border-line px-3 text-sm"
                      placeholder="noreply@partner.com"
                    />
                  </UiLabel>

                  <UiLabel className="block text-xs font-semibold">
                    {t("Reply-To Address")}
                    <UiInput
                      type="email"
                      value={config?.email_reply_to || ""}
                      onChange={(e) =>
                        setConfig((prev) =>
                          prev
                            ? { ...prev, email_reply_to: e.target.value }
                            : null,
                        )
                      }
                      className="mt-1.5 min-h-11 w-full rounded-lg border border-line px-3 text-sm"
                      placeholder="support@partner.com"
                    />
                  </UiLabel>
                </UiBox>

                <UiSection className="mt-6 rounded-xl border border-line bg-white p-5">
                  <UiH2 className="text-sm font-bold">
                    {t("Custom SMTP (Optional)")}
                  </UiH2>
                  <UiText className="mt-1 text-sm text-slate-500">
                    {t(
                      "Leave blank to use KriyoPay defaults. Credentials are encrypted at rest.",
                    )}
                  </UiText>

                  <UiBox className="mt-4 grid gap-4 md:grid-cols-2">
                    <UiLabel className="block text-xs font-semibold">
                      {t("SMTP Host")}
                      <UiInput
                        value={config?.smtp_host || ""}
                        onChange={(e) =>
                          setConfig((prev) =>
                            prev
                              ? { ...prev, smtp_host: e.target.value }
                              : null,
                          )
                        }
                        className="mt-1.5 min-h-11 w-full rounded-lg border border-line px-3 text-sm"
                        placeholder="smtp.example.com"
                      />
                    </UiLabel>

                    <UiLabel className="block text-xs font-semibold">
                      {t("SMTP Port")}
                      <UiInput
                        type="number"
                        value={config?.smtp_port || 587}
                        onChange={(e) =>
                          setConfig((prev) =>
                            prev
                              ? {
                                  ...prev,
                                  smtp_port: parseInt(e.target.value) || 587,
                                }
                              : null,
                          )
                        }
                        className="mt-1.5 min-h-11 w-full rounded-lg border border-line px-3 text-sm"
                      />
                    </UiLabel>

                    <UiLabel className="block text-xs font-semibold">
                      {t("SMTP User")}
                      <UiInput
                        value={config?.smtp_user || ""}
                        onChange={(e) =>
                          setConfig((prev) =>
                            prev
                              ? { ...prev, smtp_user: e.target.value }
                              : null,
                          )
                        }
                        className="mt-1.5 min-h-11 w-full rounded-lg border border-line px-3 text-sm"
                      />
                    </UiLabel>

                    <UiLabel className="block text-xs font-semibold">
                      {t("SMTP Password")}
                      <UiInput
                        type="password"
                        value={config?.smtp_password || ""}
                        onChange={(e) =>
                          setConfig((prev) =>
                            prev
                              ? { ...prev, smtp_password: e.target.value }
                              : null,
                          )
                        }
                        className="mt-1.5 min-h-11 w-full rounded-lg border border-line px-3 text-sm"
                        placeholder="••••••••"
                      />
                    </UiLabel>
                  </UiBox>

                  <UiLabel className="block mt-4">
                    <UiInput
                      type="checkbox"
                      checked={config?.smtp_use_tls ?? true}
                      onChange={(e) =>
                        setConfig((prev) =>
                          prev
                            ? { ...prev, smtp_use_tls: e.target.checked }
                            : null,
                        )
                      }
                      className="mt-1.5 mr-2 h-4 w-4"
                    />
                    <span className="text-sm">{t("Use TLS")}</span>
                  </UiLabel>
                </UiSection>
              </UiSection>

              <UiBox className="mt-6">
                <UiButton
                  type="submit"
                  disabled={saving}
                  className="rounded-lg bg-forest px-6 py-3 text-sm font-semibold text-white disabled:opacity-60"
                >
                  {saving ? (
                    <Loader2 size={16} className="mr-2 animate-spin" />
                  ) : (
                    <Save size={16} className="mr-2" />
                  )}{" "}
                  {saving ? t("Saving...") : t("Save Email Settings")}
                </UiButton>
              </UiBox>
            </UiForm>
          </UiTabPanel>

          {/* Modules Tab */}
          <UiTabPanel value="modules">
            <UiForm
              onSubmit={(e) => {
                e.preventDefault();
                handleSubmit("modules");
              }}
              className="space-y-6"
            >
              <UiSection className="rounded-xl border border-line bg-white p-5">
                <UiH2 className="text-sm font-bold">
                  {t("Feature Modules")}
                </UiH2>
                <UiText className="mt-1 text-sm text-slate-500">
                  {t(
                    "Enable or disable feature modules for this workspace. Disabled modules are hidden from the navigation.",
                  )}
                </UiText>

                <UiBox className="mt-4 grid gap-4 md:grid-cols-2 lg:grid-cols-3">
                  {[
                    {
                      id: "invoices",
                      label: t("Invoices"),
                      desc: t("Invoice processing and management"),
                    },
                    {
                      id: "vendors",
                      label: t("Vendors"),
                      desc: t("Vendor management and directory"),
                    },
                    {
                      id: "procurement",
                      label: t("Procurement"),
                      desc: t("Purchase orders and GRNs"),
                    },
                    {
                      id: "payments",
                      label: t("Payments"),
                      desc: t("Payment processing and reconciliation"),
                    },
                    {
                      id: "fleet",
                      label: t("Fleet"),
                      desc: t("Vehicle tracking and dispatch"),
                    },
                    {
                      id: "reconciliation",
                      label: t("Reconciliation"),
                      desc: t("Bank and vendor reconciliation"),
                    },
                    {
                      id: "approvals",
                      label: t("Approvals"),
                      desc: t("Approval workflows and delegations"),
                    },
                    {
                      id: "analytics",
                      label: t("Analytics"),
                      desc: t("Reports and dashboards"),
                    },
                    {
                      id: "vendor_portal",
                      label: t("Vendor Portal"),
                      desc: t("Supplier self-service portal"),
                    },
                    {
                      id: "ai_review",
                      label: t("AI Review"),
                      desc: t("AI-powered invoice review"),
                    },
                    {
                      id: "bank_reconciliation",
                      label: t("Bank Reconciliation"),
                      desc: t("Automated bank statement matching"),
                    },
                    {
                      id: "whitelabel",
                      label: t("White Label"),
                      desc: t("White label configuration"),
                    },
                  ].map((module) => (
                    <UiLabel
                      key={module.id}
                      className="flex items-start gap-3 p-3 rounded-lg border border-line bg-white hover:bg-slate-50"
                    >
                      <UiInput
                        type="checkbox"
                        checked={
                          config?.enabled_modules?.includes(module.id) ?? false
                        }
                        onChange={(e) =>
                          setConfig((prev) => {
                            const enabled =
                              prev?.enabled_modules?.includes(module.id) ??
                              false;
                            return prev
                              ? {
                                  ...prev,
                                  enabled_modules: enabled
                                    ? prev.enabled_modules.filter(
                                        (m) => m !== module.id,
                                      )
                                    : [
                                        ...(prev.enabled_modules || []),
                                        module.id,
                                      ],
                                }
                              : null;
                          })
                        }
                        className="mt-1 h-4 w-4"
                      />
                      <UiBox className="flex-1">
                        <UiText className="font-medium">{module.label}</UiText>
                        <UiText className="text-xs text-slate-500">
                          {module.desc}
                        </UiText>
                      </UiBox>
                    </UiLabel>
                  ))}
                </UiBox>
              </UiSection>

              <UiSection className="mt-6 rounded-xl border border-line bg-white p-5">
                <UiH2 className="text-sm font-bold">{t("Hidden Modules")}</UiH2>
                <UiText className="mt-1 text-sm text-slate-500">
                  {t(
                    "Completely hide these modules from the workspace. Users with direct links will see 404.",
                  )}
                </UiText>

                <UiBox className="mt-4 grid gap-4 md:grid-cols-2">
                  {[
                    "invoices",
                    "vendors",
                    "procurement",
                    "payments",
                    "fleet",
                    "reconciliation",
                    "approvals",
                    "analytics",
                    "vendor_portal",
                    "ai_review",
                    "bank_reconciliation",
                    "whitelabel",
                  ].map((module) => (
                    <UiLabel key={module} className="flex items-center gap-2">
                      <UiInput
                        type="checkbox"
                        checked={
                          config?.hidden_modules?.includes(module) ?? false
                        }
                        onChange={(e) =>
                          setConfig((prev) => {
                            const hidden =
                              prev?.hidden_modules?.includes(module) ?? false;
                            return prev
                              ? {
                                  ...prev,
                                  hidden_modules: hidden
                                    ? prev.hidden_modules.filter(
                                        (m) => m !== module,
                                      )
                                    : [...(prev.hidden_modules || []), module],
                                }
                              : null;
                          })
                        }
                        className="h-4 w-4"
                      />
                      <UiText className="text-sm capitalize">
                        {module.replace("_", " ")}
                      </UiText>
                    </UiLabel>
                  ))}
                </UiBox>
              </UiSection>

              <UiBox className="mt-6">
                <UiButton
                  type="submit"
                  disabled={saving}
                  className="rounded-lg bg-forest px-6 py-3 text-sm font-semibold text-white disabled:opacity-60"
                >
                  {saving ? (
                    <Loader2 size={16} className="mr-2 animate-spin" />
                  ) : (
                    <Save size={16} className="mr-2" />
                  )}{" "}
                  {saving ? t("Saving...") : t("Save Module Settings")}
                </UiButton>
              </UiBox>
            </UiForm>
          </UiTabPanel>

          {/* Legal Tab */}
          <UiTabPanel value="legal">
            <UiForm
              onSubmit={(e) => {
                e.preventDefault();
                handleSubmit("legal");
              }}
              className="space-y-6"
            >
              <UiSection className="rounded-xl border border-line bg-white p-5">
                <UiH2 className="text-sm font-bold">{t("Legal URLs")}</UiH2>
                <UiText className="mt-1 text-sm text-slate-500">
                  {t(
                    "Links displayed in footer and emails. Must be valid HTTPS URLs.",
                  )}
                </UiText>

                <UiBox className="mt-4 grid gap-4 md:grid-cols-2">
                  <UiLabel className="block text-xs font-semibold">
                    {t("Terms of Service URL")}
                    <UiInput
                      type="url"
                      value={config?.terms_url || ""}
                      onChange={(e) =>
                        setConfig((prev) =>
                          prev ? { ...prev, terms_url: e.target.value } : null,
                        )
                      }
                      className="mt-1.5 min-h-11 w-full rounded-lg border border-line px-3 text-sm"
                      placeholder="https://partner.com/terms"
                    />
                  </UiLabel>

                  <UiLabel className="block text-xs font-semibold">
                    {t("Privacy Policy URL")}
                    <UiInput
                      type="url"
                      value={config?.privacy_url || ""}
                      onChange={(e) =>
                        setConfig((prev) =>
                          prev
                            ? { ...prev, privacy_url: e.target.value }
                            : null,
                        )
                      }
                      className="mt-1.5 min-h-11 w-full rounded-lg border border-line px-3 text-sm"
                      placeholder="https://partner.com/privacy"
                    />
                  </UiLabel>
                </UiBox>

                <UiSection className="mt-6 rounded-xl border border-line bg-white p-5">
                  <UiH2 className="text-sm font-bold">
                    {t("Support Contact")}
                  </UiH2>
                  <UiText className="mt-1 text-sm text-slate-500">
                    {t("Displayed in help menus and error pages.")}
                  </UiText>

                  <UiBox className="mt-4 grid gap-4 md:grid-cols-2">
                    <UiLabel className="block text-xs font-semibold">
                      {t("Support Email")}
                      <UiInput
                        type="email"
                        value={config?.support_email || ""}
                        onChange={(e) =>
                          setConfig((prev) =>
                            prev
                              ? { ...prev, support_email: e.target.value }
                              : null,
                          )
                        }
                        className="mt-1.5 min-h-11 w-full rounded-lg border border-line px-3 text-sm"
                        placeholder="support@partner.com"
                      />
                    </UiLabel>

                    <UiLabel className="block text-xs font-semibold">
                      {t("Support Phone")}
                      <UiInput
                        value={config?.support_phone || ""}
                        onChange={(e) =>
                          setConfig((prev) =>
                            prev
                              ? { ...prev, support_phone: e.target.value }
                              : null,
                          )
                        }
                        className="mt-1.5 min-h-11 w-full rounded-lg border border-line px-3 text-sm"
                        placeholder="+91 80 1234 5678"
                      />
                    </UiLabel>
                  </UiBox>
                </UiSection>
              </UiSection>

              <UiBox className="mt-6">
                <UiButton
                  type="submit"
                  disabled={saving}
                  className="rounded-lg bg-forest px-6 py-3 text-sm font-semibold text-white disabled:opacity-60"
                >
                  {saving ? (
                    <Loader2 size={16} className="mr-2 animate-spin" />
                  ) : (
                    <Save size={16} className="mr-2" />
                  )}{" "}
                  {saving ? t("Saving...") : t("Save Legal Settings")}
                </UiButton>
              </UiBox>
            </UiForm>
          </UiTabPanel>
        </UiTabs>
      )}

      {previewOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50">
          <div className="w-full max-w-2xl max-h-[90vh] overflow-auto rounded-xl bg-white shadow-xl">
            <div className="flex items-center justify-between border-b border-line p-4">
              <UiH2>{t("Branding Preview")}</UiH2>
              <UiButton
                onClick={closePreview}
                className="p-1 text-slate-400 hover:text-slate-600"
              >
                <X size={20} />
              </UiButton>
            </div>
            <div className="p-6 space-y-6">
              <UiSection className="rounded-xl border border-line p-5">
                <UiH2 className="text-sm font-bold">
                  {t("Login Page Preview")}
                </UiH2>
                <div
                  className="mt-4 min-h-[300px] rounded-lg border border-line p-8 flex flex-col items-center justify-center"
                  style={{
                    backgroundColor: "#f8faf6",
                    backgroundImage: config?.login_background_url
                      ? `url(${config.login_background_url})`
                      : undefined,
                    backgroundSize: "cover",
                    backgroundPosition: "center",
                  }}
                >
                  {config?.logo_light_url && (
                    <img
                      src={config.logo_light_url}
                      alt="Logo"
                      className="h-16 w-auto mb-6"
                    />
                  )}
                  <div className="w-full max-w-md space-y-4">
                    <div className="rounded-lg border border-line bg-white/90 p-6">
                      <h3
                        className="text-lg font-semibold text-center mb-4"
                        style={{ color: config?.primary_color }}
                      >
                        {t("Sign in to {company}", {
                          company: config?.company_name || "KriyoPay",
                        })}
                      </h3>
                      <div className="space-y-3">
                        <input
                          type="email"
                          placeholder="you@company.com"
                          className="w-full rounded-lg border border-line px-3 py-2 text-sm"
                        />
                        <input
                          type="password"
                          placeholder={t("Enter your password")}
                          className="w-full rounded-lg border border-line px-3 py-2 text-sm"
                        />
                        <button
                          className="w-full rounded-lg px-4 py-2 text-sm font-semibold text-white"
                          style={{ backgroundColor: config?.primary_color }}
                        >
                          {t("Sign in")}
                        </button>
                      </div>
                    </div>
                    <p className="text-center text-sm text-slate-500">
                      {t("Powered by {company}", {
                        company: config?.company_name || "KriyoPay",
                      })}
                    </p>
                  </div>
                </div>
              </UiSection>

              <UiSection className="rounded-xl border border-line p-5">
                <UiH2 className="text-sm font-bold">{t("Color Palette")}</UiH2>
                <div className="mt-4 grid grid-cols-2 gap-4">
                  <div>
                    <p className="text-xs font-medium text-slate-500">
                      {t("Primary")}
                    </p>
                    <div
                      className="mt-1 h-12 w-full rounded-lg border border-line flex items-center justify-center text-sm font-mono"
                      style={{
                        backgroundColor: config?.primary_color,
                        color: "#fff",
                      }}
                    >
                      {config?.primary_color}
                    </div>
                  </div>
                  <div>
                    <p className="text-xs font-medium text-slate-500">
                      {t("Secondary")}
                    </p>
                    <div
                      className="mt-1 h-12 w-full rounded-lg border border-line flex items-center justify-center text-sm font-mono"
                      style={{
                        backgroundColor: config?.secondary_color,
                        color: "#fff",
                      }}
                    >
                      {config?.secondary_color}
                    </div>
                  </div>
                </div>
              </UiSection>

              <UiSection className="rounded-xl border border-line p-5">
                <UiH2 className="text-sm font-bold">{t("Email Preview")}</UiH2>
                <div className="mt-4 rounded-lg border border-line bg-white p-6 max-w-md">
                  <div className="mb-4 pb-4 border-b border-line">
                    <p className="text-sm text-slate-500">
                      {t("From")}: {config?.email_from_name}{" "}
                      <span>{config?.email_from_address}</span>
                    </p>
                    {config?.email_reply_to && (
                      <p className="text-sm text-slate-500">
                        {t("Reply-To")}: {config?.email_reply_to}
                      </p>
                    )}
                  </div>
                  <h3
                    className="text-lg font-semibold mb-2"
                    style={{ color: config?.primary_color }}
                  >
                    {t("Welcome to {company}", {
                      company: config?.company_name || "KriyoPay",
                    })}
                  </h3>
                  <p className="text-sm text-slate-600 mb-4">
                    {t(
                      "Thank you for joining {company}. We're excited to have you on board.",
                      { company: config?.company_name || "KriyoPay" },
                    )}
                  </p>
                  <a
                    href="#"
                    className="text-sm font-medium"
                    style={{ color: config?.primary_color }}
                  >
                    {t("Get Started")}
                  </a>
                  <div className="mt-6 pt-4 border-t border-line text-xs text-slate-400">
                    <p>
                      {config?.support_email
                        ? t("Contact us at {email}", {
                            email: config.support_email,
                          })
                        : t("KriYoPay Support")}
                    </p>
                  </div>
                </div>
              </UiSection>
            </div>
            <div className="border-t border-line p-4 flex justify-end gap-3">
              <UiButton
                onClick={closePreview}
                className="rounded-lg border border-line px-4 py-2 text-sm"
              >
                <X size={16} className="mr-2" /> {t("Close")}
              </UiButton>
            </div>
          </div>
        </div>
      )}
    </UiSection>
  );
}
