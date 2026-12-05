"use client";

import { EmptyState } from "@/components/empty-state";
import { useLanguage } from "@/components/language-provider";

export default function PageError({ reset }: { reset: () => void }) {
  const { t } = useLanguage();
  return (
    <EmptyState
      kind="error"
      title={t("Something went wrong")}
      description={t("The page could not load. Try again.")}
      onAction={reset}
      actionLabel={t("Try again")}
    />
  );
}
