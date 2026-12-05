"use client";
import { ProviderMessage } from "@/components/provider-message";
import { useLanguage } from "@/components/language-provider";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  Alert,
  Box,
  Button,
  ButtonBase,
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
  CircleCheck,
  ClipboardList,
  Pencil,
  Plus,
  RefreshCw,
  Search,
  UserRoundMinus,
  UsersRound,
} from "lucide-react";
import { ContentSkeleton } from "@/components/content-skeleton";
import { EmptyState } from "@/components/empty-state";
import Link from "next/link";
import { useListPagination } from "@/components/list-pagination";
import { apiFetch } from "@/lib/api";

type Customer = {
  id: string;
  name: string;
  contact_name: string;
  email: string;
  phone: string;
  gstin: string;
  billing_address: string;
  status: string;
  notes: string;
  dock_free_minutes: number | null;
  detention_rate_per_hour: string | null;
};
type DialogView = "add" | "edit" | "details" | "terms";
const statuses = [
  { value: "", label: "All customers", icon: UsersRound, tone: {} },
  {
    value: "ACTIVE",
    label: "Active customers",
    icon: CircleCheck,
    tone: { bgcolor: "#E2F0E5", color: "#174C35" },
  },
  {
    value: "INACTIVE",
    label: "Inactive customers",
    icon: UserRoundMinus,
    tone: { bgcolor: "#EEF0ED", color: "#48564D" },
  },
] as const;
const currency = new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
});

const number = new Intl.NumberFormat("en-IN");
const panel = {
  minWidth: 0,
  bgcolor: "#FFFFFF",
  border: "1px solid",
  borderColor: "divider",
  borderRadius: 2.5,
  boxShadow: "0 2px 6px #20372B08",
};
const muted = { color: "#53685C", fontSize: ".8125rem", lineHeight: 1.45 };
const iconTile = {
  width: 36,
  height: 36,
  display: "grid",
  placeItems: "center",
  flexShrink: 0,
  borderRadius: 2,
  bgcolor: "#E5EFE6",
  color: "#214735",
};
const wide = "@container fleet-customers (min-width: 1030px)";
const registerRow = {
  display: "grid",
  gridTemplateColumns: "repeat(2, minmax(0, 1fr))",
  alignItems: "start",
  px: { xs: 1.5, sm: 2 },
  gap: { xs: 1, sm: 1.5 },
  [wide]: {
    gridTemplateColumns:
      "minmax(0, 1.2fr) minmax(0, 1.35fr) minmax(0, .9fr) minmax(0, 1fr) 205px",
    alignItems: "center",
  },
};
const mobileLabel = {
  ...muted,
  fontSize: ".75rem",
  fontWeight: 700,
  [wide]: { display: "none" },
};
const dialogGrid = {
  display: "grid",
  gridTemplateColumns: {
    xs: "minmax(0, 1fr)",
    sm: "repeat(2, minmax(0, 1fr))",
  },
  gap: 1.25,
};

function responseError(data: Record<string, unknown> | null, fallback: string) {
  if (!data) return fallback;
  if (typeof data.error === "string") return data.error;
  if (typeof data.detail === "string") return data.detail;
  return (
    Object.entries(data)
      .flatMap(([field, errors]) =>
        Array.isArray(errors)
          ? errors
              .filter((value) => typeof value === "string")
              .map((value) => `${field.replaceAll("_", " ")}: ${value}`)
          : [],
      )
      .join(" ") || fallback
  );
}

export default function FleetCustomersPage() {
  const { t } = useLanguage();
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [loading, setLoading] = useState(true);
  const [loaded, setLoaded] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [dialogError, setDialogError] = useState("");
  const [notice, setNotice] = useState("");
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [view, setView] = useState<DialogView | null>(null);
  const [selectedId, setSelectedId] = useState("");
  const selected = customers.find((customer) => customer.id === selectedId);

  const refresh = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const response = await apiFetch("/fleet/customers");
      const result = await response.json().catch(() => null);
      if (!response.ok || !Array.isArray(result))
        throw new Error(responseError(result, "Could not load customers."));
      setCustomers(result);
      setLoaded(true);
    } catch (cause) {
      setError(
        cause instanceof Error ? cause.message : "Could not load customers.",
      );
    } finally {
      setLoading(false);
    }
  }, []);
  useEffect(() => {
    void refresh();
  }, [refresh]);

  function openDialog(next: DialogView, customer?: Customer) {
    setDialogError("");
    setSelectedId(customer?.id || "");
    setView(next);
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy || (view !== "add" && view !== "edit" && view !== "terms")) return;
    const form = new FormData(event.currentTarget);
    const creating = view === "add";
    if (!creating && !selected) return;
    const free = form.get("free");
    const data =
      view !== "terms"
        ? Object.fromEntries(form.entries())
        : {
            dock_free_minutes: free === "" ? null : Number(free),
            detention_rate_per_hour: form.get("rate") || null,
          };
    setBusy(true);
    setDialogError("");
    setNotice("");
    try {
      const response = await apiFetch(
        creating ? "/fleet/customers" : `/fleet/customers/${selected?.id}`,
        {
          method: creating ? "POST" : "PATCH",
          body: JSON.stringify(data),
        },
      );
      const result = await response.json().catch(() => null);
      if (!response.ok)
        throw new Error(
          responseError(
            result,
            view === "terms"
              ? "Could not save waiting charges."
              : "Could not save customer.",
          ),
        );
      if (creating) {
        setCustomers((current) =>
          [...current, result].sort((a, b) => a.name.localeCompare(b.name)),
        );
        setStatus("");
        setSearch("");
        setNotice(`${result.name} was added to the directory.`);
        openDialog("details", result);
      } else {
        setCustomers((current) =>
          current.map((customer) =>
            customer.id === result.id ? result : customer,
          ),
        );
        setNotice(
          view === "terms"
            ? "Waiting charges saved for future check-ins."
            : `${result.name}’s contact and billing details were updated.`,
        );
        setView(null);
      }
    } catch (cause) {
      setDialogError(
        cause instanceof Error
          ? cause.message
          : "Could not save customer information.",
      );
    } finally {
      setBusy(false);
    }
  }

  const query = search.trim().toLowerCase();
  const filtered = customers.filter(
    (customer) =>
      (!status || customer.status === status) &&
      [
        customer.name,
        customer.contact_name,
        customer.email,
        customer.phone,
        customer.gstin,
      ]
        .join(" ")
        .toLowerCase()
        .includes(query),
  );
  const page = useListPagination(
    filtered,
    `${query}:${status}`,
    "Customer directory pages",
  );
  const activeCount = customers.filter(
    (customer) => customer.status === "ACTIVE",
  ).length;

  const counts = {
    "": customers.length,
    ACTIVE: activeCount,
    INACTIVE: customers.filter((customer) => customer.status === "INACTIVE")
      .length,
  };
  const hasFilters = Boolean(status || query);
  const clearFilters = () => {
    setStatus("");
    setSearch("");
  };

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
        containerName: "fleet-customers",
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
            {t("Customers")}
          </Typography>
          <Typography sx={{ mt: 0.5, fontSize: ".875rem", color: "#D7E9DC" }}>
            {t(
              "Manage contacts, billing details, and dock waiting charges for transport customers.",
            )}
          </Typography>
        </Box>
        <Box sx={{ display: "flex", flexWrap: "wrap", gap: 1 }}>
          <Button
            variant="outlined"
            startIcon={<RefreshCw size={16} aria-hidden />}
            disabled={loading || busy}
            onClick={() => void refresh()}
            sx={{
              color: "#FFFFFF",
              borderColor: "#86A592",
              "&:hover": { bgcolor: "#FFFFFF18" },
              "&.Mui-disabled": { color: "#CADAD0", borderColor: "#6E927C" },
            }}
          >
            {loading && loaded ? t("Refreshing…") : t("Refresh")}
          </Button>
          <Button
            component={Link}
            href="/fleet/orders"
            variant="outlined"
            startIcon={<ClipboardList size={16} aria-hidden />}
            sx={{
              color: "#FFFFFF",
              borderColor: "#86A592",
              "&:hover": { bgcolor: "#FFFFFF18" },
            }}
          >
            {t("Transport orders")}
          </Button>
          <Button
            variant="contained"
            disableElevation
            startIcon={<Plus size={17} aria-hidden />}
            disabled={loading || busy}
            onClick={() => openDialog("add")}
            aria-haspopup="dialog"
            sx={{
              bgcolor: "#ECF4E9",
              color: "#193B2B",
              "&:hover": { bgcolor: "#FFFFFF" },
              "&.Mui-disabled": { bgcolor: "#FFFFFF20", color: "#CADAD0" },
            }}
          >
            {t("Add customer")}
          </Button>
        </Box>
      </Box>

      <Box
        role="group"
        aria-label={t("Filter customers by status")}
        sx={{
          display: "grid",
          gridTemplateColumns: "repeat(2, minmax(0, 1fr))",
          gap: { xs: 1, sm: 1.5 },
          "@container fleet-customers (min-width: 500px)": {
            gridTemplateColumns: "repeat(3, minmax(0, 1fr))",
          },
        }}
      >
        {statuses.map(({ value, label, icon: Icon, tone }) => (
          <ButtonBase
            key={value}
            type="button"
            disabled={!loaded}
            aria-pressed={status === value}
            onClick={() => setStatus(value)}
            sx={{
              ...panel,
              minHeight: 62,
              justifyContent: "flex-start",
              gap: 1,
              p: { xs: 1, sm: 1.5 },
              textAlign: "left",
              "&:hover": { bgcolor: "#F4F7F0" },
              "&[aria-pressed=true]": {
                bgcolor: "#F0F7EF",
                borderColor: "#ABCBB5",
                boxShadow: "inset 0 -2px #16734A",
              },
              "&.Mui-focusVisible": {
                outline: "2px solid #16734A",
                outlineOffset: -2,
              },
            }}
          >
            <Box
              component="span"
              sx={{
                ...iconTile,
                width: { xs: 28, sm: 36 },
                height: { xs: 28, sm: 36 },
                ...tone,
              }}
            >
              <Icon size={17} aria-hidden />
            </Box>
            <Box component="span" sx={{ minWidth: 0 }}>
              <Typography
                component="span"
                sx={{ ...muted, display: "block", fontWeight: 650 }}
              >
                {label}
              </Typography>
              <Typography
                component="span"
                sx={{
                  display: "block",
                  mt: 0.25,
                  fontSize: "1.25rem",
                  fontWeight: 750,
                  lineHeight: 1.1,
                  fontVariantNumeric: "tabular-nums",
                }}
              >
                {loaded ? number.format(counts[value]) : "—"}
              </Typography>
            </Box>
          </ButtonBase>
        ))}
      </Box>

      {error && (
        <Alert severity={loaded ? "warning" : "error"}>
          <ProviderMessage message={error} />
          {loaded ? t(" Showing the previously loaded customers.") : ""}
        </Alert>
      )}
      {notice && (
        <Alert severity="success" onClose={() => setNotice("")}>
          <ProviderMessage message={notice} />
        </Alert>
      )}

      <Box
        component="section"
        aria-labelledby="customer-directory"
        aria-busy={loading}
        sx={{ ...panel, overflow: "hidden" }}
      >
        <Box
          component="header"
          sx={{
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            flexWrap: "wrap",
            gap: 1.25,
            p: { xs: 1.5, sm: 2 },
          }}
        >
          <Box>
            <Typography
              id="customer-directory"
              component="h2"
              sx={{ fontSize: "1.0625rem", fontWeight: 750 }}
            >
              {t("Customer directory")}
            </Typography>
            {loaded && (
              <Typography aria-live="polite" sx={muted}>
                {hasFilters
                  ? t("{value1} of {value2} customers", {
                      value1: String(number.format(filtered.length)),
                      value2: String(number.format(customers.length)),
                    })
                  : `${number.format(customers.length)} ${customers.length === 1 ? "customer" : "customers"}`}
              </Typography>
            )}
          </Box>
          <Box
            sx={{
              flex: "1 1 300px",
              display: "flex",
              justifyContent: "flex-end",
              alignItems: "center",
              flexWrap: "wrap",
              gap: 1,
            }}
          >
            <TextField
              size="small"
              placeholder={t("Name, contact, phone, or GSTIN")}
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              slotProps={{
                htmlInput: { "aria-label": "Search customers" },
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
                flex: "1 1 200px",
                [wide]: { flex: "0 1 320px" },
              }}
            />
            {hasFilters && (
              <Button size="small" onClick={clearFilters}>
                {t("Clear filters")}
              </Button>
            )}
          </Box>
        </Box>
        {loading && !loaded ? (
          <ContentSkeleton
            variant="table"
            rows={5}
            label={t("Loading customer directory")}
          />
        ) : page.rows.length > 0 ? (
          <>
            <Box
              role="table"
              aria-labelledby="customer-directory"
              sx={{ borderTop: "1px solid", borderColor: "divider" }}
            >
              <Box
                role="rowgroup"
                sx={{
                  position: "absolute",
                  width: "1px",
                  height: "1px",
                  overflow: "hidden",
                  clipPath: "inset(50%)",
                  [wide]: {
                    position: "static",
                    width: "auto",
                    height: "auto",
                    clipPath: "none",
                  },
                }}
              >
                <Box
                  role="row"
                  sx={{
                    ...registerRow,
                    py: 0.9,
                    bgcolor: "#F4F7F1",
                    color: "#53685C",
                    fontSize: ".8125rem",
                    fontWeight: 700,
                  }}
                >
                  {[
                    "Customer",
                    "Contact",
                    "GSTIN",
                    "Waiting charges",
                    "Actions",
                  ].map((label) => (
                    <Box role="columnheader" key={label}>
                      {label}
                    </Box>
                  ))}
                </Box>
              </Box>
              <Box role="rowgroup">
                {page.rows.map((customer) => (
                  <CustomerRow
                    key={customer.id}
                    customer={customer}
                    busy={loading || busy}
                    onOpen={openDialog}
                  />
                ))}
              </Box>
            </Box>
            {filtered.length > 10 && page.controls}
          </>
        ) : (
          <Box sx={{ borderTop: "1px solid", borderColor: "divider" }}>
            {!loaded ? (
              <EmptyState
                kind="error"
                title={t("Could not load customers")}
                actionLabel={t("Retry")}
                onAction={() => void refresh()}
              />
            ) : hasFilters ? (
              <EmptyState
                kind="search"
                title={t("No matching customers")}
                description={t("Try another name, contact, GSTIN, or status.")}
              />
            ) : (
              <EmptyState
                title={t("No customers yet")}
                description={t(
                  "Add a customer to start creating transport orders.",
                )}
              />
            )}
          </Box>
        )}
      </Box>

      <CustomerDialog
        view={view}
        selected={selected}
        busy={busy}
        loading={loading}
        error={dialogError}
        onSave={save}
        onChangeView={(next) => {
          setDialogError("");
          setView(next);
        }}
      />
    </Box>
  );
}

function formattedTerms(customer: Customer) {
  return {
    free:
      customer.dock_free_minutes == null
        ? "Workspace default"
        : `${number.format(customer.dock_free_minutes)} min`,
    rate:
      customer.detention_rate_per_hour == null
        ? "Workspace default"
        : `${currency.format(Number(customer.detention_rate_per_hour))} per hour`,
  };
}

function CustomerRow({
  customer,
  busy,
  onOpen,
}: {
  customer: Customer;
  busy: boolean;
  onOpen: (view: DialogView, customer: Customer) => void;
}) {
  const { t } = useLanguage();
  const active = customer.status === "ACTIVE";
  const hasContact = Boolean(
    customer.contact_name || customer.phone || customer.email,
  );
  const terms = formattedTerms(customer);
  return (
    <Box
      role="row"
      sx={{
        ...registerRow,
        py: 1.25,
        overflowWrap: "anywhere",
        "& + &": { borderTop: "1px solid", borderColor: "divider" },
        [wide]: {
          ...registerRow[wide],
          py: 1.1,
          "&:hover": { bgcolor: "#F8FAF6" },
        },
      }}
    >
      <Box
        role="rowheader"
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
          <UsersRound size={17} aria-hidden />
        </Box>
        <Box>
          <Typography sx={{ fontSize: ".9375rem", fontWeight: 750 }}>
            {customer.name}
          </Typography>
          <Chip
            size="small"
            label={active ? t("Active") : t("Inactive")}
            sx={{
              mt: 0.25,
              bgcolor: active ? "#E2F0E5" : "#EEF0ED",
              color: active ? "#174C35" : "#48564D",
              fontWeight: 700,
            }}
          />
        </Box>
      </Box>
      <Box role="cell" sx={{ minWidth: 0 }}>
        <Typography aria-hidden sx={mobileLabel}>
          {t("Contact")}
        </Typography>
        {customer.contact_name && (
          <Typography sx={{ fontSize: ".875rem", fontWeight: 650 }}>
            {customer.contact_name}
          </Typography>
        )}
        {customer.phone && <Typography sx={muted}>{customer.phone}</Typography>}
        {customer.email && <Typography sx={muted}>{customer.email}</Typography>}
        {!hasContact && (
          <Typography sx={muted}>{t("No contact details")}</Typography>
        )}
      </Box>
      <Box role="cell" sx={{ minWidth: 0 }}>
        <Typography aria-hidden sx={mobileLabel}>
          GSTIN
        </Typography>
        <Typography
          sx={{
            fontSize: ".8125rem",
            fontWeight: 650,
            fontVariantNumeric: "tabular-nums",
          }}
        >
          {customer.gstin || "—"}
        </Typography>
      </Box>
      <Box
        role="cell"
        sx={{
          minWidth: 0,
          gridColumn: "1 / -1",
          [wide]: { gridColumn: "auto" },
        }}
      >
        <Typography aria-hidden sx={mobileLabel}>
          {t("Waiting charges")}
        </Typography>
        {customer.dock_free_minutes == null &&
        customer.detention_rate_per_hour == null ? (
          <Typography sx={muted}>{t("Workspace defaults")}</Typography>
        ) : (
          <>
            <Typography sx={muted}>
              {t("Free time · ")}
              {terms.free}
            </Typography>
            <Typography sx={muted}>
              {t("Charge · ")}
              {terms.rate}
            </Typography>
          </>
        )}
      </Box>
      <Box
        role="cell"
        sx={{
          display: "flex",
          flexWrap: "wrap",
          alignItems: "center",
          gap: 0.5,
          gridColumn: "1 / -1",
          [wide]: { gridColumn: "auto" },
        }}
      >
        <Button
          size="small"
          onClick={() => onOpen("details", customer)}
          aria-label={t("View details for {value1}", {
            value1: String(customer.name),
          })}
          aria-haspopup="dialog"
        >
          {t("View details")}
        </Button>
        <Button
          size="small"
          variant="outlined"
          startIcon={<Pencil size={14} aria-hidden />}
          disabled={busy}
          onClick={() => onOpen("edit", customer)}
          aria-label={t("Edit customer {value1}", {
            value1: String(customer.name),
          })}
          aria-haspopup="dialog"
        >
          {t("Edit customer")}
        </Button>
      </Box>
    </Box>
  );
}

function CustomerDialog({
  view,
  selected,
  busy,
  loading,
  error,
  onSave,
  onChangeView,
}: {
  view: DialogView | null;
  selected?: Customer;
  busy: boolean;
  loading: boolean;
  error: string;
  onSave: (event: FormEvent<HTMLFormElement>) => Promise<void>;
  onChangeView: (view: DialogView | null) => void;
}) {
  const { t } = useLanguage();
  const title =
    view === "add"
      ? "Add customer"
      : view === "edit"
        ? "Edit customer"
        : view === "terms"
          ? "Edit waiting charges"
          : selected?.name || "Customer details";
  const terms = selected && formattedTerms(selected);
  return (
    <Dialog
      open={Boolean(view)}
      onClose={() => {
        if (!busy) onChangeView(null);
      }}
      fullWidth
      maxWidth="sm"
      aria-labelledby="customer-dialog-title"
    >
      <DialogTitle
        id="customer-dialog-title"
        sx={{
          display: "flex",
          alignItems: "center",
          gap: 1.25,
          bgcolor: "#F4F7F1",
          color: "#20372B",
          fontWeight: 750,
          overflowWrap: "anywhere",
        }}
      >
        <Box component="span" sx={iconTile}>
          <UsersRound size={18} aria-hidden />
        </Box>
        {title}
      </DialogTitle>
      <DialogContent dividers>
        {error && (
          <Alert severity="error" sx={{ mb: 1.5 }}>
            <ProviderMessage message={error} />
          </Alert>
        )}
        {(view === "add" || (view === "edit" && selected)) && (
          <Box
            id="customer-form"
            key={`${view}:${selected?.id ?? ""}`}
            component="form"
            onSubmit={onSave}
            sx={dialogGrid}
          >
            {view === "add" ? (
              <TextField
                autoFocus
                required
                size="small"
                label={t("Business or customer name")}
                name="name"
                slotProps={{ htmlInput: { maxLength: 180 } }}
                sx={{ gridColumn: "1 / -1" }}
              />
            ) : (
              <Typography
                sx={{
                  gridColumn: "1 / -1",
                  fontSize: ".9375rem",
                  fontWeight: 700,
                }}
              >
                {selected?.name}
              </Typography>
            )}
            <TextField
              autoFocus={view === "edit"}
              size="small"
              label={t("Contact person")}
              name="contact_name"
              defaultValue={selected?.contact_name ?? ""}
              slotProps={{ htmlInput: { maxLength: 160 } }}
              sx={{ gridColumn: "1 / -1" }}
            />
            <TextField
              fullWidth
              size="small"
              label={t("Phone")}
              name="phone"
              type="tel"
              defaultValue={selected?.phone ?? ""}
              slotProps={{ htmlInput: { maxLength: 32 } }}
            />
            <TextField
              fullWidth
              size="small"
              label={t("Email")}
              name="email"
              type="email"
              defaultValue={selected?.email ?? ""}
            />
            <TextField
              size="small"
              label="GSTIN"
              name="gstin"
              defaultValue={selected?.gstin ?? ""}
              slotProps={{ htmlInput: { maxLength: 15 } }}
            />
            <TextField
              size="small"
              label={t("Billing address")}
              name="billing_address"
              defaultValue={selected?.billing_address ?? ""}
              multiline
              minRows={2}
              sx={{ gridColumn: "1 / -1" }}
            />
            {view === "add" && (
              <TextField
                size="small"
                label={t("Notes")}
                name="notes"
                multiline
                minRows={2}
                sx={{ gridColumn: "1 / -1" }}
              />
            )}
          </Box>
        )}
        {view === "details" && selected && terms && (
          <Box sx={{ display: "grid", gap: 1.5 }}>
            <Box component="dl" sx={{ ...dialogGrid, m: 0 }}>
              {[
                ["Contact person", selected.contact_name],
                ["Phone", selected.phone],
                ["Email", selected.email],
                ["GSTIN", selected.gstin],
                ["Billing address", selected.billing_address],
                ["Notes", selected.notes],
              ].map(([label, value]) => (
                <Box
                  key={label}
                  sx={{
                    minWidth: 0,
                    p: 1,
                    borderRadius: 1.5,
                    border: "1px solid",
                    borderColor: "divider",
                    bgcolor: "#FAFBF8",
                  }}
                >
                  <Typography component="dt" sx={muted}>
                    {label}
                  </Typography>
                  <Typography
                    component="dd"
                    sx={{
                      m: 0,
                      fontSize: ".875rem",
                      whiteSpace: "pre-wrap",
                      overflowWrap: "anywhere",
                    }}
                  >
                    {value || t("Not added")}
                  </Typography>
                </Box>
              ))}
            </Box>
            <Box
              sx={{
                bgcolor: "#F0F7EF",
                border: "1px solid #DCE8DA",
                borderRadius: 2,
                p: 1.25,
              }}
            >
              <Typography
                component="h3"
                sx={{ fontSize: ".9375rem", fontWeight: 750, mb: 0.75 }}
              >
                {t("Waiting charges")}
              </Typography>
              <Box component="dl" sx={{ ...dialogGrid, m: 0 }}>
                <Box>
                  <Typography component="dt" sx={muted}>
                    {t("Free waiting time")}
                  </Typography>
                  <Typography
                    component="dd"
                    sx={{ m: 0, fontSize: ".875rem", fontWeight: 700 }}
                  >
                    {terms.free}
                  </Typography>
                </Box>
                <Box>
                  <Typography component="dt" sx={muted}>
                    {t("Charge after free time")}
                  </Typography>
                  <Typography
                    component="dd"
                    sx={{ m: 0, fontSize: ".875rem", fontWeight: 700 }}
                  >
                    {terms.rate}
                  </Typography>
                </Box>
              </Box>
            </Box>
          </Box>
        )}
        {view === "terms" && selected && (
          <Box
            id="customer-form"
            key={selected.id}
            component="form"
            onSubmit={onSave}
            sx={dialogGrid}
          >
            <Box sx={{ gridColumn: "1 / -1" }}>
              <Typography sx={{ fontSize: ".9375rem", fontWeight: 750 }}>
                {selected.name}
              </Typography>
              <Typography sx={muted}>
                {t(
                  "These terms apply to new dock check-ins. Leave a field blank to use the workspace default.",
                )}
              </Typography>
            </Box>
            <TextField
              size="small"
              type="number"
              label={t("Free waiting time (minutes)")}
              name="free"
              defaultValue={selected.dock_free_minutes ?? ""}
              slotProps={{ htmlInput: { min: 0, max: 1440, step: 1 } }}
            />
            <TextField
              size="small"
              type="number"
              label={t("Waiting charge (₹ per hour)")}
              name="rate"
              defaultValue={selected.detention_rate_per_hour ?? ""}
              slotProps={{ htmlInput: { min: 0, max: 100000, step: 0.01 } }}
            />
          </Box>
        )}
      </DialogContent>
      <DialogActions sx={{ px: 3, py: 1.5 }}>
        <Button
          disabled={busy}
          onClick={() => onChangeView(view === "terms" ? "details" : null)}
        >
          {view === "details" ? t("Close") : t("Cancel")}
        </Button>
        {view === "details" ? (
          <Button
            variant="contained"
            disableElevation
            disabled={loading || busy || !selected}
            onClick={() => onChangeView("terms")}
          >
            {t("Edit waiting charges")}
          </Button>
        ) : (
          <Button
            variant="contained"
            disableElevation
            type="submit"
            form="customer-form"
            disabled={busy}
          >
            {busy
              ? t("Saving…")
              : view === "edit"
                ? t("Save changes")
                : view === "terms"
                  ? t("Save waiting charges")
                  : t("Save customer")}
          </Button>
        )}
      </DialogActions>
    </Dialog>
  );
}
