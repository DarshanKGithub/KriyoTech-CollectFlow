"use client";
import { useLanguage } from "@/components/language-provider";

import { useGridApiContext } from "@mui/x-data-grid";
import { EmptyState } from "@/components/empty-state";

export function GridNoRows() {
  const { t } = useLanguage();
  return (
    <EmptyState
      title={t("No records yet")}
      description={t("New records will appear here once they are created.")}
    />
  );
}
export function GridNoResults() {
  const api = useGridApiContext();
  return (
    <EmptyState
      kind="search"
      onAction={() =>
        api.current.setFilterModel({ items: [], quickFilterValues: [] })
      }
    />
  );
}
