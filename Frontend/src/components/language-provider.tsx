"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import hindi from "@/lib/locales/hi.json";
import marathi from "@/lib/locales/mr.json";
import { translateServerMessage } from "@/lib/server-messages";

export const languages = { en: "English", hi: "हिन्दी", mr: "मराठी" } as const;
type Language = keyof typeof languages;
type MessageValues = Record<string, string | number>;
type Translate = (message: string, values?: MessageValues) => string;

const preferenceKey = "kriyopay_language";
const locales = { en: "en-IN", hi: "hi-IN", mr: "mr-IN" } as const;
const catalogs: Record<Exclude<Language, "en">, Record<string, string>> = {
  hi: hindi,
  mr: marathi,
};

function readLanguage(value: string | null): Language {
  return value === "hi" || value === "mr" ? value : "en";
}

function translate(
  language: Language,
  message: string,
  values?: MessageValues,
): string {
  const key = message.trim().replace(/\s+/g, " ");
  const catalog = language === "en" ? undefined : catalogs[language];
  const translation =
    language === "en"
      ? undefined
      : catalog && Object.hasOwn(catalog, key)
        ? catalog[key]
        : translateServerMessage(language, key);
  const text = translation
    ? message.replace(/\S[\s\S]*\S|\S/u, () => translation)
    : message;
  return values
    ? text.replace(/\{(\w+)\}/g, (token, name: string) =>
        Object.hasOwn(values, name) ? String(values[name]) : token,
      )
    : text;
}

const LanguageContext = createContext({
  language: "en" as Language,
  locale: locales.en as (typeof locales)[Language],
  setLanguage: (_language: Language) => {},
  t: ((message, values) => translate("en", message, values)) as Translate,
});

export function LanguageProvider({ children }: { children: ReactNode }) {
  const [language, setCurrentLanguage] = useState<Language>("en");

  useEffect(() => {
    if (process.env.NODE_ENV !== "production" || !navigator.serviceWorker)
      return;
    // next-pwa generates the worker, but its registration entry is for the Pages Router.
    void navigator.serviceWorker.register("/sw.js").catch(() => {});
  }, []);

  useEffect(() => {
    try {
      setCurrentLanguage(readLanguage(localStorage.getItem(preferenceKey)));
    } catch {
      // The language picker still works when browser storage is unavailable.
    }
    const syncLanguage = (event: StorageEvent) => {
      if (event.key === preferenceKey)
        setCurrentLanguage(readLanguage(event.newValue));
    };
    window.addEventListener("storage", syncLanguage);
    return () => window.removeEventListener("storage", syncLanguage);
  }, []);

  useEffect(() => {
    document.documentElement.lang = language;
  }, [language]);

  const setLanguage = useCallback((nextLanguage: Language) => {
    setCurrentLanguage(nextLanguage);
    try {
      localStorage.setItem(preferenceKey, nextLanguage);
    } catch {
      // The selected language remains active for the current visit.
    }
  }, []);
  const value = useMemo(
    () => ({
      language,
      locale: locales[language],
      setLanguage,
      t: (message: string, values?: MessageValues) =>
        translate(language, message, values),
    }),
    [language, setLanguage],
  );

  return (
    <LanguageContext.Provider value={value}>
      {children}
    </LanguageContext.Provider>
  );
}

export function useLanguage() {
  return useContext(LanguageContext);
}

export function translateLabel<T>(
  value: T,
  t: Translate,
): T extends string ? string : T;
export function translateLabel(value: unknown, t: Translate): unknown {
  return typeof value === "string" ? t(value) : value;
}

export function translateStatus(status: string, t: Translate): string {
  const display = status.replaceAll("_", " ");
  const sentenceCase =
    display.charAt(0).toUpperCase() + display.slice(1).toLowerCase();
  const translated = t(sentenceCase);
  return translated === sentenceCase ? display : translated;
}

export function LocalizedText({
  message,
  values,
}: {
  message: string;
  values?: MessageValues;
}) {
  return useLanguage().t(message, values);
}
