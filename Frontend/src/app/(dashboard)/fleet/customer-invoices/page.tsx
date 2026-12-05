"use client";
import { ProviderMessage } from "@/components/provider-message";
import { useLanguage } from "@/components/language-provider";

import { ContentSkeleton } from "@/components/content-skeleton";
import { EmptyState } from "@/components/empty-state";
import { useListPagination } from "@/components/list-pagination";
import { LiveData } from "@/components/live-data";
import { UiSelect } from "@/components/product-ui";
import { apiFetch } from "@/lib/api";
import {
  Alert,
  Box,
  Button,
  Chip,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  InputAdornment,
  TextField,
  Typography,
} from "@mui/material";
import {
  ArrowRight,
  ChevronDown,
  CircleAlert,
  CircleCheck,
  FilePlus,
  FileText,
  Search,
  Wallet,
} from "lucide-react";
import Link from "next/link";
import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type FormEvent,
} from "react";
import {
  canCollect,
  iconTile,
  InvoiceRegister,
  isOverdue,
  localDate,
  money,
  muted,
  statuses,
  wide,
  type BankAccount,
  type Invoice,
} from "./invoice-register";

type Order = {
  id: string;
  order_number: string;
  customer: { name: string };
  origin: string;
  destination: string;
  agreed_amount: string | null;
  status: string;
  trip_id: string | null;
};
type Trip = {
  id: string;
  trip_number: string;
  delivery_at: string | null;
  delivery_proof_name: string | null;
  delivery_signature_name: string;
};

const endpoint = "/fleet/customer-invoices";
const number = new Intl.NumberFormat("en-IN");
const panel = {
  minWidth: 0,
  bgcolor: "#FFFFFF",
  border: "1px solid",
  borderColor: "divider",
  borderRadius: 2.5,
  boxShadow: "0 2px 6px #20372B08",
};

async function postInvoice(
  path: string,
  payload: object,
  fallback: string,
): Promise<Invoice> {
  const response = await apiFetch(path, {
    method: "POST",
    body: JSON.stringify(payload),
  });
  const data = await response.json().catch(() => null);
  if (!response.ok)
    throw new Error(typeof data?.error === "string" ? data.error : fallback);
  return data;
}

export default function TransportCustomerInvoicesPage() {
  const { t } = useLanguage();
  const [orders, setOrders] = useState<Order[]>([]);
  const [trips, setTrips] = useState<Trip[]>([]);
  const [invoices, setInvoices] = useState<Invoice[]>([]);
  const [accounts, setAccounts] = useState<BankAccount[]>([]);
  const collectionIntents = useRef(
    new Map<string, { payload: string; key: string }>(),
  );
  const refreshVersion = useRef(0);
  const [loaded, setLoaded] = useState(false);
  const [loadError, setLoadError] = useState("");
  const [actionError, setActionError] = useState("");
  const [notice, setNotice] = useState("");
  const [draftError, setDraftError] = useState("");
  const [collectionError, setCollectionError] = useState<{
    invoiceId: string;
    message: string;
  } | null>(null);
  const [busy, setBusy] = useState("");
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [draftOrder, setDraftOrder] = useState<Order | null>(null);

  useEffect(() => {
    const invoice = new URLSearchParams(window.location.search).get("invoice");
    if (invoice) setSearch(invoice);
    apiFetch(`${endpoint}/collection-accounts`)
      .then(async (response) => {
        if (response.ok) setAccounts(await response.json());
      })
      .catch(() => setAccounts([]));
  }, []);

  const refresh = useCallback(async () => {
    const version = ++refreshVersion.current;
    try {
      const responses = await Promise.all([
        apiFetch("/fleet/orders"),
        apiFetch("/fleet/trips"),
        apiFetch(endpoint),
      ]);
      if (responses.some((response) => !response.ok))
        throw new Error("Could not load transport billing records.");
      const [nextOrders, nextTrips, nextInvoices] = await Promise.all(
        responses.map((response) => response.json()),
      );
      if (version !== refreshVersion.current) return;
      setOrders(nextOrders);
      setTrips(nextTrips);
      setInvoices(nextInvoices);
      setLoadError("");
      setLoaded(true);
    } catch (cause) {
      if (version !== refreshVersion.current) return;
      setLoadError(
        cause instanceof Error
          ? cause.message
          : "Could not load transport billing records.",
      );
      throw cause;
    }
  }, []);
  useEffect(() => {
    void refresh().catch(() => {});
  }, [refresh]);

  function applyInvoice(invoice: Invoice) {
    // Ignore a poll started before the server accepted the write.
    refreshVersion.current += 1;
    setInvoices((current) =>
      current.some((item) => item.id === invoice.id)
        ? current.map((item) => (item.id === invoice.id ? invoice : item))
        : [invoice, ...current],
    );
  }

  async function createInvoice(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!draftOrder?.trip_id || busy) return;
    const fields = new FormData(event.currentTarget);
    const dueDate = fields.get("due_date");
    setBusy(draftOrder.id);
    setDraftError("");
    setNotice("");
    try {
      const invoice = await postInvoice(
        endpoint,
        {
          trip_id: draftOrder.trip_id,
          order_id: draftOrder.id,
          invoice_number: fields.get("invoice_number"),
          ...(dueDate ? { due_date: dueDate } : {}),
        },
        "Could not create the customer invoice.",
      );
      applyInvoice(invoice);
      setDraftOrder(null);
      setNotice(
        "Draft customer invoice created. Review the amount, then issue it to begin collection tracking.",
      );
      await refresh().catch(() => {});
    } catch (error) {
      setDraftError(
        error instanceof Error
          ? error.message
          : "Could not create the customer invoice.",
      );
    } finally {
      setBusy("");
    }
  }

  async function issueInvoice(invoice: Invoice) {
    if (busy) return;
    setBusy(invoice.id);
    setActionError("");
    setNotice("");
    try {
      const issued = await postInvoice(
        `${endpoint}/${invoice.id}/issue`,
        {},
        "Could not issue the invoice.",
      );
      applyInvoice(issued);
      setNotice(
        `Invoice ${issued.invoice_number} issued for collection tracking.`,
      );
      await refresh().catch(() => {});
    } catch (error) {
      setActionError(
        error instanceof Error ? error.message : "Could not issue the invoice.",
      );
    } finally {
      setBusy("");
    }
  }

  async function recordCollection(
    event: FormEvent<HTMLFormElement>,
    invoice: Invoice,
  ) {
    event.preventDefault();
    if (busy || !canCollect(invoice)) return;
    const form = event.currentTarget;
    const data = Object.fromEntries(new FormData(form).entries());
    if (!data.source_account_id) delete data.source_account_id;
    const payload = JSON.stringify(data);
    const previous = collectionIntents.current.get(invoice.id);
    const key =
      previous?.payload === payload ? previous.key : crypto.randomUUID();
    collectionIntents.current.set(invoice.id, { payload, key });
    setBusy(invoice.id);
    setCollectionError(null);
    setNotice("");
    try {
      const recorded = await postInvoice(
        `${endpoint}/${invoice.id}/collections`,
        { ...data, idempotency_key: key },
        "Could not record the collection.",
      );
      collectionIntents.current.delete(invoice.id);
      form.reset();
      applyInvoice(recorded);
      setNotice("Customer collection recorded.");
      await refresh().catch(() => {});
    } catch (error) {
      setCollectionError({
        invoiceId: invoice.id,
        message:
          error instanceof Error
            ? error.message
            : "Could not record the collection.",
      });
    } finally {
      setBusy("");
    }
  }

  const today = localDate();
  const invoicedOrderIds = new Set(invoices.map((invoice) => invoice.order.id));
  const tripById = new Map(trips.map((trip) => [trip.id, trip]));
  const readyOrders = orders.filter((order) => {
    const trip = order.trip_id ? tripById.get(order.trip_id) : null;
    return (
      order.status === "DELIVERED" &&
      !invoicedOrderIds.has(order.id) &&
      Number(order.agreed_amount) > 0 &&
      trip?.delivery_at &&
      (trip.delivery_proof_name || trip.delivery_signature_name)
    );
  });
  const readyOrdersPage = useListPagination(
    readyOrders,
    "",
    "Orders ready to invoice",
  );
  const query = search.trim().toLowerCase();
  const hasFilters = Boolean(query || statusFilter);
  const filteredInvoices = invoices.filter((invoice) => {
    const matchesStatus =
      !statusFilter ||
      (statusFilter === "OVERDUE"
        ? isOverdue(invoice, today)
        : invoice.status === statusFilter);
    return (
      matchesStatus &&
      [
        invoice.invoice_number,
        invoice.customer.name,
        invoice.order.order_number,
        invoice.trip.trip_number,
      ]
        .join(" ")
        .toLowerCase()
        .includes(query)
    );
  });
  const invoicesPage = useListPagination(
    filteredInvoices,
    `${query}:${statusFilter}`,
    "Customer invoice pages",
  );
  const outstandingTotal = invoices
    .filter(canCollect)
    .reduce((sum, invoice) => sum + Number(invoice.outstanding_amount), 0);
  const collectedTotal = invoices.reduce(
    (sum, invoice) => sum + Number(invoice.paid_amount),
    0,
  );
  const overdueCount = invoices.filter((invoice) =>
    isOverdue(invoice, today),
  ).length;
  const metrics = [
    {
      label: "Invoices",
      value: number.format(invoices.length),
      icon: FileText,
      tone: {},
    },
    {
      label: "Still to collect",
      value: money(outstandingTotal),
      icon: Wallet,
      tone: { bgcolor: "#F8ECD9", color: "#794310" },
    },
    {
      label: "Collected",
      value: money(collectedTotal),
      icon: CircleCheck,
      tone: { bgcolor: "#E2F0E5", color: "#174C35" },
    },
    {
      label: "Past due",
      value: number.format(overdueCount),
      icon: CircleAlert,
      tone: { bgcolor: "#F9E7E6", color: "#932F36" },
    },
  ];

  return (
    <Box
      component="main"
      sx={{
        minWidth: 0,
        flex: 1,
        display: "flex",
        flexDirection: "column",
        gap: { xs: 1.5, sm: 2 },
        px: { xs: 1.5, sm: 2.5, lg: 3 },
        py: { xs: 1.5, sm: 2.5 },
        bgcolor: "#FAF9F5",
        color: "#20372B",
        containerType: "inline-size",
        containerName: "customer-invoices",
      }}
    >
      <Box
        component="header"
        sx={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          flexWrap: "wrap",
          gap: 1.5,
          minHeight: { sm: 110 },
          borderRadius: 2.5,
          px: { xs: 2, sm: 3 },
          py: { xs: 2, sm: 2.5 },
          color: "#FFFFFF",
          background:
            "radial-gradient(ellipse at 92% 0%, #356147, transparent 61%), linear-gradient(110deg, #193B2B, #234A37)",
        }}
      >
        <Box>
          <Typography
            component="h1"
            sx={{
              fontSize: { xs: "1.5rem", sm: "2rem" },
              fontWeight: 750,
              letterSpacing: "-.035em",
              lineHeight: 1.15,
            }}
          >
            {t("Customer Invoices")}
          </Typography>
          <Typography sx={{ mt: 0.5, fontSize: ".875rem", color: "#D7E9DC" }}>
            {t(
              "Issue transport invoices and track customer payments and balances.",
            )}
          </Typography>
        </Box>
        <Button
          component={Link}
          href="/fleet/ready-to-bill"
          variant="contained"
          disableElevation
          endIcon={<ArrowRight size={16} aria-hidden />}
          sx={{
            bgcolor: "#ECF4E9",
            color: "#193B2B",
            "&:hover": { bgcolor: "#FFFFFF" },
          }}
        >
          {t("Open Ready to Bill")}
        </Button>
      </Box>

      <Box
        component="dl"
        aria-label={t("Invoice overview")}
        sx={{
          m: 0,
          display: "grid",
          gridTemplateColumns: "repeat(2, minmax(0, 1fr))",
          gap: { xs: 1, sm: 1.5 },
          "@container customer-invoices (min-width: 720px)": {
            gridTemplateColumns: "repeat(4, minmax(0, 1fr))",
          },
        }}
      >
        {metrics.map(({ label, value, icon: Icon, tone }) => (
          <Box
            key={label}
            sx={{
              ...panel,
              display: "flex",
              alignItems: "center",
              gap: 1,
              p: { xs: 1, sm: 1.5 },
            }}
          >
            <Box
              sx={{
                ...iconTile,
                width: { xs: 28, sm: 36 },
                height: { xs: 28, sm: 36 },
                ...tone,
              }}
            >
              <Icon size={17} aria-hidden />
            </Box>
            <Box sx={{ minWidth: 0 }}>
              <Typography component="dt" sx={{ ...muted, fontWeight: 650 }}>
                {label}
              </Typography>
              <Typography
                component="dd"
                sx={{
                  m: 0,
                  mt: 0.25,
                  fontSize: { xs: "1rem", sm: "1.25rem" },
                  fontWeight: 750,
                  lineHeight: 1.15,
                  overflowWrap: "anywhere",
                  fontVariantNumeric: "tabular-nums",
                }}
              >
                {loaded ? value : "—"}
              </Typography>
            </Box>
          </Box>
        ))}
      </Box>

      {loadError && (
        <Alert severity={loaded ? "warning" : "error"}>
          <ProviderMessage message={loadError} />
          {loaded ? t(" Showing the last loaded records.") : ""}
        </Alert>
      )}
      {actionError && (
        <Alert severity="error" onClose={() => setActionError("")}>
          <ProviderMessage message={actionError} />
        </Alert>
      )}
      {notice && (
        <Alert severity="success" onClose={() => setNotice("")}>
          <ProviderMessage message={notice} />
        </Alert>
      )}

      {loaded && (
        <Box
          component="details"
          sx={{
            ...panel,
            overflow: "hidden",
            "&[open] summary .manual-chevron": { transform: "rotate(180deg)" },
          }}
        >
          <Box
            component="summary"
            sx={{
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
              gap: 1,
              px: { xs: 1.5, sm: 2 },
              py: 1,
              listStyle: "none",
              cursor: "pointer",
              "&::-webkit-details-marker": { display: "none" },
              "&:hover": { bgcolor: "#F4F7F1" },
              "&:focus-visible": {
                outline: "2px solid #16734A",
                outlineOffset: -2,
              },
            }}
          >
            <Box
              component="span"
              sx={{ display: "flex", alignItems: "center", gap: 1 }}
            >
              <Box component="span" sx={iconTile}>
                <FilePlus size={17} aria-hidden />
              </Box>
              <Typography
                component="span"
                sx={{ fontSize: ".9375rem", fontWeight: 750 }}
              >
                {t("Manual invoice entry")}
              </Typography>
            </Box>
            <Box
              component="span"
              sx={{
                display: "flex",
                alignItems: "center",
                gap: 0.75,
                color: "#214735",
              }}
            >
              <Chip
                component="span"
                size="small"
                label={t("{value1} ready", {
                  value1: String(number.format(readyOrders.length)),
                })}
                sx={{ bgcolor: "#E5EFE6", color: "#214735", fontWeight: 700 }}
              />
              <ChevronDown className="manual-chevron" size={17} aria-hidden />
            </Box>
          </Box>
          {readyOrdersPage.rows.length ? (
            <>
              {readyOrdersPage.rows.map((order) => (
                <Box
                  component="article"
                  key={order.id}
                  sx={{
                    display: "grid",
                    gap: 1,
                    alignItems: "center",
                    px: { xs: 1.5, sm: 2 },
                    py: 1.25,
                    borderTop: "1px solid",
                    borderColor: "divider",
                    "@container customer-invoices (min-width: 720px)": {
                      gridTemplateColumns:
                        "minmax(0, 1fr) minmax(120px, .4fr) auto",
                    },
                  }}
                >
                  <Box sx={{ overflowWrap: "anywhere" }}>
                    <Typography
                      component="h3"
                      sx={{ fontSize: ".9375rem", fontWeight: 750 }}
                    >
                      {order.order_number} · {order.customer.name}
                    </Typography>
                    <Typography sx={muted}>
                      {order.origin} → {order.destination}
                      {t(" · Trip ")}
                      {tripById.get(order.trip_id ?? "")?.trip_number}
                    </Typography>
                  </Box>
                  <Box>
                    <Typography sx={muted}>{t("Agreed amount")}</Typography>
                    <Typography sx={{ fontSize: ".875rem", fontWeight: 750 }}>
                      {money(order.agreed_amount ?? "0")}
                    </Typography>
                  </Box>
                  <Button
                    size="small"
                    variant="outlined"
                    disabled={Boolean(busy)}
                    aria-haspopup="dialog"
                    sx={{ justifySelf: "start" }}
                    onClick={() => {
                      setDraftError("");
                      setDraftOrder(order);
                    }}
                  >
                    {t("Create draft invoice")}
                  </Button>
                </Box>
              ))}
              {readyOrders.length > 10 && readyOrdersPage.controls}
            </>
          ) : (
            <Typography
              sx={{
                ...muted,
                px: 2,
                py: 1.25,
                borderTop: "1px solid",
                borderColor: "divider",
              }}
            >
              {t(
                "No delivered orders with proof of delivery and an agreed amount are ready to invoice.",
              )}
            </Typography>
          )}
        </Box>
      )}

      <Box
        component="section"
        aria-labelledby="customer-invoice-register"
        aria-busy={!loaded && !loadError}
        sx={{ ...panel, overflow: "hidden" }}
      >
        <Box component="header" sx={{ p: { xs: 1.5, sm: 2 } }}>
          <Box
            sx={{
              display: "flex",
              flexWrap: "wrap",
              justifyContent: "space-between",
              alignItems: "center",
              gap: 1.25,
            }}
          >
            <Box>
              <Typography
                component="h2"
                id="customer-invoice-register"
                sx={{ fontSize: "1.0625rem", fontWeight: 750 }}
              >
                {t("Invoice register")}
              </Typography>
              {loaded && (
                <Typography aria-live="polite" sx={muted}>
                  {hasFilters
                    ? t("{value1} of {value2} invoices", {
                        value1: String(number.format(filteredInvoices.length)),
                        value2: String(number.format(invoices.length)),
                      })
                    : `${number.format(invoices.length)} ${invoices.length === 1 ? "invoice" : "invoices"}`}
                </Typography>
              )}
            </Box>
            <Box
              sx={{
                flex: "1 1 380px",
                display: "flex",
                flexWrap: "wrap",
                alignItems: "center",
                justifyContent: "flex-end",
                gap: 1,
              }}
            >
              <TextField
                size="small"
                value={search}
                onChange={(event) => setSearch(event.target.value)}
                placeholder={t("Invoice, customer, order, or trip")}
                slotProps={{
                  htmlInput: { "aria-label": "Search invoices" },
                  input: {
                    startAdornment: (
                      <InputAdornment position="start">
                        <Search size={16} aria-hidden />
                      </InputAdornment>
                    ),
                  },
                }}
                sx={{
                  minWidth: 0,
                  flex: "1 1 210px",
                  [wide]: { flex: "0 1 300px" },
                }}
              />
              <UiSelect
                value={statusFilter}
                onChange={(event) => setStatusFilter(event.target.value)}
                aria-label="Filter invoice status"
              >
                <option value="">{t("All statuses")}</option>
                <option value="OVERDUE">{t("Past due")}</option>
                {Object.entries(statuses).map(([key, status]) => (
                  <option key={key} value={key}>
                    {t(status.label)}
                  </option>
                ))}
              </UiSelect>
              {hasFilters && (
                <Button
                  size="small"
                  onClick={() => {
                    setSearch("");
                    setStatusFilter("");
                  }}
                >
                  {t("Clear filters")}
                </Button>
              )}
            </Box>
          </Box>
          <LiveData
            onRefresh={refresh}
            paused={Boolean(busy || draftOrder)}
            interval={20000}
            compact
          />
        </Box>
        {!loaded && !loadError ? (
          <ContentSkeleton
            variant="table"
            rows={5}
            label={t("Loading customer invoices")}
          />
        ) : invoicesPage.rows.length > 0 ? (
          <>
            <InvoiceRegister
              invoices={invoicesPage.rows}
              accounts={accounts}
              today={today}
              busy={busy}
              collectionError={collectionError}
              onIssue={issueInvoice}
              onCollect={recordCollection}
              onCreditNoteIssued={applyInvoice}
            />
            {filteredInvoices.length > 10 && invoicesPage.controls}
          </>
        ) : (
          <Box sx={{ borderTop: "1px solid", borderColor: "divider" }}>
            {!loaded ? (
              <EmptyState
                kind="error"
                title={t("Could not load invoices")}
                actionLabel={t("Retry")}
                onAction={() => void refresh().catch(() => {})}
              />
            ) : hasFilters ? (
              <EmptyState
                kind="search"
                title={t("No matching invoices")}
                description={t("Try a different invoice, customer, or status.")}
              />
            ) : (
              <EmptyState
                title={t("No customer invoices yet")}
                description={t(
                  "Invoices appear here after they are created from delivered orders.",
                )}
              />
            )}
          </Box>
        )}
      </Box>

      <Dialog
        open={Boolean(draftOrder)}
        onClose={() => {
          if (!busy) setDraftOrder(null);
        }}
        fullWidth
        maxWidth="sm"
        aria-labelledby="draft-invoice-title"
      >
        <DialogTitle
          id="draft-invoice-title"
          sx={{
            display: "flex",
            alignItems: "center",
            gap: 1.25,
            bgcolor: "#F4F7F1",
            color: "#20372B",
            fontWeight: 750,
          }}
        >
          <Box component="span" sx={iconTile}>
            <FilePlus size={18} aria-hidden />
          </Box>
          {t(" Create draft invoice")}
        </DialogTitle>
        <DialogContent dividers>
          {draftOrder && (
            <Box
              component="form"
              id="draft-invoice-form"
              key={draftOrder.id}
              onSubmit={createInvoice}
              sx={{ display: "grid", gap: 1.5 }}
            >
              <Typography sx={muted}>
                {draftOrder.order_number} · {draftOrder.customer.name} ·{" "}
                {money(draftOrder.agreed_amount ?? "0")}
              </Typography>
              {draftError && (
                <Alert severity="error">
                  <ProviderMessage message={draftError} />
                </Alert>
              )}
              <TextField
                autoFocus
                size="small"
                name="invoice_number"
                label={t("Customer invoice number")}
                defaultValue={`TR-${draftOrder.order_number}`}
                slotProps={{ htmlInput: { maxLength: 64 } }}
              />
              <TextField
                size="small"
                name="due_date"
                label={t("Payment due date")}
                type="date"
                slotProps={{ inputLabel: { shrink: true } }}
              />
            </Box>
          )}
        </DialogContent>
        <DialogActions sx={{ px: 3, py: 1.5 }}>
          <Button disabled={Boolean(busy)} onClick={() => setDraftOrder(null)}>
            {t("Cancel")}
          </Button>
          <Button
            type="submit"
            form="draft-invoice-form"
            variant="contained"
            disableElevation
            disabled={Boolean(busy)}
          >
            {busy ? t("Creating…") : t("Create draft")}
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
}
