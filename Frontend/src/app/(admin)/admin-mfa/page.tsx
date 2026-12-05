"use client";
import { ProviderMessage } from "@/components/provider-message";
import { useLanguage } from "@/components/language-provider";
import { partnerHeaders } from "@/lib/partner";
import { ProductName } from "@/components/partner-brand";
import { authStorage, authSessionStorage } from "@/lib/partner";

import { FormEvent, useEffect, useState } from "react";
import { API_URL } from "@/lib/api";
import { ShieldCheck, KeyRound } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

type Pending = { mode: "setup" | "verify"; pendingToken: string; role: string };

export default function AdminMfaPage() {
  const { t } = useLanguage();
  const [pending, setPending] = useState<Pending | null>(null);
  const [secret, setSecret] = useState("");
  const [uri, setUri] = useState("");
  const [qrImage, setQrImage] = useState("");
  const [code, setCode] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  useEffect(() => {
    let active = true;
    try {
      const value = authSessionStorage.getItem("kriyopay_admin_mfa");
      if (!value) {
        window.location.assign("/login");
        return;
      }
      const parsed = JSON.parse(value) as Pending;
      setPending(parsed);
      if (parsed.mode === "setup") {
        void fetch(`${API_URL}/admin/auth/mfa/setup`, {
          method: "POST",
          headers: { "Content-Type": "application/json", ...partnerHeaders() },
          body: JSON.stringify({ mfa_pending_token: parsed.pendingToken }),
        })
          .then(async (response) => {
            const data = await response.json().catch(() => ({}));
            if (!response.ok)
              throw new Error(data.detail || "Could not start MFA setup.");
            const nextUri = data.uri || "";
            if (active) {
              setSecret(data.secret || "");
              setUri(nextUri);
            }
            if (nextUri) {
              const qr = await import("qrcode");
              const qrModule = qr as unknown as {
                default?: {
                  toDataURL: (
                    text: string,
                    options?: object,
                  ) => Promise<string>;
                };
                toDataURL?: (text: string, options?: object) => Promise<string>;
              };
              const encode = qrModule.default?.toDataURL ?? qrModule.toDataURL;
              if (!encode)
                throw new Error(
                  "QR generation is unavailable in this browser. Use the manual setup key below.",
                );
              const image = await encode(nextUri, {
                errorCorrectionLevel: "H",
                margin: 4,
                scale: 4,
                color: { dark: "#1F3D2B", light: "#ffffff" },
              });
              if (active) setQrImage(image);
            }
          })
          .catch((e) => {
            if (active)
              setError(
                e instanceof Error
                  ? e.message
                  : "Could not generate the authenticator QR code. Use the manual setup key below.",
              );
          })
          .finally(() => {
            if (active) setLoading(false);
          });
      } else {
        setLoading(false);
      }
    } catch {
      setError(
        "The sign-in verification session is invalid. Please sign in again.",
      );
      setLoading(false);
    }
    return () => {
      active = false;
    };
  }, []);
  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!pending) return;
    setBusy(true);
    setError("");
    try {
      const setup = pending.mode === "setup";
      const response = await fetch(
        `${API_URL}/admin/auth/mfa/${setup ? "enable" : "verify"}`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json", ...partnerHeaders() },
          body: JSON.stringify({
            code,
            mfa_pending_token: pending.pendingToken,
          }),
        },
      );
      const data = await response.json().catch(() => ({}));
      if (!response.ok)
        throw new Error(
          data.detail ||
            data.error ||
            "The verification code was not accepted.",
        );
      if (!data.access || !data.refresh)
        throw new Error(
          "MFA verification completed without a session. Please sign in again.",
        );
      authStorage.setItem("kriyopay_access", data.access);
      authStorage.setItem("kriyopay_refresh", data.refresh);
      authStorage.removeItem("kriyopay_workspace");
      authSessionStorage.removeItem("kriyopay_admin_mfa");
      window.location.assign("/admin-console");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not verify your code.");
    } finally {
      setBusy(false);
    }
  }
  return (
    <main className="grid min-h-screen place-items-center bg-[#101A17] px-4 py-10 text-white">
      <section className="w-full max-w-md rounded-2xl border border-emerald-900 bg-[#18251F] p-7 shadow-2xl">
        <span className="grid size-11 place-items-center rounded-xl bg-emerald-900/50 text-emerald-300">
          <ShieldCheck size={22} />
        </span>
        <p className="mt-5 text-[10px] font-bold uppercase tracking-[.18em] text-emerald-300">
          <ProductName />
          {t(" administration")}
        </p>
        <h1 className="mt-2 text-2xl font-semibold">
          {pending?.mode === "setup"
            ? t("Set up two-factor access")
            : t("Verify your sign-in")}
        </h1>
        <p className="mt-2 text-sm leading-6 text-emerald-50/70">
          {pending?.mode === "setup"
            ? t(
                "Super Admin accounts require an authenticator code. Add this account to an authenticator app, then enter its six-digit code.",
              )
            : t(
                "Enter the current six-digit code from your authenticator app to continue.",
              )}
        </p>
        {loading ? (
          <p className="mt-6 text-sm text-emerald-100/70">
            {t("Preparing secure verification…")}
          </p>
        ) : pending?.mode === "setup" && secret ? (
          <div className="mt-5 rounded-xl border border-emerald-800 bg-[#101A17] p-4">
            <p className="text-xs font-semibold">
              {t("Scan with your authenticator app")}
            </p>
            <div className="mx-auto mt-3 grid min-h-[276px] w-full place-items-center rounded-xl bg-white p-2">
              {qrImage ? (
                <img
                  src={qrImage}
                  alt={t("Scan this QR code with your authenticator app")}
                  className="block h-auto max-w-full [image-rendering:pixelated]"
                />
              ) : (
                <span className="px-3 text-center text-xs text-slate-500">
                  {t("QR code unavailable. Use the manual setup key below.")}
                </span>
              )}
            </div>
            <p className="mt-3 text-center text-xs leading-5 text-emerald-50/60">
              {t(
                "Open Google Authenticator, Microsoft Authenticator, or another TOTP app and scan this code. If scanning is unavailable, enter the setup key manually.",
              )}
            </p>
            <details className="mt-3">
              <summary className="cursor-pointer text-xs text-emerald-300">
                {t("Show manual setup key")}
              </summary>
              <code className="mt-2 block break-all rounded-lg bg-black/20 p-3 text-sm tracking-widest text-emerald-200">
                {secret}
              </code>
              <p className="mt-2 text-xs text-emerald-50/60">
                {t("Account: ")}
                {pending?.role?.replaceAll("_", " ")}
              </p>
            </details>
            <details className="mt-3">
              <summary className="cursor-pointer text-xs text-emerald-300">
                {t("Show authenticator URI")}
              </summary>
              <code className="mt-2 block break-all text-[10px] text-emerald-50/60">
                {uri}
              </code>
            </details>
          </div>
        ) : null}
        <form className="mt-5 space-y-4" onSubmit={submit}>
          <label className="block text-xs font-semibold">
            {t("Six-digit code")}
            <Input
              value={code}
              onChange={(event) =>
                setCode(event.target.value.replace(/\D/g, "").slice(0, 6))
              }
              inputMode="numeric"
              autoComplete="one-time-code"
              pattern="[0-9]{6}"
              required
              className="mt-1.5 h-11 border-emerald-900 bg-[#101A17] text-center text-lg tracking-[.35em] text-white"
            />
          </label>
          {error && (
            <p
              role="alert"
              className="rounded-lg border border-rose-900 bg-rose-950/40 p-3 text-sm text-rose-200"
            >
              <ProviderMessage message={error} />
            </p>
          )}
          <Button
            type="submit"
            disabled={
              busy ||
              loading ||
              code.length !== 6 ||
              Boolean(pending?.mode === "setup" && !secret)
            }
            className="h-11 w-full bg-emerald-300 font-semibold text-[#101A17] hover:bg-emerald-200"
          >
            {busy
              ? t("Verifying…")
              : pending?.mode === "setup"
                ? t("Enable two-factor access")
                : t("Verify and continue")}
          </Button>
        </form>
        <p className="mt-4 flex items-center justify-center gap-2 text-[11px] text-emerald-50/50">
          <KeyRound size={13} />
          {t("Your verification code is never stored.")}
        </p>
        <button
          className="mt-4 w-full text-xs text-emerald-300 underline"
          onClick={() => {
            authSessionStorage.removeItem("kriyopay_admin_mfa");
            window.location.assign("/login");
          }}
        >
          {t("Return to sign in")}
        </button>
      </section>
    </main>
  );
}
