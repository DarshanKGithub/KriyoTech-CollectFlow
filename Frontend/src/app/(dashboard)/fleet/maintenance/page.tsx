"use client";
import { ProviderMessage } from "@/components/provider-message";
import { useLanguage } from "@/components/language-provider";

import { ContentSkeleton } from "@/components/content-skeleton";
import { EmptyState } from "@/components/empty-state";
import { applyFieldErrors } from "@/components/form-validation";
import { useListPagination } from "@/components/list-pagination";
import {
  UiForm,
  UiInput,
  UiLabel,
  UiSelect,
  UiTextarea,
} from "@/components/product-ui";
import { apiFetch } from "@/lib/api";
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
  AlertTriangle,
  ArrowRight,
  CalendarDays,
  ClipboardList,
  Plus,
  RefreshCw,
  Search,
  Truck,
  Wrench,
} from "lucide-react";
import Link from "next/link";
import {
  useCallback,
  useEffect,
  useState,
  type FormEvent,
  type ReactNode,
} from "react";

type Vehicle = { id: string; registration_number: string; make_model?: string };
type Work = {
  id: string;
  vehicle_id: string;
  registration_number: string;
  category_label: string;
  description: string;
  service_date: string;
  odometer_km: string | null;
  cost: string;
  vendor: string;
  next_due_date: string | null;
  next_due_odometer_km: string | null;
  receipt_filename: string | null;
  notes: string;
  breakdown_at: string | null;
  returned_to_service_at: string | null;
  downtime_hours: number | null;
  failure_code: string;
};
type HistoryFilter = "" | "breakdown" | "soon" | "overdue";

const number = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 2 });
const currency = new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
});
const date = new Intl.DateTimeFormat("en-IN", {
  dateStyle: "medium",
  timeZone: "UTC",
});
const timestamp = new Intl.DateTimeFormat("en-IN", {
  dateStyle: "medium",
  timeStyle: "short",
});
const panel = {
  minWidth: 0,
  bgcolor: "#FFFFFF",
  border: "1px solid",
  borderColor: "divider",
  borderRadius: 2.5,
  boxShadow: "0 2px 6px #20372B08",
};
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
const muted = { color: "#53685C", fontSize: ".8125rem", lineHeight: 1.45 };
const danger = { bgcolor: "#F9E7E6", color: "#932F36" };
const warning = { bgcolor: "#F8ECD9", color: "#794310" };
const wide = "@container maintenance (min-width: 850px)";
const historyRow = {
  display: "grid",
  gridTemplateColumns: "repeat(2, minmax(0, 1fr))",
  alignItems: "start",
  gap: { xs: 1, sm: 1.5 },
  px: { xs: 1.5, sm: 2 },
  [wide]: {
    gridTemplateColumns:
      "minmax(0, 1.05fr) minmax(0, 1.9fr) minmax(0, 1fr) minmax(0, 1.05fr) minmax(92px, .7fr)",
  },
};
const cellLabel = {
  ...muted,
  fontSize: ".75rem",
  fontWeight: 700,
  [wide]: { display: "none" },
};
const categoryOptions = {
  SERVICE: "Routine service",
  REPAIR: "Repair",
  TYRE: "Tyres",
  ENGINE: "Engine",
  BRAKES: "Brakes",
  ELECTRICAL: "Electrical",
  OTHER: "Other",
};

const isOffRoad = (work: Work) =>
  Boolean(work.breakdown_at && !work.returned_to_service_at);
const localDate = (value: Date) =>
  [
    value.getFullYear(),
    String(value.getMonth() + 1).padStart(2, "0"),
    String(value.getDate()).padStart(2, "0"),
  ].join("-");
const formatDate = (value: string) => date.format(new Date(value));

export default function TruckMaintenancePage() {
  const { t } = useLanguage();
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [rows, setRows] = useState<Work[]>([]);
  const [loading, setLoading] = useState(true);
  const [loaded, setLoaded] = useState(false);
  const [saving, setSaving] = useState(false);
  const [returning, setReturning] = useState<string | null>(null);
  const [loadError, setLoadError] = useState("");
  const [saveError, setSaveError] = useState("");
  const [repairError, setRepairError] = useState("");
  const [notice, setNotice] = useState("");
  const [addOpen, setAddOpen] = useState(false);
  const [search, setSearch] = useState("");
  const [vehicleFilter, setVehicleFilter] = useState("");
  const [serviceFilter, setServiceFilter] = useState("");
  const [historyFilter, setHistoryFilter] = useState<HistoryFilter>("");
  useEffect(() => {
    setServiceFilter(
      new URLSearchParams(window.location.search).get("service") || "",
    );
  }, []);

  const load = useCallback(async () => {
    setLoading(true);
    setLoadError("");
    try {
      const [vehicleResponse, maintenanceResponse] = await Promise.all([
        apiFetch("/fleet/vehicles"),
        apiFetch("/fleet/maintenance"),
      ]);
      const [vehicleData, maintenanceData] = await Promise.all([
        vehicleResponse.json(),
        maintenanceResponse.json(),
      ]);
      if (!vehicleResponse.ok || !maintenanceResponse.ok) {
        throw new Error(
          vehicleData.error ||
            maintenanceData.error ||
            "Could not load maintenance records.",
        );
      }
      setVehicles(vehicleData);
      setRows(maintenanceData);
      setLoaded(true);
    } catch (error) {
      setLoadError(
        error instanceof Error
          ? error.message
          : "Could not load maintenance records.",
      );
    } finally {
      setLoading(false);
    }
  }, []);
  useEffect(() => {
    void load();
  }, [load]);

  function openServiceDialog() {
    setSaveError("");
    setAddOpen(true);
  }

  async function returnToService(id: string, reason: string) {
    setReturning(id);
    setRepairError("");
    setNotice("");
    try {
      const response = await apiFetch(
        `/fleet/maintenance/${id}/return-to-service`,
        { method: "POST", body: JSON.stringify({ reason }) },
      );
      const data = await response.json();
      if (!response.ok)
        throw new Error(data.error || "Could not update the breakdown.");
      setNotice("Truck return to service recorded.");
      await load();
    } catch (error) {
      setRepairError(
        error instanceof Error
          ? error.message
          : "Could not update the breakdown.",
      );
    } finally {
      setReturning(null);
    }
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    setSaving(true);
    setSaveError("");
    setNotice("");
    try {
      const payload = new FormData(form);
      for (const key of ["breakdown_at", "returned_to_service_at"]) {
        const value = String(payload.get(key) || "");
        if (value) payload.set(key, new Date(value).toISOString());
      }
      const response = await apiFetch("/fleet/maintenance", {
        method: "POST",
        body: payload,
      });
      const data = await response.json();
      if (!response.ok) {
        applyFieldErrors(form, data);
        throw new Error(
          typeof data.error === "string"
            ? data.error
            : "Could not save the maintenance record. Check the fields and try again.",
        );
      }
      form.reset();
      setAddOpen(false);
      setNotice(`Maintenance saved for ${data.registration_number}.`);
      await load();
    } catch (error) {
      setSaveError(
        error instanceof Error
          ? error.message
          : "Could not save the maintenance record.",
      );
    } finally {
      setSaving(false);
    }
  }

  const now = new Date();
  const today = localDate(now);
  now.setDate(now.getDate() + 30);
  const dueSoonThrough = localDate(now);
  const dueStatus = (row: Work): "overdue" | "soon" | "" => {
    if (!row.next_due_date) return "";
    if (row.next_due_date < today) return "overdue";
    return row.next_due_date <= dueSoonThrough ? "soon" : "";
  };
  const openBreakdowns = rows.filter(isOffRoad);
  const query = search.trim().toLowerCase();
  const filteredRows = rows
    .filter(
      (row) =>
        (!serviceFilter || row.id === serviceFilter) &&
        (!vehicleFilter || row.vehicle_id === vehicleFilter) &&
        (!historyFilter ||
          (historyFilter === "breakdown"
            ? isOffRoad(row)
            : dueStatus(row) === historyFilter)) &&
        [
          row.registration_number,
          row.description,
          row.category_label,
          row.vendor,
          row.failure_code,
        ]
          .join(" ")
          .toLowerCase()
          .includes(query),
    )
    .sort((a, b) => b.service_date.localeCompare(a.service_date));
  const filtered = Boolean(
    query || vehicleFilter || historyFilter || serviceFilter,
  );
  const page = useListPagination(
    filteredRows,
    `${historyFilter}:${vehicleFilter}:${serviceFilter}:${query}`,
    "Maintenance history pagination",
  );
  const busy = loading || saving || returning !== null;
  const metrics = [
    {
      label: "Service records",
      filter: "",
      value: rows.length,
      icon: ClipboardList,
      tone: {},
    },
    {
      label: "Open breakdowns",
      filter: "breakdown",
      value: openBreakdowns.length,
      icon: AlertTriangle,
      tone: danger,
    },
    {
      label: "Service due soon",
      filter: "soon",
      value: rows.filter((row) => dueStatus(row) === "soon").length,
      icon: CalendarDays,
      tone: warning,
    },
    {
      label: "Overdue service",
      filter: "overdue",
      value: rows.filter((row) => dueStatus(row) === "overdue").length,
      icon: Wrench,
      tone: danger,
    },
  ] as const;

  function clearFilters() {
    setSearch("");
    setVehicleFilter("");
    setServiceFilter("");
    setHistoryFilter("");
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
        containerName: "maintenance",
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
            {t("Maintenance")}
          </Typography>
          <Typography sx={{ mt: 0.5, fontSize: ".875rem", color: "#D7E9DC" }}>
            {t(
              "Track repairs, service costs, and upcoming maintenance across your fleet.",
            )}
          </Typography>
        </Box>
        <Box sx={{ display: "flex", flexWrap: "wrap", gap: 1 }}>
          <Button
            onClick={() => void load()}
            disabled={busy}
            startIcon={<RefreshCw size={16} aria-hidden />}
            sx={{
              color: "#D7E9DC",
              "&:hover": { bgcolor: "#FFFFFF18" },
              "&.Mui-disabled": { color: "#B9D0C1" },
            }}
          >
            {loading && loaded ? t("Refreshing…") : t("Refresh")}
          </Button>
          <Button
            component={Link}
            href="/fleet/maintenance/work-orders"
            variant="outlined"
            endIcon={<ArrowRight size={16} aria-hidden />}
            sx={{
              color: "#FFFFFF",
              borderColor: "#86A592",
              "&:hover": { bgcolor: "#FFFFFF18" },
            }}
          >
            {t("Work orders")}
          </Button>
          <Button
            variant="contained"
            disableElevation
            disabled={busy}
            aria-haspopup="dialog"
            onClick={openServiceDialog}
            startIcon={<Plus size={17} aria-hidden />}
            sx={{
              bgcolor: "#ECF4E9",
              color: "#193B2B",
              "&:hover": { bgcolor: "#FFFFFF" },
              "&.Mui-disabled": { bgcolor: "#FFFFFF20", color: "#CADAD0" },
            }}
          >
            {t("Add service record")}
          </Button>
        </Box>
      </Box>

      <Box
        component="section"
        aria-label={t("Filter service history")}
        sx={{
          display: "grid",
          gridTemplateColumns: "repeat(2, minmax(0, 1fr))",
          gap: { xs: 1, sm: 1.5 },
          "@container maintenance (min-width: 640px)": {
            gridTemplateColumns: "repeat(4, minmax(0, 1fr))",
          },
        }}
      >
        {metrics.map(({ label, filter, value, icon: Icon, tone }) => (
          <ButtonBase
            key={label}
            type="button"
            disabled={!loaded}
            aria-pressed={historyFilter === filter}
            onClick={() => {
              setHistoryFilter(filter);
              setServiceFilter("");
            }}
            sx={{
              ...panel,
              minHeight: 62,
              gap: 1,
              p: { xs: 1, sm: 1.5 },
              justifyContent: "flex-start",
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
                {loaded ? number.format(value) : "—"}
              </Typography>
            </Box>
          </ButtonBase>
        ))}
      </Box>

      {notice && (
        <Alert severity="success" onClose={() => setNotice("")}>
          <ProviderMessage message={notice} />
        </Alert>
      )}
      {loadError && (
        <Alert severity="warning">
          <ProviderMessage message={loadError} />
          {loaded ? t(" Showing the previously loaded records.") : ""}
        </Alert>
      )}

      {(openBreakdowns.length > 0 || repairError) && (
        <Box
          component="section"
          aria-labelledby="maintenance-breakdowns"
          sx={{ ...panel, overflow: "hidden", borderColor: "#ECD3D2" }}
        >
          <Box
            component="header"
            sx={{
              display: "flex",
              alignItems: "center",
              gap: 1,
              px: { xs: 1.5, sm: 2 },
              py: 1.25,
              bgcolor: "#FDF3F0",
              color: "#932F36",
            }}
          >
            <AlertTriangle size={17} aria-hidden />
            <Typography
              component="h2"
              id="maintenance-breakdowns"
              sx={{ fontSize: "1rem", fontWeight: 750 }}
            >
              {t("Trucks awaiting repair")}
            </Typography>
          </Box>
          {repairError && (
            <Alert severity="error" onClose={() => setRepairError("")}>
              <ProviderMessage message={repairError} />
            </Alert>
          )}
          {openBreakdowns.map((row) => (
            <BreakdownRow
              key={row.id}
              row={row}
              busy={busy}
              returning={returning === row.id}
              onReturn={returnToService}
            />
          ))}
        </Box>
      )}

      <Box
        component="section"
        aria-labelledby="maintenance-history"
        aria-busy={loading}
        sx={{ ...panel, overflow: "hidden" }}
      >
        <Box
          component="header"
          sx={{
            display: "flex",
            flexWrap: "wrap",
            alignItems: "center",
            justifyContent: "space-between",
            gap: 1.25,
            p: { xs: 1.5, sm: 2 },
          }}
        >
          <Box>
            <Typography
              component="h2"
              id="maintenance-history"
              sx={{ fontSize: "1.0625rem", fontWeight: 750 }}
            >
              {t("Service and repair history")}
            </Typography>
            {loaded && (
              <Typography aria-live="polite" sx={muted}>
                {filtered
                  ? t("{value1} of {value2} records", {
                      value1: String(number.format(filteredRows.length)),
                      value2: String(number.format(rows.length)),
                    })
                  : `${number.format(rows.length)} ${rows.length === 1 ? "record" : "records"}`}
              </Typography>
            )}
          </Box>
          <Box
            sx={{
              flex: "1 1 390px",
              display: "flex",
              justifyContent: "flex-end",
              alignItems: "center",
              flexWrap: "wrap",
              gap: 1,
            }}
          >
            <TextField
              size="small"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder={t("Truck, repair, or workshop")}
              slotProps={{
                htmlInput: { "aria-label": "Search maintenance" },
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
                [wide]: { flex: "0 1 290px" },
              }}
            />
            <UiSelect
              value={vehicleFilter}
              onChange={(event) => setVehicleFilter(event.target.value)}
              aria-label="Filter by truck"
            >
              <option value="">{t("All trucks")}</option>
              {vehicles.map((vehicle) => (
                <option key={vehicle.id} value={vehicle.id}>
                  {vehicle.registration_number}
                </option>
              ))}
            </UiSelect>
            {filtered && (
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
            label={t("Loading maintenance records")}
          />
        ) : page.rows.length > 0 ? (
          <>
            <MaintenanceRegister rows={page.rows} dueStatus={dueStatus} />
            {filteredRows.length > 10 && page.controls}
          </>
        ) : (
          <Box sx={{ borderTop: "1px solid", borderColor: "divider" }}>
            {!loaded ? (
              <EmptyState
                kind="error"
                title={t("Could not load maintenance records")}
                actionLabel={t("Retry")}
                onAction={() => void load()}
              />
            ) : filtered ? (
              <EmptyState
                kind="search"
                title={t("No matching records")}
                description={t("Try another truck or clear the filters.")}
              />
            ) : (
              <EmptyState
                title={t("No service records yet")}
                description={t(
                  "Add a service or repair record to start the maintenance history.",
                )}
              />
            )}
          </Box>
        )}
      </Box>

      <MaintenanceDialog
        open={addOpen}
        vehicles={vehicles}
        saving={saving}
        error={saveError}
        onSubmit={submit}
        onClose={() => setAddOpen(false)}
      />
    </Box>
  );
}

function BreakdownRow({
  row,
  busy,
  returning,
  onReturn,
}: {
  row: Work;
  busy: boolean;
  returning: boolean;
  onReturn: (id: string, reason: string) => Promise<void>;
}) {
  const { t } = useLanguage();
  const [reason, setReason] = useState("");
  return (
    <Box
      component="article"
      sx={{
        display: "grid",
        alignItems: "center",
        gap: 1.25,
        px: { xs: 1.5, sm: 2 },
        py: 1.25,
        borderTop: "1px solid #F4E4E3",
        [wide]: {
          gridTemplateColumns:
            "minmax(0, .8fr) minmax(0, 1fr) minmax(0, 1.65fr)",
        },
      }}
    >
      <Box sx={{ display: "flex", gap: 1, alignItems: "center", minWidth: 0 }}>
        <Box sx={{ ...iconTile, ...danger }}>
          <Truck size={17} aria-hidden />
        </Box>
        <Box sx={{ overflowWrap: "anywhere" }}>
          <Typography
            component="h3"
            sx={{ fontSize: ".9375rem", fontWeight: 750 }}
          >
            {row.registration_number}
          </Typography>
          <Typography sx={muted}>
            {row.failure_code || row.description}
          </Typography>
        </Box>
      </Box>
      <Box
        sx={{
          display: "flex",
          flexWrap: "wrap",
          alignItems: "center",
          gap: 0.75,
        }}
      >
        <Chip
          size="small"
          label={t("Off road")}
          sx={{ ...danger, fontWeight: 700 }}
        />
        <Box>
          {row.breakdown_at && (
            <Typography sx={muted}>
              {t("Since ")}
              {timestamp.format(new Date(row.breakdown_at))}
            </Typography>
          )}
          {row.downtime_hours !== null && (
            <Typography sx={muted}>
              {number.format(row.downtime_hours)}
              {t(" hr downtime")}
            </Typography>
          )}
        </Box>
      </Box>
      <Box
        component="form"
        onSubmit={(event) => {
          event.preventDefault();
          if (!busy && reason.trim()) void onReturn(row.id, reason.trim());
        }}
        sx={{
          display: "flex",
          flexWrap: "wrap",
          alignItems: "center",
          gap: 0.75,
        }}
      >
        <TextField
          size="small"
          value={reason}
          onChange={(event) => setReason(event.target.value)}
          placeholder={t("Repair or safety checks completed")}
          slotProps={{
            htmlInput: {
              "aria-label": `Repair notes for ${row.registration_number}`,
            },
          }}
          sx={{ flex: "1 1 180px", minWidth: 0 }}
        />
        <Button
          type="submit"
          variant="outlined"
          disabled={busy || !reason.trim()}
          sx={{ minHeight: 40 }}
        >
          {returning ? t("Updating…") : t("Back in service")}
        </Button>
      </Box>
    </Box>
  );
}

function MaintenanceRegister({
  rows,
  dueStatus,
}: {
  rows: Work[];
  dueStatus: (work: Work) => "overdue" | "soon" | "";
}) {
  const { t } = useLanguage();
  return (
    <Box
      role="table"
      aria-labelledby="maintenance-history"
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
            ...historyRow,
            py: 0.9,
            bgcolor: "#F4F7F1",
            color: "#53685C",
            fontSize: ".8125rem",
            fontWeight: 700,
          }}
        >
          {[
            "Truck",
            "Work completed",
            "Service date",
            "Next service",
            "Cost",
          ].map((label) => (
            <Box key={label} role="columnheader">
              {label}
            </Box>
          ))}
        </Box>
      </Box>
      <Box role="rowgroup">
        {rows.map((row) => {
          const due = dueStatus(row);
          return (
            <Box
              role="row"
              key={row.id}
              sx={{
                ...historyRow,
                py: 1.25,
                overflowWrap: "anywhere",
                "& + &": { borderTop: "1px solid", borderColor: "divider" },
                [wide]: {
                  ...historyRow[wide],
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
                  gap: 0.75,
                  minWidth: 0,
                  gridColumn: "1 / -1",
                  [wide]: { gridColumn: "auto" },
                }}
              >
                <Box sx={iconTile}>
                  <Truck size={17} aria-hidden />
                </Box>
                <Box>
                  <Typography sx={{ fontSize: ".9375rem", fontWeight: 750 }}>
                    {row.registration_number}
                  </Typography>
                  <Typography sx={muted}>{row.category_label}</Typography>
                </Box>
              </Box>
              <Box
                role="cell"
                sx={{
                  minWidth: 0,
                  gridColumn: "1 / -1",
                  [wide]: { gridColumn: "auto" },
                }}
              >
                <Typography sx={{ fontSize: ".875rem", fontWeight: 650 }}>
                  {row.description}
                </Typography>
                {row.vendor && (
                  <Typography sx={muted}>
                    {t("Workshop · ")}
                    {row.vendor}
                  </Typography>
                )}
                {row.receipt_filename && (
                  <Typography sx={muted}>
                    {t("Receipt · ")}
                    {row.receipt_filename}
                  </Typography>
                )}
                {row.notes && (
                  <Typography sx={{ ...muted, whiteSpace: "pre-line" }}>
                    {row.notes}
                  </Typography>
                )}
              </Box>
              <Box role="cell">
                <Typography aria-hidden sx={cellLabel}>
                  {t("Service date")}
                </Typography>
                <Typography
                  component="time"
                  dateTime={row.service_date}
                  sx={{ fontSize: ".875rem", fontWeight: 650 }}
                >
                  {formatDate(row.service_date)}
                </Typography>
                <Typography sx={muted}>
                  {row.odometer_km
                    ? t("{value1} km", {
                        value1: String(number.format(Number(row.odometer_km))),
                      })
                    : t("Odometer pending")}
                </Typography>
              </Box>
              <Box role="cell">
                <Typography aria-hidden sx={cellLabel}>
                  {t("Next service")}
                </Typography>
                {row.next_due_date && (
                  <Typography
                    component="time"
                    dateTime={row.next_due_date}
                    sx={{
                      display: "block",
                      fontSize: ".875rem",
                      fontWeight: 650,
                    }}
                  >
                    {formatDate(row.next_due_date)}
                  </Typography>
                )}
                {row.next_due_odometer_km && (
                  <Typography sx={muted}>
                    {number.format(Number(row.next_due_odometer_km))}
                    {t(" km")}
                  </Typography>
                )}
                {!row.next_due_date && !row.next_due_odometer_km && (
                  <Typography sx={muted}>{t("Unscheduled")}</Typography>
                )}
                {due && (
                  <Chip
                    size="small"
                    label={due === "overdue" ? t("Overdue") : t("Due soon")}
                    sx={{
                      ...(due === "overdue" ? danger : warning),
                      mt: 0.35,
                      fontWeight: 700,
                    }}
                  />
                )}
              </Box>
              <Box role="cell">
                <Typography aria-hidden sx={cellLabel}>
                  {t("Cost")}
                </Typography>
                <Typography
                  sx={{
                    fontSize: ".875rem",
                    fontWeight: 750,
                    fontVariantNumeric: "tabular-nums",
                  }}
                >
                  {currency.format(Number(row.cost))}
                </Typography>
              </Box>
            </Box>
          );
        })}
      </Box>
    </Box>
  );
}

function MaintenanceDialog({
  open,
  vehicles,
  saving,
  error,
  onSubmit,
  onClose,
}: {
  open: boolean;
  vehicles: Vehicle[];
  saving: boolean;
  error: string;
  onSubmit: (event: FormEvent<HTMLFormElement>) => Promise<void>;
  onClose: () => void;
}) {
  const { t } = useLanguage();
  return (
    <Dialog
      open={open}
      onClose={() => {
        if (!saving) onClose();
      }}
      fullWidth
      maxWidth="md"
      aria-labelledby="add-maintenance-title"
    >
      <DialogTitle
        id="add-maintenance-title"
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
        {t(" Add service or repair")}
      </DialogTitle>
      <DialogContent dividers>
        {error && (
          <Alert severity="error" sx={{ mb: 1.5 }}>
            <ProviderMessage message={error} />
          </Alert>
        )}
        {!vehicles.length && (
          <Alert severity="warning" sx={{ mb: 1.5 }}>
            {t("Register a truck before adding service records.")}
          </Alert>
        )}
        <UiForm
          id="maintenance-record-form"
          onSubmit={(event) => void onSubmit(event)}
          encType="multipart/form-data"
        >
          <FormGroup title={t("Service details")}>
            <Field id="vehicle_id" label={t("Truck")} required>
              <UiSelect
                id="vehicle_id"
                name="vehicle_id"
                aria-label="Truck"
                required
                defaultValue=""
              >
                <option value="" disabled>
                  {t("Select a truck")}
                </option>
                {vehicles.map((vehicle) => (
                  <option key={vehicle.id} value={vehicle.id}>
                    {[vehicle.registration_number, vehicle.make_model]
                      .filter(Boolean)
                      .join(" · ")}
                  </option>
                ))}
              </UiSelect>
            </Field>
            <Field id="category" label={t("Work type")}>
              <UiSelect id="category" name="category" defaultValue="SERVICE">
                {Object.entries(categoryOptions).map(([value, label]) => (
                  <option key={value} value={value}>
                    {label}
                  </option>
                ))}
              </UiSelect>
            </Field>
            <Field id="service_date" label={t("Service date")} required>
              <UiInput
                id="service_date"
                name="service_date"
                type="date"
                required
              />
            </Field>
            <Field
              id="description"
              label={t("Work performed")}
              required
              fullWidth
            >
              <UiInput
                id="description"
                name="description"
                maxLength={240}
                required
                placeholder={t("e.g. Replaced brake pads")}
              />
            </Field>
            <Field id="odometer_km" label={t("Odometer (km)")}>
              <UiInput
                id="odometer_km"
                name="odometer_km"
                type="number"
                min="0"
                step="0.01"
              />
            </Field>
            <Field id="cost" label={t("Cost (₹)")}>
              <UiInput
                id="cost"
                name="cost"
                type="number"
                min="0"
                step="0.01"
                defaultValue="0"
              />
            </Field>
            <Field id="vendor" label={t("Workshop")}>
              <UiInput id="vendor" name="vendor" maxLength={180} />
            </Field>
            <Field id="receipt" label={t("Receipt or work order")} fullWidth>
              <UiInput
                id="receipt"
                name="receipt"
                type="file"
                accept=".pdf,image/jpeg,image/png,image/heic,image/heif"
              />
            </Field>
            <Field id="notes" label={t("Notes")} fullWidth>
              <UiTextarea
                id="notes"
                name="notes"
                maxLength={5000}
                rows={2}
                placeholder={t("Parts replaced or checks completed")}
              />
            </Field>
          </FormGroup>
          <FormGroup title={t("Breakdown and recovery")}>
            <Field id="failure_code" label={t("Breakdown reason")}>
              <UiInput
                id="failure_code"
                name="failure_code"
                maxLength={64}
                placeholder={t("e.g. Brake issue")}
              />
            </Field>
            <Field id="breakdown_at" label={t("Breakdown started")}>
              <UiInput
                id="breakdown_at"
                name="breakdown_at"
                type="datetime-local"
              />
            </Field>
            <Field id="returned_to_service_at" label={t("Returned to service")}>
              <UiInput
                id="returned_to_service_at"
                name="returned_to_service_at"
                type="datetime-local"
              />
            </Field>
          </FormGroup>
          <FormGroup title={t("Next service")}>
            <Field id="next_due_date" label={t("Next service date")}>
              <UiInput id="next_due_date" name="next_due_date" type="date" />
            </Field>
            <Field id="next_due_odometer_km" label={t("Next service at (km)")}>
              <UiInput
                id="next_due_odometer_km"
                name="next_due_odometer_km"
                type="number"
                min="0"
                step="0.01"
              />
            </Field>
          </FormGroup>
        </UiForm>
      </DialogContent>
      <DialogActions sx={{ px: 3, py: 1.5 }}>
        <Button disabled={saving} onClick={onClose}>
          {t("Cancel")}
        </Button>
        <Button
          type="submit"
          form="maintenance-record-form"
          variant="contained"
          disableElevation
          disabled={saving || !vehicles.length}
        >
          {saving ? t("Saving…") : t("Save record")}
        </Button>
      </DialogActions>
    </Dialog>
  );
}

function FormGroup({
  title,
  children,
}: {
  title: string;
  children: ReactNode;
}) {
  return (
    <Box
      component="fieldset"
      sx={{
        minWidth: 0,
        border: 0,
        p: 0,
        m: 0,
        "& + &": { mt: 2 },
      }}
    >
      <Typography
        component="legend"
        sx={{ mb: 1, color: "#214735", fontSize: ".9375rem", fontWeight: 750 }}
      >
        {title}
      </Typography>
      <Box
        sx={{
          display: "grid",
          gridTemplateColumns: {
            xs: "minmax(0, 1fr)",
            sm: "repeat(2, minmax(0, 1fr))",
            md: "repeat(3, minmax(0, 1fr))",
          },
          gap: 1.25,
        }}
      >
        {children}
      </Box>
    </Box>
  );
}

function Field({
  id,
  label,
  required,
  fullWidth,
  children,
}: {
  id: string;
  label: string;
  required?: boolean;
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
      <UiLabel htmlFor={id}>
        {label}
        {required && <span aria-hidden> *</span>}
      </UiLabel>
      {children}
    </Box>
  );
}
