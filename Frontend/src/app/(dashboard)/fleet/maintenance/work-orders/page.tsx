"use client";
import { ProviderMessage } from "@/components/provider-message";
import { useLanguage } from "@/components/language-provider";

import Link from "next/link";
import { useEffect, useState, type FormEvent, type ReactNode } from "react";
import {
  ArrowLeft,
  ArrowRight,
  CalendarDays,
  RefreshCw,
  Search,
  Wrench,
} from "lucide-react";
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
import { ContentSkeleton } from "@/components/content-skeleton";
import { EmptyState } from "@/components/empty-state";
import { UiForm, UiInput, UiLabel, UiTextarea } from "@/components/product-ui";
import { apiFetch } from "@/lib/api";

type Status = "DRAFT" | "APPROVED" | "COMPLETED" | "CANCELLED";
type WorkOrder = {
  id: string;
  truck: string;
  description: string;
  category: string;
  status: Status;
  source_service_date: string;
  due_odometer_km: string;
  trigger_odometer_km: string;
  starts_at: string | null;
  ends_at: string | null;
  workshop: string;
  notes: string;
  cancellation_reason: string;
  completed_service_id: string | null;
};
type Page = {
  count: number;
  next: string | null;
  previous: string | null;
  results: WorkOrder[];
  permissions: { edit: boolean; approve: boolean; complete: boolean };
};
type Action =
  "schedule" | "approve" | "reschedule" | "complete" | "cancel" | "reopen";

const endpoint = "/fleet/maintenance/work-orders";
const states = {
  DRAFT: { label: "Draft", bgcolor: "#F8ECD9", color: "#794310" },
  APPROVED: { label: "Booked", bgcolor: "#E9F0F4", color: "#31586A" },
  COMPLETED: { label: "Completed", bgcolor: "#E2F0E5", color: "#174C35" },
  CANCELLED: { label: "Cancelled", bgcolor: "#EEF0ED", color: "#48564D" },
} satisfies Record<Status, { label: string; bgcolor: string; color: string }>;

const statusFilters: { value: Status | ""; label: string }[] = [
  { value: "", label: "All statuses" },
  { value: "DRAFT", label: states.DRAFT.label },
  { value: "APPROVED", label: states.APPROVED.label },
  { value: "COMPLETED", label: states.COMPLETED.label },
  { value: "CANCELLED", label: states.CANCELLED.label },
];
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
const wide = "@container work-orders (min-width: 850px)";
const serviceDate = new Intl.DateTimeFormat("en-IN", {
  dateStyle: "medium",
  timeZone: "UTC",
});
const labels: Record<Action, string> = {
  schedule: "Set workshop window",
  approve: "Approve booking",
  complete: "Record completed service",
  reschedule: "Reschedule booking",
  cancel: "Cancel work order",
  reopen: "Reopen draft",
};
const km = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 2 });
const time = (value: string) =>
  new Date(value).toLocaleString("en-IN", {
    dateStyle: "medium",
    timeStyle: "short",
  });
const localInput = (value: string | null) => {
  if (!value) return "";
  const date = new Date(value);
  return new Date(date.getTime() - date.getTimezoneOffset() * 60_000)
    .toISOString()
    .slice(0, 16);
};

async function request<T>(path: string, payload?: object): Promise<T> {
  const response = await apiFetch(
    path,
    payload
      ? { method: "POST", body: JSON.stringify(payload) }
      : { cache: "no-store" },
  );
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const message = data?.error?.message ?? data?.error ?? data?.detail;
    const fields =
      data && typeof data === "object"
        ? Object.values(data)
            .flat()
            .filter((value) => typeof value === "string")
            .join(" ")
        : "";
    throw new Error(
      typeof message === "string"
        ? message
        : fields || "Could not update maintenance work orders.",
    );
  }
  return data as T;
}

export default function MaintenanceWorkOrdersPage() {
  const { t } = useLanguage();
  const [data, setData] = useState<Page | null>(null);
  const [page, setPage] = useState(1);
  const [status, setStatus] = useState<Status | "">("");
  const [search, setSearch] = useState("");
  const [query, setQuery] = useState("");
  const [reload, setReload] = useState(0);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [actionError, setActionError] = useState("");
  const [message, setMessage] = useState("");
  const [selection, setSelection] = useState<{
    order: WorkOrder;
    action: Action;
  } | null>(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError("");
    const params = new URLSearchParams({
      page: String(page),
      status,
      q: query,
    });
    request<Page>(`${endpoint}?${params}`)
      .then((result) => {
        if (active) setData(result);
      })
      .catch((cause) => {
        if (active) setError(cause.message);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [page, status, query, reload]);

  async function scan() {
    setBusy(true);
    setMessage("");
    setError("");
    try {
      const result = await request<{ drafts_created: number }>(
        `${endpoint}/scan`,
        {},
      );
      const count = result.drafts_created;
      setMessage(
        count
          ? `Created ${count} maintenance draft${count === 1 ? "" : "s"}.`
          : "No new kilometre reminders are due.",
      );
      setStatus("");
      setPage(1);
      setReload((value) => value + 1);
    } catch (cause) {
      setError(
        cause instanceof Error
          ? cause.message
          : "Could not scan service reminders.",
      );
    } finally {
      setBusy(false);
    }
  }

  function choose(order: WorkOrder, action: Action) {
    setActionError("");
    setSelection({ order, action });
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selection || busy) return;
    const { order, action } = selection;
    const values = new FormData(event.currentTarget);
    const payload = Object.fromEntries(values.entries()) as Record<
      string,
      string
    >;
    if (!payload.next_due_odometer_km) delete payload.next_due_odometer_km;
    setBusy(true);
    setActionError("");
    setMessage("");
    try {
      if (
        action === "schedule" ||
        action === "approve" ||
        action === "reschedule"
      ) {
        payload.starts_at = new Date(payload.starts_at).toISOString();
        payload.ends_at = new Date(payload.ends_at).toISOString();
      }
      await request(`${endpoint}/${order.id}/${action}`, payload);
      const feedback = {
        schedule: "Workshop window saved for review.",
        approve: "Booking approved. Dispatch now checks this window.",
        reschedule: "Booking moved to the new workshop window.",
        complete:
          "Service recorded in maintenance history. The booking window has been released.",
        cancel: "Work order cancelled.",
        reopen: "Work order reopened as a draft.",
      };
      setMessage(feedback[action]);
      setSelection(null);
      setPage(1);
      setReload((value) => value + 1);
    } catch (cause) {
      setActionError(
        cause instanceof Error
          ? cause.message
          : "Could not save this work order.",
      );
    } finally {
      setBusy(false);
    }
  }

  const permissions = data?.permissions;
  const filtered = Boolean(status || query);
  const scanning = busy && !selection;

  function clearFilters() {
    setSearch("");
    setQuery("");
    setStatus("");
    setPage(1);
  }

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
        containerName: "work-orders",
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
          <Button
            component={Link}
            href="/fleet/maintenance"
            size="small"
            startIcon={<ArrowLeft size={15} aria-hidden />}
            sx={{
              color: "#D7E9DC",
              px: 0,
              mb: 0.5,
              "&:hover": { color: "#FFFFFF", bgcolor: "transparent" },
            }}
          >
            {t("Maintenance history")}
          </Button>
          <Typography
            component="h1"
            sx={{
              fontSize: { xs: "1.5rem", sm: "2rem" },
              fontWeight: 750,
              letterSpacing: "-.035em",
              lineHeight: 1.15,
            }}
          >
            {t("Maintenance Work Orders")}
          </Typography>
          <Typography sx={{ mt: 0.5, fontSize: ".875rem", color: "#D7E9DC" }}>
            {t(
              "Review kilometre-based service drafts and book workshop time around dispatch.",
            )}
          </Typography>
        </Box>
        {permissions?.complete && (
          <Button
            type="button"
            variant="contained"
            disableElevation
            disabled={busy || loading}
            onClick={() => void scan()}
            startIcon={<RefreshCw size={16} aria-hidden />}
            sx={{
              bgcolor: "#ECF4E9",
              color: "#193B2B",
              "&:hover": { bgcolor: "#FFFFFF" },
              "&.Mui-disabled": { bgcolor: "#FFFFFF20", color: "#CADAD0" },
            }}
          >
            {scanning ? t("Scanning…") : t("Scan due services")}
          </Button>
        )}
      </Box>

      {message && (
        <Alert severity="success" onClose={() => setMessage("")}>
          <ProviderMessage message={message} />
        </Alert>
      )}
      {error && (
        <Alert
          severity="error"
          action={
            <Button
              color="inherit"
              size="small"
              disabled={busy || loading}
              onClick={() => setReload((value) => value + 1)}
            >
              {t("Refresh list")}
            </Button>
          }
        >
          <ProviderMessage message={error} />
        </Alert>
      )}

      <Box
        component="section"
        aria-labelledby="work-order-register"
        aria-busy={loading}
        sx={{ display: "grid", gap: 1.25, minWidth: 0 }}
      >
        <Box
          component="header"
          sx={{ ...panel, display: "grid", gap: 1.25, p: { xs: 1.5, sm: 2 } }}
        >
          <Box
            sx={{
              display: "flex",
              alignItems: "center",
              flexWrap: "wrap",
              justifyContent: "space-between",
              gap: 1.25,
            }}
          >
            <Box>
              <Typography
                id="work-order-register"
                component="h2"
                sx={{ fontSize: "1.0625rem", fontWeight: 750 }}
              >
                {t("Work order register")}
              </Typography>
              {!loading && data && (
                <Typography aria-live="polite" sx={muted}>
                  {km.format(data.count)}{" "}
                  {data.count === 1 ? t("work order") : t("work orders")}
                </Typography>
              )}
            </Box>
            <Box
              component="form"
              role="search"
              aria-label={t("Search work orders")}
              onSubmit={(event) => {
                event.preventDefault();
                setQuery(search.trim());
                setPage(1);
                setReload((value) => value + 1);
              }}
              sx={{
                display: "flex",
                alignItems: "center",
                flexWrap: "wrap",
                justifyContent: "flex-end",
                gap: 0.75,
                flex: "1 1 340px",
              }}
            >
              <TextField
                size="small"
                type="search"
                value={search}
                onChange={(event) => setSearch(event.target.value)}
                placeholder={t("Truck or service")}
                slotProps={{
                  htmlInput: {
                    "aria-label": "Search work orders",
                    maxLength: 100,
                  },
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
                  flex: "1 1 175px",
                  [wide]: { flex: "0 1 280px" },
                }}
              />
              <Button
                type="submit"
                variant="outlined"
                disabled={busy}
                sx={{ minHeight: 40 }}
              >
                {t("Search")}
              </Button>
            </Box>
          </Box>
          <Box
            role="group"
            aria-label={t("Filter by status")}
            sx={{
              display: "flex",
              flexWrap: "wrap",
              alignItems: "center",
              gap: 0.5,
            }}
          >
            {statusFilters.map(({ value, label }) => (
              <ButtonBase
                key={value}
                type="button"
                aria-pressed={status === value}
                disabled={busy}
                onClick={() => {
                  setStatus(value);
                  setPage(1);
                }}
                sx={{
                  minHeight: 34,
                  px: 1.25,
                  py: 0.5,
                  borderRadius: 1.5,
                  color: "#53685C",
                  fontSize: ".8125rem",
                  fontWeight: 700,
                  "&:hover": { bgcolor: "#F4F7F0" },
                  "&[aria-pressed=true]": {
                    bgcolor: "#E5EFE6",
                    color: "#174C35",
                  },
                  "&.Mui-focusVisible": {
                    outline: "2px solid #16734A",
                    outlineOffset: -2,
                  },
                }}
              >
                {label}
              </ButtonBase>
            ))}
            {filtered && (
              <Button size="small" disabled={busy} onClick={clearFilters}>
                {t("Clear filters")}
              </Button>
            )}
          </Box>
        </Box>

        {loading ? (
          <Box sx={panel}>
            <ContentSkeleton
              variant="table"
              rows={5}
              label={t("Loading work orders")}
            />
          </Box>
        ) : data?.results.length ? (
          data.results.map((order) => (
            <WorkOrderCard
              key={order.id}
              order={order}
              permissions={data.permissions}
              busy={busy}
              onChoose={choose}
            />
          ))
        ) : (
          !error && (
            <Box sx={panel}>
              <EmptyState
                kind={filtered ? "search" : "empty"}
                title={
                  filtered
                    ? t("No matching work orders")
                    : t("No work orders yet")
                }
                description={
                  filtered
                    ? t("Try another truck, service, or status.")
                    : t(
                        "A draft appears when a truck reaches the next service reading on its maintenance record.",
                      )
                }
              />
            </Box>
          )
        )}
        {!loading && data && (page > 1 || data.next) && (
          <Box
            component="nav"
            aria-label={t("Work order pages")}
            sx={{
              ...panel,
              display: "flex",
              flexWrap: "wrap",
              alignItems: "center",
              justifyContent: "space-between",
              gap: 1,
              px: 2,
              py: 1,
            }}
          >
            <Typography sx={muted}>
              {t("Page ")}
              {km.format(page)}
            </Typography>
            <Box sx={{ display: "flex", gap: 0.75 }}>
              <Button
                size="small"
                variant="outlined"
                disabled={busy || !data.previous}
                onClick={() => setPage((value) => value - 1)}
              >
                {t("Previous")}
              </Button>
              <Button
                size="small"
                variant="outlined"
                disabled={busy || !data.next}
                onClick={() => setPage((value) => value + 1)}
              >
                {t("Next")}
              </Button>
            </Box>
          </Box>
        )}
      </Box>

      {selection && (
        <WorkOrderDialog
          order={selection.order}
          action={selection.action}
          busy={busy}
          error={actionError}
          onSave={save}
          onClose={() => setSelection(null)}
        />
      )}
    </Box>
  );
}

function WorkOrderCard({
  order,
  permissions,
  busy,
  onChoose,
}: {
  order: WorkOrder;
  permissions: Page["permissions"];
  busy: boolean;
  onChoose: (order: WorkOrder, action: Action) => void;
}) {
  const { t } = useLanguage();
  const state = states[order.status];
  const draft = order.status === "DRAFT";
  const booked = order.status === "APPROVED";
  const actions = [
    {
      action: "schedule",
      visible: draft && permissions.edit,
      variant: "outlined",
    },
    {
      action: "approve",
      visible: draft && permissions.approve,
      variant: "contained",
    },
    {
      action: "complete",
      visible: booked && permissions.complete,
      variant: "contained",
    },
    {
      action: "reschedule",
      visible: booked && permissions.approve,
      variant: "outlined",
    },
    {
      action: "cancel",
      visible:
        (draft && permissions.complete) || (booked && permissions.approve),
      variant: "text",
    },
    {
      action: "reopen",
      visible: order.status === "CANCELLED" && permissions.complete,
      variant: "outlined",
    },
  ] as const;
  const visibleActions = actions.filter((action) => action.visible);
  const hasNotes = Boolean(order.notes || order.cancellation_reason);
  return (
    <Box
      component="article"
      sx={{ ...panel, overflow: "hidden", overflowWrap: "anywhere" }}
    >
      <Box
        sx={{
          display: "grid",
          gridTemplateColumns: "minmax(0, 1.1fr) minmax(0, 1fr)",
          gridTemplateAreas: '"identity status" "reading workshop"',
          alignItems: "start",
          gap: { xs: 1.25, sm: 2 },
          p: { xs: 1.5, sm: 2 },
          [wide]: {
            gridTemplateColumns:
              "minmax(0, 1.45fr) minmax(0, 1fr) minmax(0, 1.3fr) 112px",
            gridTemplateAreas: '"identity reading workshop status"',
          },
        }}
      >
        <Box
          sx={{
            gridArea: "identity",
            display: "flex",
            gap: 1,
            alignItems: "flex-start",
            minWidth: 0,
          }}
        >
          <Box sx={{ ...iconTile, display: { xs: "none", sm: "grid" } }}>
            <Wrench size={17} aria-hidden />
          </Box>
          <Box>
            <Typography
              component="h3"
              sx={{ fontSize: ".9375rem", fontWeight: 750 }}
            >
              {order.truck}
            </Typography>
            <Typography sx={{ mt: 0.25, fontSize: ".875rem", fontWeight: 650 }}>
              {order.description}
            </Typography>
            <Typography sx={muted}>{order.category}</Typography>
            <Typography sx={muted}>
              {t("Previous service ")}
              {serviceDate.format(new Date(order.source_service_date))}
            </Typography>
          </Box>
        </Box>

        <Box sx={{ gridArea: "status", justifySelf: "end" }}>
          <Chip
            size="small"
            label={state.label}
            sx={{ bgcolor: state.bgcolor, color: state.color, fontWeight: 700 }}
          />
        </Box>

        <Box component="dl" sx={{ gridArea: "reading", minWidth: 0, m: 0 }}>
          <Typography component="dt" sx={{ ...muted, fontWeight: 650 }}>
            {t("Service due at")}
          </Typography>
          <Typography
            component="dd"
            sx={{
              m: 0,
              fontSize: ".875rem",
              fontWeight: 750,
              fontVariantNumeric: "tabular-nums",
            }}
          >
            {km.format(Number(order.due_odometer_km))}
            {t(" km")}
          </Typography>
          <Typography component="dt" sx={{ ...muted, mt: 0.5 }}>
            {t("Reading at reminder")}
          </Typography>
          <Typography
            component="dd"
            sx={{
              m: 0,
              fontSize: ".875rem",
              fontVariantNumeric: "tabular-nums",
            }}
          >
            {km.format(Number(order.trigger_odometer_km))}
            {t(" km")}
          </Typography>
        </Box>

        <Box sx={{ gridArea: "workshop", minWidth: 0 }}>
          <Typography
            sx={{
              ...muted,
              display: "flex",
              alignItems: "center",
              gap: 0.5,
              fontWeight: 650,
            }}
          >
            <CalendarDays size={14} aria-hidden />
            {t(" Workshop window")}
          </Typography>
          {order.starts_at && order.ends_at ? (
            <>
              <Typography
                sx={{ mt: 0.25, fontSize: ".875rem", fontWeight: 750 }}
              >
                {order.workshop}
              </Typography>
              <Typography sx={muted}>
                <time dateTime={order.starts_at}>{time(order.starts_at)}</time>
              </Typography>
              <Typography sx={muted}>
                to <time dateTime={order.ends_at}>{time(order.ends_at)}</time>
              </Typography>
            </>
          ) : (
            <Typography sx={{ mt: 0.25, fontSize: ".875rem" }}>
              {t("Unscheduled")}
            </Typography>
          )}
        </Box>
      </Box>

      {(hasNotes ||
        visibleActions.length > 0 ||
        order.completed_service_id) && (
        <Box
          sx={{
            display: "flex",
            flexWrap: "wrap",
            alignItems: "center",
            gap: 1.25,
            px: { xs: 1.5, sm: 2 },
            py: 1,
            bgcolor: "#F6F8F3",
            borderTop: "1px solid",
            borderColor: "divider",
          }}
        >
          {hasNotes && (
            <Box sx={{ flex: "1 1 260px", minWidth: 0 }}>
              {order.notes && (
                <Typography sx={{ ...muted, whiteSpace: "pre-line" }}>
                  {order.notes}
                </Typography>
              )}
              {order.cancellation_reason && (
                <Typography sx={muted}>
                  {t("Cancellation reason · ")}
                  {order.cancellation_reason}
                </Typography>
              )}
            </Box>
          )}
          {(visibleActions.length > 0 || order.completed_service_id) && (
            <Box
              sx={{
                display: "flex",
                flexWrap: "wrap",
                gap: 0.75,
                ml: { xs: 0, sm: "auto" },
              }}
            >
              {visibleActions.map(({ action, variant }) => (
                <Button
                  key={action}
                  size="small"
                  variant={variant}
                  disableElevation
                  color={action === "cancel" ? "error" : "primary"}
                  disabled={busy}
                  onClick={() => onChoose(order, action)}
                >
                  {labels[action]}
                </Button>
              ))}
              {order.completed_service_id && (
                <Button
                  component={Link}
                  href={`/fleet/maintenance?service=${order.completed_service_id}`}
                  size="small"
                  variant="outlined"
                  endIcon={<ArrowRight size={14} aria-hidden />}
                >
                  {t("View service record")}
                </Button>
              )}
            </Box>
          )}
        </Box>
      )}
    </Box>
  );
}

function WorkOrderDialog({
  order,
  action,
  busy,
  error,
  onSave,
  onClose,
}: {
  order: WorkOrder;
  action: Action;
  busy: boolean;
  error: string;
  onSave: (event: FormEvent<HTMLFormElement>) => Promise<void>;
  onClose: () => void;
}) {
  const { t } = useLanguage();
  const booking =
    action === "schedule" || action === "approve" || action === "reschedule";
  return (
    <Dialog
      open
      onClose={() => {
        if (!busy) onClose();
      }}
      fullWidth
      maxWidth="sm"
      aria-labelledby="work-order-action-title"
      aria-describedby="work-order-action-context"
    >
      <DialogTitle
        id="work-order-action-title"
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
          <Wrench size={18} aria-hidden />
        </Box>
        {labels[action]}
      </DialogTitle>
      <DialogContent dividers>
        <Typography id="work-order-action-context" sx={{ ...muted, mb: 1.5 }}>
          {order.truck} · {order.description}
        </Typography>
        {error && (
          <Alert severity="error" sx={{ mb: 1.5 }}>
            <ProviderMessage message={error} />
          </Alert>
        )}
        <UiForm
          id="work-order-action-form"
          onSubmit={(event) => void onSave(event)}
        >
          <Box
            sx={{
              display: "grid",
              gridTemplateColumns: {
                xs: "minmax(0, 1fr)",
                sm: "repeat(2, minmax(0, 1fr))",
              },
              gap: 1.5,
            }}
          >
            {booking && (
              <>
                <ActionField id="workshop" label={t("Workshop")} fullWidth>
                  <UiInput
                    id="workshop"
                    name="workshop"
                    required
                    maxLength={180}
                    defaultValue={order.workshop}
                  />
                </ActionField>
                <ActionField id="starts_at" label={t("Start")}>
                  <UiInput
                    id="starts_at"
                    name="starts_at"
                    type="datetime-local"
                    required
                    defaultValue={localInput(order.starts_at)}
                  />
                </ActionField>
                <ActionField id="ends_at" label={t("End")}>
                  <UiInput
                    id="ends_at"
                    name="ends_at"
                    type="datetime-local"
                    required
                    defaultValue={localInput(order.ends_at)}
                  />
                </ActionField>
              </>
            )}
            {action === "complete" && (
              <>
                <ActionField id="service_date" label={t("Service date")}>
                  <UiInput
                    id="service_date"
                    name="service_date"
                    type="date"
                    required
                    defaultValue={localInput(new Date().toISOString()).slice(
                      0,
                      10,
                    )}
                  />
                </ActionField>
                <ActionField id="odometer_km" label={t("Odometer (km)")}>
                  <UiInput
                    id="odometer_km"
                    name="odometer_km"
                    type="number"
                    min="0"
                    step="0.01"
                    required
                  />
                </ActionField>
                <ActionField id="cost" label={t("Actual cost (₹)")}>
                  <UiInput
                    id="cost"
                    name="cost"
                    type="number"
                    min="0"
                    step="0.01"
                    required
                  />
                </ActionField>
                <ActionField
                  id="next_due_odometer_km"
                  label={t("Next service at (km)")}
                >
                  <UiInput
                    id="next_due_odometer_km"
                    name="next_due_odometer_km"
                    type="number"
                    min="0"
                    step="0.01"
                  />
                </ActionField>
              </>
            )}
            {(booking || action === "complete") && (
              <ActionField id="notes" label={t("Notes")} fullWidth>
                <UiTextarea
                  id="notes"
                  name="notes"
                  maxLength={5000}
                  rows={3}
                  defaultValue={booking ? order.notes : ""}
                />
              </ActionField>
            )}
            {(action === "cancel" || action === "reopen") && (
              <ActionField id="reason" label={t("Reason")} fullWidth>
                <UiInput id="reason" name="reason" required maxLength={500} />
              </ActionField>
            )}
          </Box>
        </UiForm>
      </DialogContent>
      <DialogActions sx={{ px: 3, py: 1.5 }}>
        <Button disabled={busy} onClick={onClose}>
          {t("Close")}
        </Button>
        <Button
          type="submit"
          form="work-order-action-form"
          variant="contained"
          color={action === "cancel" ? "error" : "primary"}
          disableElevation
          disabled={busy}
        >
          {busy ? t("Saving…") : labels[action]}
        </Button>
      </DialogActions>
    </Dialog>
  );
}

function ActionField({
  id,
  label,
  fullWidth,
  children,
}: {
  id: string;
  label: string;
  fullWidth?: boolean;
  children: ReactNode;
}) {
  return (
    <Box
      sx={{
        gridColumn: fullWidth ? "1 / -1" : undefined,
        minWidth: 0,
        display: "grid",
        alignContent: "start",
        gap: 0.5,
      }}
    >
      <UiLabel htmlFor={id}>{label}</UiLabel>
      {children}
    </Box>
  );
}
