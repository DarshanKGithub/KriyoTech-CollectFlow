"use client";

import { useEffect, useState, type FormEvent } from "react";
import { Plus, Trash2 } from "lucide-react";
import { useLanguage } from "@/components/language-provider";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  commercialRequest,
  useCommercialList,
  type Lead,
  type QuoteDetail,
  type QuoteLine,
} from "./workspace";

type EditableLine = QuoteLine & { key: string };
const nextLine = (): EditableLine => ({
  key: crypto.randomUUID(),
  description: "",
  quantity: "1",
  unit_price: "",
});

export function QuoteEditor({
  quotation,
  initialLeadId,
  onSave,
  onCancel,
  onBusy,
}: {
  quotation?: QuoteDetail;
  initialLeadId?: string;
  onSave: (quotation: QuoteDetail) => void;
  onCancel: () => void;
  onBusy: (value: boolean) => void;
}) {
  const { t } = useLanguage();
  const [lead, setLead] = useState<Lead | null>(null);
  const [lookup, setLookup] = useState("");
  const [search, setSearch] = useState("");
  const [leadError, setLeadError] = useState("");
  const [lines, setLines] = useState<EditableLine[]>(
    () =>
      quotation?.lines.map((line) => ({
        ...line,
        key: crypto.randomUUID(),
      })) ?? [nextLine()],
  );
  const [requestId] = useState(() => crypto.randomUUID());
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const leads = useCommercialList<Lead>(
    "leads",
    new URLSearchParams({ search }).toString(),
  );

  useEffect(() => {
    if (!initialLeadId || quotation) return;
    const controller = new AbortController();
    commercialRequest<Lead>(`leads/${encodeURIComponent(initialLeadId)}`, {
      signal: controller.signal,
    })
      .then((item) => {
        if (!controller.signal.aborted) setLead(item);
      })
      .catch((failure: Error) => {
        if (!controller.signal.aborted) setLeadError(failure.message);
      });
    return () => controller.abort();
  }, [initialLeadId, quotation]);

  function updateLine(key: string, field: keyof QuoteLine, value: string) {
    setLines((current) =>
      current.map((line) =>
        line.key === key ? { ...line, [field]: value } : line,
      ),
    );
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy || (!quotation && (!lead || lead.stage === "LOST"))) return;
    const terms = Object.fromEntries(new FormData(event.currentTarget));
    const payload = {
      ...terms,
      lines: lines.map(({ description, quantity, unit_price }) => ({
        description,
        quantity,
        unit_price,
      })),
      ...(!quotation && { lead: lead?.id, request_id: requestId }),
    };
    setBusy(true);
    onBusy(true);
    setError("");
    try {
      const saved = await commercialRequest<QuoteDetail>(
        quotation ? `quotations/${quotation.id}` : "quotations",
        {
          method: quotation ? "PATCH" : "POST",
          body: JSON.stringify(payload),
        },
      );
      onSave(saved);
    } catch (failure) {
      setError(
        failure instanceof Error
          ? failure.message
          : "Could not save the quotation.",
      );
    } finally {
      setBusy(false);
      onBusy(false);
    }
  }

  return (
    <>
      {!quotation && (
        <section
          className="space-y-2 rounded-lg border p-3"
          aria-label={t("Quotation lead")}
        >
          {lead ? (
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <p className="font-semibold">{lead.company_name}</p>
                <p className="text-sm text-muted-foreground">
                  {lead.title} · {lead.branch_name}
                </p>
              </div>
              <Button
                type="button"
                size="sm"
                variant="outline"
                disabled={busy}
                onClick={() => setLead(null)}
              >
                {t("Change lead")}
              </Button>
            </div>
          ) : (
            <>
              <form
                className="flex flex-wrap gap-2"
                onSubmit={(event) => {
                  event.preventDefault();
                  setSearch(lookup.trim());
                  leads.setPage(1);
                }}
              >
                <Input
                  aria-label={t("Find a lead")}
                  placeholder={t("Find a lead")}
                  value={lookup}
                  onChange={(event) => setLookup(event.target.value)}
                  className="w-full sm:max-w-xs"
                  maxLength={200}
                />
                <Button type="submit" size="sm" variant="outline">
                  {t("Find lead")}
                </Button>
              </form>
              {(leadError || leads.error) && (
                <p role="alert" className="text-sm text-destructive">
                  {t(leadError || leads.error)}
                </p>
              )}
              {leads.data ? (
                <>
                  {leads.data.results
                    .filter((item) => item.stage !== "LOST")
                    .map((item) => (
                      <button
                        key={item.id}
                        type="button"
                        onClick={() => setLead(item)}
                        className="block w-full rounded-md px-2 py-2 text-left text-sm hover:bg-muted"
                      >
                        <strong>{item.company_name}</strong> · {item.title}
                      </button>
                    ))}
                  {!leads.data.results.some(
                    (item) => item.stage !== "LOST",
                  ) && (
                    <p className="text-sm text-muted-foreground">
                      {t(
                        "No eligible leads on this page. Create a lead in CRM or try a different search.",
                      )}
                    </p>
                  )}
                  <div className="flex gap-2">
                    {leads.data.previous && (
                      <Button
                        type="button"
                        size="sm"
                        variant="outline"
                        onClick={() => leads.setPage((page) => page - 1)}
                      >
                        {t("Previous leads")}
                      </Button>
                    )}
                    {leads.data.next && (
                      <Button
                        type="button"
                        size="sm"
                        variant="outline"
                        onClick={() => leads.setPage((page) => page + 1)}
                      >
                        {t("More leads")}
                      </Button>
                    )}
                  </div>
                </>
              ) : (
                !leads.error && (
                  <p className="text-sm text-muted-foreground">
                    {t("Loading leads…")}
                  </p>
                )
              )}
            </>
          )}
          {lead?.stage === "LOST" && (
            <p role="alert" className="text-sm text-destructive">
              {t("Reopen this lead before creating a quotation.")}
            </p>
          )}
        </section>
      )}
      <form onSubmit={save} className="space-y-4">
        <fieldset disabled={busy} className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-2">
            <label className="text-sm">
              {t("Quotation title")}
              <Input
                name="title"
                defaultValue={quotation?.title ?? lead?.title ?? ""}
                key={quotation?.id ?? lead?.id ?? "title"}
                maxLength={200}
                required
                className="mt-1"
              />
            </label>
            <label className="text-sm">
              {t("Valid until")}
              <Input
                name="valid_until"
                type="date"
                defaultValue={quotation?.valid_until}
                required
                className="mt-1"
              />
            </label>
          </div>
          <fieldset className="space-y-2">
            <legend className="text-sm font-semibold">{t("Line items")}</legend>
            {lines.map((line, index) => (
              <div
                key={line.key}
                className="grid min-w-0 gap-2 rounded-lg border p-3 sm:grid-cols-[minmax(0,1fr)_6rem_8rem_auto] sm:items-end"
              >
                <label className="text-sm">
                  {t("Description")}
                  <Input
                    aria-label={`${t("Description")} ${index + 1}`}
                    value={line.description}
                    onChange={(event) =>
                      updateLine(line.key, "description", event.target.value)
                    }
                    maxLength={300}
                    required
                    className="mt-1"
                  />
                </label>
                <label className="text-sm">
                  {t("Quantity")}
                  <Input
                    aria-label={`${t("Quantity")} ${index + 1}`}
                    type="number"
                    min="0.001"
                    step="0.001"
                    max="999999.999"
                    value={line.quantity}
                    onChange={(event) =>
                      updateLine(line.key, "quantity", event.target.value)
                    }
                    required
                    className="mt-1"
                  />
                </label>
                <label className="text-sm">
                  {t("Unit price (INR)")}
                  <Input
                    aria-label={`${t("Unit price (INR)")} ${index + 1}`}
                    type="number"
                    min="0"
                    step="0.01"
                    max="9999999999.99"
                    value={line.unit_price}
                    onChange={(event) =>
                      updateLine(line.key, "unit_price", event.target.value)
                    }
                    required
                    className="mt-1"
                  />
                </label>
                <Button
                  type="button"
                  size="icon"
                  variant="outline"
                  aria-label={`${t("Remove line")} ${index + 1}`}
                  disabled={lines.length < 2}
                  onClick={() =>
                    setLines((current) =>
                      current.filter((item) => item.key !== line.key),
                    )
                  }
                >
                  <Trash2 size={16} />
                </Button>
              </div>
            ))}
            <Button
              type="button"
              variant="outline"
              disabled={lines.length >= 50}
              onClick={() => setLines((current) => [...current, nextLine()])}
            >
              <Plus size={16} />
              {t("Add line item")}
            </Button>
          </fieldset>
          <label className="block text-sm">
            {t("Terms")}
            <textarea
              name="terms"
              defaultValue={quotation?.terms}
              rows={3}
              maxLength={4000}
              className="mt-1 w-full rounded-md border border-input bg-background px-3 py-2"
            />
          </label>
        </fieldset>
        {error && (
          <p role="alert" className="text-sm text-destructive">
            {t(error)}
          </p>
        )}
        <div className="flex justify-end gap-2">
          <Button
            type="button"
            variant="outline"
            disabled={busy}
            onClick={onCancel}
          >
            {t("Cancel")}
          </Button>
          <Button
            type="submit"
            disabled={busy || (!quotation && (!lead || lead.stage === "LOST"))}
          >
            {t(busy ? "Saving…" : "Save draft")}
          </Button>
        </div>
      </form>
    </>
  );
}
