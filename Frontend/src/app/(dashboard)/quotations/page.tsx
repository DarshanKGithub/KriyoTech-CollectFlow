"use client";

import { Suspense, useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Download, Plus } from "lucide-react";
import { useLanguage } from "@/components/language-provider";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { apiFetch } from "@/lib/api";
import { financialDate, formatMoney } from "@/lib/finance";
import { QuoteEditor } from "@/features/commercial/quote-editor";
import {
  CommercialPage,
  CommercialResults,
  CommercialSearch,
  commercialRequest,
  quoteStatuses,
  useCloseOnBranchChange,
  useCommercialList,
  useCommercialWriteAccess,
  type Quotation,
  type QuoteDetail,
} from "@/features/commercial/workspace";

const transitions = {
  DRAFT: [
    ["SENT", "Mark as sent"],
    ["CANCELLED", "Cancel quotation"],
  ],
  SENT: [
    ["ACCEPTED", "Record acceptance"],
    ["DECLINED", "Record decline"],
    ["CANCELLED", "Cancel quotation"],
  ],
  EXPIRED: [["CANCELLED", "Cancel quotation"]],
} satisfies Partial<Record<Quotation["status"], string[][]>>;

function Quotations() {
  const { t } = useLanguage();
  const params = useSearchParams();
  const leadId = params.get("lead") ?? "";
  const startNew = params.get("new") === "1";
  const canWrite = useCommercialWriteAccess();
  const [search, setSearch] = useState("");
  const requestedStatus = params.get("status") ?? "";
  const [status, setStatus] = useState(requestedStatus);
  const [modal, setModal] = useState<"new" | "edit" | "detail" | null>(null);
  const [selectedId, setSelectedId] = useState("");
  const [quote, setQuote] = useState<QuoteDetail | null>(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [pendingStatus, setPendingStatus] = useState<string | null>(null);
  const list = useCommercialList<Quotation>(
    "quotations",
    new URLSearchParams({ search, status, lead: leadId }).toString(),
  );

  const close = useCallback(() => {
    setModal(null);
    setSelectedId("");
    setQuote(null);
    setPendingStatus(null);
    setError("");
  }, []);
  useCloseOnBranchChange(close);
  useEffect(() => {
    setStatus(requestedStatus);
    list.setPage(1);
  }, [requestedStatus, list.setPage]);
  useEffect(() => {
    if (canWrite && startNew) setModal("new");
    if (!startNew) close();
    list.setPage(1);
  }, [startNew, canWrite, leadId, close, list.setPage]);

  useEffect(() => {
    if (!selectedId) return;
    const controller = new AbortController();
    commercialRequest<QuoteDetail>(`quotations/${selectedId}`, {
      signal: controller.signal,
    })
      .then((item) => {
        if (!controller.signal.aborted) setQuote(item);
      })
      .catch((failure: Error) => {
        if (!controller.signal.aborted) setError(failure.message);
      });
    return () => controller.abort();
  }, [selectedId]);

  function open(quotation: Quotation) {
    setError("");
    setNotice("");
    setQuote(null);
    setSelectedId(quotation.id);
    setModal("detail");
  }

  function saved(item: QuoteDetail) {
    setSelectedId("");
    setQuote(item);
    setModal("detail");
    setNotice("Quotation draft saved.");
    list.refresh();
  }

  async function changeStatus() {
    if (!quote || !pendingStatus || busy) return;
    setBusy(true);
    setError("");
    try {
      const changed = await commercialRequest<QuoteDetail>(
        `quotations/${quote.id}/status`,
        {
          method: "POST",
          body: JSON.stringify({ status: pendingStatus }),
        },
      );
      setQuote(changed);
      setPendingStatus(null);
      setNotice("Quotation status updated.");
      list.refresh();
    } catch (failure) {
      setError(
        failure instanceof Error
          ? failure.message
          : "Could not update the quotation.",
      );
    } finally {
      setBusy(false);
    }
  }

  async function download() {
    if (!quote || busy) return;
    setBusy(true);
    setError("");
    try {
      const response = await apiFetch(`/commercial/quotations/${quote.id}/pdf`);
      if (!response.ok)
        throw new Error("Could not download the quotation PDF.");
      const url = URL.createObjectURL(await response.blob());
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = `${quote.reference}.pdf`;
      anchor.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (failure) {
      setError(
        failure instanceof Error
          ? failure.message
          : "Could not download the quotation PDF.",
      );
    } finally {
      setBusy(false);
    }
  }

  const actions = quote
    ? (transitions[quote.status as keyof typeof transitions] ?? [])
    : [];
  return (
    <CommercialPage
      title="Quotations"
      description="Create draft quotations, share the PDF, and record customer decisions."
      actions={
        <>
          <Button variant="outline" asChild>
            <Link href="/crm">{t("CRM sales pipeline")}</Link>
          </Button>
          {canWrite && (
            <Button
              onClick={() => {
                setError("");
                setNotice("");
                setModal("new");
              }}
            >
              <Plus size={16} />
              {t("New quotation")}
            </Button>
          )}
        </>
      }
    >
      <CommercialSearch
        onSearch={(value) => {
          setSearch(value);
          list.setPage(1);
        }}
      >
        <select
          aria-label={t("Quotation status")}
          value={status}
          onChange={(event) => {
            setStatus(event.target.value);
            list.setPage(1);
          }}
          className="h-10 rounded-md border border-input bg-background px-3 text-sm"
        >
          <option value="">{t("All statuses")}</option>
          {Object.entries(quoteStatuses).map(([value, label]) => (
            <option key={value} value={value}>
              {t(label)}
            </option>
          ))}
        </select>
        {leadId && (
          <Button variant="outline" asChild>
            <Link href="/quotations">{t("Show all quotations")}</Link>
          </Button>
        )}
      </CommercialSearch>
      {notice && (
        <p role="status" className="text-sm text-forest">
          {t(notice)}
        </p>
      )}
      <CommercialResults {...list}>
        {(items) => (
          <div className="divide-y overflow-hidden rounded-xl border bg-card">
            {items.map((item) => (
              <article
                key={item.id}
                className="grid min-w-0 gap-3 p-4 sm:grid-cols-[minmax(0,1fr)_auto_auto] sm:items-center"
              >
                <div className="min-w-0 break-words">
                  <h2 className="font-semibold">{item.title}</h2>
                  <p className="text-sm text-muted-foreground">
                    {item.company_name} · {item.branch_name}
                  </p>
                  <p className="mt-1 break-all text-xs text-muted-foreground">
                    {item.reference}
                  </p>
                </div>
                <div className="flex min-w-0 flex-wrap items-center gap-2 sm:justify-end">
                  <Badge variant="secondary">
                    {t(quoteStatuses[item.status])}
                  </Badge>
                  <strong className="break-all text-sm tabular-nums">
                    {formatMoney(item.total)}
                  </strong>
                </div>
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  onClick={() => open(item)}
                  aria-label={`${t("View quotation")} ${item.title}`}
                >
                  {t("View quotation")}
                </Button>
              </article>
            ))}
          </div>
        )}
      </CommercialResults>
      <Dialog
        open={modal !== null}
        onOpenChange={(open) => {
          if (!open && !busy) close();
        }}
      >
        <DialogContent className="max-h-[90dvh] overflow-y-auto sm:max-w-3xl">
          <DialogHeader>
            <DialogTitle>
              {modal === "new"
                ? t("New quotation")
                : modal === "edit"
                  ? t("Edit draft quotation")
                  : (quote?.title ?? t("Quotation details"))}
            </DialogTitle>
            <DialogDescription className="break-all">
              {quote && modal !== "new"
                ? quote.reference
                : t("Prepare a quotation for a lead and save it as a draft.")}
            </DialogDescription>
          </DialogHeader>
          {(modal === "new" || (modal === "edit" && quote)) && (
            <QuoteEditor
              key={modal === "new" ? "new" : quote?.id}
              quotation={modal === "edit" ? (quote ?? undefined) : undefined}
              initialLeadId={leadId}
              onCancel={modal === "edit" ? () => setModal("detail") : close}
              onSave={saved}
              onBusy={setBusy}
            />
          )}
          {modal === "detail" && (
            <>
              {error && (
                <p role="alert" className="text-sm text-destructive">
                  {t(error)}
                </p>
              )}
              {quote ? (
                <>
                  <div className="flex flex-wrap items-center gap-3">
                    <Badge variant="secondary">
                      {t(quoteStatuses[quote.status])}
                    </Badge>
                    <strong className="text-xl tabular-nums">
                      {formatMoney(quote.total)}
                    </strong>
                  </div>
                  <dl className="grid gap-2 text-sm sm:grid-cols-2">
                    <div>
                      <dt className="text-muted-foreground">{t("Company")}</dt>
                      <dd>{quote.company_name}</dd>
                    </div>
                    <div>
                      <dt className="text-muted-foreground">
                        {t("Valid until")}
                      </dt>
                      <dd>{financialDate(quote.valid_until)}</dd>
                    </div>
                    {quote.sent_at && (
                      <div>
                        <dt className="text-muted-foreground">
                          {t("Marked as sent")}
                        </dt>
                        <dd>{financialDate(quote.sent_at, true)}</dd>
                      </div>
                    )}
                    {quote.decided_at && (
                      <div>
                        <dt className="text-muted-foreground">
                          {t("Decision recorded")}
                        </dt>
                        <dd>{financialDate(quote.decided_at, true)}</dd>
                      </div>
                    )}
                  </dl>
                  <div
                    className="overflow-x-auto rounded-lg border"
                    role="region"
                    tabIndex={0}
                    aria-label={t("Quotation line items")}
                  >
                    <table className="w-full text-sm">
                      <thead className="bg-muted">
                        <tr>
                          {[
                            "Description",
                            "Quantity",
                            "Unit price",
                            "Amount",
                          ].map((label, index) => (
                            <th
                              key={label}
                              scope="col"
                              className={`whitespace-nowrap p-2 ${index ? "text-right" : "text-left"}`}
                            >
                              {t(label)}
                            </th>
                          ))}
                        </tr>
                      </thead>
                      <tbody>
                        {quote.lines.map((line, index) => (
                          <tr key={index} className="border-t">
                            <td className="min-w-28 break-words p-2">
                              {line.description}
                            </td>
                            <td className="p-2 text-right">{line.quantity}</td>
                            <td className="whitespace-nowrap p-2 text-right">
                              {formatMoney(line.unit_price)}
                            </td>
                            <td className="whitespace-nowrap p-2 text-right">
                              {formatMoney(line.amount)}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                  {quote.terms && (
                    <p className="whitespace-pre-wrap break-words text-sm">
                      {quote.terms}
                    </p>
                  )}
                  {pendingStatus ? (
                    <div className="space-y-3 rounded-lg border bg-muted p-3">
                      <p className="text-sm">
                        {t(
                          pendingStatus === "SENT"
                            ? "Use this after sharing the quotation with the customer. This action records the sent status."
                            : pendingStatus === "ACCEPTED"
                              ? "Record the customer’s acceptance and move the linked lead to Won?"
                              : "Confirm this change to the quotation status?",
                        )}
                      </p>
                      <div className="flex gap-2">
                        <Button
                          variant="outline"
                          disabled={busy}
                          onClick={() => {
                            setPendingStatus(null);
                            setError("");
                          }}
                        >
                          {t("Back")}
                        </Button>
                        <Button
                          disabled={busy}
                          onClick={() => void changeStatus()}
                        >
                          {t("Confirm status change")}
                        </Button>
                      </div>
                    </div>
                  ) : (
                    <div className="flex flex-wrap gap-2">
                      <Button
                        variant="outline"
                        disabled={busy}
                        onClick={() => void download()}
                      >
                        <Download size={16} />
                        {t("Download PDF")}
                      </Button>
                      {quote.transport_order ? (
                        <Button asChild>
                          <Link
                            href={`/fleet/orders?order=${quote.transport_order.id}`}
                          >
                            {t("Track transport order")}
                          </Link>
                        </Button>
                      ) : (
                        canWrite &&
                        quote.status === "ACCEPTED" && (
                          <Button asChild>
                            <Link href={`/fleet/orders?quotation=${quote.id}`}>
                              {t("Create transport order")}
                            </Link>
                          </Button>
                        )
                      )}
                      {canWrite && quote.state === "DRAFT" && (
                        <Button
                          variant="outline"
                          onClick={() => {
                            setError("");
                            setModal("edit");
                          }}
                        >
                          {t("Edit draft")}
                        </Button>
                      )}
                      {canWrite &&
                        actions.map(([value, label]) => (
                          <Button
                            key={value}
                            variant="outline"
                            disabled={busy}
                            onClick={() => {
                              setError("");
                              setPendingStatus(value);
                            }}
                          >
                            {t(label)}
                          </Button>
                        ))}
                    </div>
                  )}
                </>
              ) : (
                !error && (
                  <p role="status" className="text-sm text-muted-foreground">
                    {t("Loading quotation…")}
                  </p>
                )
              )}
            </>
          )}
        </DialogContent>
      </Dialog>
    </CommercialPage>
  );
}

export default function QuotationsPage() {
  return (
    <Suspense
      fallback={
        <p role="status" className="p-6">
          Loading quotations…
        </p>
      }
    >
      <Quotations />
    </Suspense>
  );
}
