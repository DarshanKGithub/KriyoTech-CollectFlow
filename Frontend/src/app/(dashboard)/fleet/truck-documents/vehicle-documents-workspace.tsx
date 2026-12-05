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
  ArrowLeft,
  ArrowRight,
  CalendarDays,
  CheckCircle2,
  Download,
  FileText,
  RefreshCw,
  Search,
  Truck,
  Upload,
} from "lucide-react";
import NextLink from "next/link";
import {
  useCallback,
  useEffect,
  useMemo,
  useState,
  type FormEvent,
} from "react";

type Vehicle = { id: string; registration_number: string; make_model?: string };
type TruckDocument = {
  id: string;
  vehicle_id: string;
  registration_number: string;
  filename: string;
  kind_label: string;
  document_number: string;
  issued_on: string | null;
  expires_on: string | null;
  days_until_expiry: number | null;
  status: DocumentStatus;
  notes: string;
};
type VehicleGroup = { vehicle: Vehicle; count: number };

const statuses = {
  EXPIRED: {
    label: "Expired",
    background: "#F9E7E6",
    color: "#932F36",
    order: 0,
  },
  DUE_SOON: {
    label: "Due soon",
    background: "#F8ECD9",
    color: "#794310",
    order: 1,
  },
  VALID: { label: "Valid", background: "#E2F0E5", color: "#174C35", order: 2 },
  NO_EXPIRY: {
    label: "No expiry date",
    background: "#EEF0ED",
    color: "#48564D",
    order: 3,
  },
};
type DocumentStatus = keyof typeof statuses;

const number = new Intl.NumberFormat("en-IN");
const directoryPath = "/fleet/truck-documents";
const date = new Intl.DateTimeFormat("en-IN", {
  dateStyle: "medium",
  timeZone: "UTC",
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
  flexShrink: 0,
  display: "grid",
  placeItems: "center",
  borderRadius: 2,
  bgcolor: "#E5EFE6",
  color: "#214735",
};
const wide = "@container vehicle-documents (min-width: 760px)";
const registerRow = {
  display: "grid",
  alignItems: "center",
  gridTemplateColumns: "repeat(2, minmax(0, 1fr))",
  px: { xs: 1.5, sm: 2 },
  gap: { xs: 1, sm: 1.5 },
  [wide]: {
    gridTemplateColumns:
      "minmax(0, 1.7fr) minmax(0, 1fr) 128px minmax(132px, 1fr)",
  },
};
const mobileLabel = {
  display: "block",
  color: "#53685C",
  fontSize: ".75rem",
  fontWeight: 650,
  [wide]: { display: "none" },
};
const secondaryText = {
  display: "block",
  color: "#53685C",
  fontSize: ".8125rem",
  lineHeight: 1.4,
};
const documentKinds = {
  PUC: "PUC certificate",
  INSURANCE: "Insurance",
  REGISTRATION: "Registration certificate",
  PERMIT: "Permit",
  FITNESS: "Fitness certificate",
  TAX: "Road tax",
  OTHER: "Other",
};

function statusLabel(row: TruckDocument) {
  if (row.status === "DUE_SOON" && row.days_until_expiry !== null) {
    if (row.days_until_expiry === 0) return "Due today";
    return `Due in ${row.days_until_expiry} ${row.days_until_expiry === 1 ? "day" : "days"}`;
  }
  return (statuses[row.status] ?? statuses.NO_EXPIRY).label;
}

export function VehicleDocumentsWorkspace({
  vehicleId,
}: {
  vehicleId?: string;
}) {
  const { t } = useLanguage();
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [rows, setRows] = useState<TruckDocument[]>([]);
  const [loading, setLoading] = useState(true);
  const [loaded, setLoaded] = useState(false);
  const [saving, setSaving] = useState(false);
  const [loadError, setLoadError] = useState("");
  const [uploadError, setUploadError] = useState("");
  const [downloadError, setDownloadError] = useState("");
  const [notice, setNotice] = useState("");
  const [downloading, setDownloading] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [addDialogOpen, setAddDialogOpen] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setLoadError("");
    try {
      const path = vehicleId
        ? `/fleet/vehicle-documents?${new URLSearchParams({ vehicle_id: vehicleId })}`
        : "/fleet/vehicle-documents";
      const [vehicleResponse, documentResponse] = await Promise.all([
        apiFetch("/fleet/vehicles"),
        apiFetch(path),
      ]);
      const [vehicleData, documentData] = await Promise.all([
        vehicleResponse.json(),
        documentResponse.json(),
      ]);
      if (!vehicleResponse.ok || !documentResponse.ok) {
        throw new Error(
          vehicleData.error ||
            documentData.error ||
            "Could not load vehicle documents.",
        );
      }
      setVehicles(vehicleData);
      setRows(
        vehicleId
          ? documentData.filter(
              (row: TruckDocument) => row.vehicle_id === vehicleId,
            )
          : documentData,
      );
      setLoaded(true);
    } catch (error) {
      setLoadError(
        error instanceof Error
          ? error.message
          : "Could not load vehicle documents.",
      );
    } finally {
      setLoading(false);
    }
  }, [vehicleId]);
  useEffect(() => {
    void load();
  }, [load]);

  function openUpload() {
    setUploadError("");
    setAddDialogOpen(true);
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    setSaving(true);
    setUploadError("");
    setNotice("");
    try {
      const response = await apiFetch("/fleet/vehicle-documents", {
        method: "POST",
        body: new FormData(form),
      });
      const data = await response.json();
      if (!response.ok) {
        applyFieldErrors(form, data);
        throw new Error(
          typeof data.error === "string"
            ? data.error
            : "Could not save the document. Check the fields and try again.",
        );
      }
      form.reset();
      setAddDialogOpen(false);
      setNotice(`Saved ${data.kind_label} for ${data.registration_number}.`);
      await load();
    } catch (error) {
      setUploadError(
        error instanceof Error ? error.message : "Could not save the document.",
      );
    } finally {
      setSaving(false);
    }
  }

  async function download(row: TruckDocument) {
    setDownloading(row.id);
    setDownloadError("");
    try {
      const response = await apiFetch(
        `/fleet/vehicle-documents/${row.id}/download`,
      );
      if (!response.ok) throw new Error("Could not download this document.");
      const url = URL.createObjectURL(await response.blob());
      const link = document.createElement("a");
      link.href = url;
      link.download = row.filename;
      link.click();
      window.setTimeout(() => URL.revokeObjectURL(url), 30_000);
    } catch {
      setDownloadError(`Could not download ${row.filename}. Try again.`);
    } finally {
      setDownloading(null);
    }
  }

  const query = search.trim().toLowerCase();
  const filteredRows = useMemo(
    () =>
      rows
        .filter(
          (row) =>
            (!statusFilter || row.status === statusFilter) &&
            `${row.registration_number} ${row.kind_label} ${row.document_number} ${row.filename}`
              .toLowerCase()
              .includes(query),
        )
        .sort(
          (a, b) =>
            (statuses[a.status]?.order ?? 3) - (statuses[b.status]?.order ?? 3),
        ),
    [rows, query, statusFilter],
  );
  const filtered = Boolean(query || statusFilter);
  const vehicle = vehicles.find((vehicle) => vehicle.id === vehicleId);
  const missingVehicle = Boolean(vehicleId && loaded && !vehicle);
  const groups = useMemo(() => {
    if (vehicleId) return [];
    const byVehicle = new Map<string, VehicleGroup>();
    const vehicleById = new Map(
      vehicles.map((vehicle) => [vehicle.id, vehicle]),
    );
    for (const row of filteredRows) {
      const existing = byVehicle.get(row.vehicle_id);
      if (existing) {
        existing.count += 1;
      } else {
        const vehicle = vehicleById.get(row.vehicle_id) ?? {
          id: row.vehicle_id,
          registration_number: row.registration_number,
        };
        byVehicle.set(row.vehicle_id, { vehicle, count: 1 });
      }
    }
    for (const vehicle of vehicles) {
      if (
        !statusFilter &&
        !byVehicle.has(vehicle.id) &&
        vehicle.registration_number.toLowerCase().includes(query)
      ) {
        byVehicle.set(vehicle.id, { vehicle, count: 0 });
      }
    }
    return [...byVehicle.values()];
  }, [filteredRows, vehicles, query, statusFilter, vehicleId]);
  const page = useListPagination(
    groups,
    `${statusFilter}:${query}`,
    "Vehicles in the document register",
  );
  const metrics = [
    {
      label: "All documents",
      filter: "",
      value: rows.length,
      icon: FileText,
      background: "#E5EFE6",
      color: "#214735",
    },
    {
      ...statuses.EXPIRED,
      filter: "EXPIRED",
      value: rows.filter((row) => row.status === "EXPIRED").length,
      icon: AlertTriangle,
    },
    {
      ...statuses.DUE_SOON,
      filter: "DUE_SOON",
      value: rows.filter((row) => row.status === "DUE_SOON").length,
      icon: CalendarDays,
    },
    {
      ...statuses.VALID,
      filter: "VALID",
      value: rows.filter((row) => row.status === "VALID").length,
      icon: CheckCircle2,
    },
  ];

  function clearFilters() {
    setSearch("");
    setStatusFilter("");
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
        containerName: "vehicle-documents",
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
          {vehicleId && (
            <Button
              component={NextLink}
              href={directoryPath}
              size="small"
              startIcon={<ArrowLeft size={15} aria-hidden />}
              sx={{
                color: "#D7E9DC",
                px: 0,
                mb: 0.5,
                "&:hover": { color: "#FFFFFF", bgcolor: "transparent" },
              }}
            >
              {t("All vehicles")}
            </Button>
          )}
          <Typography
            component="h1"
            sx={{
              fontSize: { xs: "1.5rem", sm: "2rem" },
              fontWeight: 750,
              letterSpacing: "-.035em",
              lineHeight: 1.15,
            }}
          >
            {vehicle?.registration_number ?? t("Vehicle Documents")}
          </Typography>
          <Typography sx={{ mt: 0.5, fontSize: ".875rem", color: "#D7E9DC" }}>
            {vehicle
              ? [vehicle.make_model, "Vehicle documents"]
                  .filter(Boolean)
                  .join(" · ")
              : t(
                  "Manage insurance, permits and certificates, and track upcoming expiries.",
                )}
          </Typography>
        </Box>
        <Box sx={{ display: "flex", flexWrap: "wrap", gap: 1 }}>
          <Button
            variant="outlined"
            disabled={loading || saving}
            onClick={() => void load()}
            startIcon={<RefreshCw size={16} aria-hidden />}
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
            variant="contained"
            disableElevation
            disabled={loading || saving || Boolean(vehicleId && !vehicle)}
            aria-haspopup="dialog"
            onClick={openUpload}
            startIcon={<Upload size={16} aria-hidden />}
            sx={{
              bgcolor: "#ECF4E9",
              color: "#193B2B",
              "&:hover": { bgcolor: "#FFFFFF" },
              "&.Mui-disabled": { bgcolor: "#FFFFFF20", color: "#CADAD0" },
            }}
          >
            {t("Add document")}
          </Button>
        </Box>
      </Box>

      <Box
        component="section"
        aria-label={t("Filter documents by status")}
        sx={{
          display: "grid",
          gridTemplateColumns: "repeat(2, minmax(0, 1fr))",
          gap: { xs: 1, sm: 1.5 },
          "@container vehicle-documents (min-width: 620px)": {
            gridTemplateColumns: "repeat(4, minmax(0, 1fr))",
          },
        }}
      >
        {metrics.map(
          ({ label, value, filter, icon: Icon, background, color }) => (
            <ButtonBase
              key={label}
              type="button"
              disabled={!loaded}
              aria-pressed={statusFilter === filter}
              onClick={() => setStatusFilter(filter)}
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
                  bgcolor: background,
                  color,
                }}
              >
                <Icon size={17} aria-hidden />
              </Box>
              <Box component="span">
                <Typography
                  component="span"
                  sx={{ ...secondaryText, fontWeight: 650 }}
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
          ),
        )}
      </Box>

      {notice && (
        <Alert severity="success" onClose={() => setNotice("")}>
          <ProviderMessage message={notice} />
        </Alert>
      )}
      {loadError && (
        <Alert severity="warning">
          <ProviderMessage message={loadError} />
          {loaded ? t(" Showing the previously loaded documents.") : ""}
        </Alert>
      )}
      {downloadError && (
        <Alert severity="error" onClose={() => setDownloadError("")}>
          <ProviderMessage message={downloadError} />
        </Alert>
      )}

      <Box
        component="section"
        aria-labelledby="vehicle-document-register"
        aria-busy={loading}
        sx={{ display: "grid", gap: 1.25, minWidth: 0 }}
      >
        <Box
          component="header"
          sx={{
            ...panel,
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
              id="vehicle-document-register"
              sx={{ fontSize: "1.0625rem", fontWeight: 750 }}
            >
              {vehicleId ? t("Saved documents") : t("Documents by vehicle")}
            </Typography>
            {loaded && (
              <Typography aria-live="polite" sx={secondaryText}>
                {filtered
                  ? t("{value1} of {value2} documents", {
                      value1: String(number.format(filteredRows.length)),
                      value2: String(number.format(rows.length)),
                    })
                  : `${number.format(rows.length)} ${rows.length === 1 ? "document" : "documents"}`}
              </Typography>
            )}
          </Box>
          <Box
            sx={{
              display: "flex",
              flexWrap: "wrap",
              alignItems: "center",
              justifyContent: "flex-end",
              gap: 1,
              flex: "1 1 360px",
            }}
          >
            <TextField
              size="small"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder={
                vehicleId
                  ? t("Document or filename")
                  : t("Registration, document, or filename")
              }
              slotProps={{
                htmlInput: { "aria-label": "Search vehicle documents" },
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
                [wide]: { flex: "0 1 300px" },
              }}
            />
            <UiSelect
              value={statusFilter}
              onChange={(event) => setStatusFilter(event.target.value)}
              aria-label="Filter by document status"
            >
              <option value="">{t("All statuses")}</option>
              {Object.entries(statuses).map(([value, { label }]) => (
                <option key={value} value={value}>
                  {label}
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
            label={t("Loading vehicle documents")}
          />
        ) : vehicle && filteredRows.length > 0 ? (
          <Box sx={{ ...panel, overflow: "hidden" }}>
            <DocumentRegister
              rows={filteredRows}
              labelledBy="vehicle-document-register"
              downloading={downloading}
              onDownload={download}
            />
          </Box>
        ) : page.rows.length > 0 ? (
          <>
            {page.rows.map((group) => (
              <VehicleDocumentLink key={group.vehicle.id} group={group} />
            ))}
            {groups.length > 10 && (
              <Box sx={{ ...panel, overflow: "hidden" }}>{page.controls}</Box>
            )}
          </>
        ) : (
          <Box sx={panel}>
            {!loaded ? (
              <EmptyState
                kind="error"
                title={t("Could not load documents")}
                actionLabel={t("Retry")}
                onAction={() => void load()}
              />
            ) : missingVehicle ? (
              <EmptyState
                title={t("Vehicle not found")}
                description={t(
                  "Choose a registered vehicle from the document list.",
                )}
              />
            ) : filtered ? (
              <EmptyState
                kind="search"
                title={t("No matching documents")}
                description={t("Try another search or status filter.")}
              />
            ) : vehicle ? (
              <EmptyState
                title={t("No documents saved for this vehicle")}
                description={t(
                  "Add an insurance policy, permit, or certificate.",
                )}
              />
            ) : (
              <EmptyState
                title={t("No vehicles registered")}
                description={t(
                  "Register a vehicle before adding insurance, permits, or certificates.",
                )}
              />
            )}
          </Box>
        )}
      </Box>

      <DocumentUploadDialog
        open={addDialogOpen}
        vehicles={vehicles}
        vehicle={vehicle}
        saving={saving}
        error={uploadError}
        onSubmit={submit}
        onClose={() => setAddDialogOpen(false)}
      />
    </Box>
  );
}

function VehicleDocumentLink({
  group: { vehicle, count },
}: {
  group: VehicleGroup;
}) {
  return (
    <ButtonBase
      component={NextLink}
      href={`${directoryPath}/${encodeURIComponent(vehicle.id)}`}
      sx={{
        ...panel,
        justifyContent: "space-between",
        flexWrap: "wrap",
        gap: 1.25,
        px: { xs: 1.5, sm: 2 },
        py: 1.25,
        textAlign: "left",
        "&:hover": { bgcolor: "#F4F7F0", borderColor: "#ABCBB5" },
        "&.Mui-focusVisible": {
          outline: "2px solid #16734A",
          outlineOffset: -2,
        },
      }}
    >
      <Box
        component="span"
        sx={{ display: "flex", alignItems: "center", gap: 1, minWidth: 0 }}
      >
        <Box component="span" sx={iconTile}>
          <Truck size={18} aria-hidden />
        </Box>
        <Box component="span" sx={{ overflowWrap: "anywhere" }}>
          <Typography
            component="span"
            sx={{ display: "block", fontSize: "1rem", fontWeight: 750 }}
          >
            {vehicle.registration_number}
          </Typography>
          {vehicle.make_model && (
            <Typography component="span" sx={secondaryText}>
              {vehicle.make_model}
            </Typography>
          )}
        </Box>
      </Box>
      <Box
        component="span"
        sx={{
          display: "inline-flex",
          alignItems: "center",
          gap: 1.25,
          color: "#214735",
        }}
      >
        <Chip
          component="span"
          size="small"
          label={`${number.format(count)} ${count === 1 ? "document" : "documents"}`}
          sx={{
            bgcolor: count ? "#E5EFE6" : "#EEF0ED",
            color: count ? "#214735" : "#48564D",
            fontWeight: 700,
          }}
        />
        <ArrowRight size={17} aria-hidden />
      </Box>
    </ButtonBase>
  );
}

function DocumentRegister({
  rows,
  labelledBy,
  downloading,
  onDownload,
}: {
  rows: TruckDocument[];
  labelledBy: string;
  downloading: string | null;
  onDownload: (row: TruckDocument) => Promise<void>;
}) {
  const { t } = useLanguage();
  return (
    <Box
      role="table"
      aria-labelledby={labelledBy}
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
          {["Document", "Expiry", "Status", "File"].map((label) => (
            <Box key={label} role="columnheader">
              {label}
            </Box>
          ))}
        </Box>
      </Box>
      <Box role="rowgroup">
        {rows.map((row) => {
          const tone = statuses[row.status] ?? statuses.NO_EXPIRY;
          return (
            <Box
              role="row"
              key={row.id}
              sx={{
                ...registerRow,
                py: 1.25,
                overflowWrap: "anywhere",
                "& + &": { borderTop: "1px solid", borderColor: "divider" },
                [wide]: {
                  ...registerRow[wide],
                  py: 1,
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
                  <FileText size={17} aria-hidden />
                </Box>
                <Box sx={{ minWidth: 0 }}>
                  <Typography sx={{ fontSize: ".9375rem", fontWeight: 750 }}>
                    {row.kind_label}
                  </Typography>
                  {row.document_number && (
                    <Typography
                      sx={{
                        ...secondaryText,
                        fontVariantNumeric: "tabular-nums",
                      }}
                    >
                      {row.document_number}
                    </Typography>
                  )}
                  {row.notes && (
                    <Typography sx={secondaryText}>{row.notes}</Typography>
                  )}
                </Box>
              </Box>
              <Box role="cell">
                <Typography component="span" aria-hidden sx={mobileLabel}>
                  {t("Expiry")}
                </Typography>
                <Typography
                  component="span"
                  sx={{
                    display: "block",
                    fontSize: ".875rem",
                    fontWeight: 650,
                  }}
                >
                  {row.expires_on ? (
                    <time dateTime={row.expires_on}>
                      {date.format(new Date(row.expires_on))}
                    </time>
                  ) : (
                    "—"
                  )}
                </Typography>
                {row.issued_on && (
                  <Typography component="span" sx={secondaryText}>
                    {t("Issued ")}
                    <time dateTime={row.issued_on}>
                      {date.format(new Date(row.issued_on))}
                    </time>
                  </Typography>
                )}
              </Box>
              <Box role="cell">
                <Typography
                  component="span"
                  aria-hidden
                  sx={{ ...mobileLabel, mb: 0.25 }}
                >
                  {t("Status")}
                </Typography>
                <Chip
                  size="small"
                  label={statusLabel(row)}
                  sx={{
                    bgcolor: tone.background,
                    color: tone.color,
                    fontWeight: 700,
                    maxWidth: "100%",
                  }}
                />
              </Box>
              <Box role="cell" sx={{ minWidth: 0 }}>
                <Button
                  size="small"
                  variant="outlined"
                  onClick={() => void onDownload(row)}
                  disabled={downloading !== null}
                  aria-label={t("Download {value1}", {
                    value1: String(row.filename),
                  })}
                  startIcon={<Download size={15} aria-hidden />}
                >
                  {downloading === row.id ? t("Downloading…") : t("Download")}
                </Button>
                <Typography
                  component="span"
                  sx={{ ...secondaryText, mt: 0.35 }}
                >
                  {row.filename}
                </Typography>
              </Box>
            </Box>
          );
        })}
      </Box>
    </Box>
  );
}

function DocumentUploadDialog({
  open,
  vehicles,
  vehicle,
  saving,
  error,
  onSubmit,
  onClose,
}: {
  open: boolean;
  vehicles: Vehicle[];
  vehicle?: Vehicle;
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
      maxWidth="sm"
      aria-labelledby="vehicle-document-upload-title"
    >
      <DialogTitle
        id="vehicle-document-upload-title"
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
          <Upload size={18} aria-hidden />
        </Box>
        {t("Add a vehicle document")}
      </DialogTitle>
      <DialogContent dividers>
        {error && (
          <Alert severity="error" sx={{ mb: 1.5 }}>
            <ProviderMessage message={error} />
          </Alert>
        )}
        {!vehicles.length && (
          <Alert severity="warning" sx={{ mb: 1.5 }}>
            {t("Register a vehicle before uploading its documents.")}
          </Alert>
        )}
        <UiForm
          id="vehicle-document-upload"
          onSubmit={(event) => void onSubmit(event)}
        >
          <Box
            sx={{
              display: "grid",
              gridTemplateColumns: {
                xs: "minmax(0, 1fr)",
                sm: "repeat(2, minmax(0, 1fr))",
              },
              gap: 1.5,
              "& label": { color: "#20372B" },
            }}
          >
            {vehicle ? (
              <Box sx={{ gridColumn: "1 / -1" }}>
                <UiInput type="hidden" name="vehicle_id" value={vehicle.id} />
                <Typography sx={secondaryText}>{t("Vehicle")}</Typography>
                <Typography sx={{ fontWeight: 700, fontSize: ".9375rem" }}>
                  {vehicle.registration_number}
                </Typography>
              </Box>
            ) : (
              <DocumentField id="vehicle_id" label={t("Vehicle")} required>
                <UiSelect
                  name="vehicle_id"
                  id="vehicle_id"
                  aria-label="Vehicle"
                  required
                  defaultValue=""
                >
                  <option value="" disabled>
                    {t("Select a vehicle")}
                  </option>
                  {vehicles.map((vehicle) => (
                    <option key={vehicle.id} value={vehicle.id}>
                      {vehicle.registration_number}
                      {vehicle.make_model ? ` · ${vehicle.make_model}` : ""}
                    </option>
                  ))}
                </UiSelect>
              </DocumentField>
            )}
            <DocumentField id="kind" label={t("Document type")} required>
              <UiSelect name="kind" id="kind" required defaultValue="PUC">
                {Object.entries(documentKinds).map(([value, label]) => (
                  <option key={value} value={value}>
                    {label}
                  </option>
                ))}
              </UiSelect>
            </DocumentField>
            <DocumentField
              id="file"
              label={t("Document file")}
              required
              fullWidth
            >
              <UiInput
                name="file"
                id="file"
                type="file"
                accept=".pdf,image/jpeg,image/png,image/heic,image/heif"
                required
              />
            </DocumentField>
            <DocumentField
              id="document_number"
              label={t("Document number")}
              fullWidth
            >
              <UiInput
                name="document_number"
                id="document_number"
                maxLength={100}
                placeholder={t("Policy or certificate number")}
              />
            </DocumentField>
            <DocumentField id="issued_on" label={t("Issue date")}>
              <UiInput name="issued_on" id="issued_on" type="date" />
            </DocumentField>
            <DocumentField id="expires_on" label={t("Expiry date")}>
              <UiInput
                name="expires_on"
                id="expires_on"
                type="date"
                helperText={t("Required for expiry reminders.")}
              />
            </DocumentField>
            <DocumentField id="notes" label={t("Notes")} fullWidth>
              <UiTextarea
                name="notes"
                id="notes"
                maxLength={5000}
                rows={2}
                placeholder={t("Insurer, agent, or renewal details")}
              />
            </DocumentField>
          </Box>
        </UiForm>
      </DialogContent>
      <DialogActions sx={{ px: 3, py: 1.5 }}>
        <Button disabled={saving} onClick={onClose}>
          {t("Cancel")}
        </Button>
        <Button
          type="submit"
          form="vehicle-document-upload"
          variant="contained"
          disableElevation
          startIcon={<Upload size={16} aria-hidden />}
          disabled={saving || !vehicles.length}
        >
          {saving ? t("Saving…") : t("Save document")}
        </Button>
      </DialogActions>
    </Dialog>
  );
}

function DocumentField({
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
  children: React.ReactNode;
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
