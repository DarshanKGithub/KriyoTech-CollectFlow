"use client";

import { useEffect, useId, useState } from "react";
import { useLanguage } from "@/components/language-provider";
import { providerMessageFallback } from "@/lib/provider-message-fallback";
import {
  translateProviderMessage,
  type ProviderLanguage,
} from "@/lib/provider-translation";

export function ProviderMessage({ message = "" }: { message?: string | null }) {
  const { language, t } = useLanguage();
  const source = message ?? "";
  const known = t(source);
  if (language === "en" || !source.trim()) return <>{known}</>;
  const fallback = providerMessageFallback(language, source);
  if (known !== source && !fallback.hasRawDiagnostic) return <>{known}</>;

  return (
    <LocalizedProviderMessage
      key={JSON.stringify([language, source])}
      language={language}
      source={source}
      fallback={fallback}
    />
  );
}

function LocalizedProviderMessage({
  language,
  source,
  fallback,
}: {
  language: ProviderLanguage;
  source: string;
  fallback: ReturnType<typeof providerMessageFallback>;
}) {
  const [translation, setTranslation] = useState<string | null>();
  const [originalVisible, setOriginalVisible] = useState(false);
  const originalId = useId();

  useEffect(() => {
    let active = true;
    void translateProviderMessage(language, source).then(
      (text) => {
        if (active) setTranslation(text || null);
      },
      () => {
        if (active) setTranslation(null);
      },
    );
    return () => {
      active = false;
    };
  }, [language, source]);

  if (translation === undefined)
    return <span lang={language}>{fallback.translating}</span>;
  if (translation) return <span lang={language}>{translation}</span>;

  return (
    <span lang={language}>
      {fallback.text}{" "}
      <button
        type="button"
        className="text-inherit underline underline-offset-2"
        aria-expanded={originalVisible}
        aria-controls={originalId}
        onClick={() => setOriginalVisible((visible) => !visible)}
      >
        {originalVisible ? fallback.hideOriginal : fallback.showOriginal}
      </button>
      <span
        id={originalId}
        hidden={!originalVisible}
        className="block whitespace-pre-wrap break-words"
        lang=""
      >
        {originalVisible ? source : null}
      </span>
    </span>
  );
}
