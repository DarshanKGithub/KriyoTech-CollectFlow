"use client";
import { ProviderMessage } from "@/components/provider-message";
import { useLanguage } from "@/components/language-provider";

import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type FormEvent,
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
  MenuItem,
  TextField,
  Typography,
} from "@mui/material";
import {
  ChevronDown,
  CircleCheck,
  Clock3,
  FileText,
  RefreshCw,
  Search,
  TriangleAlert,
  Upload,
} from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useListPagination } from "@/components/list-pagination";
import { ContentSkeleton } from "@/components/content-skeleton";
import { EmptyState } from "@/components/empty-state";
import { UiSelect } from "@/components/product-ui";

type DocumentRow = {
  id: string;
  filename: string;
  kind: string;
  status: string;
  trip_id: string | null;
  trip_number: string;
  order_id: string | null;
  order_number: string;
  fields: Record<string, unknown>;
  confidence: Record<string, number>;
  warnings: string[];
  created_at: string;
};
type Trip = {
  id: string;
  trip_number: string;
  origin: string;
  destination: string;
};
type Order = {
  id: string;
  order_number: string;
  origin: string;
  destination: string;
};

const kinds: Record<string, string> = {
  EWAY_BILL: "E-way bill",
  CONSIGNMENT_NOTE: "Consignment note / lorry receipt",
  PROOF_OF_DELIVERY: "Proof of delivery",
};
const statuses: Record<
  string,
  { label: string; bgcolor: string; color: string }
> = {
  EXTRACTING: { label: "Reading file", bgcolor: "#E9F0F4", color: "#31586A" },
  NEEDS_REVIEW: { label: "Needs review", bgcolor: "#F8ECD9", color: "#794310" },
  FAILED: {
    label: "Could not read file",
    bgcolor: "#F9E7E6",
    color: "#932F36",
  },
  CONFIRMED: { label: "Confirmed", bgcolor: "#E2F0E5", color: "#174C35" },
};
const fieldLabel = (key: string) =>
  key.replaceAll("_", " ").replace(/^./, (first) => first.toUpperCase());

const number = new Intl.NumberFormat("en-IN");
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
const dialogTitle = {
  display: "flex",
  alignItems: "center",
  gap: 1.25,
  bgcolor: "#F4F7F1",
  color: "#20372B",
  fontWeight: 750,
};
const wide = "@container logistics-documents (min-width: 960px)";
const registerRow = {
  display: "grid",
  gridTemplateColumns: "repeat(2, minmax(0, 1fr))",
  alignItems: "start",
  px: { xs: 1.5, sm: 2 },
  gap: { xs: 1, sm: 1.5 },
  [wide]: {
    gridTemplateColumns:
      "minmax(0, 1.5fr) minmax(0, 1fr) minmax(120px, .85fr) minmax(130px, .85fr) 145px",
    alignItems: "center",
  },
};
const mobileLabel = {
  ...muted,
  fontSize: ".75rem",
  fontWeight: 700,
  [wide]: { display: "none" },
};
const needsReview = (row: DocumentRow) =>
  row.status === "NEEDS_REVIEW" || row.status === "FAILED";
const typeLabel = (row: DocumentRow) => kinds[row.kind] || row.kind;

export default function LogisticsDocumentsPage() {
  const { t } = useLanguage();
  const [rows, setRows] = useState<DocumentRow[]>([]);
  const [trips, setTrips] = useState<Trip[]>([]);
  const [orders, setOrders] = useState<Order[]>([]);
  const [loading, setLoading] = useState(true);
  const [loaded, setLoaded] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [dialogError, setDialogError] = useState("");
  const [uploadOpen, setUploadOpen] = useState(false);
  const [selectedId, setSelectedId] = useState("");
  const [search, setSearch] = useState("");
  const [kindFilter, setKindFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const requestVersion = useRef(0);

  const loadDocuments = useCallback(async () => {
    const version = ++requestVersion.current;
    try {
      const response = await apiFetch("/fleet/logistics-documents");
      const result = await response.json();
      if (!response.ok)
        throw new Error(result.error || "Could not load documents.");
      if (version === requestVersion.current) {
        setRows(Array.isArray(result) ? result : []);
        setLoaded(true);
        setError("");
      }
    } catch (cause) {
      if (version === requestVersion.current)
        setError(
          cause instanceof Error ? cause.message : "Could not load documents.",
        );
    }
  }, []);

  const refresh = useCallback(async () => {
    setLoading(true);
    try {
      await Promise.all([
        loadDocuments(),
        apiFetch("/fleet/trips")
          .then(async (response) => {
            if (!response.ok) return;
            const result = await response.json();
            if (Array.isArray(result)) setTrips(result);
          })
          .catch(() => {}),
        apiFetch("/fleet/orders")
          .then(async (response) => {
            if (!response.ok) return;
            const result = await response.json();
            if (Array.isArray(result)) setOrders(result);
          })
          .catch(() => {}),
      ]);
    } finally {
      setLoading(false);
    }
  }, [loadDocuments]);

  useEffect(() => {
    void refresh();
  }, [refresh]);
  const extracting = rows.some((row) => row.status === "EXTRACTING");
  useEffect(() => {
    if (!extracting || busy || loading) return;
    let checking = false;
    const timer = window.setInterval(async () => {
      if (checking) return;
      checking = true;
      try {
        await loadDocuments();
      } finally {
        checking = false;
      }
    }, 5000);
    return () => window.clearInterval(timer);
  }, [extracting, busy, loading, loadDocuments]);

  async function upload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    const form = new FormData(event.currentTarget);
    setBusy(true);
    setDialogError("");
    setNotice("");
    try {
      const response = await apiFetch("/fleet/documents", {
        method: "POST",
        body: form,
      });
      const result = await response.json();
      if (!response.ok)
        throw new Error(result.error || "Could not upload document.");
      setUploadOpen(false);
      setSearch("");
      setKindFilter("");
      setStatusFilter("");
      setNotice("Document uploaded. Check the list for its review status.");
      await loadDocuments();
    } catch (cause) {
      setDialogError(
        cause instanceof Error ? cause.message : "Could not upload document.",
      );
    } finally {
      setBusy(false);
    }
  }

  async function confirm(event: FormEvent<HTMLFormElement>, row: DocumentRow) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    let fields: unknown;
    try {
      fields = JSON.parse(String(form.get("fields") || "{}"));
      if (!fields || typeof fields !== "object" || Array.isArray(fields))
        throw new Error();
    } catch {
      setDialogError("Enter the document fields as a valid JSON object.");
      return;
    }
    if (!form.get("trip_id") && !form.get("order_id")) {
      setDialogError("Choose a trip or an order before confirming.");
      return;
    }
    setBusy(true);
    setDialogError("");
    setNotice("");
    try {
      const response = await apiFetch(
        `/fleet/logistics-documents/${row.id}/review`,
        {
          method: "POST",
          body: JSON.stringify({
            trip_id: form.get("trip_id"),
            order_id: form.get("order_id"),
            fields,
            confirm: true,
          }),
        },
      );
      const result = await response.json();
      if (!response.ok)
        throw new Error(result.error || "Could not confirm document.");
      requestVersion.current++;
      setRows((current) =>
        current.map((item) => (item.id === row.id ? result : item)),
      );
      setSelectedId("");
      setNotice(
        result.kind === "PROOF_OF_DELIVERY" && result.trip_id
          ? "Document confirmed and attached to the trip as proof of delivery."
          : "Document confirmed.",
      );
    } catch (cause) {
      setDialogError(
        cause instanceof Error ? cause.message : "Could not confirm document.",
      );
    } finally {
      setBusy(false);
    }
  }

  const selected = rows.find((row) => row.id === selectedId);
  const query = search.trim().toLowerCase();
  const filtered = rows.filter(
    (row) =>
      (!kindFilter || row.kind === kindFilter) &&
      (!statusFilter ||
        row.status === statusFilter ||
        (statusFilter === "NEEDS_REVIEW" && needsReview(row))) &&
      [row.filename, row.trip_number, row.order_number, kinds[row.kind]]
        .join(" ")
        .toLowerCase()
        .includes(query),
  );
  const page = useListPagination(
    filtered,
    `${query}:${kindFilter}:${statusFilter}`,
    "Logistics documents",
  );
  const summaries = [
    {
      value: "",
      label: "All documents",
      count: rows.length,
      icon: FileText,
      bgcolor: "#E5EFE6",
      color: "#214735",
    },
    {
      ...statuses.NEEDS_REVIEW,
      value: "NEEDS_REVIEW",
      label: "Needs attention",
      count: rows.filter(needsReview).length,
      icon: TriangleAlert,
    },
    {
      ...statuses.EXTRACTING,
      value: "EXTRACTING",
      count: rows.filter((row) => row.status === "EXTRACTING").length,
      icon: Clock3,
    },
    {
      ...statuses.CONFIRMED,
      value: "CONFIRMED",
      count: rows.filter((row) => row.status === "CONFIRMED").length,
      icon: CircleCheck,
    },
  ];

  const hasFilters = Boolean(query || kindFilter || statusFilter);
  const clearFilters = () => {
    setSearch("");
    setKindFilter("");
    setStatusFilter("");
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
        containerName: "logistics-documents",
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
            {t("Logistics Documents")}
          </Typography>
          <Typography sx={{ mt: 0.5, fontSize: ".875rem", color: "#D7E9DC" }}>
            {t(
              "Upload and review e-way bills, lorry receipts, and proof of delivery by trip or order.",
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
            variant="contained"
            disableElevation
            startIcon={<Upload size={16} aria-hidden />}
            disabled={busy || loading}
            aria-haspopup="dialog"
            onClick={() => {
              setDialogError("");
              setUploadOpen(true);
            }}
            sx={{
              bgcolor: "#ECF4E9",
              color: "#193B2B",
              "&:hover": { bgcolor: "#FFFFFF" },
              "&.Mui-disabled": { bgcolor: "#FFFFFF20", color: "#CADAD0" },
            }}
          >
            {t("Upload document")}
          </Button>
        </Box>
      </Box>

      <Box
        role="group"
        aria-label={t("Filter documents by status")}
        sx={{
          display: "grid",
          gridTemplateColumns: "repeat(2, minmax(0, 1fr))",
          gap: { xs: 1, sm: 1.5 },
          "@container logistics-documents (min-width: 650px)": {
            gridTemplateColumns: "repeat(4, minmax(0, 1fr))",
          },
        }}
      >
        {summaries.map(
          ({ value, label, count, icon: Icon, bgcolor, color }) => (
            <ButtonBase
              key={value}
              type="button"
              disabled={!loaded}
              aria-pressed={statusFilter === value}
              onClick={() =>
                setStatusFilter(statusFilter === value ? "" : value)
              }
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
                  {loaded ? number.format(count) : "—"}
                </Typography>
              </Box>
            </ButtonBase>
          ),
        )}
      </Box>

      {error && (
        <Alert severity={loaded ? "warning" : "error"}>
          <ProviderMessage message={error} />
          {loaded ? t(" Showing the last loaded documents.") : ""}
        </Alert>
      )}
      {notice && (
        <Alert severity="success" onClose={() => setNotice("")}>
          <ProviderMessage message={notice} />
        </Alert>
      )}

      <Box
        component="section"
        aria-labelledby="logistics-register"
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
              id="logistics-register"
              component="h2"
              sx={{ fontSize: "1.0625rem", fontWeight: 750 }}
            >
              {t("Saved documents")}
            </Typography>
            {loaded && (
              <Typography aria-live="polite" sx={muted}>
                {hasFilters
                  ? t("{value1} of {value2} documents", {
                      value1: String(number.format(filtered.length)),
                      value2: String(number.format(rows.length)),
                    })
                  : `${number.format(rows.length)} ${rows.length === 1 ? "document" : "documents"}`}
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
              placeholder={t("File name, trip, or order")}
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              slotProps={{
                htmlInput: { "aria-label": "Search documents" },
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
                [wide]: { flex: "0 1 280px" },
              }}
            />
            <Box
              sx={{
                minWidth: 0,
                maxWidth: "100%",
                "& .MuiInputBase-root": { maxWidth: "100%" },
                "& select": { textOverflow: "ellipsis" },
              }}
            >
              <UiSelect
                value={kindFilter}
                onChange={(event) => setKindFilter(event.target.value)}
                aria-label="Filter document type"
              >
                <option value="">{t("All types")}</option>
                {Object.entries(kinds).map(([value, label]) => (
                  <option key={value} value={value}>
                    {label}
                  </option>
                ))}
              </UiSelect>
            </Box>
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
            label={t("Loading logistics documents")}
          />
        ) : page.rows.length > 0 ? (
          <>
            <Box
              role="table"
              aria-labelledby="logistics-register"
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
                    "File and document type",
                    "Linked trip or order",
                    "Status",
                    "Uploaded",
                    "Actions",
                  ].map((label) => (
                    <Box key={label} role="columnheader">
                      {label}
                    </Box>
                  ))}
                </Box>
              </Box>
              <Box role="rowgroup">
                {page.rows.map((row) => (
                  <DocumentRegisterRow
                    key={row.id}
                    row={row}
                    onOpen={() => {
                      setDialogError("");
                      setSelectedId(row.id);
                    }}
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
                title={t("Could not load documents")}
                actionLabel={t("Retry")}
                onAction={() => void refresh()}
              />
            ) : hasFilters ? (
              <EmptyState
                kind="search"
                title={t("No matching documents")}
                description={t(
                  "Try another file name, trip, order, or document type.",
                )}
              />
            ) : (
              <EmptyState
                title={t("No documents uploaded yet")}
                description={t(
                  "Upload an e-way bill, lorry receipt, or proof of delivery.",
                )}
              />
            )}
          </Box>
        )}
      </Box>

      <UploadDialog
        open={uploadOpen}
        busy={busy}
        error={dialogError}
        onClose={() => setUploadOpen(false)}
        onUpload={upload}
      />
      <ReviewDialog
        row={selected}
        trips={trips}
        orders={orders}
        busy={busy}
        error={dialogError}
        onClose={() => setSelectedId("")}
        onConfirm={confirm}
      />
    </Box>
  );
}

function StatusBadge({ row }: { row: DocumentRow }) {
  const status = statuses[row.status];
  return (
    <Chip
      size="small"
      label={status?.label ?? fieldLabel(row.status)}
      sx={{
        bgcolor: status?.bgcolor ?? "#EEF0ED",
        color: status?.color ?? "#48564D",
        fontWeight: 700,
        maxWidth: "100%",
        height: "auto",
        minHeight: 24,
        "& .MuiChip-label": { whiteSpace: "normal", py: 0.35 },
      }}
    />
  );
}

function LinkSummary({ row }: { row: DocumentRow }) {
  const { t } = useLanguage();
  return (
    <>
      {row.trip_number && (
        <Typography sx={{ fontSize: ".875rem", fontWeight: 650 }}>
          {t("Trip ")}
          {row.trip_number}
        </Typography>
      )}
      {row.order_number && (
        <Typography sx={muted}>
          {t("Order ")}
          {row.order_number}
        </Typography>
      )}
      {!row.trip_number && !row.order_number && (
        <Typography sx={muted}>{t("No trip or order linked")}</Typography>
      )}
    </>
  );
}

function DocumentRegisterRow({
  row,
  onOpen,
}: {
  row: DocumentRow;
  onOpen: () => void;
}) {
  const { t } = useLanguage();
  const warningCount = row.warnings?.length ?? 0;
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
          <FileText size={17} aria-hidden />
        </Box>
        <Box sx={{ minWidth: 0 }}>
          <Typography sx={{ fontSize: ".9375rem", fontWeight: 750 }}>
            {row.filename}
          </Typography>
          <Typography sx={muted}>{typeLabel(row)}</Typography>
        </Box>
      </Box>
      <Box role="cell">
        <Typography aria-hidden sx={mobileLabel}>
          {t("Linked trip or order")}
        </Typography>
        <LinkSummary row={row} />
      </Box>
      <Box role="cell">
        <Typography aria-hidden sx={{ ...mobileLabel, mb: 0.25 }}>
          {t("Status")}
        </Typography>
        <StatusBadge row={row} />
        {warningCount > 0 && (
          <Typography sx={{ ...muted, mt: 0.35 }}>
            {number.format(warningCount)}{" "}
            {warningCount === 1 ? t("review note") : t("review notes")}
          </Typography>
        )}
      </Box>
      <Box role="cell">
        <Typography aria-hidden sx={mobileLabel}>
          {t("Uploaded")}
        </Typography>
        <Typography component="time" dateTime={row.created_at} sx={muted}>
          {timestamp.format(new Date(row.created_at))}
        </Typography>
      </Box>
      <Box role="cell">
        <Button
          size="small"
          variant={needsReview(row) ? "outlined" : "text"}
          aria-haspopup="dialog"
          onClick={onOpen}
        >
          {needsReview(row) ? t("Review document") : t("View details")}
        </Button>
      </Box>
    </Box>
  );
}

function UploadDialog({
  open,
  busy,
  error,
  onClose,
  onUpload,
}: {
  open: boolean;
  busy: boolean;
  error: string;
  onClose: () => void;
  onUpload: (event: FormEvent<HTMLFormElement>) => Promise<void>;
}) {
  const { t } = useLanguage();
  return (
    <Dialog
      open={open}
      onClose={() => {
        if (!busy) onClose();
      }}
      fullWidth
      maxWidth="sm"
      aria-labelledby="logistics-upload-title"
    >
      <DialogTitle id="logistics-upload-title" sx={dialogTitle}>
        <Box component="span" sx={iconTile}>
          <Upload size={18} aria-hidden />
        </Box>
        {t(" Upload a logistics document")}
      </DialogTitle>
      <DialogContent dividers>
        <Box
          id="logistics-upload-form"
          component="form"
          onSubmit={(event) => void onUpload(event)}
          sx={{ display: "grid", gap: 1.5, pt: 0.5 }}
        >
          {error && (
            <Alert severity="error">
              <ProviderMessage message={error} />
            </Alert>
          )}
          <TextField
            select
            size="small"
            required
            name="logistics_kind"
            label={t("Document type")}
            defaultValue=""
          >
            {Object.entries(kinds).map(([value, label]) => (
              <MenuItem key={value} value={value}>
                {label}
              </MenuItem>
            ))}
          </TextField>
          <Box
            sx={{
              border: "1px dashed #B8CCBD",
              borderRadius: 1.75,
              bgcolor: "#F6F8F3",
              p: 1.25,
              minWidth: 0,
            }}
          >
            <Typography
              component="label"
              htmlFor="logistics-document-file"
              sx={{ fontSize: ".875rem", fontWeight: 750 }}
            >
              {t("Document file")}
            </Typography>
            <Box
              component="input"
              id="logistics-document-file"
              name="file"
              type="file"
              required
              accept=".pdf,.jpg,.jpeg,.png,.heic,.heif"
              aria-describedby="logistics-file-formats"
              sx={{
                display: "block",
                width: "100%",
                minWidth: 0,
                mt: 0.75,
                fontSize: ".875rem",
                "&::file-selector-button": {
                  border: "1px solid #BCD0C1",
                  borderRadius: 1.25,
                  bgcolor: "#E5EFE6",
                  color: "#214735",
                  fontWeight: 700,
                  p: 0.75,
                  mr: 1,
                  cursor: "pointer",
                },
                "&:focus-visible": {
                  outline: "2px solid #16734A",
                  outlineOffset: 2,
                },
              }}
            />
            <Typography id="logistics-file-formats" sx={{ ...muted, mt: 0.75 }}>
              {t("PDF, JPEG, PNG, HEIC, or HEIF. Up to 25 MB.")}
            </Typography>
          </Box>
        </Box>
      </DialogContent>
      <DialogActions sx={{ px: 3, py: 1.5 }}>
        <Button disabled={busy} onClick={onClose}>
          {t("Cancel")}
        </Button>
        <Button
          variant="contained"
          disableElevation
          type="submit"
          form="logistics-upload-form"
          disabled={busy}
        >
          {busy ? t("Uploading…") : t("Upload document")}
        </Button>
      </DialogActions>
    </Dialog>
  );
}

function ReviewDialog({
  row,
  trips,
  orders,
  busy,
  error,
  onClose,
  onConfirm,
}: {
  row?: DocumentRow;
  trips: Trip[];
  orders: Order[];
  busy: boolean;
  error: string;
  onClose: () => void;
  onConfirm: (
    event: FormEvent<HTMLFormElement>,
    row: DocumentRow,
  ) => Promise<void>;
}) {
  const { t } = useLanguage();
  const canConfirm = Boolean(row && needsReview(row));
  return (
    <Dialog
      open={Boolean(row)}
      onClose={() => {
        if (!busy) onClose();
      }}
      fullWidth
      maxWidth={canConfirm ? "lg" : "sm"}
      aria-labelledby="logistics-review-title"
    >
      <DialogTitle id="logistics-review-title" sx={dialogTitle}>
        <Box component="span" sx={iconTile}>
          <FileText size={18} aria-hidden />
        </Box>
        {canConfirm ? t("Review document") : t("Document details")}
      </DialogTitle>
      <DialogContent dividers>
        {row && (
          <Box
            key={row.id}
            sx={{ display: "grid", gap: 1.5, overflowWrap: "anywhere" }}
          >
            <Box
              sx={{
                bgcolor: "#F6F8F3",
                p: 1.25,
                borderRadius: 1.75,
                display: "flex",
                flexWrap: "wrap",
                alignItems: "center",
                justifyContent: "space-between",
                gap: 0.75,
              }}
            >
              <Box>
                <Typography sx={{ fontSize: ".9375rem", fontWeight: 750 }}>
                  {row.filename}
                </Typography>
                <Typography sx={muted}>{typeLabel(row)}</Typography>
                {!canConfirm && <LinkSummary row={row} />}
              </Box>
              <StatusBadge row={row} />
            </Box>
            {error && (
              <Alert severity="error">
                <ProviderMessage message={error} />
              </Alert>
            )}
            {row.warnings?.length > 0 && (
              <Alert severity="warning">
                <Box component="ul" sx={{ m: 0, pl: 2, listStyle: "disc" }}>
                  {row.warnings.map((warning, index) => (
                    <li key={`${warning}-${index}`}>
                      <ProviderMessage message={warning} />
                    </li>
                  ))}
                </Box>
              </Alert>
            )}
            {row.status === "EXTRACTING" ? (
              <Typography sx={muted}>
                {t(
                  "The file is being read. Review will be available when it finishes.",
                )}
              </Typography>
            ) : (
              <Box
                sx={{
                  display: "grid",
                  gap: 1.5,
                  ...(canConfirm && {
                    gridTemplateColumns: {
                      md: "minmax(0, 1fr) minmax(0, 1fr)",
                    },
                  }),
                }}
              >
                <ExtractedFields row={row} />
                {canConfirm && (
                  <Box
                    id="logistics-review-form"
                    component="form"
                    onSubmit={(event) => void onConfirm(event, row)}
                    sx={{
                      ...panel,
                      p: 1.25,
                      display: "grid",
                      alignContent: "start",
                      gap: 1.25,
                      boxShadow: "none",
                    }}
                  >
                    <Typography
                      component="h3"
                      sx={{ fontSize: ".9375rem", fontWeight: 750 }}
                    >
                      {t("Link to a trip or order")}
                    </Typography>
                    <Box
                      sx={{
                        display: "grid",
                        gridTemplateColumns: {
                          xs: "minmax(0, 1fr)",
                          sm: "repeat(2, minmax(0, 1fr))",
                        },
                        gap: 1.25,
                        pt: 0.5,
                      }}
                    >
                      <TextField
                        select
                        fullWidth
                        size="small"
                        name="trip_id"
                        label={t("Trip")}
                        defaultValue={row.trip_id || ""}
                      >
                        <MenuItem value="">{t("No trip")}</MenuItem>
                        {row.trip_id &&
                          !trips.some((trip) => trip.id === row.trip_id) && (
                            <MenuItem value={row.trip_id}>
                              {row.trip_number}
                            </MenuItem>
                          )}
                        {trips.map((trip) => (
                          <MenuItem key={trip.id} value={trip.id}>
                            {trip.trip_number} · {trip.origin || "—"} →{" "}
                            {trip.destination || "—"}
                          </MenuItem>
                        ))}
                      </TextField>
                      <TextField
                        select
                        fullWidth
                        size="small"
                        name="order_id"
                        label={t("Transport order")}
                        defaultValue={row.order_id || ""}
                      >
                        <MenuItem value="">{t("No order")}</MenuItem>
                        {row.order_id &&
                          !orders.some(
                            (order) => order.id === row.order_id,
                          ) && (
                            <MenuItem value={row.order_id}>
                              {row.order_number}
                            </MenuItem>
                          )}
                        {orders.map((order) => (
                          <MenuItem key={order.id} value={order.id}>
                            {order.order_number} · {order.origin || "—"} →{" "}
                            {order.destination || "—"}
                          </MenuItem>
                        ))}
                      </TextField>
                    </Box>
                    <Box
                      component="details"
                      sx={{
                        border: "1px solid",
                        borderColor: "divider",
                        borderRadius: 1.5,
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
                          cursor: "pointer",
                          px: 1,
                          py: 0.85,
                          fontSize: ".8125rem",
                          fontWeight: 750,
                          color: "#214735",
                          "&::-webkit-details-marker": { display: "none" },
                          "&:focus-visible": {
                            outline: "2px solid #16734A",
                            outlineOffset: -2,
                          },
                        }}
                      >
                        {t("Edit or add document fields ")}
                        <ChevronDown size={16} aria-hidden />
                      </Box>
                      <Box
                        sx={{
                          p: 1,
                          borderTop: "1px solid",
                          borderColor: "divider",
                        }}
                      >
                        <TextField
                          name="fields"
                          label={t("Document fields (JSON)")}
                          size="small"
                          fullWidth
                          multiline
                          minRows={4}
                          maxRows={12}
                          defaultValue={JSON.stringify(
                            row.fields || {},
                            null,
                            2,
                          )}
                          sx={{
                            "& .MuiOutlinedInput-root": { bgcolor: "#FFFFFF" },
                            "& textarea": { fontFamily: "monospace" },
                          }}
                        />
                      </Box>
                    </Box>
                  </Box>
                )}
              </Box>
            )}
          </Box>
        )}
      </DialogContent>
      <DialogActions sx={{ px: 3, py: 1.5 }}>
        <Button disabled={busy} onClick={onClose}>
          {canConfirm ? t("Cancel") : t("Close")}
        </Button>
        {canConfirm && (
          <Button
            variant="contained"
            disableElevation
            type="submit"
            form="logistics-review-form"
            disabled={busy}
          >
            {busy ? t("Confirming…") : t("Confirm document")}
          </Button>
        )}
      </DialogActions>
    </Dialog>
  );
}

function ExtractedFields({ row }: { row: DocumentRow }) {
  const { t } = useLanguage();
  const entries = Object.entries(row.fields || {});
  return (
    <Box sx={{ ...panel, p: 1.25, boxShadow: "none" }}>
      <Typography
        component="h3"
        sx={{ mb: 1, fontSize: ".9375rem", fontWeight: 750 }}
      >
        {t("Extracted fields")}
      </Typography>
      {entries.length ? (
        <Box
          component="dl"
          sx={{
            m: 0,
            display: "grid",
            gridTemplateColumns: {
              xs: "minmax(0, 1fr)",
              sm: "repeat(2, minmax(0, 1fr))",
            },
            gap: 0.75,
          }}
        >
          {entries.map(([key, value]) => (
            <Box
              key={key}
              sx={{
                p: 1,
                bgcolor: "#F6F8F3",
                borderRadius: 1.5,
                minWidth: 0,
                overflowWrap: "anywhere",
              }}
            >
              <Typography component="dt" sx={muted}>
                {fieldLabel(key)}
              </Typography>
              <Typography
                component="dd"
                sx={{ m: 0, fontSize: ".875rem", fontWeight: 650 }}
              >
                {typeof value === "object"
                  ? JSON.stringify(value)
                  : String(value)}
              </Typography>
              {typeof row.confidence?.[key] === "number" && (
                <Typography sx={muted}>
                  {Math.round(row.confidence[key] * 100)}
                  {t("% extraction confidence")}
                </Typography>
              )}
            </Box>
          ))}
        </Box>
      ) : (
        <Typography sx={muted}>{t("No fields were extracted.")}</Typography>
      )}
    </Box>
  );
}
