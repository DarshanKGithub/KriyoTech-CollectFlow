"use client";

import { useCallback, useState, type FormEvent } from "react";
import Link from "next/link";
import { Plus } from "lucide-react";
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
import { Input } from "@/components/ui/input";
import {
  CommercialPage,
  CommercialResults,
  CommercialSearch,
  commercialRequest,
  leadStages,
  useCloseOnBranchChange,
  useCommercialList,
  useCommercialWriteAccess,
  type Lead,
} from "@/features/commercial/workspace";

type Stage = Lead["stage"];
const stages = Object.entries(leadStages) as [Stage, string][];
const inputClass =
  "mt-1 w-full rounded-md border border-input bg-background px-3 py-2 text-sm";

export default function CRMPage() {
  const { t } = useLanguage();
  const canWrite = useCommercialWriteAccess();
  const [stage, setStage] = useState<Stage | "">("");
  const [search, setSearch] = useState("");
  const [editor, setEditor] = useState<Lead | "new" | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const list = useCommercialList<Lead>(
    "leads",
    new URLSearchParams({ search, stage }).toString(),
  );
  const current = editor && editor !== "new" ? editor : null;
  const closeEditor = useCallback(() => {
    setEditor(null);
    setError("");
  }, []);
  useCloseOnBranchChange(closeEditor);

  function open(record: Lead | "new") {
    setError("");
    setNotice("");
    setEditor(record);
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    const payload = Object.fromEntries(new FormData(event.currentTarget));
    setBusy(true);
    setError("");
    try {
      await commercialRequest(current ? `leads/${current.id}` : "leads", {
        method: current ? "PATCH" : "POST",
        body: JSON.stringify(payload),
      });
      closeEditor();
      setNotice(current ? "Lead updated." : "Lead created.");
      list.refresh();
    } catch (failure) {
      setError(
        failure instanceof Error ? failure.message : "Could not save the lead.",
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <CommercialPage
      title="CRM sales pipeline"
      description="Track prospects from first contact through quotation and decision."
      actions={
        <>
          <Button variant="outline" asChild>
            <Link href="/fleet/customers">{t("Customer accounts")}</Link>
          </Button>
          {canWrite && (
            <Button onClick={() => open("new")}>
              <Plus size={16} />
              {t("New lead")}
            </Button>
          )}
        </>
      }
    >
      <section
        aria-label={t("Pipeline stages")}
        className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-6"
      >
        {([["", "All leads"], ...stages] as const).map(([value, label]) => (
          <button
            key={value}
            type="button"
            aria-pressed={stage === value}
            className="rounded-xl border bg-card p-3 text-left text-sm font-medium outline-offset-4 aria-pressed:border-forest aria-pressed:bg-muted"
            onClick={() => {
              setStage(value);
              list.setPage(1);
            }}
          >
            <span>{t(label)}</span>
            <strong className="mt-1 block text-xl">
              {list.data
                ? value
                  ? (list.data.stage_counts?.[value] ?? 0)
                  : Object.values(list.data.stage_counts ?? {}).reduce(
                      (sum, count) => sum + count,
                      0,
                    )
                : "—"}
            </strong>
          </button>
        ))}
      </section>
      <CommercialSearch
        onSearch={(value) => {
          setSearch(value);
          list.setPage(1);
        }}
      />
      {notice && (
        <p role="status" className="text-sm text-forest">
          {t(notice)}
        </p>
      )}
      <CommercialResults {...list}>
        {(leads) => (
          <div className="grid gap-3 sm:grid-cols-2">
            {leads.map((lead) => (
              <article
                key={lead.id}
                className="min-w-0 space-y-3 rounded-xl border bg-card p-4"
              >
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div className="min-w-0 break-words">
                    <h2 className="font-semibold">{lead.title}</h2>
                    <p className="text-sm text-muted-foreground">
                      {lead.company_name} · {lead.branch_name}
                    </p>
                  </div>
                  <Badge variant="secondary">{t(leadStages[lead.stage])}</Badge>
                </div>
                {(lead.contact_name || lead.email || lead.phone) && (
                  <p className="break-words text-sm">
                    {[lead.contact_name, lead.email, lead.phone]
                      .filter(Boolean)
                      .join(" · ")}
                  </p>
                )}
                {lead.notes && (
                  <p className="whitespace-pre-wrap break-words text-sm text-muted-foreground">
                    {lead.notes}
                  </p>
                )}
                <div className="flex flex-wrap gap-2">
                  {canWrite && (
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => open(lead)}
                    >
                      {t("Edit lead")}
                    </Button>
                  )}
                  <Button size="sm" variant="outline" asChild>
                    <Link href={`/quotations?lead=${lead.id}`}>
                      {t("View quotations")}
                    </Link>
                  </Button>
                  {canWrite && lead.stage !== "LOST" && (
                    <Button size="sm" asChild>
                      <Link href={`/quotations?lead=${lead.id}&new=1`}>
                        {t("Create quotation")}
                      </Link>
                    </Button>
                  )}
                </div>
              </article>
            ))}
          </div>
        )}
      </CommercialResults>
      <Dialog
        open={editor !== null}
        onOpenChange={(open) => {
          if (!open && !busy) closeEditor();
        }}
      >
        {editor && (
          <DialogContent className="max-h-[90dvh] overflow-y-auto sm:max-w-xl">
            <DialogHeader>
              <DialogTitle>{t(current ? "Edit lead" : "New lead")}</DialogTitle>
              <DialogDescription>
                {t("Record the opportunity and contact details.")}
              </DialogDescription>
            </DialogHeader>
            <form
              key={current?.id ?? "new"}
              onSubmit={save}
              className="grid gap-3 sm:grid-cols-2"
            >
              <label className="text-sm">
                {t("Opportunity title")}
                <Input
                  name="title"
                  defaultValue={current?.title}
                  required
                  maxLength={200}
                  className="mt-1"
                />
              </label>
              <label className="text-sm">
                {t("Company name")}
                <Input
                  name="company_name"
                  defaultValue={current?.company_name}
                  required
                  maxLength={200}
                  className="mt-1"
                />
              </label>
              <label className="text-sm">
                {t("Contact name")}
                <Input
                  name="contact_name"
                  defaultValue={current?.contact_name}
                  maxLength={160}
                  className="mt-1"
                />
              </label>
              <label className="text-sm">
                {t("Email")}
                <Input
                  name="email"
                  type="email"
                  defaultValue={current?.email}
                  className="mt-1"
                />
              </label>
              <label className="text-sm">
                {t("Phone")}
                <Input
                  name="phone"
                  type="tel"
                  defaultValue={current?.phone}
                  maxLength={40}
                  className="mt-1"
                />
              </label>
              <div>
                <label htmlFor="lead-stage" className="text-sm">
                  {t("Stage")}
                </label>
                <select
                  id="lead-stage"
                  name="stage"
                  defaultValue={current?.stage ?? "NEW"}
                  className={inputClass}
                >
                  {stages.map(([key, label]) => (
                    <option key={key} value={key}>
                      {t(label)}
                    </option>
                  ))}
                </select>
              </div>
              <label className="text-sm sm:col-span-2">
                {t("Notes")}
                <textarea
                  name="notes"
                  rows={3}
                  defaultValue={current?.notes}
                  maxLength={4000}
                  className={inputClass}
                />
              </label>
              {error && (
                <p
                  role="alert"
                  className="text-sm text-destructive sm:col-span-2"
                >
                  {t(error)}
                </p>
              )}
              <div className="flex justify-end gap-2 sm:col-span-2">
                <Button
                  type="button"
                  disabled={busy}
                  variant="outline"
                  onClick={closeEditor}
                >
                  {t("Cancel")}
                </Button>
                <Button type="submit" disabled={busy}>
                  {t(busy ? "Saving…" : "Save lead")}
                </Button>
              </div>
            </form>
          </DialogContent>
        )}
      </Dialog>
    </CommercialPage>
  );
}
