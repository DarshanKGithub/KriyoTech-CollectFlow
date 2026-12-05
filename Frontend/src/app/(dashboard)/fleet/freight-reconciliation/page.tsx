"use client";
import { ProviderMessage } from "@/components/provider-message";
import { useLanguage } from "@/components/language-provider";

import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type ChangeEvent,
  type ReactNode,
} from "react";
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
  ChevronDown,
  CircleCheck,
  CircleMinus,
  FileSpreadsheet,
  RefreshCw,
  Search,
  TriangleAlert,
  Upload,
} from "lucide-react";
import { apiFetch } from "@/lib/api";
import { ContentSkeleton } from "@/components/content-skeleton";
import { EmptyState } from "@/components/empty-state";
import { useListPagination } from "@/components/list-pagination";
import { UiForm, UiInput, UiLabel, UiSelect } from "@/components/product-ui";

type Row = {
  id: string;
  filename: string;
  row_number: number;
  trip_id: string | null;
  trip_number: string;
  kind: string;
  category: string;
  description: string;
  amount: string | null;
  is_refund: boolean;
  quantity_litres: string | null;
  fuel_fill_type: string;
  odometer_km: string | null;
  payment_reference: string;
  incurred_at: string | null;
  status: string;
  review_note: string;
  raw_data: Record<string, string | boolean>;
};
type Trip = {
  id: string;
  trip_number: string;
  origin: string;
  destination: string;
};

const statuses = [
  {
    value: "",
    label: "All rows",
    bgcolor: "#E5EFE6",
    color: "#214735",
    icon: FileSpreadsheet,
  },
  {
    value: "NEEDS_REVIEW",
    label: "Needs review",
    bgcolor: "#F8ECD9",
    color: "#794310",
    icon: TriangleAlert,
  },
  {
    value: "RECONCILED",
    label: "Draft created",
    bgcolor: "#E2F0E5",
    color: "#174C35",
    icon: CircleCheck,
  },
  {
    value: "IGNORED",
    label: "Ignored",
    bgcolor: "#EEF0ED",
    color: "#48564D",
    icon: CircleMinus,
  },
] as const;
const categories = [
  "OTHER",
  "FUEL",
  "TOLL",
  "LOADING",
  "ALLOWANCE",
  "PERMIT",
  "REPAIR",
  "PARKING",
  "COMMISSION",
];
const money = new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
});

const number = new Intl.NumberFormat("en-IN");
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
const wide = "@container freight-reconciliation (min-width: 940px)";
const registerRow = {
  display: "grid",
  gridTemplateColumns: "repeat(2, minmax(0, 1fr))",
  alignItems: "start",
  px: { xs: 1.5, sm: 2 },
  gap: { xs: 1, sm: 1.5 },
  [wide]: {
    gridTemplateColumns:
      "minmax(0, 1.7fr) minmax(0, 1fr) minmax(0, 1fr) 140px 120px",
    alignItems: "center",
  },
};
const mobileLabel = {
  ...muted,
  fontSize: ".75rem",
  fontWeight: 700,
  [wide]: { display: "none" },
};
const formGrid = {
  display: "grid",
  gridTemplateColumns: {
    xs: "minmax(0, 1fr)",
    sm: "repeat(2, minmax(0, 1fr))",
  },
  gap: 1.25,
};
const readable = (value: string) =>
  value
    .replaceAll("_", " ")
    .toLowerCase()
    .replace(/^./, (char) => char.toUpperCase());

export default function FreightReconciliationPage() {
  const { t } = useLanguage();
  const [rows, setRows] = useState<Row[]>([]);
  const [trips, setTrips] = useState<Trip[]>([]);
  const [loading, setLoading] = useState(true);
  const [loaded, setLoaded] = useState(false);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [reviewError, setReviewError] = useState("");
  const [batchFile, setBatchFile] = useState<string | null>(null);
  const [selected, setSelected] = useState<Row | null>(null);
  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState("");
  const uploadInput = useRef<HTMLInputElement>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [imports, tripList] = await Promise.all([
        apiFetch("/fleet/freight-imports"),
        apiFetch("/fleet/trips"),
      ]);
      const [importData, tripData] = await Promise.all([
        imports.json(),
        tripList.json(),
      ]);
      if (!imports.ok)
        throw new Error(importData.error || "Could not load imported rows.");
      if (!tripList.ok)
        throw new Error(tripData.error || "Could not load the trip list.");
      setRows(importData.rows || []);
      setLoaded(true);
      setTrips(Array.isArray(tripData) ? tripData : []);
      setBatchFile(null);
      setNotice("");
    } catch (cause) {
      setError(
        cause instanceof Error
          ? cause.message
          : "Could not load freight reconciliation.",
      );
    } finally {
      setLoading(false);
    }
  }, []);
  useEffect(() => {
    void load();
  }, [load]);

  async function upload(event: ChangeEvent<HTMLInputElement>) {
    const file = event.currentTarget.files?.[0];
    event.currentTarget.value = "";
    if (!file || busy || loading) return;
    setBusy("upload");
    setError("");
    setNotice("");
    const form = new FormData();
    form.set("file", file);
    try {
      const response = await apiFetch("/fleet/freight-imports", {
        method: "POST",
        body: form,
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || "Import failed.");
      setRows(data.rows || []);
      setBatchFile(file.name);
      setSearch("");
      setFilter("");
      setNotice(
        data.duplicate_upload
          ? "This file was already imported. Showing its existing rows."
          : `Imported ${data.rows?.length || 0} rows for review.`,
      );
    } catch (cause) {
      setError(
        cause instanceof Error ? cause.message : "Could not import the file.",
      );
    } finally {
      setBusy("");
    }
  }

  async function action(
    row: Row,
    which: "reconcile" | "ignore",
    form?: HTMLFormElement,
  ) {
    if (busy || loading) return;
    setBusy(which);
    setReviewError("");
    setNotice("");
    const data = form ? Object.fromEntries(new FormData(form).entries()) : {};
    try {
      const response = await apiFetch(
        `/fleet/freight-import-rows/${row.id}/${which}`,
        { method: "POST", body: JSON.stringify(data) },
      );
      const result = await response.json();
      if (!response.ok)
        throw new Error(result.error || "Could not update this row.");
      setRows((current) =>
        current.map((item) => (item.id === row.id ? result : item)),
      );
      setSelected(null);
      setNotice(
        which === "reconcile"
          ? "Trip ledger draft created. It still needs approval."
          : "Row ignored.",
      );
    } catch (cause) {
      setReviewError(
        cause instanceof Error ? cause.message : "Could not update this row.",
      );
    } finally {
      setBusy("");
    }
  }

  const query = search.trim().toLowerCase();
  const filtered = rows.filter(
    (row) =>
      (!filter || row.status === filter) &&
      [
        row.description,
        row.filename,
        row.trip_number,
        row.payment_reference,
        row.raw_data?.vehicle_registration,
      ]
        .join(" ")
        .toLowerCase()
        .includes(query),
  );
  const page = useListPagination(
    filtered,
    `${batchFile}:${filter}:${query}`,
    "Imported freight rows",
  );

  const hasFilters = Boolean(filter || query);
  const disabled = Boolean(busy || loading);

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
        containerName: "freight-reconciliation",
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
            {t("Freight Reconciliation")}
          </Typography>
          <Typography sx={{ mt: 0.5, fontSize: ".875rem", color: "#D7E9DC" }}>
            {t(
              "Import freight entries, match them to trips, and create ledger drafts for approval.",
            )}
          </Typography>
        </Box>
        <Box sx={{ display: "flex", flexWrap: "wrap", gap: 1 }}>
          <Button
            variant="outlined"
            startIcon={<RefreshCw size={16} aria-hidden />}
            disabled={disabled}
            onClick={() => void load()}
            sx={{
              color: "#FFFFFF",
              borderColor: "#86A592",
              "&:hover": { bgcolor: "#FFFFFF18" },
              "&.Mui-disabled": { color: "#CADAD0", borderColor: "#6E927C" },
            }}
          >
            {loading && loaded
              ? t("Refreshing…")
              : batchFile
                ? t("Show all imports")
                : t("Refresh")}
          </Button>
          <Button
            variant="contained"
            disableElevation
            startIcon={<Upload size={16} aria-hidden />}
            disabled={disabled}
            onClick={() => uploadInput.current?.click()}
            sx={{
              bgcolor: "#ECF4E9",
              color: "#193B2B",
              "&:hover": { bgcolor: "#FFFFFF" },
              "&.Mui-disabled": { bgcolor: "#FFFFFF20", color: "#CADAD0" },
            }}
          >
            {busy === "upload" ? t("Importing…") : t("Import CSV / Excel")}
          </Button>
          <input
            ref={uploadInput}
            type="file"
            accept=".csv,.xlsx,.xlsm"
            aria-label={t("Freight file")}
            hidden
            onChange={upload}
          />
        </Box>
      </Box>

      <Box
        role="group"
        aria-label={t("Filter imported rows by status")}
        sx={{
          display: "grid",
          gridTemplateColumns: "repeat(2, minmax(0, 1fr))",
          gap: { xs: 1, sm: 1.5 },
          "@container freight-reconciliation (min-width: 640px)": {
            gridTemplateColumns: "repeat(4, minmax(0, 1fr))",
          },
        }}
      >
        {statuses.map(({ value, label, bgcolor, color, icon: Icon }) => (
          <ButtonBase
            key={value}
            type="button"
            disabled={!loaded}
            aria-pressed={filter === value}
            onClick={() => setFilter(filter === value ? "" : value)}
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
                bgcolor,
                color,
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
                {loaded
                  ? number.format(
                      value
                        ? rows.filter((row) => row.status === value).length
                        : rows.length,
                    )
                  : "—"}
              </Typography>
            </Box>
          </ButtonBase>
        ))}
      </Box>

      {error && (
        <Alert
          severity="error"
          onClose={loaded ? () => setError("") : undefined}
        >
          <ProviderMessage message={error} />
        </Alert>
      )}
      {notice && (
        <Alert severity="success" onClose={() => setNotice("")}>
          <ProviderMessage message={notice} />
        </Alert>
      )}

      <Box
        component="section"
        aria-labelledby="freight-register"
        aria-busy={Boolean(loading || busy === "upload")}
        sx={{ ...panel, overflow: "hidden" }}
      >
        <Box
          component="header"
          sx={{ p: { xs: 1.5, sm: 2 }, display: "grid", gap: 0.75 }}
        >
          <Box
            sx={{
              display: "flex",
              flexWrap: "wrap",
              alignItems: "center",
              justifyContent: "space-between",
              gap: 1.25,
            }}
          >
            <Box sx={{ minWidth: 0 }}>
              <Typography
                id="freight-register"
                component="h2"
                sx={{ fontSize: "1.0625rem", fontWeight: 750 }}
              >
                {t("Imported rows")}
              </Typography>
              {loaded && (
                <Typography aria-live="polite" sx={muted}>
                  {hasFilters
                    ? t("{value1} of {value2} rows", {
                        value1: String(number.format(filtered.length)),
                        value2: String(number.format(rows.length)),
                      })
                    : `${number.format(rows.length)} ${rows.length === 1 ? "row" : "rows"}`}
                </Typography>
              )}
            </Box>
            <Box
              sx={{
                flex: "1 1 290px",
                display: "flex",
                flexWrap: "wrap",
                alignItems: "center",
                justifyContent: "flex-end",
                gap: 1,
              }}
            >
              <TextField
                size="small"
                placeholder={t("Trip, truck, file, or reference")}
                value={search}
                onChange={(event) => setSearch(event.target.value)}
                slotProps={{
                  htmlInput: { "aria-label": "Search rows" },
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
                  flex: "1 1 185px",
                  [wide]: { flex: "0 1 300px" },
                }}
              />
              {hasFilters && (
                <Button
                  size="small"
                  onClick={() => {
                    setSearch("");
                    setFilter("");
                  }}
                >
                  {t("Clear filters")}
                </Button>
              )}
            </Box>
          </Box>
          {batchFile && (
            <Box
              sx={{
                display: "flex",
                alignItems: "center",
                gap: 0.75,
                color: "#214735",
              }}
            >
              <FileSpreadsheet size={16} aria-hidden />
              <Typography sx={{ ...muted, overflowWrap: "anywhere" }}>
                {t("Current import · ")}
                {batchFile}
              </Typography>
            </Box>
          )}
        </Box>
        {loading && !loaded ? (
          <ContentSkeleton
            variant="table"
            rows={5}
            label={t("Loading freight reconciliation")}
          />
        ) : page.rows.length ? (
          <>
            <Box
              role="table"
              aria-labelledby="freight-register"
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
                    "Entry and source",
                    "Trip match",
                    "Amount",
                    "Status",
                    "Actions",
                  ].map((label) => (
                    <Box role="columnheader" key={label}>
                      {label}
                    </Box>
                  ))}
                </Box>
              </Box>
              {page.rows.map((row) => (
                <FreightRow
                  key={row.id}
                  row={row}
                  disabled={disabled}
                  onReview={() => {
                    setReviewError("");
                    setSelected(row);
                  }}
                />
              ))}
            </Box>
            {filtered.length > 10 && page.controls}
          </>
        ) : (
          <Box sx={{ borderTop: "1px solid", borderColor: "divider" }}>
            {!loaded ? (
              <EmptyState
                kind="error"
                title={t("Could not load imported rows")}
                actionLabel={t("Retry")}
                onAction={() => void load()}
              />
            ) : hasFilters ? (
              <EmptyState
                kind="search"
                title={t("No matching rows")}
                description={t("Try a different trip, truck, file, or status.")}
              />
            ) : (
              <EmptyState
                title={t("No freight rows to show")}
                description={t(
                  "Import a CSV or Excel file to start reviewing freight entries.",
                )}
              />
            )}
          </Box>
        )}
      </Box>

      <ReviewDialog
        row={selected}
        trips={trips}
        busy={busy}
        error={reviewError}
        onClose={() => setSelected(null)}
        onAction={action}
      />
    </Box>
  );
}

function FreightRow({
  row,
  disabled,
  onReview,
}: {
  row: Row;
  disabled: boolean;
  onReview: () => void;
}) {
  const { t } = useLanguage();
  const status = statuses.find((item) => item.value === row.status);
  const truck = row.raw_data?.vehicle_registration;
  const kind =
    row.kind === "REVENUE"
      ? "Freight income"
      : row.kind === "EXPENSE"
        ? "Trip expense"
        : "";
  return (
    <Box
      role="rowgroup"
      sx={{
        "& + &": { borderTop: "1px solid", borderColor: "divider" },
        overflowWrap: "anywhere",
      }}
    >
      <Box
        role="row"
        sx={{
          ...registerRow,
          py: 1.25,
          [wide]: { ...registerRow[wide], py: 1.1 },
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
            <FileSpreadsheet size={17} aria-hidden />
          </Box>
          <Box sx={{ minWidth: 0 }}>
            <Typography sx={{ fontSize: ".9375rem", fontWeight: 750 }}>
              {row.description || t("Imported freight entry")}
            </Typography>
            <Typography sx={muted}>
              {row.filename}
              {t(" · Row ")}
              {number.format(row.row_number)}
            </Typography>
            {row.payment_reference && (
              <Typography sx={muted}>
                {t("Ref ")}
                {row.payment_reference}
              </Typography>
            )}
            {(row.is_refund || row.raw_data?.synthetic_demo) && (
              <Box
                sx={{ display: "flex", flexWrap: "wrap", gap: 0.5, mt: 0.35 }}
              >
                {row.is_refund && (
                  <Chip
                    size="small"
                    variant="outlined"
                    label={t("Fuel refund")}
                  />
                )}
                {row.raw_data?.synthetic_demo && (
                  <Chip size="small" variant="outlined" label={t("Demo row")} />
                )}
              </Box>
            )}
          </Box>
        </Box>
        <Box role="cell">
          <Typography aria-hidden sx={mobileLabel}>
            {t("Trip match")}
          </Typography>
          <Typography
            sx={{
              fontSize: ".875rem",
              fontWeight: 700,
              color: row.trip_number ? "inherit" : "#794310",
            }}
          >
            {row.trip_number || t("No trip matched")}
          </Typography>
          {typeof truck === "string" && truck && (
            <Typography sx={muted}>
              {t("Truck ")}
              {truck}
            </Typography>
          )}
        </Box>
        <Box role="cell">
          <Typography aria-hidden sx={mobileLabel}>
            {t("Amount")}
          </Typography>
          <Typography
            sx={{
              fontSize: ".875rem",
              fontWeight: 750,
              fontVariantNumeric: "tabular-nums",
            }}
          >
            {row.amount
              ? money.format(Number(row.amount))
              : t("Amount missing")}
          </Typography>
          {(kind || row.category) && (
            <Typography sx={muted}>
              {[kind, row.category && readable(row.category)]
                .filter(Boolean)
                .join(" · ")}
            </Typography>
          )}
          {row.incurred_at && (
            <Typography component="time" dateTime={row.incurred_at} sx={muted}>
              {date.format(new Date(row.incurred_at))}
            </Typography>
          )}
        </Box>
        <Box role="cell">
          <Typography aria-hidden sx={{ ...mobileLabel, mb: 0.25 }}>
            {t("Status")}
          </Typography>
          <Chip
            size="small"
            label={status?.label ?? readable(row.status)}
            sx={{
              bgcolor: status?.bgcolor ?? "#EEF0ED",
              color: status?.color ?? "#48564D",
              fontWeight: 700,
            }}
          />
        </Box>
        <Box role="cell">
          {row.status === "NEEDS_REVIEW" && (
            <Button
              size="small"
              variant="outlined"
              disabled={disabled}
              aria-haspopup="dialog"
              onClick={onReview}
            >
              {t("Review row")}
            </Button>
          )}
        </Box>
      </Box>
      {row.review_note && (
        <Box role="row" sx={{ px: { xs: 1.5, sm: 2 }, pb: 1 }}>
          <Typography
            role="cell"
            aria-colspan={5}
            sx={{
              ...muted,
              px: 1,
              py: 0.6,
              borderRadius: 1.5,
              ...(row.status === "NEEDS_REVIEW"
                ? { bgcolor: "#FDF5E8", color: "#794310" }
                : { bgcolor: "#F6F8F3" }),
            }}
          >
            {row.review_note}
          </Typography>
        </Box>
      )}
    </Box>
  );
}

function ReviewDialog({
  row,
  trips,
  busy,
  error,
  onClose,
  onAction,
}: {
  row: Row | null;
  trips: Trip[];
  busy: string;
  error: string;
  onClose: () => void;
  onAction: (
    row: Row,
    which: "reconcile" | "ignore",
    form?: HTMLFormElement,
  ) => Promise<void>;
}) {
  const { t } = useLanguage();
  return (
    <Dialog
      open={Boolean(row)}
      onClose={() => {
        if (!busy) onClose();
      }}
      fullWidth
      maxWidth="sm"
      aria-labelledby="freight-review-title"
    >
      <DialogTitle
        id="freight-review-title"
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
          <FileSpreadsheet size={18} aria-hidden />
        </Box>
        {t(" Review freight row")}
      </DialogTitle>
      <DialogContent dividers>
        {row && (
          <UiForm
            key={row.id}
            id="freight-row-form"
            onSubmit={(event) => {
              event.preventDefault();
              void onAction(row, "reconcile", event.currentTarget);
            }}
          >
            <Box
              sx={{
                ...formGrid,
                "& .MuiOutlinedInput-root": { bgcolor: "#FFFFFF" },
              }}
            >
              <Box
                sx={{
                  gridColumn: "1 / -1",
                  bgcolor: "#F6F8F3",
                  p: 1.25,
                  borderRadius: 1.75,
                  overflowWrap: "anywhere",
                }}
              >
                <Typography sx={{ fontSize: ".9375rem", fontWeight: 750 }}>
                  {row.description || t("Imported freight entry")}
                </Typography>
                <Typography sx={muted}>
                  {row.filename}
                  {t(" · Row ")}
                  {number.format(row.row_number)}
                </Typography>
              </Box>
              {error && (
                <Alert sx={{ gridColumn: "1 / -1" }} severity="error">
                  <ProviderMessage message={error} />
                </Alert>
              )}
              {row.review_note && (
                <Alert sx={{ gridColumn: "1 / -1" }} severity="info">
                  {row.review_note}
                </Alert>
              )}
              <Field id="freight-trip" label={t("Trip")} fullWidth>
                <UiSelect
                  id="freight-trip"
                  name="trip_id"
                  defaultValue={row.trip_id || ""}
                  required
                >
                  <option value="">{t("Choose trip")}</option>
                  {trips.map((trip) => (
                    <option key={trip.id} value={trip.id}>
                      {trip.trip_number} · {trip.origin || "—"} →{" "}
                      {trip.destination || "—"}
                    </option>
                  ))}
                </UiSelect>
              </Field>
              <Field id="freight-kind" label={t("Type")}>
                <UiSelect
                  id="freight-kind"
                  name="kind"
                  defaultValue={row.kind}
                  required
                >
                  <option value="">{t("Choose type")}</option>
                  <option value="REVENUE">{t("Freight income")}</option>
                  <option value="EXPENSE">{t("Trip expense")}</option>
                </UiSelect>
              </Field>
              <Field id="freight-category" label={t("Category")}>
                <UiSelect
                  id="freight-category"
                  name="category"
                  defaultValue={row.category || "OTHER"}
                >
                  {categories.map((category) => (
                    <option key={category} value={category}>
                      {readable(category)}
                    </option>
                  ))}
                </UiSelect>
              </Field>
              <Field id="freight-amount" label={t("Amount (₹)")}>
                <UiInput
                  id="freight-amount"
                  name="amount"
                  type="number"
                  min="0.01"
                  step="0.01"
                  defaultValue={row.amount || ""}
                  required
                />
              </Field>
              <Field id="freight-date" label={t("Transaction date")}>
                <UiInput
                  id="freight-date"
                  name="incurred_at"
                  type="date"
                  defaultValue={row.incurred_at || ""}
                />
              </Field>
              <Box
                component="details"
                open={
                  row.category === "FUEL" || row.is_refund ? true : undefined
                }
                sx={{
                  gridColumn: "1 / -1",
                  border: "1px solid",
                  borderColor: "divider",
                  borderRadius: 1.75,
                  bgcolor: "#F6F8F3",
                  "&[open] summary svg": { transform: "rotate(180deg)" },
                }}
              >
                <Box
                  component="summary"
                  sx={{
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "space-between",
                    gap: 0.75,
                    listStyle: "none",
                    px: 1.25,
                    py: 1,
                    color: "#214735",
                    fontSize: ".8125rem",
                    fontWeight: 750,
                    cursor: "pointer",
                    "&::-webkit-details-marker": { display: "none" },
                    "&:focus-visible": {
                      outline: "2px solid #16734A",
                      outlineOffset: -2,
                    },
                  }}
                >
                  {t("Fuel details and transaction reference ")}
                  <ChevronDown size={16} aria-hidden />
                </Box>
                <Box
                  sx={{
                    ...formGrid,
                    p: 1.25,
                    borderTop: "1px solid",
                    borderColor: "divider",
                  }}
                >
                  <Field id="freight-fuel-litres" label={t("Fuel litres")}>
                    <UiInput
                      id="freight-fuel-litres"
                      name="quantity_litres"
                      type="number"
                      min="0.01"
                      step="0.01"
                      defaultValue={row.quantity_litres || ""}
                    />
                  </Field>
                  <Field id="freight-fill-type" label={t("Fill type")}>
                    <UiSelect
                      id="freight-fill-type"
                      name="fuel_fill_type"
                      defaultValue={row.fuel_fill_type || "UNKNOWN"}
                    >
                      <option value="UNKNOWN">{t("Unknown")}</option>
                      <option value="FULL">{t("Full tank")}</option>
                      <option value="PARTIAL">{t("Partial fill")}</option>
                    </UiSelect>
                  </Field>
                  <Field id="freight-odometer" label={t("Truck reading (km)")}>
                    <UiInput
                      id="freight-odometer"
                      name="odometer_km"
                      type="number"
                      min="0"
                      step="0.1"
                      defaultValue={row.odometer_km || ""}
                    />
                  </Field>
                  <Field
                    id="freight-reference"
                    label={t("Transaction reference")}
                  >
                    <UiInput
                      id="freight-reference"
                      name="payment_reference"
                      maxLength={120}
                      defaultValue={row.payment_reference || ""}
                    />
                  </Field>
                </Box>
              </Box>
            </Box>
          </UiForm>
        )}
      </DialogContent>
      <DialogActions sx={{ px: 3, py: 1.5, flexWrap: "wrap", gap: 0.5 }}>
        <Button disabled={Boolean(busy)} onClick={onClose}>
          {t("Cancel")}
        </Button>
        <Button
          color="inherit"
          disabled={Boolean(busy) || !row}
          onClick={() => {
            if (row) void onAction(row, "ignore");
          }}
        >
          {busy === "ignore" ? t("Ignoring…") : t("Ignore row")}
        </Button>
        <Button
          type="submit"
          form="freight-row-form"
          variant="contained"
          disableElevation
          disabled={Boolean(busy) || !row}
        >
          {busy === "reconcile" ? t("Saving…") : t("Match and create draft")}
        </Button>
      </DialogActions>
    </Dialog>
  );
}

function Field({
  id,
  label,
  children,
  fullWidth,
}: {
  id: string;
  label: string;
  children: ReactNode;
  fullWidth?: boolean;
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
