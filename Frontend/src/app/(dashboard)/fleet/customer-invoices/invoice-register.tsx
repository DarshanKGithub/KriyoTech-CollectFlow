"use client";
import { ProviderMessage } from "@/components/provider-message";
import { useLanguage } from "@/components/language-provider";

import { UiForm, UiInput, UiLabel, UiSelect } from "@/components/product-ui";
import {
  Alert,
  Box,
  Button,
  Chip,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  TextField,
  Typography,
} from "@mui/material";
import { Download, FileText, ReceiptText } from "lucide-react";
import { useId, useState, type FormEvent, type ReactNode } from "react";
import { apiFetch } from "@/lib/api";

type Collection = {
  id: string;
  amount: string;
  received_date: string;
  method: string;
  reference: string;
  source_account?: string | null;
  currency?: string;
};
export type CreditNote = {
  id: string;
  credit_note_number: string;
  amount: string;
  date: string;
  reason: string;
  status: string;
};
export type BankAccount = { id: string; name: string; currency: string };
export type Invoice = {
  id: string;
  invoice_number: string;
  customer: { id: string; name: string };
  order: { id: string; order_number: string };
  trip: { id: string; trip_number: string };
  invoice_date: string;
  due_date: string | null;
  amount: string;
  paid_amount: string;
  outstanding_amount: string;
  credit_notes_total?: string;
  taxable_amount?: string;
  gst_rate?: string;
  cgst_amount?: string;
  sgst_amount?: string;
  igst_amount?: string;
  is_rcm?: boolean;
  irn?: string;
  status: string;
  collections: Collection[];
  credit_notes?: CreditNote[];
  billing_snapshot?: {
    contract_reference?: string;
    lines?: {
      label: string;
      quantity: string;
      unit: string;
      unit_rate: string;
      amount: string;
    }[];
  };
};

export const muted = {
  color: "#53685C",
  fontSize: ".8125rem",
  lineHeight: 1.45,
};
export const iconTile = {
  width: 36,
  height: 36,
  display: "grid",
  placeItems: "center",
  flexShrink: 0,
  borderRadius: 2,
  bgcolor: "#E5EFE6",
  color: "#214735",
};
export const wide = "@container customer-invoices (min-width: 1040px)";
const medium = "@container customer-invoices (min-width: 690px)";
const registerRow = {
  display: "grid",
  gridTemplateColumns: "repeat(2, minmax(0, 1fr))",
  alignItems: "start",
  px: { xs: 1.5, sm: 2 },
  gap: { xs: 1, sm: 1.5 },
  [wide]: {
    gridTemplateColumns:
      "minmax(0, 1.45fr) minmax(0, 1fr) repeat(3, minmax(0, .85fr)) 210px",
    alignItems: "center",
  },
};
const mobileLabel = {
  ...muted,
  fontSize: ".75rem",
  fontWeight: 700,
  [wide]: {
    position: "absolute",
    width: "1px",
    height: "1px",
    overflow: "hidden",
    clipPath: "inset(50%)",
  },
};
const currency = new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
});
export const money = (value: string | number) => currency.format(Number(value));
export const statuses = {
  DRAFT: { label: "Draft", bgcolor: "#EEF0ED", color: "#48564D" },
  ISSUED: {
    label: "Waiting for payment",
    bgcolor: "#F8ECD9",
    color: "#794310",
  },
  PARTIALLY_PAID: {
    label: "Partly paid",
    bgcolor: "#E9F0F4",
    color: "#31586A",
  },
  PAID: { label: "Paid", bgcolor: "#E2F0E5", color: "#174C35" },
  CANCELLED: { label: "Cancelled", bgcolor: "#EEF0ED", color: "#48564D" },
};
const pastDue = { label: "Past due", bgcolor: "#F9E7E6", color: "#932F36" };
export const canCollect = (invoice: Invoice) =>
  ["ISSUED", "PARTIALLY_PAID"].includes(invoice.status) &&
  Number(invoice.outstanding_amount) > 0;
export function localDate() {
  const now = new Date();
  return [
    now.getFullYear(),
    String(now.getMonth() + 1).padStart(2, "0"),
    String(now.getDate()).padStart(2, "0"),
  ].join("-");
}
export const isOverdue = (invoice: Invoice, today: string) =>
  canCollect(invoice) && Boolean(invoice.due_date && invoice.due_date < today);
const methods = {
  BANK: "Bank transfer",
  UPI: "UPI",
  CASH: "Cash",
  CHEQUE: "Cheque",
  OTHER: "Other",
};

export function InvoiceRegister({
  invoices,
  accounts,
  today,
  busy,
  collectionError,
  onIssue,
  onCollect,
  onCreditNoteIssued,
}: {
  invoices: Invoice[];
  accounts: BankAccount[];
  today: string;
  busy: string;
  collectionError: { invoiceId: string; message: string } | null;
  onIssue: (invoice: Invoice) => Promise<void>;
  onCollect: (
    event: FormEvent<HTMLFormElement>,
    invoice: Invoice,
  ) => Promise<void>;
  onCreditNoteIssued?: (updatedInvoice: Invoice) => void;
}) {
  const { t } = useLanguage();
  return (
    <>
      <Box
        aria-hidden
        sx={{
          ...registerRow,
          display: "none",
          [wide]: { ...registerRow[wide], display: "grid" },
          py: 0.9,
          bgcolor: "#F4F7F1",
          borderTop: "1px solid",
          borderColor: "divider",
          color: "#53685C",
          fontSize: ".8125rem",
          fontWeight: 700,
        }}
      >
        {[
          "Invoice and customer",
          "Dates",
          "Invoice total",
          "Received",
          "Still due",
          "Actions",
        ].map((label) => (
          <Box key={label}>{t(label)}</Box>
        ))}
      </Box>
      {invoices.map((invoice) => (
        <InvoiceRow
          key={invoice.id}
          invoice={invoice}
          accounts={accounts}
          overdue={isOverdue(invoice, today)}
          busy={busy}
          error={
            collectionError?.invoiceId === invoice.id
              ? collectionError.message
              : ""
          }
          onIssue={onIssue}
          onCollect={onCollect}
          onCreditNoteIssued={onCreditNoteIssued}
        />
      ))}
    </>
  );
}

function InvoiceRow({
  invoice,
  accounts,
  overdue,
  busy,
  error,
  onIssue,
  onCollect,
  onCreditNoteIssued,
}: {
  invoice: Invoice;
  accounts: BankAccount[];
  overdue: boolean;
  busy: string;
  error: string;
  onIssue: (invoice: Invoice) => Promise<void>;
  onCollect: (
    event: FormEvent<HTMLFormElement>,
    invoice: Invoice,
  ) => Promise<void>;
  onCreditNoteIssued?: (updatedInvoice: Invoice) => void;
}) {
  const { locale, t } = useLanguage();
  const formatDate = (value: string) =>
    new Date(value).toLocaleDateString(locale, {
      dateStyle: "medium",
      timeZone: "UTC",
    });
  const [open, setOpen] = useState<
    "payment" | "details" | "credit_note" | null
  >(null);
  const [downloading, setDownloading] = useState(false);
  const [cnAmount, setCnAmount] = useState("");
  const [cnReason, setCnReason] = useState("");
  const [cnError, setCnError] = useState("");
  const [cnBusy, setCnBusy] = useState(false);
  const panelId = useId();
  const status = overdue
    ? pastDue
    : (statuses[invoice.status as keyof typeof statuses] ?? {
        ...statuses.DRAFT,
        label: invoice.status.replaceAll("_", " "),
      });
  const collectible = canCollect(invoice);
  const chargeLines = invoice.billing_snapshot?.lines ?? [];
  const creditNotes = invoice.credit_notes ?? [];
  const hasDetails =
    chargeLines.length > 0 ||
    invoice.collections.length > 0 ||
    creditNotes.length > 0 ||
    Boolean(invoice.taxable_amount);

  async function downloadPdf() {
    if (downloading) return;
    setDownloading(true);
    try {
      const res = await apiFetch(`/fleet/customer-invoices/${invoice.id}/pdf`);
      if (!res.ok) throw new Error("Could not download invoice PDF.");
      const blob = await res.blob();
      const url = window.URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = `Invoice-${invoice.invoice_number}.pdf`;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      window.URL.revokeObjectURL(url);
    } catch {
      alert("Failed to download PDF.");
    } finally {
      setDownloading(false);
    }
  }

  async function submitCreditNote(e: FormEvent) {
    e.preventDefault();
    setCnBusy(true);
    setCnError("");
    try {
      const res = await apiFetch(
        `/fleet/customer-invoices/${invoice.id}/credit-notes`,
        {
          method: "POST",
          body: JSON.stringify({ amount: cnAmount, reason: cnReason }),
        },
      );
      const data = await res.json().catch(() => ({}));
      if (!res.ok)
        throw new Error(data.error || "Could not issue credit note.");
      setOpen(null);
      setCnAmount("");
      setCnReason("");
      if (onCreditNoteIssued) onCreditNoteIssued(data);
    } catch (err) {
      setCnError(err instanceof Error ? err.message : "Credit note failed.");
    } finally {
      setCnBusy(false);
    }
  }

  return (
    <Box
      component="article"
      sx={{
        borderTop: "1px solid",
        borderColor: "divider",
        overflowWrap: "anywhere",
      }}
    >
      <Box
        sx={{
          ...registerRow,
          py: 1.25,
          [wide]: { ...registerRow[wide], py: 1.1 },
        }}
      >
        <Box
          sx={{
            display: "flex",
            alignItems: "center",
            gap: 1,
            minWidth: 0,
            gridColumn: "1 / -1",
            [wide]: { gridColumn: "auto" },
          }}
        >
          <Box sx={iconTile}>
            <FileText size={17} aria-hidden />
          </Box>
          <Box sx={{ minWidth: 0 }}>
            <Box
              sx={{
                display: "flex",
                alignItems: "center",
                flexWrap: "wrap",
                gap: 0.5,
              }}
            >
              <Typography
                component="h3"
                sx={{ fontSize: ".9375rem", fontWeight: 750 }}
              >
                {invoice.invoice_number}
              </Typography>
              <Chip
                size="small"
                label={t(status.label)}
                sx={{
                  bgcolor: status.bgcolor,
                  color: status.color,
                  fontWeight: 700,
                }}
              />
              {Number(invoice.credit_notes_total || 0) > 0 && (
                <Chip
                  size="small"
                  variant="outlined"
                  label={t("Credit Note: -{value1}", {
                    value1: String(money(invoice.credit_notes_total || 0)),
                  })}
                  sx={{
                    fontVariantNumeric: "tabular-nums",
                    fontSize: ".75rem",
                    borderColor: "#C87C74",
                    color: "#8B2B24",
                  }}
                />
              )}
            </Box>
            <Typography sx={{ fontSize: ".875rem", fontWeight: 650 }}>
              {invoice.customer.name}
            </Typography>
            <Typography sx={muted}>
              {t("Order ")}
              {invoice.order.order_number}
              {t(" · Trip ")}
              {invoice.trip.trip_number}
            </Typography>
          </Box>
        </Box>
        <Box>
          <Typography
            sx={{
              fontSize: ".8125rem",
              fontWeight: 700,
              color: overdue ? "#932F36" : "inherit",
            }}
          >
            {invoice.due_date ? (
              <>
                {t("Due ")}
                <time dateTime={invoice.due_date}>
                  {formatDate(invoice.due_date)}
                </time>
              </>
            ) : (
              t("Due date pending")
            )}
          </Typography>
          <Typography sx={muted}>
            {t("Created ")}
            <time dateTime={invoice.invoice_date}>
              {formatDate(invoice.invoice_date)}
            </time>
          </Typography>
        </Box>
        <Balance label={t("Invoice total")} value={invoice.amount} />
        <Balance
          label={t("Received")}
          value={invoice.paid_amount}
          color={Number(invoice.paid_amount) > 0 ? "#174C35" : undefined}
        />
        <Balance
          label={t("Still due")}
          value={invoice.outstanding_amount}
          color={overdue ? "#932F36" : collectible ? "#794310" : undefined}
        />
        <Box
          sx={{
            display: "flex",
            flexWrap: "wrap",
            alignItems: "center",
            gap: 0.5,
            gridColumn: "1 / -1",
            [wide]: { gridColumn: "auto" },
          }}
        >
          {invoice.status === "DRAFT" && (
            <Button
              size="small"
              variant="contained"
              aria-label={t("Issue invoice")}
              disableElevation
              disabled={Boolean(busy)}
              onClick={() => void onIssue(invoice)}
            >
              {busy === invoice.id ? t("Issuing…") : t("Issue")}
            </Button>
          )}
          <Button
            size="small"
            variant="outlined"
            startIcon={<Download size={13} aria-hidden />}
            disabled={downloading}
            onClick={downloadPdf}
            sx={{ bgcolor: "#F0F5ED", color: "#174C35" }}
          >
            {downloading ? "…" : "PDF"}
          </Button>
          {collectible && (
            <Button
              size="small"
              variant="outlined"
              aria-label={t("Record payment")}
              disabled={Boolean(busy)}
              aria-expanded={open === "payment"}
              aria-controls={`${panelId}-payment`}
              onClick={() => setOpen(open === "payment" ? null : "payment")}
            >
              {t("Pay")}
            </Button>
          )}
          {["ISSUED", "PARTIALLY_PAID", "PAID"].includes(invoice.status) && (
            <Button
              size="small"
              variant="text"
              onClick={() =>
                setOpen(open === "credit_note" ? null : "credit_note")
              }
              sx={{ color: "#794310" }}
            >
              {t("Credit Note")}
            </Button>
          )}
          {hasDetails && (
            <Button
              size="small"
              aria-label={t("Invoice details")}
              aria-expanded={open === "details"}
              aria-controls={`${panelId}-details`}
              onClick={() => setOpen(open === "details" ? null : "details")}
            >
              {t("Details")}
            </Button>
          )}
        </Box>
      </Box>

      {open === "credit_note" && (
        <Box
          sx={{
            borderTop: "1px solid",
            borderColor: "divider",
            bgcolor: "#FDF8F5",
            px: { xs: 1.5, sm: 2 },
            py: 1.5,
          }}
        >
          <Box
            component="form"
            onSubmit={submitCreditNote}
            sx={{ maxWidth: 500, display: "grid", gap: 1 }}
          >
            <Typography
              sx={{ fontWeight: 700, fontSize: ".875rem", color: "#794310" }}
            >
              {t("Issue Credit Note / Deduction")}
            </Typography>
            {cnError && (
              <Alert severity="error">
                <ProviderMessage message={cnError} />
              </Alert>
            )}
            <Box
              sx={{ display: "grid", gridTemplateColumns: "1fr 2fr", gap: 1 }}
            >
              <TextField
                size="small"
                required
                label={t("Amount (₹)")}
                type="number"
                value={cnAmount}
                onChange={(e) => setCnAmount(e.target.value)}
                slotProps={{
                  htmlInput: {
                    min: "0.01",
                    max: invoice.outstanding_amount,
                    step: "0.01",
                  },
                }}
              />
              <TextField
                size="small"
                required
                label={t("Reason (e.g. POD Shortage / Damage)")}
                value={cnReason}
                onChange={(e) => setCnReason(e.target.value)}
              />
            </Box>
            <Box sx={{ display: "flex", gap: 1, justifyContent: "flex-end" }}>
              <Button
                size="small"
                onClick={() => setOpen(null)}
                disabled={cnBusy}
              >
                {t("Cancel")}
              </Button>
              <Button
                size="small"
                type="submit"
                variant="contained"
                disabled={cnBusy}
                sx={{
                  bgcolor: "#8B2B24",
                  color: "#fff",
                  "&:hover": { bgcolor: "#6E221C" },
                }}
              >
                {cnBusy ? t("Issuing…") : t("Issue Credit Note")}
              </Button>
            </Box>
          </Box>
        </Box>
      )}

      {collectible && (
        <Box
          id={`${panelId}-payment`}
          hidden={open !== "payment"}
          sx={{
            borderTop: "1px solid",
            borderColor: "divider",
            bgcolor: "#F6F8F3",
            px: { xs: 1.5, sm: 2 },
            py: 1.25,
          }}
        >
          <CollectionForm
            invoice={invoice}
            accounts={accounts}
            busy={busy}
            error={error}
            onCollect={onCollect}
          />
        </Box>
      )}

      {hasDetails && (
        <Box
          id={`${panelId}-details`}
          hidden={open !== "details"}
          sx={{
            borderTop: "1px solid",
            borderColor: "divider",
            bgcolor: "#F6F8F3",
            px: { xs: 1.5, sm: 2 },
            py: 1.25,
          }}
        >
          <Box
            sx={{
              display: "grid",
              gap: 1.5,
              [medium]: {
                gridTemplateColumns: "repeat(auto-fit, minmax(280px, 1fr))",
              },
            }}
          >
            {chargeLines.length > 0 && (
              <Box>
                <Typography
                  component="h4"
                  sx={{ fontSize: ".875rem", fontWeight: 750 }}
                >
                  {invoice.billing_snapshot?.contract_reference
                    ? t("Contract charges · {value1}", {
                        value1: String(
                          invoice.billing_snapshot.contract_reference,
                        ),
                      })
                    : t("Agreed freight and charges")}
                </Typography>
                {chargeLines.map((line, index) => (
                  <Box
                    key={`${line.label}-${index}`}
                    sx={{
                      display: "flex",
                      flexWrap: "wrap",
                      justifyContent: "space-between",
                      gap: 0.5,
                      py: 0.6,
                      borderBottom: "1px solid",
                      borderColor: "divider",
                    }}
                  >
                    <Typography sx={muted}>
                      {line.label} · {line.quantity} {line.unit} ×{" "}
                      {money(line.unit_rate)}
                    </Typography>
                    <Typography sx={{ fontSize: ".8125rem", fontWeight: 750 }}>
                      {money(line.amount)}
                    </Typography>
                  </Box>
                ))}
              </Box>
            )}

            {invoice.taxable_amount && (
              <Box
                sx={{
                  p: 1,
                  bgcolor: "#FFFFFF",
                  borderRadius: 1.5,
                  border: "1px solid",
                  borderColor: "divider",
                }}
              >
                <Typography
                  component="h4"
                  sx={{
                    fontSize: ".875rem",
                    fontWeight: 750,
                    color: "#174C35",
                  }}
                >
                  {t("GST & Tax Breakdown")}
                </Typography>
                <Box
                  sx={{
                    display: "grid",
                    gap: 0.4,
                    mt: 0.5,
                    fontSize: ".8125rem",
                  }}
                >
                  <Box
                    sx={{ display: "flex", justifyContent: "space-between" }}
                  >
                    <Typography sx={muted}>{t("Taxable Amount")}</Typography>
                    <Typography sx={{ fontWeight: 650 }}>
                      {money(invoice.taxable_amount)}
                    </Typography>
                  </Box>
                  <Box
                    sx={{ display: "flex", justifyContent: "space-between" }}
                  >
                    <Typography sx={muted}>{t("GST Rate")}</Typography>
                    <Typography sx={{ fontWeight: 650 }}>
                      {invoice.gst_rate || "5.00"}
                      {t("% (GTA)")}
                    </Typography>
                  </Box>
                  {Number(invoice.cgst_amount || 0) > 0 && (
                    <Box
                      sx={{ display: "flex", justifyContent: "space-between" }}
                    >
                      <Typography sx={muted}>{t("CGST + SGST")}</Typography>
                      <Typography sx={{ fontWeight: 650 }}>
                        {money(
                          Number(invoice.cgst_amount || 0) +
                            Number(invoice.sgst_amount || 0),
                        )}
                      </Typography>
                    </Box>
                  )}
                  {Number(invoice.igst_amount || 0) > 0 && (
                    <Box
                      sx={{ display: "flex", justifyContent: "space-between" }}
                    >
                      <Typography sx={muted}>IGST</Typography>
                      <Typography sx={{ fontWeight: 650 }}>
                        {money(invoice.igst_amount || 0)}
                      </Typography>
                    </Box>
                  )}
                  <Box
                    sx={{ display: "flex", justifyContent: "space-between" }}
                  >
                    <Typography sx={muted}>
                      {t("Reverse Charge (RCM)")}
                    </Typography>
                    <Typography sx={{ fontWeight: 650 }}>
                      {invoice.is_rcm ? t("Yes (by Recipient)") : t("No")}
                    </Typography>
                  </Box>
                </Box>
              </Box>
            )}

            {creditNotes.length > 0 && (
              <Box
                sx={{
                  p: 1,
                  bgcolor: "#FFFFFF",
                  borderRadius: 1.5,
                  border: "1px solid",
                  borderColor: "#E8D0CC",
                }}
              >
                <Typography
                  component="h4"
                  sx={{
                    fontSize: ".875rem",
                    fontWeight: 750,
                    color: "#8B2B24",
                  }}
                >
                  {t("Issued Credit Notes")}
                </Typography>
                {creditNotes.map((cn) => (
                  <Box
                    key={cn.id}
                    sx={{ py: 0.5, borderBottom: "1px solid #F0ECE8" }}
                  >
                    <Box
                      sx={{ display: "flex", justifyContent: "space-between" }}
                    >
                      <Typography
                        sx={{ fontWeight: 700, fontSize: ".8125rem" }}
                      >
                        {cn.credit_note_number}
                      </Typography>
                      <Typography
                        sx={{
                          fontWeight: 700,
                          color: "#8B2B24",
                          fontSize: ".8125rem",
                        }}
                      >
                        -{money(cn.amount)}
                      </Typography>
                    </Box>
                    <Typography sx={{ ...muted, fontSize: ".75rem" }}>
                      {cn.date} · {cn.reason}
                    </Typography>
                  </Box>
                ))}
              </Box>
            )}

            {invoice.collections.length > 0 && (
              <Box>
                <Typography
                  component="h4"
                  sx={{ fontSize: ".875rem", fontWeight: 750 }}
                >
                  {t("Payment history")}
                </Typography>
                {invoice.collections.map((item) => {
                  const bank =
                    item.source_account &&
                    accounts.find(
                      (account) => account.id === item.source_account,
                    )?.name;
                  return (
                    <Box
                      key={item.id}
                      sx={{
                        display: "flex",
                        flexWrap: "wrap",
                        justifyContent: "space-between",
                        gap: 0.5,
                        py: 0.6,
                        borderBottom: "1px solid",
                        borderColor: "divider",
                      }}
                    >
                      <Typography sx={muted}>
                        {[
                          formatDate(item.received_date),
                          t(
                            methods[item.method as keyof typeof methods] ??
                              item.method,
                          ),
                          item.currency,
                          bank,
                          item.reference,
                        ]
                          .filter(Boolean)
                          .join(" · ")}
                      </Typography>
                      <Typography
                        sx={{ fontSize: ".8125rem", fontWeight: 750 }}
                      >
                        {money(item.amount)}
                      </Typography>
                    </Box>
                  );
                })}
              </Box>
            )}
          </Box>
        </Box>
      )}
    </Box>
  );
}

function Balance({
  label,
  value,
  color,
}: {
  label: string;
  value: string;
  color?: string;
}) {
  return (
    <Box sx={{ minWidth: 0 }}>
      <Typography sx={mobileLabel}>{label}</Typography>
      <Typography
        sx={{
          fontSize: ".875rem",
          fontWeight: 750,
          fontVariantNumeric: "tabular-nums",
          color,
        }}
      >
        {money(value)}
      </Typography>
    </Box>
  );
}

function CollectionForm({
  invoice,
  accounts,
  busy,
  error,
  onCollect,
}: {
  invoice: Invoice;
  accounts: BankAccount[];
  busy: string;
  error: string;
  onCollect: (
    event: FormEvent<HTMLFormElement>,
    invoice: Invoice,
  ) => Promise<void>;
}) {
  const { t } = useLanguage();
  const id = useId();
  const [method, setMethod] = useState("BANK");
  const bankRequired = ["BANK", "UPI", "CHEQUE"].includes(method);
  return (
    <UiForm
      aria-label={t("Record payment for {value1}", {
        value1: String(invoice.invoice_number),
      })}
      onSubmit={(event) => void onCollect(event, invoice)}
      onReset={() => setMethod("BANK")}
    >
      {error && (
        <Alert severity="error" sx={{ mb: 1.25 }}>
          <ProviderMessage message={error} />
        </Alert>
      )}
      <Box
        sx={{
          display: "grid",
          gridTemplateColumns:
            "repeat(auto-fit, minmax(min(100%, 11rem), 1fr))",
          gap: 1,
          "& .MuiOutlinedInput-root": { bgcolor: "#FFFFFF" },
        }}
      >
        <Field id={`${id}-amount`} label={t("Received amount (₹)")}>
          <UiInput
            id={`${id}-amount`}
            name="amount"
            type="number"
            min="0.01"
            max={invoice.outstanding_amount}
            step="0.01"
            required
          />
        </Field>
        <Field id={`${id}-date`} label={t("Payment date")}>
          <UiInput
            id={`${id}-date`}
            name="received_date"
            type="date"
            required
            defaultValue={localDate()}
          />
        </Field>
        <Field id={`${id}-method`} label={t("Payment method")}>
          <UiSelect
            id={`${id}-method`}
            name="method"
            value={method}
            onChange={(event) => setMethod(event.target.value)}
          >
            {Object.entries(methods).map(([value, label]) => (
              <option key={value} value={value}>
                {t(label)}
              </option>
            ))}
          </UiSelect>
        </Field>
        {method !== "CASH" && (
          <Field id={`${id}-account`} label={t("Receiving bank account")}>
            <UiSelect
              id={`${id}-account`}
              name="source_account_id"
              required={bankRequired}
              defaultValue=""
            >
              <option value="">
                {accounts.length
                  ? t("Select bank account")
                  : t("No active INR bank accounts")}
              </option>
              {accounts.map((account) => (
                <option key={account.id} value={account.id}>
                  {account.name} · {account.currency}
                </option>
              ))}
            </UiSelect>
          </Field>
        )}
        <Field id={`${id}-reference`} label={t("Payment reference")}>
          <UiInput
            id={`${id}-reference`}
            name="reference"
            placeholder={t("Txn or cheque reference")}
          />
        </Field>
        <input type="hidden" name="currency" value="INR" />
      </Box>
      <Box sx={{ mt: 1, display: "flex", justifyContent: "flex-end" }}>
        <Button
          type="submit"
          size="small"
          variant="contained"
          disableElevation
          disabled={Boolean(busy)}
        >
          {busy === invoice.id ? t("Saving…") : t("Record collection")}
        </Button>
      </Box>
    </UiForm>
  );
}

function Field({
  id,
  label,
  children,
}: {
  id: string;
  label: string;
  children: ReactNode;
}) {
  return (
    <Box sx={{ minWidth: 0, display: "grid", alignContent: "start", gap: 0.5 }}>
      <UiLabel htmlFor={id}>{label}</UiLabel>
      {children}
    </Box>
  );
}
