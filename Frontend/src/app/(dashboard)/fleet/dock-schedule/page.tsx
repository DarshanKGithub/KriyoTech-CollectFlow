"use client";
import { ProviderMessage } from "@/components/provider-message";
import { useLanguage, translateLabel } from "@/components/language-provider";

import {
  Alert,
  Box,
  Button,
  IconButton,
  InputAdornment,
  TextField,
  Typography,
} from "@mui/material";
import { ContentSkeleton } from "@/components/content-skeleton";
import { WorkflowFeedback } from "@/components/workflow-feedback";
import { UiForm, UiInput, UiSelect, UiTextarea } from "@/components/product-ui";
import { useListPagination } from "@/components/list-pagination";
import { apiFetch } from "@/lib/api";
import { apiError, formatMoney } from "@/lib/finance";
import Dialog from "@mui/material/Dialog";
import DialogActions from "@mui/material/DialogActions";
import DialogContent from "@mui/material/DialogContent";
import DialogTitle from "@mui/material/DialogTitle";
import useMediaQuery from "@mui/material/useMediaQuery";
import {
  CalendarClock,
  ChevronDown,
  CircleAlert,
  Clock3,
  ClipboardList,
  Plus,
  RefreshCw,
  Search,
  Truck,
  Warehouse,
  X,
} from "lucide-react";
import {
  useCallback,
  useEffect,
  useMemo,
  useState,
  type FormEvent,
  type ReactNode,
} from "react";

type Dock = {
  id: string;
  site_name: string;
  code: string;
  name: string;
  parallel_capacity: number;
};
type Order = {
  id: string;
  order_number: string;
  customer: { name: string };
  origin: string;
  destination: string;
  status: string;
};
type Appointment = {
  id: string;
  dock_id: string;
  dock_name: string;
  site_name: string;
  order_id: string;
  order_number: string;
  customer: string;
  origin: string;
  destination: string;
  appointment_type: "PICKUP" | "DELIVERY";
  starts_at: string;
  ends_at: string;
  status: string;
  checked_in_at: string | null;
  checked_out_at: string | null;
  loading_started_at: string | null;
  loading_finished_at: string | null;
  delay_reason: string;
  wait_minutes: number | null;
  free_minutes: number;
  chargeable_minutes: number;
  detention_estimate: string;
  detention_status: "OVER_FREE_TIME" | "WITHIN_FREE_TIME" | "NOT_CHECKED_IN";
  notes: string;
};
type AppointmentType = "PICKUP" | "DELIVERY";
type DialogMode = "booking" | "dock" | null;

const input = "w-full";
const localInput = (date: Date) => {
  const adjusted = new Date(date.getTime() - date.getTimezoneOffset() * 60000);
  return adjusted.toISOString().slice(0, 16);
};
const initialStart = () => {
  const date = new Date();
  date.setHours(date.getHours() + 1, 0, 0, 0);
  return localInput(date);
};
const initialEnd = () => {
  const date = new Date();
  date.setHours(date.getHours() + 2, 0, 0, 0);
  return localInput(date);
};
const appointmentStatus = (value: string) =>
  value
    .toLowerCase()
    .replaceAll("_", " ")
    .replace(/\b\w/g, (letter) => letter.toUpperCase());
const dateTime = (value: string) =>
  new Date(value).toLocaleString("en-IN", {
    dateStyle: "medium",
    timeStyle: "short",
  });
const count = new Intl.NumberFormat("en-IN");
const appointmentStatuses = [
  "BOOKED",
  "ARRIVED",
  "LOADING",
  "COMPLETED",
  "CANCELLED",
];
const activeStatuses = new Set(["BOOKED", "ARRIVED", "LOADING"]);
const statusTone: Record<string, { background: string; text: string }> = {
  BOOKED: { background: "#E7EFED", text: "#245346" },
  ARRIVED: { background: "#F8ECD9", text: "#794310" },
  LOADING: { background: "#ECEAF6", text: "#52407F" },
  COMPLETED: { background: "#E2F0E5", text: "#174C35" },
  CANCELLED: { background: "#EDF0EB", text: "#53685C" },
};
const panel = {
  minWidth: 0,
  bgcolor: "#FFFFFF",
  border: "1px solid",
  borderColor: "divider",
  borderRadius: 2,
  boxShadow: "0 2px 6px #20372B08",
  overflow: "hidden",
};
const wideSchedule = "@container dock-workspace (min-width: 860px)";
const scheduleRow = {
  display: "grid",
  gridTemplateColumns: "repeat(2, minmax(0, 1fr))",
  gap: { xs: 1, sm: 1.5 },
  px: { xs: 1.5, sm: 2 },
  alignItems: "start",
  [wideSchedule]: {
    gridTemplateColumns:
      "minmax(0, 1.4fr) minmax(155px, 1fr) minmax(155px, 1fr) 11rem",
  },
};
const formGrid = {
  display: "grid",
  gridTemplateColumns: {
    xs: "minmax(0, 1fr)",
    sm: "repeat(2, minmax(0, 1fr))",
  },
  gap: 1.25,
};

function DockField({
  label,
  children,
  wide = false,
}: {
  label: string;
  children: ReactNode;
  wide?: boolean;
}) {
  return (
    <Box
      component="label"
      sx={{
        display: "grid",
        gap: 0.5,
        minWidth: 0,
        ...(wide && { gridColumn: "1 / -1" }),
      }}
    >
      <Typography
        component="span"
        sx={{ color: "#53685C", fontSize: ".8125rem", fontWeight: 600 }}
      >
        {label}
      </Typography>
      {children}
    </Box>
  );
}

function DockDialog({
  title,
  description,
  open,
  close,
  saving,
  submit,
  submitLabel,
  submitDisabled,
  onSubmit,
  error,
  children,
  wide = false,
}: {
  title: string;
  description: string;
  open: boolean;
  close: () => void;
  saving: boolean;
  submit: boolean;
  submitLabel: string;
  submitDisabled?: boolean;
  onSubmit: (event: FormEvent<HTMLFormElement>) => void;
  error: string;
  children: ReactNode;
  wide?: boolean;
}) {
  const { t } = useLanguage();
  const mobile = useMediaQuery("(max-width: 639px)");
  const titleId = wide ? "book-dock-title" : "add-dock-title";
  return (
    <Dialog
      open={open}
      onClose={() => {
        if (!saving) close();
      }}
      fullWidth
      maxWidth={wide ? "md" : "sm"}
      fullScreen={mobile}
      aria-labelledby={titleId}
      slotProps={{ paper: { sx: { borderRadius: { xs: 0, sm: 2.5 } } } }}
    >
      <UiForm onSubmit={onSubmit} className="flex min-h-0 flex-1 flex-col">
        <DialogTitle
          sx={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "flex-start",
            gap: 1,
            bgcolor: "#F0F6ED",
            px: 2.5,
            py: 1.5,
          }}
        >
          <Box component="span" sx={{ minWidth: 0 }}>
            <Typography
              id={titleId}
              component="span"
              sx={{ display: "block", fontSize: "1.125rem", fontWeight: 750 }}
            >
              {title}
            </Typography>
            <Typography component="span" variant="body2" color="text.secondary">
              {description}
            </Typography>
          </Box>
          <IconButton
            type="button"
            aria-label={"Close " + title.toLowerCase()}
            onClick={close}
            disabled={saving}
            size="small"
          >
            <X size={18} aria-hidden />
          </IconButton>
        </DialogTitle>
        <DialogContent
          dividers
          sx={{ bgcolor: "#FAF9F5", px: { xs: 1.5, sm: 2.5 }, py: 1.5 }}
        >
          {error && (
            <Alert severity="error" sx={{ mb: 1.25 }}>
              <ProviderMessage message={error} />
            </Alert>
          )}
          {children}
        </DialogContent>
        <DialogActions sx={{ px: 2.5, py: 1.25 }}>
          <Button
            type="button"
            variant="outlined"
            onClick={close}
            disabled={saving}
          >
            {t("Cancel")}
          </Button>
          {submit && (
            <Button
              type="submit"
              variant="contained"
              disabled={saving || submitDisabled}
            >
              {submitLabel}
            </Button>
          )}
        </DialogActions>
      </UiForm>
    </Dialog>
  );
}

export default function DockSchedulePage() {
  const { t } = useLanguage();
  const [docks, setDocks] = useState<Dock[]>([]);
  const [orders, setOrders] = useState<Order[]>([]);
  const [appointments, setAppointments] = useState<Appointment[]>([]);
  const [loading, setLoading] = useState(true);
  const [loaded, setLoaded] = useState(false);
  const [loadError, setLoadError] = useState("");
  const [formError, setFormError] = useState("");
  const [saving, setSaving] = useState("");
  const [message, setMessage] = useState("");
  const [dialog, setDialog] = useState<DialogMode>(null);
  const [startsAt, setStartsAt] = useState(initialStart);
  const [endsAt, setEndsAt] = useState(initialEnd);
  const [appointmentType, setAppointmentType] =
    useState<AppointmentType>("PICKUP");
  const [detentionAppointment, setDetentionAppointment] = useState("");
  const [delayReason, setDelayReason] = useState("");
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [dockResponse, orderResponse, appointmentResponse] =
        await Promise.all([
          apiFetch("/fleet/docks"),
          apiFetch("/fleet/orders"),
          apiFetch("/fleet/dock-appointments"),
        ]);
      const [dockData, orderData, appointmentData] = await Promise.all([
        dockResponse.json(),
        orderResponse.json(),
        appointmentResponse.json(),
      ]);
      if (!dockResponse.ok || !orderResponse.ok || !appointmentResponse.ok)
        throw new Error(
          dockData.error ||
            orderData.error ||
            appointmentData.error ||
            "Could not load the dock schedule. Check workspace access and try again.",
        );
      setDocks(dockData);
      setOrders(orderData);
      setAppointments(appointmentData);
      setLoaded(true);
      setLoadError("");
      return true;
    } catch (error) {
      setLoadError(
        error instanceof Error
          ? error.message
          : "Could not load the dock schedule.",
      );
      return false;
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  function openDialog(mode: DialogMode) {
    setMessage("");
    setFormError("");
    setDialog(mode);
  }

  async function createDock(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (saving) return;
    setSaving("dock");
    setFormError("");
    const formElement = event.currentTarget;
    const form = new FormData(formElement);
    try {
      const response = await apiFetch("/fleet/docks", {
        method: "POST",
        body: JSON.stringify({
          site_name: form.get("site_name"),
          code: form.get("code"),
          name: form.get("name"),
          parallel_capacity: Number(form.get("parallel_capacity")),
        }),
      });
      const data = await response.json().catch(() => null);
      if (!response.ok)
        throw new Error(
          apiError(
            data,
            "Could not add the dock. Check the details and try again.",
          ),
        );
      formElement.reset();
      setDialog(null);
      const refreshed = await load();
      setMessage(
        refreshed
          ? "Dock added to this workspace."
          : "Dock added, but the list did not refresh. Use Refresh to reload it.",
      );
    } catch (error) {
      setFormError(
        error instanceof Error ? error.message : "Could not add the dock.",
      );
    } finally {
      setSaving("");
    }
  }

  async function bookAppointment(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (saving) return;
    const start = new Date(startsAt);
    const end = new Date(endsAt);
    if (
      !Number.isFinite(start.getTime()) ||
      !Number.isFinite(end.getTime()) ||
      end <= start
    ) {
      setFormError("Choose a valid end time after the start time.");
      return;
    }
    if (end.getTime() - start.getTime() > 12 * 60 * 60 * 1000) {
      setFormError("A dock slot can be no longer than 12 hours.");
      return;
    }
    setSaving("booking");
    setFormError("");
    const formElement = event.currentTarget;
    const form = new FormData(formElement);
    try {
      const response = await apiFetch("/fleet/dock-appointments", {
        method: "POST",
        body: JSON.stringify({
          dock_id: form.get("dock_id"),
          order_id: form.get("order_id"),
          appointment_type: form.get("appointment_type"),
          starts_at: start.toISOString(),
          ends_at: end.toISOString(),
          idempotency_key: crypto.randomUUID(),
          notes: form.get("notes"),
        }),
      });
      const data = await response.json().catch(() => null);
      if (!response.ok)
        throw new Error(
          apiError(
            data,
            "Could not book this dock time. Check capacity and order status.",
          ),
        );
      formElement.reset();
      setStartsAt(initialStart());
      setEndsAt(initialEnd());
      setAppointmentType("PICKUP");
      setDialog(null);
      const refreshed = await load();
      setMessage(
        refreshed
          ? "Dock time booked."
          : "Dock time booked, but the schedule did not refresh. Use Refresh to reload it.",
      );
    } catch (error) {
      setFormError(
        error instanceof Error
          ? error.message
          : "Could not book this dock time.",
      );
    } finally {
      setSaving("");
    }
  }

  async function updateAppointment(
    row: Appointment,
    action: "arrive" | "start" | "complete" | "cancel",
  ) {
    if (saving) return;
    setSaving(row.id);
    setMessage("");
    try {
      const response = await apiFetch(
        `/fleet/dock-appointments/${row.id}/${action}`,
        { method: "POST", body: JSON.stringify({}) },
      );
      const data = await response.json().catch(() => null);
      if (!response.ok)
        throw new Error(data?.error || "Could not update this appointment.");
      const refreshed = await load();
      const pastTense =
        action === "arrive"
          ? "checked in"
          : action === "start"
            ? "marked as loading"
            : action === "complete"
              ? "completed"
              : "cancelled";
      setMessage(
        refreshed
          ? `Appointment ${pastTense}.`
          : `Appointment ${pastTense}, but the schedule did not refresh. Use Refresh to reload it.`,
      );
    } catch (error) {
      setMessage(
        error instanceof Error
          ? error.message
          : "Could not update the appointment.",
      );
    } finally {
      setSaving("");
    }
  }

  async function detentionAction(
    action: "reason" | "finish-loading" | "prepare-billing",
  ) {
    if (!detentionAppointment || saving) return;
    setSaving(`detention:${action}`);
    setMessage("");
    try {
      const response = await apiFetch(
        `/fleet/detention/${detentionAppointment}/${action}`,
        { method: "POST", body: JSON.stringify({ reason: delayReason }) },
      );
      const data = await response.json().catch(() => null);
      if (!response.ok)
        throw new Error(data?.error || "Could not update detention evidence.");
      const refreshed = await load();
      setMessage(
        refreshed
          ? action === "prepare-billing"
            ? "Detention draft prepared. Submit the trip for independent approval before customer billing."
            : "Detention record updated."
          : "Detention record updated, but the schedule did not refresh.",
      );
    } catch (error) {
      setMessage(
        error instanceof Error
          ? error.message
          : "Could not update detention evidence.",
      );
    } finally {
      setSaving("");
    }
  }

  const schedulableOrders = orders.filter((order) =>
    appointmentType === "PICKUP"
      ? ["OPEN", "ASSIGNED"].includes(order.status)
      : order.status === "IN_TRANSIT",
  );
  const detentionRows = appointments.filter(
    (row) => row.detention_status === "OVER_FREE_TIME",
  );
  const estimatedDetention = detentionRows.reduce(
    (total, row) => total + Number(row.detention_estimate || 0),
    0,
  );
  const selectedDetention = appointments.find(
    (row) => row.id === detentionAppointment,
  );
  const checkedInCount = appointments.filter(
    (row) => row.checked_in_at && !row.checked_out_at,
  ).length;
  const activeAppointmentsCount = appointments.filter((row) =>
    activeStatuses.has(row.status),
  ).length;
  const visibleAppointments = useMemo(() => {
    const query = search.trim().toLowerCase();
    return appointments.filter((row) => {
      const matchesStatus = !statusFilter || row.status === statusFilter;
      const matchesSearch =
        !query ||
        [
          row.order_number,
          row.customer,
          row.site_name,
          row.dock_name,
          row.origin,
          row.destination,
        ].some((value) => value?.toLowerCase().includes(query));
      return matchesStatus && matchesSearch;
    });
  }, [appointments, search, statusFilter]);
  const page = useListPagination(
    visibleAppointments,
    search + ":" + statusFilter,
    "Dock appointment pagination",
  );
  const filtered = Boolean(search.trim() || statusFilter);
  const metrics = [
    {
      label: "Active appointments",
      value: activeAppointmentsCount,
      icon: CalendarClock,
      note: "Booked, arrived, or loading",
    },
    {
      label: "Trucks on site",
      value: checkedInCount,
      icon: Truck,
      note: "Checked in and still on site",
    },
    {
      label: "Detention alerts",
      value: detentionRows.length,
      icon: CircleAlert,
      alert: detentionRows.length > 0,
      note:
        "Estimated exposure " +
        estimatedDetention.toLocaleString("en-IN", {
          style: "currency",
          currency: "INR",
        }),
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
        containerName: "dock-workspace",
      }}
    >
      <Box
        component="header"
        sx={{
          display: "flex",
          flexDirection: { xs: "column", sm: "row" },
          alignItems: { xs: "flex-start", sm: "center" },
          justifyContent: "space-between",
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
        <Box sx={{ minWidth: 0 }}>
          <Typography
            component="h1"
            sx={{
              fontSize: { xs: "1.5rem", sm: "2rem" },
              fontWeight: 750,
              letterSpacing: "-.035em",
              lineHeight: 1.15,
            }}
          >
            {t("Dock schedule")}
          </Typography>
          <Typography sx={{ mt: 0.5, fontSize: ".875rem", color: "#D7E9DC" }}>
            {t(
              "Book dock windows, check trucks in, and track loading and time on site.",
            )}
          </Typography>
        </Box>
        <Box sx={{ display: "flex", flexWrap: "wrap", gap: 0.75 }}>
          <Button
            type="button"
            variant="outlined"
            onClick={() => openDialog("dock")}
            disabled={Boolean(saving)}
            startIcon={<Warehouse size={16} aria-hidden />}
            sx={{
              minHeight: 42,
              color: "#FFFFFF",
              borderColor: "#9EB9A7",
              "&:hover": { borderColor: "#FFFFFF", bgcolor: "#FFFFFF12" },
              "&.Mui-focusVisible": { outlineColor: "#FFFFFF" },
              "&.Mui-disabled": { color: "#AEC5B8", borderColor: "#9EB9A7" },
            }}
          >
            {t("Add dock")}
          </Button>
          <Button
            type="button"
            variant="contained"
            onClick={() => openDialog("booking")}
            disabled={!loaded || Boolean(saving)}
            startIcon={<Plus size={17} aria-hidden />}
            sx={{
              minHeight: 42,
              bgcolor: "#ECF4E9",
              color: "#193B2B",
              "&:hover": { bgcolor: "#D7EBDD" },
              "&.Mui-focusVisible": { outlineColor: "#FFFFFF" },
              "&.Mui-disabled": { bgcolor: "#D7E9DC", color: "#395849" },
            }}
          >
            {t("Book dock time")}
          </Button>
        </Box>
      </Box>

      <Box
        component="section"
        aria-label={t("Dock schedule summary")}
        sx={{
          display: "grid",
          gridTemplateColumns: "repeat(2, minmax(0, 1fr))",
          gap: { xs: 1, sm: 1.5 },
          "& > :last-child": { gridColumn: "span 2" },
          "@container dock-workspace (min-width: 620px)": {
            gridTemplateColumns: "repeat(3, minmax(0, 1fr))",
            "& > :last-child": { gridColumn: "auto" },
          },
        }}
      >
        {metrics.map(({ label, value, icon: Icon, note, alert }) => (
          <Box
            key={label}
            sx={{
              ...panel,
              display: "flex",
              alignItems: "center",
              gap: 1,
              minHeight: 74,
              p: { xs: 1, sm: 1.5 },
            }}
          >
            <Box
              sx={{
                display: "grid",
                placeItems: "center",
                width: { xs: 28, sm: 36 },
                height: { xs: 28, sm: 36 },
                flexShrink: 0,
                borderRadius: 1,
                bgcolor: alert ? "#F8ECD9" : "#E8F1E8",
                color: alert ? "#794310" : "#234A37",
              }}
            >
              <Icon size={17} aria-hidden />
            </Box>
            <Box sx={{ minWidth: 0 }}>
              <Typography
                sx={{
                  color: "#53685C",
                  fontSize: ".8125rem",
                  fontWeight: 600,
                  lineHeight: 1.2,
                }}
              >
                {label}
              </Typography>
              <Typography
                sx={{
                  mt: 0.25,
                  fontSize: { xs: "1.0625rem", sm: "1.375rem" },
                  fontWeight: 750,
                  lineHeight: 1.15,
                  fontVariantNumeric: "tabular-nums",
                }}
              >
                {loaded ? count.format(value) : "—"}
              </Typography>
              {loaded && (
                <Typography
                  variant="caption"
                  color="text.secondary"
                  sx={{ display: "block", mt: 0.25, lineHeight: 1.3 }}
                >
                  {note}
                </Typography>
              )}
            </Box>
          </Box>
        ))}
      </Box>

      {loadError && (
        <Alert severity="warning">
          <ProviderMessage message={loadError} />
          {loaded ? t(" Showing the previously loaded schedule.") : ""}
        </Alert>
      )}
      {message && <WorkflowFeedback message={message} />}

      <Box
        component="section"
        aria-labelledby="appointments-heading"
        aria-busy={loading}
        sx={panel}
      >
        <Box
          component="header"
          sx={{ px: { xs: 1.5, sm: 2 }, pt: 1.5, pb: 1.25 }}
        >
          <Box
            sx={{
              display: "flex",
              flexWrap: "wrap",
              alignItems: "center",
              justifyContent: "space-between",
              gap: 0.75,
            }}
          >
            <Box>
              <Typography
                id="appointments-heading"
                component="h2"
                sx={{ fontSize: "1.0625rem", fontWeight: 700 }}
              >
                {t("Appointments")}
              </Typography>
              {loaded && (
                <Typography variant="caption" color="text.secondary">
                  {count.format(visibleAppointments.length)}{" "}
                  {visibleAppointments.length === 1
                    ? t("appointment")
                    : t("appointments")}
                  {filtered ? t(" match your filters") : t(" on the schedule")}
                </Typography>
              )}
            </Box>
            <Button
              type="button"
              size="small"
              onClick={() => void load()}
              disabled={loading || Boolean(saving)}
              startIcon={<RefreshCw size={15} aria-hidden />}
            >
              {loading ? t("Refreshing…") : t("Refresh")}
            </Button>
          </Box>
          <Box
            sx={{
              display: "grid",
              gridTemplateColumns: {
                xs: "minmax(0, 1fr)",
                sm: "minmax(0, 1fr) minmax(190px, 24%)",
              },
              gap: 1,
              mt: 1.25,
            }}
          >
            <TextField
              fullWidth
              size="small"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder={t("Order, dock, site, or customer")}
              slotProps={{
                htmlInput: {
                  "aria-label": "Search appointments",
                  maxLength: 150,
                },
                input: {
                  startAdornment: (
                    <InputAdornment position="start">
                      <Search size={16} aria-hidden />
                    </InputAdornment>
                  ),
                },
              }}
            />
            <UiSelect
              className={input}
              value={statusFilter}
              onChange={(event) => setStatusFilter(event.target.value)}
              aria-label="Filter appointment status"
            >
              <option value="">{t("All statuses")}</option>
              {appointmentStatuses.map((status) => (
                <option key={status} value={status}>
                  {appointmentStatus(status)}
                </option>
              ))}
            </UiSelect>
          </Box>
        </Box>

        {loading && !loaded ? (
          <ContentSkeleton
            variant="table"
            label={t("Loading dock schedule")}
            rows={4}
          />
        ) : page.rows.length ? (
          <>
            <Box
              sx={{
                ...scheduleRow,
                display: "none",
                py: 0.75,
                bgcolor: "#F6F8F2",
                borderTop: "1px solid",
                borderColor: "divider",
                color: "#53685C",
                fontSize: ".75rem",
                fontWeight: 700,
                [wideSchedule]: {
                  ...scheduleRow[wideSchedule],
                  display: "grid",
                },
              }}
            >
              <span>{t("Order & dock")}</span>
              <span>{t("Scheduled window")}</span>
              <span>{t("Time on site")}</span>
              <Box component="span" sx={{ textAlign: "right" }}>
                {t("Actions")}
              </Box>
            </Box>
            <Box component="ul" sx={{ m: 0, p: 0, listStyle: "none" }}>
              {page.rows.map((row) => {
                const tone = statusTone[row.status] ?? statusTone.CANCELLED;
                const start = new Date(row.starts_at);
                const end = new Date(row.ends_at);
                const endLabel =
                  start.toDateString() === end.toDateString()
                    ? end.toLocaleTimeString("en-IN", {
                        hour: "numeric",
                        minute: "2-digit",
                      })
                    : dateTime(row.ends_at);
                const action =
                  row.status === "BOOKED"
                    ? ({ key: "arrive", title: "Check in" } as const)
                    : row.status === "ARRIVED"
                      ? ({ key: "start", title: "Start loading" } as const)
                      : row.status === "LOADING"
                        ? ({ key: "complete", title: "Complete" } as const)
                        : null;
                return (
                  <Box
                    component="li"
                    key={row.id}
                    sx={{
                      ...scheduleRow,
                      py: 1.25,
                      borderTop: "1px solid",
                      borderColor: "divider",
                      "&:hover, &:focus-within": { bgcolor: "#FAFCF8" },
                    }}
                  >
                    <Box
                      sx={{
                        display: "flex",
                        alignItems: "flex-start",
                        gap: 1,
                        minWidth: 0,
                        gridColumn: "1 / -1",
                        [wideSchedule]: { gridColumn: "auto" },
                      }}
                    >
                      <Box
                        sx={{
                          display: "grid",
                          placeItems: "center",
                          width: 35,
                          height: 35,
                          flexShrink: 0,
                          borderRadius: 1,
                          bgcolor: "#E8F1E8",
                          color: "#234A37",
                        }}
                      >
                        <Warehouse size={17} aria-hidden />
                      </Box>
                      <Box sx={{ minWidth: 0, overflowWrap: "anywhere" }}>
                        <Box
                          sx={{
                            display: "flex",
                            flexWrap: "wrap",
                            alignItems: "center",
                            gap: 0.5,
                          }}
                        >
                          <Typography
                            component="h3"
                            sx={{ fontSize: ".9375rem", fontWeight: 750 }}
                          >
                            {row.order_number}
                          </Typography>
                          <Box
                            component="span"
                            sx={{
                              px: 0.75,
                              py: 0.25,
                              borderRadius: 99,
                              fontSize: ".75rem",
                              fontWeight: 700,
                              bgcolor: tone.background,
                              color: tone.text,
                            }}
                          >
                            {appointmentStatus(row.status)}
                          </Box>
                          <Typography
                            component="span"
                            variant="caption"
                            color="text.secondary"
                            sx={{ fontWeight: 600 }}
                          >
                            {row.appointment_type === "PICKUP"
                              ? t("Pickup")
                              : t("Delivery")}
                          </Typography>
                        </Box>
                        <Typography variant="body2" sx={{ mt: 0.25 }}>
                          {row.origin} → {row.destination}
                        </Typography>
                        <Typography variant="caption" color="text.secondary">
                          {row.customer} · {row.site_name} · {row.dock_name}
                        </Typography>
                      </Box>
                    </Box>
                    <Box sx={{ minWidth: 0 }}>
                      <Typography
                        variant="caption"
                        color="text.secondary"
                        sx={{ display: "flex", alignItems: "center", gap: 0.5 }}
                      >
                        <Clock3 size={13} aria-hidden />{" "}
                        <Box component="span">{t("Scheduled window")}</Box>
                      </Typography>
                      <Typography
                        component="time"
                        dateTime={row.starts_at}
                        variant="body2"
                        sx={{ display: "block", fontWeight: 700 }}
                      >
                        {dateTime(row.starts_at)}
                      </Typography>
                      <Typography variant="caption" color="text.secondary">
                        {t("Until ")}
                        <time dateTime={row.ends_at}>{endLabel}</time>
                      </Typography>
                    </Box>
                    <Box sx={{ minWidth: 0 }}>
                      <Typography variant="caption" color="text.secondary">
                        {t("Time on site")}
                      </Typography>
                      {row.wait_minutes === null ? (
                        <Typography variant="body2" color="text.secondary">
                          {t("Not checked in")}
                        </Typography>
                      ) : (
                        <>
                          <Typography
                            variant="body2"
                            sx={{
                              fontWeight: 750,
                              fontVariantNumeric: "tabular-nums",
                            }}
                          >
                            {count.format(row.wait_minutes)}
                            {t(" min")}
                          </Typography>
                          <Typography
                            variant="caption"
                            sx={{
                              fontWeight:
                                row.chargeable_minutes > 0 ? 700 : 400,
                              color:
                                row.chargeable_minutes > 0
                                  ? "#794310"
                                  : "#53685C",
                            }}
                          >
                            {row.chargeable_minutes > 0
                              ? count.format(row.chargeable_minutes) +
                                " min beyond free time · " +
                                formatMoney(row.detention_estimate) +
                                " estimate"
                              : "Within " +
                                count.format(row.free_minutes) +
                                " min free time"}
                          </Typography>
                        </>
                      )}
                    </Box>
                    <Box
                      sx={{
                        gridColumn: "1 / -1",
                        alignSelf: "center",
                        display: "flex",
                        justifyContent: "flex-end",
                        flexWrap: "wrap",
                        alignItems: "center",
                        gap: 0.5,
                        [wideSchedule]: { gridColumn: 4 },
                      }}
                    >
                      {action ? (
                        <>
                          <Button
                            type="button"
                            size="small"
                            variant={
                              row.status === "BOOKED" ? "outlined" : "contained"
                            }
                            disabled={Boolean(saving)}
                            onClick={() =>
                              void updateAppointment(row, action.key)
                            }
                          >
                            {saving === row.id
                              ? t("Updating…")
                              : translateLabel(action.title, t)}
                          </Button>
                          {row.status === "BOOKED" && (
                            <Button
                              type="button"
                              size="small"
                              disabled={Boolean(saving)}
                              onClick={() =>
                                void updateAppointment(row, "cancel")
                              }
                            >
                              {t("Cancel")}
                            </Button>
                          )}
                        </>
                      ) : (
                        <Typography variant="caption" color="text.secondary">
                          {t("No action needed")}
                        </Typography>
                      )}
                    </Box>
                    {(row.notes || row.delay_reason) && (
                      <Box
                        sx={{
                          gridColumn: "1 / -1",
                          display: "flex",
                          flexWrap: "wrap",
                          columnGap: 2,
                          rowGap: 0.5,
                          px: 1,
                          py: 0.5,
                          borderRadius: 1,
                          bgcolor: "#F6F8F2",
                        }}
                      >
                        {row.notes && (
                          <Typography
                            variant="caption"
                            color="text.secondary"
                            sx={{ overflowWrap: "anywhere" }}
                          >
                            <strong>{t("Note:")}</strong> {row.notes}
                          </Typography>
                        )}
                        {row.delay_reason && (
                          <Typography
                            variant="caption"
                            sx={{ color: "#794310", overflowWrap: "anywhere" }}
                          >
                            <strong>{t("Delay:")}</strong> {row.delay_reason}
                          </Typography>
                        )}
                      </Box>
                    )}
                  </Box>
                );
              })}
            </Box>
            {page.controls}
          </>
        ) : (
          <Box
            sx={{
              textAlign: "center",
              px: 2,
              py: { xs: 3, sm: 4 },
              borderTop: "1px solid",
              borderColor: "divider",
            }}
          >
            <Box
              sx={{
                mx: "auto",
                display: "grid",
                placeItems: "center",
                width: 44,
                height: 44,
                borderRadius: 1.5,
                bgcolor: "#E8F1E8",
                color: "#234A37",
              }}
            >
              <CalendarClock size={21} aria-hidden />
            </Box>
            <Typography component="h3" sx={{ mt: 1, fontWeight: 700 }}>
              {!loaded
                ? t("Dock schedule unavailable")
                : filtered
                  ? t("No matching appointments")
                  : t("No dock appointments yet")}
            </Typography>
            {loaded &&
              (filtered ? (
                <Button
                  size="small"
                  onClick={() => {
                    setSearch("");
                    setStatusFilter("");
                  }}
                  sx={{ mt: 0.5 }}
                >
                  {t("Clear filters")}
                </Button>
              ) : (
                <>
                  <Typography
                    variant="body2"
                    color="text.secondary"
                    sx={{ mt: 0.5 }}
                  >
                    {docks.length
                      ? t("Book a time slot for an eligible transport order.")
                      : t(
                          "Add a dock first, then book a slot for an eligible order.",
                        )}
                  </Typography>
                  <Button
                    size="small"
                    onClick={() =>
                      openDialog(docks.length ? "booking" : "dock")
                    }
                    startIcon={<Plus size={15} aria-hidden />}
                    sx={{ mt: 0.75 }}
                  >
                    {docks.length ? t("Book dock time") : t("Add dock")}
                  </Button>
                </>
              ))}
          </Box>
        )}
      </Box>

      <Box
        component="details"
        sx={{
          ...panel,
          "&[open] .detention-chevron": { transform: "rotate(180deg)" },
        }}
      >
        <Box
          component="summary"
          sx={{
            display: "flex",
            alignItems: "center",
            gap: 1,
            px: { xs: 1.5, sm: 2 },
            py: 1.5,
            cursor: "pointer",
            listStyle: "none",
            "&::-webkit-details-marker": { display: "none" },
            "&:hover": { bgcolor: "#F4F7F0" },
            "&:focus-visible": { outlineOffset: -2 },
          }}
        >
          <Box
            component="span"
            sx={{
              display: "grid",
              placeItems: "center",
              width: 35,
              height: 35,
              flexShrink: 0,
              borderRadius: 1,
              bgcolor: "#E8F1E8",
              color: "#234A37",
            }}
          >
            <ClipboardList size={17} aria-hidden />
          </Box>
          <Box component="span" sx={{ flex: 1 }}>
            <Typography
              component="strong"
              sx={{ display: "block", fontSize: "1rem", fontWeight: 700 }}
            >
              {t("Detention evidence & billing")}
            </Typography>
            <Typography
              component="span"
              variant="caption"
              color="text.secondary"
            >
              {t("Record delays and prepare drafts for trip approval.")}
            </Typography>
          </Box>
          <ChevronDown
            size={17}
            className="detention-chevron transition-transform"
            aria-hidden
          />
        </Box>
        <Box
          sx={{
            borderTop: "1px solid",
            borderColor: "divider",
            bgcolor: "#F6F8F2",
            p: 1.5,
            display: "grid",
            gap: 1.25,
          }}
        >
          <Typography variant="body2" color="text.secondary">
            {t(
              "Detention uses the free time and rate recorded at check-in. Draft charges need independent trip approval before customer billing. Estimates do not represent receivables.",
            )}
          </Typography>
          <Box sx={formGrid}>
            <DockField label={t("Appointment")}>
              <UiSelect
                value={detentionAppointment}
                onChange={(event) =>
                  setDetentionAppointment(event.target.value)
                }
                className={input}
                aria-label="Select appointment for detention review"
              >
                <option value="">{t("Select appointment")}</option>
                {appointments
                  .filter((row) =>
                    ["ARRIVED", "LOADING", "COMPLETED"].includes(row.status),
                  )
                  .map((row) => (
                    <option key={row.id} value={row.id}>
                      {row.order_number} · {row.dock_name} ·{" "}
                      {appointmentStatus(row.status)}
                    </option>
                  ))}
              </UiSelect>
            </DockField>
            <DockField label={t("Delay reason / billing evidence")}>
              <UiInput
                value={delayReason}
                onChange={(event) => setDelayReason(event.target.value)}
                placeholder={t("Describe the delay and evidence")}
                maxLength={500}
                className={input}
              />
            </DockField>
          </Box>
          {selectedDetention && (
            <Box sx={{ ...panel, p: 1.25, display: "grid", gap: 0.5 }}>
              <Typography variant="body2">
                <strong>{t("Loading:")}</strong>{" "}
                {selectedDetention.loading_started_at
                  ? dateTime(selectedDetention.loading_started_at)
                  : t("Not started")}{" "}
                →{" "}
                {selectedDetention.loading_finished_at
                  ? dateTime(selectedDetention.loading_finished_at)
                  : t("Not finished")}
              </Typography>
              <Typography variant="body2">
                <strong>{t("Waiting:")}</strong>{" "}
                {selectedDetention.wait_minutes === null
                  ? t("Not checked in")
                  : selectedDetention.wait_minutes +
                    " minutes · " +
                    selectedDetention.chargeable_minutes +
                    " chargeable minutes"}
              </Typography>
              {selectedDetention.delay_reason && (
                <Typography variant="body2">
                  <strong>{t("Saved reason:")}</strong>{" "}
                  {selectedDetention.delay_reason}
                </Typography>
              )}
            </Box>
          )}
          <Box sx={{ display: "flex", flexWrap: "wrap", gap: 0.75 }}>
            <Button
              type="button"
              size="small"
              variant="outlined"
              disabled={
                Boolean(saving) || !detentionAppointment || !delayReason.trim()
              }
              onClick={() => void detentionAction("reason")}
            >
              {saving === "detention:reason" ? t("Saving…") : t("Save reason")}
            </Button>
            <Button
              type="button"
              size="small"
              variant="outlined"
              disabled={
                Boolean(saving) ||
                selectedDetention?.status !== "LOADING" ||
                Boolean(selectedDetention?.loading_finished_at)
              }
              onClick={() => void detentionAction("finish-loading")}
            >
              {saving === "detention:finish-loading"
                ? t("Saving…")
                : t("Mark loading finished")}
            </Button>
            <Button
              type="button"
              size="small"
              variant="contained"
              disabled={
                Boolean(saving) ||
                selectedDetention?.status !== "COMPLETED" ||
                !delayReason.trim() ||
                Number(selectedDetention?.detention_estimate || 0) <= 0
              }
              onClick={() => void detentionAction("prepare-billing")}
            >
              {saving === "detention:prepare-billing"
                ? t("Preparing…")
                : t("Prepare draft for approval")}
            </Button>
          </Box>
          {detentionRows.length > 0 && (
            <Typography variant="caption" sx={{ color: "#794310" }}>
              {count.format(detentionRows.length)}{" "}
              {detentionRows.length === 1
                ? t("appointment is")
                : t("appointments are")}
              {t(
                " beyond recorded free time. Review the contract and evidence before preparing a draft.",
              )}
            </Typography>
          )}
        </Box>
      </Box>

      <DockDialog
        title={t("Add dock")}
        description={t("Create a bookable bay at a warehouse or site.")}
        open={dialog === "dock"}
        close={() => setDialog(null)}
        saving={Boolean(saving)}
        onSubmit={createDock}
        submit
        submitLabel={saving === "dock" ? "Adding…" : "Add dock"}
        error={formError}
      >
        <Box sx={{ ...panel, p: 1.5, ...formGrid }}>
          <DockField label={t("Warehouse / site")} wide>
            <UiInput
              name="site_name"
              required
              maxLength={160}
              className={input}
              placeholder={t("e.g. Mumbai North Hub")}
            />
          </DockField>
          <DockField label={t("Dock code")}>
            <UiInput
              name="code"
              required
              maxLength={40}
              className={input}
              placeholder="D-01"
            />
          </DockField>
          <DockField label={t("Dock name")}>
            <UiInput
              name="name"
              required
              maxLength={120}
              className={input}
              placeholder={t("Main loading bay")}
            />
          </DockField>
          <DockField label={t("Parallel truck capacity")}>
            <UiInput
              name="parallel_capacity"
              required
              type="number"
              min="1"
              max="100"
              defaultValue="1"
              className={input}
            />
          </DockField>
        </Box>
      </DockDialog>

      <DockDialog
        title={t("Book dock time")}
        description={t(
          "The system checks order eligibility and dock capacity before confirming the slot.",
        )}
        open={dialog === "booking"}
        close={() => setDialog(null)}
        saving={Boolean(saving)}
        onSubmit={bookAppointment}
        submit={docks.length > 0}
        submitDisabled={!schedulableOrders.length}
        submitLabel={saving === "booking" ? "Booking…" : "Confirm booking"}
        error={formError}
        wide
      >
        {!docks.length ? (
          <Alert
            severity="warning"
            action={
              <Button color="inherit" onClick={() => openDialog("dock")}>
                {t("Add dock")}
              </Button>
            }
          >
            {t("Add a dock before booking a time slot.")}
          </Alert>
        ) : (
          <Box sx={{ ...panel, p: 1.5, ...formGrid }}>
            <DockField label={t("Dock")}>
              <UiSelect
                name="dock_id"
                required
                defaultValue=""
                className={input}
              >
                <option value="" disabled>
                  {t("Select dock")}
                </option>
                {docks.map((dock) => (
                  <option key={dock.id} value={dock.id}>
                    {dock.site_name} · {dock.code} · {dock.name}
                    {t(" · capacity ")}
                    {dock.parallel_capacity}
                  </option>
                ))}
              </UiSelect>
            </DockField>
            <DockField label={t("Appointment type")}>
              <UiSelect
                name="appointment_type"
                value={appointmentType}
                onChange={(event) =>
                  setAppointmentType(event.target.value as AppointmentType)
                }
                className={input}
              >
                <option value="PICKUP">{t("Pickup")}</option>
                <option value="DELIVERY">{t("Delivery")}</option>
              </UiSelect>
            </DockField>
            <DockField label={t("Eligible order")} wide>
              <UiSelect
                name="order_id"
                key={appointmentType}
                required
                defaultValue=""
                className={input}
              >
                <option value="" disabled>
                  {t("Select order")}
                </option>
                {schedulableOrders.map((order) => (
                  <option key={order.id} value={order.id}>
                    {order.order_number} · {order.customer.name} ·{" "}
                    {order.status}
                  </option>
                ))}
              </UiSelect>
              <Typography
                component="span"
                variant="caption"
                color="text.secondary"
              >
                {appointmentType === "PICKUP"
                  ? t("Pickups can be booked for open or assigned orders.")
                  : t("Deliveries can be booked for in-transit orders.")}
              </Typography>
            </DockField>
            <DockField label={t("Start time")}>
              <UiInput
                type="datetime-local"
                required
                value={startsAt}
                onChange={(event) => setStartsAt(event.target.value)}
                className={input}
              />
            </DockField>
            <DockField label={t("End time")}>
              <UiInput
                type="datetime-local"
                required
                value={endsAt}
                onChange={(event) => setEndsAt(event.target.value)}
                className={input}
              />
            </DockField>
            <DockField label={t("Handling notes")} wide>
              <UiTextarea
                name="notes"
                maxLength={500}
                rows={2}
                className={input}
                placeholder={t("Optional instructions for the dock team")}
              />
            </DockField>
          </Box>
        )}
      </DockDialog>
    </Box>
  );
}
