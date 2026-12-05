"use client";

import {
  useContext,
  useEffect,
  useState,
  type FormEvent,
  type ReactNode,
} from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useLanguage } from "@/components/language-provider";
import { WorkspaceAccessContext } from "@/components/workspace-access-context";
import { apiFetch } from "@/lib/api";
import { apiError } from "@/lib/finance";

export const leadStages = {
  NEW: "New",
  QUALIFIED: "Qualified",
  PROPOSAL: "Proposal",
  WON: "Won",
  LOST: "Lost",
} as const;

export const quoteStatuses = {
  DRAFT: "Draft",
  SENT: "Sent",
  ACCEPTED: "Accepted",
  DECLINED: "Declined",
  CANCELLED: "Cancelled",
  EXPIRED: "Expired",
} as const;

export type Lead = {
  id: string;
  branch_name: string;
  title: string;
  company_name: string;
  contact_name: string;
  email: string;
  phone: string;
  notes: string;
  stage: keyof typeof leadStages;
};
export type Quotation = {
  id: string;
  reference: string;
  lead: string;
  branch_name: string;
  company_name: string;
  title: string;
  valid_until: string;
  total: string;
  status: keyof typeof quoteStatuses;
  updated_at: string;
};
export type QuoteLine = {
  description: string;
  quantity: string;
  unit_price: string;
};
export type QuoteDetail = Quotation & {
  state: Exclude<Quotation["status"], "EXPIRED">;
  contact_name: string;
  email: string;
  terms: string;
  created_at: string;
  sent_at: string | null;
  decided_at: string | null;
  lines: (QuoteLine & { amount: string })[];
  transport_order?: { id: string; order_number: string; status: string } | null;
};
type Page<T> = {
  results: T[];
  count: number;
  previous: string | null;
  next: string | null;
  stage_counts?: Partial<Record<Lead["stage"], number>>;
};

function firstError(value: unknown, path: string[] = []): string | undefined {
  if (typeof value === "string")
    return path.length ? `${path.join(" · ")}: ${value}` : value;
  if (Array.isArray(value))
    return value.map((entry) => firstError(entry, path)).find(Boolean);
  if (value && typeof value === "object") {
    return Object.entries(value)
      .map(([key, entry]) =>
        firstError(entry, [...path, key.replaceAll("_", " ")]),
      )
      .find(Boolean);
  }
}

export async function commercialRequest<T>(
  path: string,
  init?: RequestInit,
): Promise<T> {
  const response = await apiFetch(`/commercial/${path}`, init);
  const body = await response.json().catch(() => null);
  if (response.ok && body != null) return body as T;
  throw new Error(
    apiError(
      body,
      firstError(body) || "Could not complete the request. Please retry.",
    ),
  );
}

export function useCommercialList<T>(endpoint: string, filters: string) {
  const [page, setPage] = useState(1);
  const [revision, setRevision] = useState(0);
  const [data, setData] = useState<Page<T> | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    setData(null);
    setError("");
    const params = new URLSearchParams(filters);
    params.set("page", String(page));
    commercialRequest<Page<T>>(`${endpoint}?${params}`, {
      signal: controller.signal,
    })
      .then((result) => {
        if (!controller.signal.aborted) setData(result);
      })
      .catch((failure: Error) => {
        if (!controller.signal.aborted) setError(failure.message);
      });
    return () => controller.abort();
  }, [endpoint, filters, page, revision]);

  useEffect(() => {
    function refresh() {
      setData(null);
      setPage(1);
      setRevision((current) => current + 1);
    }
    window.addEventListener("kriyopay:branch-change", refresh);
    return () => window.removeEventListener("kriyopay:branch-change", refresh);
  }, []);

  return {
    data,
    error,
    setPage,
    refresh: () => setRevision((current) => current + 1),
  };
}

export function useCommercialWriteAccess() {
  const access = useContext(WorkspaceAccessContext);
  return ["OWNER", "FINANCE", "FLEET"].includes(access?.role ?? "");
}

export function useCloseOnBranchChange(close: () => void) {
  useEffect(() => {
    window.addEventListener("kriyopay:branch-change", close);
    return () => window.removeEventListener("kriyopay:branch-change", close);
  }, [close]);
}

export function CommercialPage({
  title,
  description,
  actions,
  children,
}: {
  title: string;
  description: string;
  actions?: ReactNode;
  children: ReactNode;
}) {
  const { t } = useLanguage();
  return (
    <main className="mx-auto w-full min-w-0 max-w-6xl space-y-6 px-4 py-6 sm:px-6">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">{t(title)}</h1>
          <p className="mt-2 text-sm text-muted-foreground">{t(description)}</p>
        </div>
        <div className="flex flex-wrap gap-2">{actions}</div>
      </header>
      {children}
    </main>
  );
}

export function CommercialSearch({
  onSearch,
  children,
}: {
  onSearch: (value: string) => void;
  children?: ReactNode;
}) {
  const { t } = useLanguage();
  const [query, setQuery] = useState("");
  function submit(event: FormEvent) {
    event.preventDefault();
    onSearch(query.trim());
  }
  return (
    <form onSubmit={submit} className="flex flex-wrap items-center gap-2">
      <Input
        type="search"
        aria-label={t("Search records")}
        placeholder={t("Search records")}
        value={query}
        onChange={(event) => setQuery(event.target.value)}
        className="w-full sm:max-w-xs"
        maxLength={200}
      />
      <Button type="submit" variant="outline">
        {t("Search")}
      </Button>
      {children}
    </form>
  );
}

export function CommercialResults<T>({
  data,
  error,
  refresh,
  setPage,
  children,
}: ReturnType<typeof useCommercialList<T>> & {
  children: (items: T[]) => ReactNode;
}) {
  const { t } = useLanguage();
  if (error)
    return (
      <div role="alert" className="flex flex-wrap items-center gap-3 text-sm">
        <span>{t(error)}</span>
        <Button type="button" variant="outline" onClick={refresh}>
          {t("Retry")}
        </Button>
      </div>
    );
  if (!data)
    return (
      <p role="status" className="text-sm text-muted-foreground">
        {t("Loading records…")}
      </p>
    );
  if (!data.results.length)
    return (
      <p
        role="status"
        className="rounded-xl border bg-card p-6 text-sm text-muted-foreground"
      >
        {t("No matching records")}
      </p>
    );
  return (
    <>
      {children(data.results)}
      <div className="flex flex-wrap items-center justify-between gap-3 text-sm">
        <span>{t("{value1} records", { value1: String(data.count) })}</span>
        <div className="flex gap-2">
          <Button
            type="button"
            variant="outline"
            disabled={!data.previous}
            onClick={() => setPage((page) => page - 1)}
          >
            {t("Previous")}
          </Button>
          <Button
            type="button"
            variant="outline"
            disabled={!data.next}
            onClick={() => setPage((page) => page + 1)}
          >
            {t("Next")}
          </Button>
        </div>
      </div>
    </>
  );
}
