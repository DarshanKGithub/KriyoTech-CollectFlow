"use client";
import { useLanguage } from "@/components/language-provider";
import { ProductName } from "@/components/partner-brand";
import { useEffect, useState } from "react";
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
  UiMain,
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
import { Download, Upload, Globe, GlobeLock, Mail, Shield, Palette, GlobeLock as GlobeLockIcon, ShieldCheck, AlertCircle, CheckCircle, Loader2, X, Edit, Trash2, Save, Copy, Eye, EyeOff, Send, Shield as ShieldIcon, Key, Wifi, AlertTriangle } from "lucide-react";
import { AdminIdentityContext } from "@/components/admin/admin-context";

interface WhiteLabelConfig {
  id: string;
  tenant_id: string;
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
  smtp_password: string | null;
  smtp_use_tls: boolean;
  enabled_modules: string[];
  hidden_modules: string[];
  terms_url: string | null;
  privacy_url: string | null;
  support_email: string | null;
  support_phone: string | null;
  ssl_certificate: string | null;
  ssl_private_key: string | null;
  ssl_expires_at: string | null;
  force_https: boolean;
  hsts_enabled: boolean;
  secure_cookies: boolean;
  csp_enabled: boolean;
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

export default function WhiteLabelPage() {
  const { t } = useLanguage();
  const [config, setConfig] = useState<WhiteLabelConfig | null>(null);
  const [verifications, setVerifications] = useState<DomainVerification[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [activeTab, setActiveTab] = useState<"branding" | "domain" | "email" | "ssl" | "modules" | "legal">("branding");
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [previewOpen, setPreviewOpen] = useState(false);

  useEffect(() => {
    loadConfig();
  }, []);

  async function loadConfig() {
    setLoading(true);
    try {
      const [configRes, verificationsRes] = await Promise.all([
        apiFetch("/admin/whitelabel/config"),
        apiFetch("/admin/whitelabel/domain-verifications"),
      ]);
      if (configRes.ok) setConfig(await configRes.json());
      if (verificationsRes.ok) setVerifications(await verificationsRes.json());
    } catch (e) {
      setError(t("Failed to load white label configuration"));
    } finally {
      setLoading(false);
    }
  }

  async function handleSubmit(section: string) {
    setSaving(true);
    setError("");
    setSuccess("");
    try {
      let payload: any;
      let endpoint = "/admin/whitelabel/config";

      switch (section) {
        case "branding":
          payload = {
            company_name: config?.company_name,
            primary_color: config?.primary_color,
            secondary_color: config?.secondary_color,
            logo_light: config?.logo_light_url,
            logo_dark: config?.logo_dark_url,
            favicon: config?.favicon_url,
            login_background: config?.login_background_url,
          };
          break;
        case "domain":
          payload = {
            custom_domain: config?.custom_domain,
          };
          break;
        case "email":
          payload = {
            email_from_name: config?.email_from_name,
            email_from_address: config?.email_from_address,
            email_reply_to: config?.email_reply_to,
            smtp_host: config?.smtp_host,
            smtp_port: config?.smtp_port,
            smtp_user: config?.smtp_user,
            smtp_password: config?.smtp_password,
            smtp_use_tls: config?.smtp_use_tls,
          };
          break;
        case "ssl":
          payload = {
            ssl_certificate: config?.ssl_certificate,
            ssl_private_key: config?.ssl_private_key,
            force_https: config?.force_https,
            hsts_enabled: config?.hsts_enabled,
            secure_cookies: config?.secure_cookies,
            csp_enabled: config?.csp_enabled,
          };
          break;
        case "modules":
          payload = {
            enabled_modules: config?.enabled_modules,
            hidden_modules: config?.hidden_modules,
          };
          break;
        case "legal":
          payload = {
            terms_url: config?.terms_url,
            privacy_url: config?.privacy_url,
            support_email: config?.support_email,
            support_phone: config?.support_phone,
          };
          break;
        default:
          return;
      }

      const res = await apiFetch("/admin/whitelabel/config", {
        method: "PATCH",
        body: JSON.stringify(payload),
      });

      if (res.ok) {
        const data = await res.json();
        setConfig(data);
        setSuccess(t("Configuration saved successfully"));
      } else {
        const data = await res.json();
        throw new Error(data.error || t("Failed to save configuration"));
      }
    } catch (e: any) {
      setError(e.message || t("Failed to save configuration"));
    } finally {
      setSaving(false);
    }
  }

  async function initiateDomainVerification() {
    if (!config?.custom_domain) return;
    setSaving(true);
    setError("");
    try {
      const res = await apiFetch("/admin/whitelabel/domain/verify", {
        method: "POST",
        body: JSON.stringify({ domain: config?.custom_domain }),
      });
      const data = await res.json();
      if (res.ok) {
        setSuccess(t("Domain verification initiated. Add the CNAME record and wait for verification."));
        await loadConfig();
      } else {
        throw new Error(data.error || "Failed to initiate verification");
      }
    } catch (e: any) {
      setError(e.message || "Failed to initiate verification");
    } finally {
      setSaving(false);
    }
  }

  async function handleFileUpload(field: keyof WhiteLabelConfig, event: React.ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (!file) return;
    setSaving(true);
    try {
      const formData = new FormData();
      formData.append("file", file);
      formData.append("field", field as string);

      const res = await apiFetch("/admin/whitelabel/upload", {
        method: "POST",
        body: formData,
      });

      if (res.ok) {
        const data = await res.json();
        setConfig(prev => prev ? { ...prev, [`${field}_url`]: data.url } : null);
        setSuccess(t("File uploaded successfully"));
      } else {
        throw new Error("Upload failed");
      }
    } catch (e) {
      setError("Failed to upload file");
    } finally {
      setSaving(false);
    }
  }

  async function downloadConfig() {
    if (!config) return;
    const dataStr = JSON.stringify(config, null, 2);
    const blob = new Blob([dataStr], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `whitelabel-config-${config.tenant_id}-${new Date().toISOString().split("T")[0]}.json`;
    a.click();
    URL.revokeObjectURL(url);
  }

  async function sendTestEmail() {
    if (!config?.smtp_host || !config?.email_from_address) return;
    setSaving(true);
    setError("");
    setSuccess("");
    try {
      const res = await apiFetch("/admin/whitelabel/test-email", {
        method: "POST",
        body: JSON.stringify({
          to: config.email_from_address,
          subject: "KriyoPay White Label Test Email",
          html: `<p>This is a test email from your KriyoPay white label configuration.</p><p>If you received this, your SMTP settings are working correctly.</p>`,
        }),
      });
      if (res.ok) {
        setSuccess(t("Test email sent successfully"));
      } else {
        const data = await res.json();
        throw new Error(data.error || "Failed to send test email");
      }
    } catch (e: any) {
      setError(e.message || "Failed to send test email");
    } finally {
      setSaving(false);
    }
  }

  function openPreview() {
    setPreviewOpen(true);
  }

  function closePreview() {
    setPreviewOpen(false);
  }

  if (loading) {
    return <div className="flex items-center justify-center h-64"><div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary"></div></div>;
  }

  return (
    <UiMain className="w-full min-w-0 space-y-6 px-5 py-8">
      <UiBox className="flex flex-wrap items-center justify-between gap-3">
        <UiBox>
          <UiText className="text-xs font-bold uppercase tracking-[.14em] text-forest">{t("Configuration")}</UiText>
          <UiH1 className="mt-2 text-2xl font-bold">{t("White Label Configuration")}</UiH1>
          <UiText className="mt-1 text-sm text-slate-500">{t("Manage branding, domains, emails and features for this workspace")}</UiText>
        </UiBox>
        {config && (
          <UiBox className="flex items-center gap-2">
            <UiButton onClick={downloadConfig} className="rounded-lg border border-line px-3 py-2 text-sm font-semibold">
              <Download size={16} className="mr-2" />
              {t("Export Config")}
            </UiButton>
          </UiBox>
        )}
      </UiBox>

      {error && <UiAlert role="alert" className="mb-4 text-sm text-rose-700 bg-rose-50 border-rose-200 p-3">{error}</UiAlert>}
      {success && <UiAlert role="status" className="mb-4 text-sm text-emerald-700 bg-emerald-50 border-emerald-200 p-3">{success}</UiAlert>}

      <UiTabs value={activeTab} onValueChange={(v: string) => setActiveTab(v as "branding" | "domain" | "email" | "ssl" | "modules" | "legal")} className="w-full">
        <UiTabList aria-label="White Label Configuration" className="mb-6">
          {[
            { value: "branding", label: t("Branding"), icon: Palette },
            { value: "domain", label: t("Custom Domain"), icon: Globe },
            { value: "email", label: t("Email Settings"), icon: Mail },
            { value: "ssl", label: t("SSL & Security"), icon: ShieldIcon },
            { value: "modules", label: t("Feature Modules"), icon: ShieldCheck },
            { value: "legal", label: t("Legal & Support"), icon: ShieldCheck },
          ].map(tab => (
            <UiTab key={tab.value} value={tab.value} className="flex items-center gap-2">
              <tab.icon size={16} />
              <span>{tab.label}</span>
            </UiTab>
          ))}
        </UiTabList>

        {/* Branding Tab */}
        <UiTabPanel value="branding">
          <UiForm onSubmit={e => { e.preventDefault(); handleSubmit("branding"); }} className="space-y-6">
            <UiSection className="rounded-xl border border-line bg-white p-5">
              <UiH2 className="text-sm font-bold">{t("Visual Identity")}</UiH2>
              <UiText className="mt-1 text-sm text-slate-500">{t("Upload logos and set brand colors. Light logo for light mode, dark logo for dark mode.")}</UiText>

              <UiBox className="mt-4 grid gap-4 md:grid-cols-2">
                <UiLabel className="block text-xs font-semibold">
                  {t("Company Name")}
                  <UiInput
                    value={config?.company_name || ""}
                    onChange={e => setConfig(prev => prev ? { ...prev, company_name: e.target.value } : null)}
                    className="mt-1.5 min-h-11 w-full rounded-lg border border-line px-3 text-sm"
                    placeholder={t("Acme Logistics Pvt Ltd")}
                  />
                </UiLabel>

                <UiLabel className="block text-xs font-semibold">
                  {t("Primary Color")}
                  <UiInput
                    type="color"
                    value={config?.primary_color || "#1F3D2B"}
                    onChange={e => setConfig(prev => prev ? { ...prev, primary_color: e.target.value } : null)}
                    className="mt-1.5 min-h-11 w-full rounded-lg border border-line px-3 text-sm"
                  />
                </UiLabel>

                <UiLabel className="block text-xs font-semibold">
                  {t("Secondary Color")}
                  <UiInput
                    type="color"
                    value={config?.secondary_color || "#4A6B3D"}
                    onChange={e => setConfig(prev => prev ? { ...prev, secondary_color: e.target.value } : null)}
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
                    onChange={e => handleFileUpload("logo_light" as keyof WhiteLabelConfig, e)}
                    className="mt-1.5 min-h-11 w-full rounded-lg border border-line px-3 text-sm"
                  />
                  {config?.logo_light_url && (
                    <UiBox className="mt-2 flex items-center gap-2">
                      <img src={config.logo_light_url} alt="Light logo" className="h-12 w-auto rounded border border-line" />
                      <UiButton onClick={() => setConfig(prev => prev ? { ...prev, logo_light_url: null } : null)} className="text-rose-600 border-rose-600 px-2 py-1 text-xs">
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
                    onChange={e => handleFileUpload("logo_dark" as keyof WhiteLabelConfig, e)}
                    className="mt-1.5 min-h-11 w-full rounded-lg border border-line px-3 text-sm"
                  />
                  {config?.logo_dark_url && (
                    <UiBox className="mt-2 flex items-center gap-2">
                      <img src={config.logo_dark_url} alt="Dark logo" className="h-12 w-auto rounded border border-line" />
                      <UiButton onClick={() => setConfig(prev => prev ? { ...prev, logo_dark_url: null } : null)} className="text-rose-600 border-rose-600 px-2 py-1 text-xs">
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
                    onChange={e => handleFileUpload("favicon" as keyof WhiteLabelConfig, e)}
                    className="mt-1.5 min-h-11 w-full rounded-lg border border-line px-3 text-sm"
                  />
                  {config?.favicon_url && (
                    <UiBox className="mt-2 flex items-center gap-2">
                      <img src={config.favicon_url} alt="Favicon" className="h-8 w-8 rounded border border-line" />
                      <UiButton onClick={() => setConfig(prev => prev ? { ...prev, favicon_url: null } : null)} className="text-rose-600 border-rose-600 px-2 py-1 text-xs">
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
                    onChange={e => handleFileUpload("login_background" as keyof WhiteLabelConfig, e)}
                    className="mt-1.5 min-h-11 w-full rounded-lg border border-line px-3 text-sm"
                  />
                  {config?.login_background_url && (
                    <UiBox className="mt-2 flex items-center gap-2">
                      <img src={config.login_background_url} alt="Login background" className="h-16 w-auto rounded border border-line" />
                      <UiButton onClick={() => setConfig(prev => prev ? { ...prev, login_background_url: null } : null)} className="text-rose-600 border-rose-600 px-2 py-1 text-xs">
                        <X size={14} className="mr-1" /> {t("Remove")}
                      </UiButton>
                    </UiBox>
                  )}
                </UiLabel>
              </UiBox>
            </UiSection>

            <UiBox className="mt-6 flex gap-3">
              <UiButton type="submit" disabled={saving} className="rounded-lg bg-forest px-6 py-3 text-sm font-semibold text-white disabled:opacity-60">
                {saving ? <Loader2 size={16} className="mr-2 animate-spin" /> : <Save size={16} className="mr-2" />} {saving ? t("Saving...") : t("Save Branding")}
              </UiButton>
              <UiButton type="button" onClick={() => openPreview()} disabled={saving} className="rounded-lg border border-line px-6 py-3 text-sm font-semibold text-slate-700 disabled:opacity-60">
                <Eye size={16} className="mr-2" /> {t("Preview")}
              </UiButton>
            </UiBox>
          </UiForm>
        </UiTabPanel>

        {/* Domain Tab */}
        <UiTabPanel value="domain">
          <UiForm onSubmit={e => { e.preventDefault(); handleSubmit("domain"); }} className="space-y-6">
            <UiSection className="rounded-xl border border-line bg-white p-5">
              <UiH2 className="text-sm font-bold">{t("Custom Domain")}</UiH2>
              <UiText className="mt-1 text-sm text-slate-500">{t("Set a custom domain for this workspace. Requires CNAME verification and SSL provisioning.")}</UiText>

              <UiLabel className="mt-4 block text-xs font-semibold">
                {t("Custom Domain")}
                <UiInput
                  value={config?.custom_domain || ""}
                  onChange={e => setConfig(prev => prev ? { ...prev, custom_domain: e.target.value } : null)}
                  placeholder={t("e.g., app.partner.com")}
                  className="mt-1.5 min-h-11 w-full max-w-md rounded-lg border border-line px-3 text-sm"
                />
                <UiText className="mt-1 text-xs text-slate-500">{t("Add a CNAME record pointing to {target}", { target: "app.kriyopay.com" })}</UiText>
              </UiLabel>

              {config?.custom_domain && (
                <UiBox className="mt-4 p-4 rounded-lg border border-line bg-slate-50">
                  <UiBox className="flex items-center justify-between">
                    <UiBox>
                      <UiText className="font-medium">{config.custom_domain}</UiText>
                      <UiText className="text-xs text-slate-500">
                        {config.domain_verified
                          ? <span className="text-emerald-600">{t("Verified")}</span>
                          : <span className="text-amber-600">{t("Pending Verification")}</span>
                        }
                      </UiText>
                    </UiBox>
                    {!config.domain_verified && (
                      <UiButton onClick={initiateDomainVerification} disabled={saving} className="text-emerald-600 border-emerald-600">
                        <GlobeLockIcon size={14} className="mr-2" /> {t("Initiate Verification")}
                      </UiButton>
                    )}
                    {config.domain_verified && config.ssl_certificate && (
                      <UiButton onClick={() => {}} disabled className="text-slate-400">
                        <ShieldCheck size={14} className="mr-2" /> {t("SSL Active")}
                      </UiButton>
                    )}
                  </UiBox>
                </UiBox>
              )}

              {!config?.custom_domain && (
                <UiAlert role="info" className="mt-4 text-sm text-blue-700 bg-blue-50 border-blue-200 p-3">
                  {t("Add a custom domain to enable branded access for your partners and customers.")}
                </UiAlert>
              )}
            </UiSection>

            <UiBox className="mt-6">
              <UiH2 className="text-sm font-bold">{t("Domain Verification History")}</UiH2>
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
                    {verifications.map(v => (
                      <tr key={v.id} className="border-t border-line">
                        <td className="py-3 pr-4 font-mono">{v.domain}</td>
                        <td className="py-3 pr-4">{v.verification_type}</td>
                        <td className="py-3 pr-4">
                          <UiBadge variant={v.verified ? "default" : "secondary"}>{v.verified ? t("Verified") : t("Pending")}</UiBadge>
                        </td>
                        <td className="py-3 pr-4">{v.verified_at ? new Date(v.verified_at).toLocaleString() : "-"}</td>
                        <td className="py-3 pr-4">{v.attempts}</td>
                        <td className="py-3 pr-4">{v.last_checked ? new Date(v.last_checked).toLocaleString() : "-"}</td>
                      </tr>
                    ))}
                    {verifications.length === 0 && (
                      <tr>
                        <td colSpan={6} className="py-8 text-center text-slate-500">{t("No verification records yet")}</td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </UiBox>
            </UiBox>

            <UiBox className="mt-6">
              <UiButton type="submit" disabled={saving} className="rounded-lg bg-forest px-6 py-3 text-sm font-semibold text-white disabled:opacity-60">
                {saving ? <Loader2 size={16} className="mr-2 animate-spin" /> : <Save size={16} className="mr-2" />} {saving ? t("Saving...") : t("Save Domain Settings")}
              </UiButton>
            </UiBox>
          </UiForm>
        </UiTabPanel>

        {/* SSL & Security Tab */}
        <UiTabPanel value="ssl">
          <UiForm onSubmit={e => { e.preventDefault(); handleSubmit("ssl"); }} className="space-y-6">
            <UiSection className="rounded-xl border border-line bg-white p-5">
              <UiH2 className="text-sm font-bold">{t("SSL Certificate")}</UiH2>
              <UiText className="mt-1 text-sm text-slate-500">{t("Upload SSL certificate and private key for your custom domain. Certificate must be in PEM format.")}</UiText>

              <UiBox className="mt-4 grid gap-4 md:grid-cols-2">
                <UiLabel className="block text-xs font-semibold">
                  {t("SSL Certificate (PEM)")}
                  <UiInput
                    type="file"
                    accept=".pem,.crt,.cert"
                    onChange={e => handleFileUpload("ssl_certificate" as keyof WhiteLabelConfig, e)}
                    className="mt-1.5 min-h-11 w-full rounded-lg border border-line px-3 text-sm"
                  />
                  {config?.ssl_certificate && (
                    <UiBox className="mt-2 flex items-center gap-2">
                      <UiBadge variant="default" className="text-xs">{t("Certificate uploaded")}</UiBadge>
                      <UiButton onClick={() => setConfig(prev => prev ? { ...prev, ssl_certificate: null } : null)} className="text-rose-600 border-rose-600 px-2 py-1 text-xs">
                        <X size={14} className="mr-1" /> {t("Remove")}
                      </UiButton>
                    </UiBox>
                  )}
                </UiLabel>

                <UiLabel className="block text-xs font-semibold">
                  {t("Private Key (PEM)")}
                  <UiInput
                    type="file"
                    accept=".pem,.key"
                    onChange={e => handleFileUpload("ssl_private_key" as keyof WhiteLabelConfig, e)}
                    className="mt-1.5 min-h-11 w-full rounded-lg border border-line px-3 text-sm"
                  />
                  {config?.ssl_private_key && (
                    <UiBox className="mt-2 flex items-center gap-2">
                      <UiBadge variant="default" className="text-xs">{t("Private key uploaded")}</UiBadge>
                      <UiButton onClick={() => setConfig(prev => prev ? { ...prev, ssl_private_key: null } : null)} className="text-rose-600 border-rose-600 px-2 py-1 text-xs">
                        <X size={14} className="mr-1" /> {t("Remove")}
                      </UiButton>
                    </UiBox>
                  )}
                </UiLabel>
              </UiBox>

              {config?.ssl_expires_at && (
                <UiBox className="mt-4 p-4 rounded-lg border border-line bg-slate-50">
                  <UiBox className="flex items-center justify-between">
                    <UiBox>
                      <UiText className="font-medium">{t("Certificate Expires")}</UiText>
                      <UiText className="text-xs text-slate-500">
                        {new Date(config.ssl_expires_at).toLocaleString()}
                      </UiText>
                    </UiBox>
                    <UiBadge variant={new Date(config.ssl_expires_at) > new Date(Date.now() + 30 * 24 * 60 * 60 * 1000) ? "default" : "secondary"}>
                      {new Date(config.ssl_expires_at) > new Date(Date.now() + 30 * 24 * 60 * 60 * 1000) ? t("Valid") : t("Expiring Soon")}
                    </UiBadge>
                  </UiBox>
                </UiBox>
              )}

              {!config?.ssl_certificate && !config?.ssl_private_key && (
                <UiAlert role="info" className="mt-4 text-sm text-blue-700 bg-blue-50 border-blue-200 p-3">
                  {t("Upload SSL certificate and private key to enable HTTPS on your custom domain. KriyoPay can also provision Let's Encrypt certificates automatically for verified domains.")}
                </UiAlert>
              )}
            </UiSection>

            <UiSection className="mt-6 rounded-xl border border-line bg-white p-5">
              <UiH2 className="text-sm font-bold">{t("Security Settings")}</UiH2>
              <UiText className="mt-1 text-sm text-slate-500">{t("Configure additional security options for your white label workspace.")}</UiText>

              <UiBox className="mt-4 grid gap-4 md:grid-cols-2">
                <UiLabel className="flex items-center gap-2">
                  <UiInput
                    type="checkbox"
                    checked={config?.force_https ?? true}
                    onChange={e => setConfig(prev => prev ? { ...prev, force_https: e.target.checked } : null)}
                    className="h-4 w-4"
                  />
                  <span className="text-sm">{t("Force HTTPS (redirect all HTTP to HTTPS)")}</span>
                </UiLabel>

                <UiLabel className="flex items-center gap-2">
                  <UiInput
                    type="checkbox"
                    checked={config?.hsts_enabled ?? true}
                    onChange={e => setConfig(prev => prev ? { ...prev, hsts_enabled: e.target.checked } : null)}
                    className="h-4 w-4"
                  />
                  <span className="text-sm">{t("Enable HSTS (HTTP Strict Transport Security)")}</span>
                </UiLabel>

                <UiLabel className="flex items-center gap-2">
                  <UiInput
                    type="checkbox"
                    checked={config?.secure_cookies ?? true}
                    onChange={e => setConfig(prev => prev ? { ...prev, secure_cookies: e.target.checked } : null)}
                    className="h-4 w-4"
                  />
                  <span className="text-sm">{t("Secure Cookies (cookies only over HTTPS)")}</span>
                </UiLabel>

                <UiLabel className="flex items-center gap-2">
                  <UiInput
                    type="checkbox"
                    checked={config?.csp_enabled ?? false}
                    onChange={e => setConfig(prev => prev ? { ...prev, csp_enabled: e.target.checked } : null)}
                    className="h-4 w-4"
                  />
                  <span className="text-sm">{t("Custom CSP (Content Security Policy)")}</span>
                </UiLabel>
              </UiBox>
            </UiSection>

            <UiBox className="mt-6">
              <UiButton type="submit" disabled={saving} className="rounded-lg bg-forest px-6 py-3 text-sm font-semibold text-white disabled:opacity-60">
                {saving ? <Loader2 size={16} className="mr-2 animate-spin" /> : <Save size={16} className="mr-2" />} {saving ? t("Saving...") : t("Save SSL & Security Settings")}
              </UiButton>
            </UiBox>
          </UiForm>
        </UiTabPanel>

        {/* Email Tab */}
        <UiTabPanel value="email">
          <UiForm onSubmit={e => { e.preventDefault(); handleSubmit("email"); }} className="space-y-6">
            <UiSection className="rounded-xl border border-line bg-white p-5">
              <UiH2 className="text-sm font-bold">{t("Email Configuration")}</UiH2>
              <UiText className="mt-1 text-sm text-slate-500">{t("Configure sender identity and SMTP settings. Use KriyoPay defaults or provide your own SMTP.")}</UiText>

              <UiBox className="mt-4 grid gap-4 md:grid-cols-2">
                <UiLabel className="block text-xs font-semibold">
                  {t("From Name")}
                  <UiInput
                    value={config?.email_from_name || ""}
                    onChange={e => setConfig(prev => prev ? { ...prev, email_from_name: e.target.value } : null)}
                    className="mt-1.5 min-h-11 w-full rounded-lg border border-line px-3 text-sm"
                    placeholder={t("KriyoPay Finance")}
                  />
                </UiLabel>

                <UiLabel className="block text-xs font-semibold">
                  {t("From Address")}
                  <UiInput
                    type="email"
                    value={config?.email_from_address || ""}
                    onChange={e => setConfig(prev => prev ? { ...prev, email_from_address: e.target.value } : null)}
                    className="mt-1.5 min-h-11 w-full rounded-lg border border-line px-3 text-sm"
                    placeholder="noreply@partner.com"
                  />
                </UiLabel>

                <UiLabel className="block text-xs font-semibold">
                  {t("Reply-To Address")}
                  <UiInput
                    type="email"
                    value={config?.email_reply_to || ""}
                    onChange={e => setConfig(prev => prev ? { ...prev, email_reply_to: e.target.value } : null)}
                    className="mt-1.5 min-h-11 w-full rounded-lg border border-line px-3 text-sm"
                    placeholder="support@partner.com"
                  />
                </UiLabel>
              </UiBox>

              <UiSection className="mt-6 rounded-xl border border-line bg-white p-5">
                <UiH2 className="text-sm font-bold">{t("Custom SMTP (Optional)")}</UiH2>
                <UiText className="mt-1 text-sm text-slate-500">{t("Leave blank to use KriyoPay defaults. Credentials are encrypted at rest.")}</UiText>

                <UiBox className="mt-4 grid gap-4 md:grid-cols-2">
                  <UiLabel className="block text-xs font-semibold">
                    {t("SMTP Host")}
                    <UiInput
                      value={config?.smtp_host || ""}
                      onChange={e => setConfig(prev => prev ? { ...prev, smtp_host: e.target.value } : null)}
                      className="mt-1.5 min-h-11 w-full rounded-lg border border-line px-3 text-sm"
                      placeholder="smtp.example.com"
                    />
                  </UiLabel>

                  <UiLabel className="block text-xs font-semibold">
                    {t("SMTP Port")}
                    <UiInput
                      type="number"
                      value={config?.smtp_port || 587}
                      onChange={e => setConfig(prev => prev ? { ...prev, smtp_port: parseInt(e.target.value) || 587 } : null)}
                      className="mt-1.5 min-h-11 w-full rounded-lg border border-line px-3 text-sm"
                    />
                  </UiLabel>

                  <UiLabel className="block text-xs font-semibold">
                    {t("SMTP User")}
                    <UiInput
                      value={config?.smtp_user || ""}
                      onChange={e => setConfig(prev => prev ? { ...prev, smtp_user: e.target.value } : null)}
                      className="mt-1.5 min-h-11 w-full rounded-lg border border-line px-3 text-sm"
                    />
                  </UiLabel>

                  <UiLabel className="block text-xs font-semibold">
                    {t("SMTP Password")}
                    <UiInput
                      type="password"
                      value={config?.smtp_password || ""}
                      onChange={e => setConfig(prev => prev ? { ...prev, smtp_password: e.target.value } : null)}
                      className="mt-1.5 min-h-11 w-full rounded-lg border border-line px-3 text-sm"
                      placeholder="••••••••"
                    />
                  </UiLabel>
                </UiBox>

                <UiLabel className="block mt-4">
                  <UiInput
                    type="checkbox"
                    checked={config?.smtp_use_tls ?? true}
                    onChange={e => setConfig(prev => prev ? { ...prev, smtp_use_tls: e.target.checked } : null)}
                    className="mt-1.5 mr-2 h-4 w-4"
                  />
                  <span className="text-sm">{t("Use TLS")}</span>
                </UiLabel>
              </UiSection>
            </UiSection>

            <UiBox className="mt-6">
              <UiButton type="submit" disabled={saving} className="rounded-lg bg-forest px-6 py-3 text-sm font-semibold text-white disabled:opacity-60">
                {saving ? <Loader2 size={16} className="mr-2 animate-spin" /> : <Save size={16} className="mr-2" />} {saving ? t("Saving...") : t("Save Email Settings")}
              </UiButton>
              <UiButton type="button" onClick={sendTestEmail} disabled={saving || !config?.smtp_host} className="ml-3 rounded-lg border border-line px-6 py-3 text-sm font-semibold text-slate-700 disabled:opacity-60">
                <Send size={16} className="mr-2" /> {t("Send Test Email")}
              </UiButton>
            </UiBox>
          </UiForm>
        </UiTabPanel>

        {/* Modules Tab */}
        <UiTabPanel value="modules">
          <UiForm onSubmit={e => { e.preventDefault(); handleSubmit("modules"); }} className="space-y-6">
            <UiSection className="rounded-xl border border-line bg-white p-5">
              <UiH2 className="text-sm font-bold">{t("Feature Modules")}</UiH2>
              <UiText className="mt-1 text-sm text-slate-500">{t("Enable or disable feature modules for this workspace. Disabled modules are hidden from the navigation.")}</UiText>

              <UiBox className="mt-4 grid gap-4 md:grid-cols-2 lg:grid-cols-3">
                {[
                  { id: "invoices", label: t("Invoices"), desc: t("Invoice processing and management") },
                  { id: "vendors", label: t("Vendors"), desc: t("Vendor management and directory") },
                  { id: "procurement", label: t("Procurement"), desc: t("Purchase orders and GRNs") },
                  { id: "payments", label: t("Payments"), desc: t("Payment processing and reconciliation") },
                  { id: "fleet", label: t("Fleet"), desc: t("Vehicle tracking and dispatch") },
                  { id: "reconciliation", label: t("Reconciliation"), desc: t("Bank and vendor reconciliation") },
                  { id: "approvals", label: t("Approvals"), desc: t("Approval workflows and delegations") },
                  { id: "analytics", label: t("Analytics"), desc: t("Reports and dashboards") },
                  { id: "vendor_portal", label: t("Vendor Portal"), desc: t("Supplier self-service portal") },
                  { id: "ai_review", label: t("AI Review"), desc: t("AI-powered invoice review") },
                  { id: "bank_reconciliation", label: t("Bank Reconciliation"), desc: t("Automated bank statement matching") },
                  { id: "whitelabel", label: t("White Label"), desc: t("White label configuration") },
                ].map(module => (
                  <UiLabel key={module.id} className="flex items-start gap-3 p-3 rounded-lg border border-line bg-white hover:bg-slate-50">
                    <UiInput
                      type="checkbox"
                      checked={config?.enabled_modules?.includes(module.id) ?? false}
                      onChange={e => setConfig(prev => {
                        const enabled = prev?.enabled_modules?.includes(module.id) ?? false;
                        return prev ? {
                          ...prev,
                          enabled_modules: enabled
                            ? prev.enabled_modules.filter(m => m !== module.id)
                            : [...(prev.enabled_modules || []), module.id]
                        } : null;
                      })}
                      className="mt-1 h-4 w-4"
                    />
                    <UiBox className="flex-1">
                      <UiText className="font-medium">{module.label}</UiText>
                      <UiText className="text-xs text-slate-500">{module.desc}</UiText>
                    </UiBox>
                  </UiLabel>
                ))}
              </UiBox>
            </UiSection>

            <UiSection className="mt-6 rounded-xl border border-line bg-white p-5">
              <UiH2 className="text-sm font-bold">{t("Hidden Modules")}</UiH2>
              <UiText className="mt-1 text-sm text-slate-500">{t("Completely hide these modules from the workspace. Users with direct links will see 404.")}</UiText>

              <UiBox className="mt-4 grid gap-4 md:grid-cols-2">
                {[
                  "invoices", "vendors", "procurement", "payments",
                  "fleet", "reconciliation", "approvals", "analytics",
                  "vendor_portal", "ai_review", "bank_reconciliation", "whitelabel"
                ].map(module => (
                  <UiLabel key={module} className="flex items-center gap-2">
                    <UiInput
                      type="checkbox"
                      checked={config?.hidden_modules?.includes(module) ?? false}
                      onChange={e => setConfig(prev => {
                        const hidden = prev?.hidden_modules?.includes(module) ?? false;
                        return prev ? {
                          ...prev,
                          hidden_modules: hidden
                            ? prev.hidden_modules.filter(m => m !== module)
                            : [...(prev.hidden_modules || []), module]
                        } : null;
                      })}
                      className="h-4 w-4"
                    />
                    <UiText className="text-sm capitalize">{module.replace("_", " ")}</UiText>
                  </UiLabel>
                ))}
              </UiBox>
            </UiSection>

            <UiBox className="mt-6">
              <UiButton type="submit" disabled={saving} className="rounded-lg bg-forest px-6 py-3 text-sm font-semibold text-white disabled:opacity-60">
                {saving ? <Loader2 size={16} className="mr-2 animate-spin" /> : <Save size={16} className="mr-2" />} {saving ? t("Saving...") : t("Save Module Settings")}
              </UiButton>
            </UiBox>
          </UiForm>
        </UiTabPanel>

        {/* Legal Tab */}
        <UiTabPanel value="legal">
          <UiForm onSubmit={e => { e.preventDefault(); handleSubmit("legal"); }} className="space-y-6">
            <UiSection className="rounded-xl border border-line bg-white p-5">
              <UiH2 className="text-sm font-bold">{t("Legal URLs")}</UiH2>
              <UiText className="mt-1 text-sm text-slate-500">{t("Links displayed in footer and emails. Must be valid HTTPS URLs.")}</UiText>

              <UiBox className="mt-4 grid gap-4 md:grid-cols-2">
                <UiLabel className="block text-xs font-semibold">
                  {t("Terms of Service URL")}
                  <UiInput
                    type="url"
                    value={config?.terms_url || ""}
                    onChange={e => setConfig(prev => prev ? { ...prev, terms_url: e.target.value } : null)}
                    className="mt-1.5 min-h-11 w-full rounded-lg border border-line px-3 text-sm"
                    placeholder="https://partner.com/terms"
                  />
                </UiLabel>

                <UiLabel className="block text-xs font-semibold">
                  {t("Privacy Policy URL")}
                  <UiInput
                    type="url"
                    value={config?.privacy_url || ""}
                    onChange={e => setConfig(prev => prev ? { ...prev, privacy_url: e.target.value } : null)}
                    className="mt-1.5 min-h-11 w-full rounded-lg border border-line px-3 text-sm"
                    placeholder="https://partner.com/privacy"
                  />
                </UiLabel>
              </UiBox>

              <UiSection className="mt-6 rounded-xl border border-line bg-white p-5">
                <UiH2 className="text-sm font-bold">{t("Support Contact")}</UiH2>
                <UiText className="mt-1 text-sm text-slate-500">{t("Displayed in help menus and error pages.")}</UiText>

                <UiBox className="mt-4 grid gap-4 md:grid-cols-2">
                  <UiLabel className="block text-xs font-semibold">
                    {t("Support Email")}
                    <UiInput
                      type="email"
                      value={config?.support_email || ""}
                      onChange={e => setConfig(prev => prev ? { ...prev, support_email: e.target.value } : null)}
                      className="mt-1.5 min-h-11 w-full rounded-lg border border-line px-3 text-sm"
                      placeholder="support@partner.com"
                    />
                  </UiLabel>

                  <UiLabel className="block text-xs font-semibold">
                    {t("Support Phone")}
                    <UiInput
                      value={config?.support_phone || ""}
                      onChange={e => setConfig(prev => prev ? { ...prev, support_phone: e.target.value } : null)}
                      className="mt-1.5 min-h-11 w-full rounded-lg border border-line px-3 text-sm"
                      placeholder="+91 80 1234 5678"
                    />
                  </UiLabel>
                </UiBox>
              </UiSection>
            </UiSection>

            <UiBox className="mt-6">
              <UiButton type="submit" disabled={saving} className="rounded-lg bg-forest px-6 py-3 text-sm font-semibold text-white disabled:opacity-60">
                {saving ? <Loader2 size={16} className="mr-2 animate-spin" /> : <Save size={16} className="mr-2" />} {saving ? t("Saving...") : t("Save Legal Settings")}
              </UiButton>
            </UiBox>
          </UiForm>
        </UiTabPanel>
      </UiTabs>

      {previewOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50">
          <div className="w-full max-w-2xl max-h-[90vh] overflow-auto rounded-xl bg-white shadow-xl">
            <div className="flex items-center justify-between border-b border-line p-4">
              <UiH2>{t("Branding Preview")}</UiH2>
              <UiButton onClick={closePreview} className="p-1 text-slate-400 hover:text-slate-600"><X size={20} /></UiButton>
            </div>
            <div className="p-6 space-y-6">
              <UiSection className="rounded-xl border border-line p-5">
                <UiH2 className="text-sm font-bold">{t("Login Page Preview")}</UiH2>
                <div className="mt-4 min-h-[300px] rounded-lg border border-line p-8 flex flex-col items-center justify-center" style={{
                  backgroundColor: config?.login_background_url ? `url(${config.login_background_url})` : '#f8faf6',
                  backgroundSize: 'cover',
                  backgroundPosition: 'center'
                }}>
                  {config?.logo_light_url && (
                    <img src={config.logo_light_url} alt="Logo" className="h-16 w-auto mb-6" />
                  )}
                  <div className="w-full max-w-md space-y-4">
                    <div className="rounded-lg border border-line bg-white/90 p-6">
                      <h3 className="text-lg font-semibold text-center mb-4" style={{ color: config?.primary_color }}>
                        {t("Sign in to {company}", { company: config?.company_name || "KriyoPay" })}
                      </h3>
                      <div className="space-y-3">
                        <input type="email" placeholder="you@company.com" className="w-full rounded-lg border border-line px-3 py-2 text-sm" />
                        <input type="password" placeholder={t("Enter your password")} className="w-full rounded-lg border border-line px-3 py-2 text-sm" />
                        <button className="w-full rounded-lg px-4 py-2 text-sm font-semibold text-white" style={{ backgroundColor: config?.primary_color }}>
                          {t("Sign in")}
                        </button>
                      </div>
                    </div>
                    <p className="text-center text-sm text-slate-500">
                      {t("Powered by {company}", { company: config?.company_name || "KriyoPay" })}
                    </p>
                  </div>
                </div>
              </UiSection>

              <UiSection className="rounded-xl border border-line p-5">
                <UiH2 className="text-sm font-bold">{t("Color Palette")}</UiH2>
                <div className="mt-4 grid grid-cols-2 gap-4">
                  <div>
                    <p className="text-xs font-medium text-slate-500">{t("Primary")}</p>
                    <div className="mt-1 h-12 w-full rounded-lg border border-line flex items-center justify-center text-sm font-mono" style={{ backgroundColor: config?.primary_color, color: '#fff' }}>
                      {config?.primary_color}
                    </div>
                  </div>
                  <div>
                    <p className="text-xs font-medium text-slate-500">{t("Secondary")}</p>
                    <div className="mt-1 h-12 w-full rounded-lg border border-line flex items-center justify-center text-sm font-mono" style={{ backgroundColor: config?.secondary_color, color: '#fff' }}>
                      {config?.secondary_color}
                    </div>
                  </div>
                </div>
              </UiSection>

              <UiSection className="rounded-xl border border-line p-5">
                <UiH2 className="text-sm font-bold">{t("Email Preview")}</UiH2>
                <div className="mt-4 rounded-lg border border-line bg-white p-6 max-w-md">
                  <div className="mb-4 pb-4 border-b border-line">
                    <p className="text-sm text-slate-500">{t("From")}: {config?.email_from_name} <span>{config?.email_from_address}</span></p>
                    {config?.email_reply_to && <p className="text-sm text-slate-500">{t("Reply-To")}: {config?.email_reply_to}</p>}
                  </div>
                  <h3 className="text-lg font-semibold mb-2" style={{ color: config?.primary_color }}>
                    {t("Welcome to {company}", { company: config?.company_name || "KriyoPay" })}
                  </h3>
                  <p className="text-sm text-slate-600 mb-4">
                    {t("Thank you for joining {company}. We're excited to have you on board.", { company: config?.company_name || "KriyoPay" })}
                  </p>
                  <a href="#" className="text-sm font-medium" style={{ color: config?.primary_color }}>
                    {t("Get Started")}
                  </a>
                  <div className="mt-6 pt-4 border-t border-line text-xs text-slate-400">
                    <p>{config?.support_email ? t("Contact us at {email}", { email: config.support_email }) : t("KriYoPay Support")}</p>
                  </div>
                </div>
              </UiSection>
            </div>
            <div className="border-t border-line p-4 flex justify-end gap-3">
              <UiButton onClick={closePreview} className="rounded-lg border border-line px-4 py-2 text-sm"><X size={16} className="mr-2" /> {t("Close")}</UiButton>
            </div>
          </div>
        </div>
      )}
    </UiMain>
  );
}