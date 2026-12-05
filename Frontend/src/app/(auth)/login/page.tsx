"use client";
import { ProviderMessage } from "@/components/provider-message";
import { useLanguage } from "@/components/language-provider";
import { LanguagePicker } from "@/components/language-picker";
import { ProductName, usePartnerBrand } from "@/components/partner-brand";
import { authStorage, authSessionStorage, partnerHeaders } from "@/lib/partner";

import { FormEvent, useEffect, useState } from "react";
import Link from "next/link";
import Image from "next/image";
import {
  ArrowRight,
  Building2,
  Eye,
  EyeOff,
  LockKeyhole,
  MapPin,
  Navigation,
  PackageCheck,
  Route,
  ShieldCheck,
  Truck,
  CircleCheck,
  LoaderCircle,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { API_URL } from "@/lib/api";
import "./login.css";

type Workspace = {
  tenant: string;
  workspace_key: string;
  role: string;
};
export default function LoginPage() {
  const { t } = useLanguage();
  const brand = usePartnerBrand();
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [sessionExpired, setSessionExpired] = useState(false);
  const [busy, setBusy] = useState(false);
  const [choices, setChoices] = useState<Workspace[]>([]);
  const [pendingTokens, setPendingTokens] = useState<{
    access: string;
    refresh: string;
  } | null>(null);
  useEffect(() => {
    setSessionExpired(
      new URLSearchParams(window.location.search).get("reason") ===
        "session_expired",
    );
  }, []);
  function nextPath(fallback: string) {
    const value = new URLSearchParams(window.location.search).get("next") || "";
    return value.startsWith("/") &&
      !value.startsWith("//") &&
      !value.startsWith("/login")
      ? value
      : fallback;
  }
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    const form = new FormData(event.currentTarget);
    try {
      const response = await fetch(`${API_URL}/auth/login`, {
        method: "POST",
        headers: { "Content-Type": "application/json", ...partnerHeaders() },
        body: JSON.stringify({
          email: form.get("email"),
          password: form.get("password"),
        }),
      });
      if (!response.ok) {
        if (response.status === 404)
          throw new Error(
            "The KriyoPay login service was not found. The frontend may be connected to another app's backend. Restart KriyoPay using start-dev.ps1.",
          );
        if (response.status === 429)
          throw new Error(
            "Too many sign-in attempts. Wait a moment before trying again.",
          );
        if (response.status === 400 || response.status === 401)
          throw new Error("Email or password is incorrect for this workspace.");
        throw new Error(
          "The sign-in service is unavailable. Please retry shortly.",
        );
      }
      const data = await response.json();
      if (data.account_type === "ADMIN") {
        const adminData = data;
        authStorage.removeItem("kriyopay_workspace");
        if (adminData.mfa_setup_required || adminData.mfa_required) {
          authStorage.removeItem("kriyopay_access");
          authStorage.removeItem("kriyopay_refresh");
          authSessionStorage.setItem(
            "kriyopay_admin_mfa",
            JSON.stringify({
              mode: adminData.mfa_setup_required ? "setup" : "verify",
              pendingToken: adminData.mfa_pending_token,
              role: adminData.role,
            }),
          );
          window.location.assign("/admin-mfa");
          return;
        }
        authStorage.setItem("kriyopay_access", adminData.access || data.access);
        authStorage.setItem(
          "kriyopay_refresh",
          adminData.refresh || data.refresh,
        );
        window.location.assign(nextPath("/admin-console"));
        return;
      }
      const memberships = await fetch(`${API_URL}/auth/workspaces`, {
        headers: {
          Authorization: `Bearer ${data.access}`,
          ...partnerHeaders(),
        },
        cache: "no-store",
      });
      if (!memberships.ok)
        throw new Error(
          "Signed in, but KriyoPay could not load your company access. Please try again.",
        );
      const workspaces: Workspace[] = await memberships.json();
      if (!workspaces.length)
        throw new Error(
          "This account has no active company access. Ask your company administrator for an invitation.",
        );
      setPendingTokens({ access: data.access, refresh: data.refresh });
      if (workspaces.length === 1) {
        enterWorkspace(workspaces[0], data.access, data.refresh);
        return;
      }
      setChoices(workspaces);
    } catch (err) {
      setError(
        err instanceof SyntaxError
          ? "The sign-in service returned an unreadable response. Check that KriyoPay's backend is running."
          : err instanceof TypeError
            ? "Could not reach KriyoPay. Start the backend and try again."
            : err instanceof Error
              ? err.message
              : "Could not sign in. Check that the API is available.",
      );
    } finally {
      setBusy(false);
    }
  }
  function enterWorkspace(
    workspace: Workspace,
    access = pendingTokens?.access,
    refresh = pendingTokens?.refresh,
  ) {
    if (!access || !refresh) return;
    authStorage.setItem("kriyopay_access", access);
    authStorage.setItem("kriyopay_refresh", refresh);
    authStorage.setItem("kriyopay_workspace", workspace.workspace_key);
    window.location.assign(nextPath("/"));
  }
  return (
    <main className="login-page">
      <header className="login-header">
        <Link
          href="/login"
          className="login-brand"
          aria-label={t("{value1} sign in", {
            value1: String(brand.product_name),
          })}
        >
          <Image
            className="login-brand-wordmark"
            src="/kriyotech-logistics-wordmark.png"
            alt="KriyoTech"
            width={188}
            height={50}
            priority
          />
          <span className="login-brand-divider" aria-hidden="true" />
          <span className="login-brand-product">
            <ProductName />
            <small>{t("TRANSPORT ERP")}</small>
          </span>
        </Link>
        <div className="flex shrink-0 items-center gap-3">
          <span className="login-secure">
            <LockKeyhole size={13} />
            {t("Secure company access")}
          </span>
          <LanguagePicker />
        </div>
      </header>
      <div className="login-layout">
        <section className="login-story" aria-labelledby="login-story-title">
          <div className="login-story-content">
            <div className="login-eyebrow">
              <span />
              {t("YOUR TRANSPORT CONTROL CENTER")}
            </div>
            <h1 id="login-story-title">
              {t("Every trip.")}
              <br />
              {t("Every delivery.")}
              <br />
              <em>{t("In one view.")}</em>
            </h1>
            <p className="login-intro">
              {t(
                "Plan dispatch, follow your fleet, and keep customer billing connected from pickup to payment.",
              )}
            </p>
            <div
              className="login-route-preview"
              aria-label={t(
                "Illustration of a shipment route from Bengaluru to Chennai",
              )}
            >
              <div className="login-preview-heading">
                <span>
                  <Route size={15} />
                  {t("SHIPMENT OVERVIEW")}
                </span>
                <span className="login-preview-tag">
                  {t("WORKSPACE PREVIEW")}
                </span>
              </div>
              <div className="login-route-map" aria-hidden="true">
                <div className="login-map-grid" />
                <svg
                  className="login-route-line"
                  viewBox="0 0 600 190"
                  preserveAspectRatio="none"
                >
                  <path
                    className="login-route-shadow"
                    d="M88 135 C150 135 150 65 240 72 S350 130 410 90 S500 50 525 52"
                  />
                  <path
                    className="login-route-dash"
                    d="M88 135 C150 135 150 65 240 72 S350 130 410 90 S500 50 525 52"
                  />
                </svg>
                <span className="login-map-pin login-map-start">
                  <span>
                    <MapPin size={14} />
                  </span>
                  <small>{t("BENGALURU")}</small>
                </span>
                <span className="login-map-pin login-map-end">
                  <span>
                    <MapPin size={14} />
                  </span>
                  <small>{t("CHENNAI")}</small>
                </span>
                <span className="login-map-truck">
                  <Truck size={17} />
                </span>
                <span className="login-map-caption">
                  <Navigation size={12} />
                  {t(" Route at a glance")}
                </span>
              </div>
              <div className="login-route-summary">
                <span className="login-route-summary-icon">
                  <PackageCheck size={19} />
                </span>
                <span className="login-route-copy">
                  <strong>{t("One connected journey")}</strong>
                  <small>
                    {t("Dispatch · Live tracking · Customer invoice")}
                  </small>
                </span>
                <CircleCheck className="login-route-check" size={19} />
              </div>
            </div>
            <div className="login-trust">
              <span>
                <ShieldCheck size={15} />
                {t("Role-based access")}
              </span>
              <span>
                <Building2 size={15} />
                {t("Separate company workspaces")}
              </span>
            </div>
          </div>
        </section>
        <section className="login-access" aria-labelledby="login-access-title">
          <div className="login-card">
            <span className="login-access-icon">
              <LockKeyhole size={22} />
            </span>
            <div className="login-eyebrow">
              {choices.length ? t("YOUR COMPANIES") : t("WELCOME BACK")}
            </div>
            <h2 id="login-access-title">
              {choices.length
                ? t("Choose a workspace")
                : t("Sign in to KriyoPay")}
            </h2>
            <p className="login-card-description">
              {choices.length
                ? t("Select the company you want to work with.")
                : t(
                    "Access your trips, fleet, and financial work in one place.",
                  )}
            </p>
            {!choices.length ? (
              <>
                {sessionExpired && (
                  <div role="status" className="login-notice">
                    {t(
                      "Your session expired. Sign in to continue where you left off.",
                    )}
                  </div>
                )}
                <form onSubmit={submit} className="login-form">
                  <div>
                    <label htmlFor="login-email">{t("Work email")}</label>
                    <Input
                      id="login-email"
                      name="email"
                      type="email"
                      autoComplete="username"
                      required
                      placeholder="you@company.com"
                      className="login-input"
                      disabled={busy}
                    />
                  </div>
                  <div>
                    <div className="login-label-row">
                      <label htmlFor="login-password">{t("Password")}</label>
                      <Link href="/forgot-password">
                        {t("Forgot password?")}
                      </Link>
                    </div>
                    <div className="login-password">
                      <Input
                        id="login-password"
                        name="password"
                        type={showPassword ? "text" : "password"}
                        autoComplete="current-password"
                        required
                        placeholder={t("Enter your password")}
                        className="login-input"
                        disabled={busy}
                      />
                      <button
                        type="button"
                        onClick={() => setShowPassword((value) => !value)}
                        aria-label={
                          showPassword ? t("Hide password") : t("Show password")
                        }
                        aria-pressed={showPassword}
                        disabled={busy}
                      >
                        {showPassword ? (
                          <EyeOff size={18} />
                        ) : (
                          <Eye size={18} />
                        )}
                      </button>
                    </div>
                  </div>
                  {error && (
                    <div role="alert" className="login-error">
                      <ProviderMessage message={error} />
                    </div>
                  )}
                  <Button
                    type="submit"
                    disabled={busy}
                    className="login-submit"
                  >
                    {busy ? (
                      <>
                        <LoaderCircle size={17} className="animate-spin" />
                        {t("Signing in…")}
                      </>
                    ) : (
                      <>
                        {t("Sign in to your workspace")}
                        <ArrowRight size={17} />
                      </>
                    )}
                  </Button>
                </form>
                <div className="login-account-note">
                  <ShieldCheck size={18} />
                  <p>
                    <strong>{t("Your work stays with your company.")}</strong>
                    <span>
                      {t(
                        "Company access and available actions follow your assigned role.",
                      )}
                    </span>
                  </p>
                </div>
                <p className="login-invite-note">
                  {t(
                    "New to your team? Ask your company administrator for an invitation.",
                  )}
                </p>
              </>
            ) : (
              <div className="login-workspaces">
                {choices.map((workspace) => (
                  <button
                    type="button"
                    key={workspace.workspace_key}
                    onClick={() => enterWorkspace(workspace)}
                  >
                    <span className="login-workspace-icon">
                      <Building2 size={20} />
                    </span>
                    <span>
                      <strong>{workspace.tenant}</strong>
                      <small>{workspace.role.replaceAll("_", " ")}</small>
                    </span>
                    <ArrowRight size={17} />
                  </button>
                ))}
              </div>
            )}
          </div>
          <p className="login-access-caption">
            <LockKeyhole size={12} />
            {t("Access follows your company role and permissions.")}
          </p>
        </section>
      </div>
      <footer className="login-footer">
        <span>
          © {new Date().getFullYear()} <ProductName />
        </span>
        <a
          href={`mailto:${brand.support_email}`}
          className="underline underline-offset-4"
        >
          {t("Contact KriyoPay support")}
        </a>
      </footer>
    </main>
  );
}
