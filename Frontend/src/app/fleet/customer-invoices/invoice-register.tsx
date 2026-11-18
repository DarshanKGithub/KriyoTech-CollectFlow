"use client";

import { UiForm, UiInput, UiLabel, UiSelect } from "@/components/product-ui";
import { Alert, Box, Button, Chip, Typography } from "@mui/material";
import { FileText } from "lucide-react";
import { useId, useState, type FormEvent, type ReactNode } from "react";

type Collection = {
    id: string; amount: string; received_date: string; method: string; reference: string;
    source_account?: string | null; currency?: string;
};
export type BankAccount = { id: string; name: string; currency: string };
export type Invoice = {
    id: string; invoice_number: string; customer: { id: string; name: string };
    order: { id: string; order_number: string }; trip: { id: string; trip_number: string };
    invoice_date: string; due_date: string | null; amount: string; paid_amount: string; outstanding_amount: string;
    status: string; collections: Collection[];
    billing_snapshot?: { contract_reference?: string; lines?: { label: string; quantity: string; unit: string; unit_rate: string; amount: string }[] };
};

export const muted = { color: "#53685C", fontSize: ".8125rem", lineHeight: 1.45 };
export const iconTile = {
    width: 36, height: 36, display: "grid", placeItems: "center", flexShrink: 0,
    borderRadius: 2, bgcolor: "#E5EFE6", color: "#214735",
};
export const wide = "@container customer-invoices (min-width: 1040px)";
const medium = "@container customer-invoices (min-width: 690px)";
const registerRow = {
    display: "grid", gridTemplateColumns: "repeat(2, minmax(0, 1fr))", alignItems: "start",
    px: { xs: 1.5, sm: 2 }, gap: { xs: 1, sm: 1.5 },
    [wide]: { gridTemplateColumns: "minmax(0, 1.55fr) minmax(0, 1.05fr) repeat(3, minmax(0, .85fr)) 160px", alignItems: "center" },
};
const mobileLabel = {
    ...muted, fontSize: ".75rem", fontWeight: 700,
    [wide]: { position: "absolute", width: "1px", height: "1px", overflow: "hidden", clipPath: "inset(50%)" },
};
const currency = new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR" });
const date = new Intl.DateTimeFormat("en-IN", { dateStyle: "medium", timeZone: "UTC" });
export const money = (value: string | number) => currency.format(Number(value));
const formatDate = (value: string) => date.format(new Date(value));
export const statuses = {
    DRAFT: { label: "Draft", bgcolor: "#EEF0ED", color: "#48564D" },
    ISSUED: { label: "Waiting for payment", bgcolor: "#F8ECD9", color: "#794310" },
    PARTIALLY_PAID: { label: "Partly paid", bgcolor: "#E9F0F4", color: "#31586A" },
    PAID: { label: "Paid", bgcolor: "#E2F0E5", color: "#174C35" },
    CANCELLED: { label: "Cancelled", bgcolor: "#EEF0ED", color: "#48564D" },
};
const pastDue = { label: "Past due", bgcolor: "#F9E7E6", color: "#932F36" };
export const canCollect = (invoice: Invoice) => ["ISSUED", "PARTIALLY_PAID"].includes(invoice.status) && Number(invoice.outstanding_amount) > 0;
export function localDate() {
    const now = new Date();
    return [now.getFullYear(), String(now.getMonth() + 1).padStart(2, "0"), String(now.getDate()).padStart(2, "0")].join("-");
}
export const isOverdue = (invoice: Invoice, today: string) => canCollect(invoice) && Boolean(invoice.due_date && invoice.due_date < today);
const methods = { BANK: "Bank transfer", UPI: "UPI", CASH: "Cash", CHEQUE: "Cheque", OTHER: "Other" };

export function InvoiceRegister({ invoices, accounts, today, busy, collectionError, onIssue, onCollect }: {
    invoices: Invoice[]; accounts: BankAccount[]; today: string; busy: string;
    collectionError: { invoiceId: string; message: string } | null;
    onIssue: (invoice: Invoice) => Promise<void>;
    onCollect: (event: FormEvent<HTMLFormElement>, invoice: Invoice) => Promise<void>;
}) {
    return <>
        <Box aria-hidden sx={{
            ...registerRow, display: "none", [wide]: { ...registerRow[wide], display: "grid" }, py: .9,
            bgcolor: "#F4F7F1", borderTop: "1px solid", borderColor: "divider", color: "#53685C", fontSize: ".8125rem", fontWeight: 700,
        }}>
            {["Invoice and customer", "Dates", "Invoice total", "Received", "Still due", "Actions"].map(label => <Box key={label}>{label}</Box>)}
        </Box>
        {invoices.map(invoice => <InvoiceRow key={invoice.id} invoice={invoice} accounts={accounts} overdue={isOverdue(invoice, today)}
            busy={busy} error={collectionError?.invoiceId === invoice.id ? collectionError.message : ""}
            onIssue={onIssue} onCollect={onCollect} />)}
    </>;
}

function InvoiceRow({ invoice, accounts, overdue, busy, error, onIssue, onCollect }: {
    invoice: Invoice; accounts: BankAccount[]; overdue: boolean; busy: string; error: string;
    onIssue: (invoice: Invoice) => Promise<void>;
    onCollect: (event: FormEvent<HTMLFormElement>, invoice: Invoice) => Promise<void>;
}) {
    const [open, setOpen] = useState<"payment" | "details" | null>(null);
    const panelId = useId();
    const status = overdue ? pastDue : statuses[invoice.status as keyof typeof statuses] ?? { ...statuses.DRAFT, label: invoice.status.replaceAll("_", " ") };
    const collectible = canCollect(invoice);
    const chargeLines = invoice.billing_snapshot?.lines ?? [];
    const hasDetails = chargeLines.length > 0 || invoice.collections.length > 0;

    return <Box component="article" sx={{ borderTop: "1px solid", borderColor: "divider", overflowWrap: "anywhere" }}>
        <Box sx={{ ...registerRow, py: 1.25, [wide]: { ...registerRow[wide], py: 1.1 } }}>
            <Box sx={{
                display: "flex", alignItems: "center", gap: 1, minWidth: 0,
                gridColumn: "1 / -1", [wide]: { gridColumn: "auto" },
            }}>
                <Box sx={iconTile}><FileText size={17} aria-hidden /></Box>
                <Box sx={{ minWidth: 0 }}>
                    <Box sx={{ display: "flex", alignItems: "center", flexWrap: "wrap", gap: .5 }}>
                        <Typography component="h3" sx={{ fontSize: ".9375rem", fontWeight: 750 }}>{invoice.invoice_number}</Typography>
                        <Chip size="small" label={status.label} sx={{ bgcolor: status.bgcolor, color: status.color, fontWeight: 700 }} />
                    </Box>
                    <Typography sx={{ fontSize: ".875rem", fontWeight: 650 }}>{invoice.customer.name}</Typography>
                    <Typography sx={muted}>Order {invoice.order.order_number} · Trip {invoice.trip.trip_number}</Typography>
                </Box>
            </Box>
            <Box>
                <Typography sx={{ fontSize: ".8125rem", fontWeight: 700, color: overdue ? "#932F36" : "inherit" }}>
                    {invoice.due_date ? <>Due <time dateTime={invoice.due_date}>{formatDate(invoice.due_date)}</time></> : "Due date pending"}
                </Typography>
                <Typography sx={muted}>Created <time dateTime={invoice.invoice_date}>{formatDate(invoice.invoice_date)}</time></Typography>
            </Box>
            <Balance label="Invoice total" value={invoice.amount} />
            <Balance label="Received" value={invoice.paid_amount} color={Number(invoice.paid_amount) > 0 ? "#174C35" : undefined} />
            <Balance label="Still due" value={invoice.outstanding_amount} color={overdue ? "#932F36" : collectible ? "#794310" : undefined} />
            <Box sx={{ display: "flex", flexWrap: "wrap", alignItems: "flex-start", gap: .5, gridColumn: "1 / -1", [wide]: { gridColumn: "auto" } }}>
                {invoice.status === "DRAFT" && <Button size="small" variant="contained" disableElevation disabled={Boolean(busy)} onClick={() => void onIssue(invoice)}>
                    {busy === invoice.id ? "Issuing…" : "Issue invoice"}
                </Button>}
                {collectible && <Button size="small" variant="outlined" disabled={Boolean(busy)} aria-expanded={open === "payment"}
                    aria-controls={`${panelId}-payment`} onClick={() => setOpen(open === "payment" ? null : "payment")}>
                    Record payment
                </Button>}
                {hasDetails && <Button size="small" aria-expanded={open === "details"} aria-controls={`${panelId}-details`}
                    onClick={() => setOpen(open === "details" ? null : "details")}>
                    Invoice details
                </Button>}
            </Box>
        </Box>
        {collectible && <Box id={`${panelId}-payment`} hidden={open !== "payment"} sx={{
            borderTop: "1px solid", borderColor: "divider", bgcolor: "#F6F8F3", px: { xs: 1.5, sm: 2 }, py: 1.25,
        }}>
            <CollectionForm invoice={invoice} accounts={accounts} busy={busy} error={error} onCollect={onCollect} />
        </Box>}
        {hasDetails && <Box id={`${panelId}-details`} hidden={open !== "details"} sx={{
            borderTop: "1px solid", borderColor: "divider", bgcolor: "#F6F8F3", px: { xs: 1.5, sm: 2 }, py: 1.25,
        }}>
            <Box sx={{ display: "grid", gap: 1.25, ...(chargeLines.length > 0 && invoice.collections.length > 0 && {
                [medium]: { gridTemplateColumns: "repeat(2, minmax(0, 1fr))" },
            }) }}>
                {chargeLines.length > 0 && <Box>
                    <Typography component="h4" sx={{ fontSize: ".875rem", fontWeight: 750 }}>
                        {invoice.billing_snapshot?.contract_reference ? `Contract charges · ${invoice.billing_snapshot.contract_reference}` : "Agreed freight and charges"}
                    </Typography>
                    {chargeLines.map((line, index) => <Box key={`${line.label}-${index}`} sx={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", gap: .5, py: .6, borderBottom: "1px solid", borderColor: "divider" }}>
                        <Typography sx={muted}>{line.label} · {line.quantity} {line.unit} × {money(line.unit_rate)}</Typography>
                        <Typography sx={{ fontSize: ".8125rem", fontWeight: 750 }}>{money(line.amount)}</Typography>
                    </Box>)}
                </Box>}
                {invoice.collections.length > 0 && <Box>
                    <Typography component="h4" sx={{ fontSize: ".875rem", fontWeight: 750 }}>Payment history</Typography>
                    {invoice.collections.map(item => {
                        const bank = item.source_account && accounts.find(account => account.id === item.source_account)?.name;
                        return <Box key={item.id} sx={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", gap: .5, py: .6, borderBottom: "1px solid", borderColor: "divider" }}>
                            <Typography sx={muted}>
                                {[formatDate(item.received_date), methods[item.method as keyof typeof methods] ?? item.method, item.currency, bank, item.reference].filter(Boolean).join(" · ")}
                            </Typography>
                            <Typography sx={{ fontSize: ".8125rem", fontWeight: 750 }}>{money(item.amount)}</Typography>
                        </Box>;
                    })}
                </Box>}
            </Box>
        </Box>}
    </Box>;
}

function Balance({ label, value, color }: { label: string; value: string; color?: string }) {
    return <Box sx={{ minWidth: 0 }}>
        <Typography sx={mobileLabel}>{label}</Typography>
        <Typography sx={{ fontSize: ".875rem", fontWeight: 750, fontVariantNumeric: "tabular-nums", color }}>{money(value)}</Typography>
    </Box>;
}

function CollectionForm({ invoice, accounts, busy, error, onCollect }: {
    invoice: Invoice; accounts: BankAccount[]; busy: string; error: string;
    onCollect: (event: FormEvent<HTMLFormElement>, invoice: Invoice) => Promise<void>;
}) {
    const id = useId();
    const [method, setMethod] = useState("BANK");
    const bankRequired = ["BANK", "UPI", "CHEQUE"].includes(method);
    return <UiForm aria-label={`Record payment for ${invoice.invoice_number}`} onSubmit={event => void onCollect(event, invoice)} onReset={() => setMethod("BANK")}>
        {error && <Alert severity="error" sx={{ mb: 1.25 }}>{error}</Alert>}
        <Box sx={{
            display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(min(100%, 11rem), 1fr))", gap: 1,
            "& .MuiOutlinedInput-root": { bgcolor: "#FFFFFF" },
        }}>
            <Field id={`${id}-amount`} label="Received amount (₹)">
                <UiInput id={`${id}-amount`} name="amount" type="number" min="0.01" max={invoice.outstanding_amount} step="0.01" required />
            </Field>
            <Field id={`${id}-date`} label="Payment date">
                <UiInput id={`${id}-date`} name="received_date" type="date" required defaultValue={localDate()} />
            </Field>
            <Field id={`${id}-method`} label="Payment method">
                <UiSelect id={`${id}-method`} name="method" value={method} onChange={event => setMethod(event.target.value)}>
                    {Object.entries(methods).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
                </UiSelect>
            </Field>
            {method !== "CASH" && <Field id={`${id}-account`} label="Receiving bank account">
                <UiSelect id={`${id}-account`} name="source_account_id" required={bankRequired} defaultValue="">
                    <option value="">{accounts.length ? "Select bank account" : "No active INR bank accounts"}</option>
                    {accounts.map(account => <option key={account.id} value={account.id}>{account.name} · {account.currency}</option>)}
                </UiSelect>
            </Field>}
            <Field id={`${id}-reference`} label="Payment reference">
                <UiInput id={`${id}-reference`} name="reference" placeholder="Txn or cheque reference" />
            </Field>
            <input type="hidden" name="currency" value="INR" />
        </Box>
        <Box sx={{ mt: 1, display: "flex", justifyContent: "flex-end" }}>
            <Button type="submit" size="small" variant="contained" disableElevation disabled={Boolean(busy)}>
                {busy === invoice.id ? "Saving…" : "Record collection"}
            </Button>
        </Box>
    </UiForm>;
}

function Field({ id, label, children }: { id: string; label: string; children: ReactNode }) {
    return <Box sx={{ minWidth: 0, display: "grid", alignContent: "start", gap: .5 }}>
        <UiLabel htmlFor={id}>{label}</UiLabel>
        {children}
    </Box>;
}
