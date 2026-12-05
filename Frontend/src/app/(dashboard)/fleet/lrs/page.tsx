"use client";
import { ProviderMessage } from "@/components/provider-message";
import { useLanguage } from "@/components/language-provider";

import {
  useCallback,
  useEffect,
  useMemo,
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
  Divider,
  FormControl,
  IconButton,
  InputAdornment,
  InputLabel,
  MenuItem,
  Select,
  TextField,
  Typography,
} from "@mui/material";
import useMediaQuery from "@mui/material/useMediaQuery";
import {
  CheckCircle2,
  CircleOff,
  Download,
  FilePlus2,
  FileText,
  Printer,
  RefreshCw,
  Search,
  X,
} from "lucide-react";
import { ContentSkeleton } from "@/components/content-skeleton";
import { useListPagination } from "@/components/list-pagination";
import { apiFetch } from "@/lib/api";
import { apiError, formatMoney } from "@/lib/finance";

type Order = {
  id: string;
  order_number: string;
  customer: { id: string; name: string };
  origin: string;
  destination: string;
  cargo_description: string;
  agreed_amount: string | null;
  status: string;
};
type LorryReceipt = {
  id: string;
  lr_number: string;
  lr_date: string;
  status: "ISSUED" | "CANCELLED";
  order_id: string;
  order_number: string;
  customer: string;
  origin: string;
  destination: string;
  trip_number: string | null;
  vehicle: string | null;
  driver: string | null;
  consignor_name: string;
  consignor_address: string;
  consignee_name: string;
  consignee_address: string;
  goods_description: string;
  package_count: number;
  weight_kg: string | null;
  freight_amount: string;
  payment_type: string;
  eway_bill_number: string;
  invoice_reference: string;
  delivery_instructions: string;
  cancellation_reason: string;
};

const inputSx = {
  "& .MuiInputBase-root": { borderRadius: 1.5 },
  "& .MuiFormLabel-root": { fontSize: 14 },
};
const paymentLabels: Record<string, string> = {
  TO_PAY: "To Pay",
  PAID: "Paid",
  TO_BE_BILLED: "To Be Billed",
};
const number = new Intl.NumberFormat("en-IN");
const wideRegister = "@container lr-register (min-width: 1040px)";
const panel = {
  minWidth: 0,
  bgcolor: "#FFFFFF",
  border: "1px solid",
  borderColor: "divider",
  borderRadius: 2,
  boxShadow: "0 2px 6px #20372B08",
};
const rowGrid = {
  display: "grid",
  gridTemplateColumns: "repeat(2, minmax(0, 1fr))",
  gap: { xs: 1, sm: 1.5 },
  px: { xs: 1.5, sm: 2 },
  alignItems: "start",
  [wideRegister]: {
    gridTemplateColumns:
      "minmax(135px, .9fr) minmax(175px, 1.25fr) minmax(155px, 1.05fr) minmax(115px, .75fr) 96px 10.5rem",
  },
};
const formPanel = { ...panel, p: 1.5 };
const formGrid = {
  display: "grid",
  gridTemplateColumns: {
    xs: "minmax(0, 1fr)",
    sm: "repeat(2, minmax(0, 1fr))",
  },
  gap: 1.25,
};
const iconTile = {
  display: "grid",
  placeItems: "center",
  width: 35,
  height: 35,
  flexShrink: 0,
  borderRadius: 1,
  bgcolor: "#E8F1E8",
  color: "#234A37",
};
const dialogTitle = {
  display: "flex",
  alignItems: "flex-start",
  justifyContent: "space-between",
  gap: 1,
  bgcolor: "#F0F6ED",
  px: 2.5,
  py: 1.5,
};
const localToday = () => {
  const date = new Date();
  return new Date(date.getTime() - date.getTimezoneOffset() * 60000)
    .toISOString()
    .slice(0, 10);
};

export default function LorryReceiptsPage() {
  const { t } = useLanguage();
  const mobile = useMediaQuery("(max-width: 639px)");
  const [orders, setOrders] = useState<Order[]>([]);
  const [receipts, setReceipts] = useState<LorryReceipt[]>([]);
  const [loading, setLoading] = useState(true);
  const [loaded, setLoaded] = useState(false);
  const [busy, setBusy] = useState(false);
  const [loadError, setLoadError] = useState("");
  const [actionError, setActionError] = useState("");
  const [notice, setNotice] = useState("");
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<LorryReceipt["status"] | "">(
    "",
  );
  const [showForm, setShowForm] = useState(false);
  const [preview, setPreview] = useState<LorryReceipt | null>(null);
  const [cancelTarget, setCancelTarget] = useState<LorryReceipt | null>(null);
  const [downloadingId, setDownloadingId] = useState<string | null>(null);
  const [generatingEwbId, setGeneratingEwbId] = useState<string | null>(null);

  async function generateEwayBill(id: string) {
    if (generatingEwbId) return;
    setGeneratingEwbId(id);
    setActionError("");
    setNotice("");
    try {
      const response = await apiFetch(
        `/fleet/lorry-receipts/${id}/generate-eway-bill`,
        { method: "POST" },
      );
      const data = await response.json().catch(() => ({}));
      if (!response.ok) {
        throw new Error(
          data.message || data.error || "Could not generate E-Way bill.",
        );
      }
      if (data.status === "ok") {
        setNotice(`E-Way bill generated: ${data.eway_bill_number}`);
        setReceipts((prev) =>
          prev.map((r) =>
            r.id === id ? { ...r, eway_bill_number: data.eway_bill_number } : r,
          ),
        );
        setPreview((prev) =>
          prev && prev.id === id
            ? { ...prev, eway_bill_number: data.eway_bill_number }
            : prev,
        );
      } else if (data.status === "not_configured") {
        setActionError(
          "NIC E-Way Bill credentials are not configured on server. Contact administrator.",
        );
      } else {
        setActionError(data.message || "Failed to generate E-Way bill.");
      }
    } catch (err) {
      setActionError(
        err instanceof Error ? err.message : "Failed to generate E-Way bill.",
      );
    } finally {
      setGeneratingEwbId(null);
    }
  }

  async function downloadPdf(id: string, lrNumber: string) {
    if (downloadingId) return;
    setDownloadingId(id);
    try {
      const response = await apiFetch(`/fleet/lorry-receipts/${id}/pdf`);
      if (!response.ok) throw new Error("Could not download Lorry Receipt PDF");
      const blob = await response.blob();
      const url = window.URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = `LR-${lrNumber}.pdf`;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      setActionError(
        err instanceof Error ? err.message : "PDF download failed.",
      );
    } finally {
      setDownloadingId(null);
    }
  }

  const load = useCallback(async () => {
    setLoading(true);
    setLoadError("");
    try {
      const [orderResponse, lrResponse] = await Promise.all([
        apiFetch("/fleet/orders"),
        apiFetch("/fleet/lorry-receipts"),
      ]);
      const [orderData, lrData] = await Promise.all([
        orderResponse.json(),
        lrResponse.json(),
      ]);
      if (!orderResponse.ok || !lrResponse.ok)
        throw new Error(
          apiError(
            lrData,
            apiError(orderData, "Could not load lorry receipts."),
          ),
        );
      setOrders(Array.isArray(orderData) ? orderData : []);
      setReceipts(Array.isArray(lrData) ? lrData : []);
      setLoaded(true);
    } catch (cause) {
      setLoadError(
        cause instanceof Error
          ? cause.message
          : "Could not load lorry receipts.",
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const filtered = useMemo(() => {
    const needle = search.trim().toLowerCase();
    return receipts.filter(
      (item) =>
        (!statusFilter || item.status === statusFilter) &&
        (!needle ||
          [
            item.lr_number,
            item.order_number,
            item.customer,
            item.consignor_name,
            item.consignee_name,
            item.eway_bill_number,
            item.origin,
            item.destination,
          ].some((value) => value?.toLowerCase().includes(needle))),
    );
  }, [receipts, search, statusFilter]);
  const pagination = useListPagination(
    filtered,
    statusFilter + ":" + search,
    "Lorry receipt pagination",
  );
  const eligibleOrders = orders.filter((order) => order.status !== "CANCELLED");
  const hasFilters = Boolean(search.trim() || statusFilter);
  const metrics = [
    {
      label: "All receipts",
      value: receipts.length,
      filter: "" as const,
      icon: FileText,
    },
    {
      label: "Issued",
      value: receipts.filter((item) => item.status === "ISSUED").length,
      filter: "ISSUED" as const,
      icon: CheckCircle2,
    },
    {
      label: "Cancelled",
      value: receipts.filter((item) => item.status === "CANCELLED").length,
      filter: "CANCELLED" as const,
      icon: CircleOff,
    },
  ];

  function openIssue() {
    setActionError("");
    setShowForm(true);
  }

  async function createReceipt(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    setBusy(true);
    setActionError("");
    setNotice("");
    const form = event.currentTarget;
    const values = Object.fromEntries(new FormData(form).entries());
    for (const key of [
      "consignor_address",
      "consignee_address",
      "weight_kg",
      "eway_bill_number",
      "invoice_reference",
      "delivery_instructions",
    ])
      if (!values[key]) delete values[key];
    try {
      const response = await apiFetch("/fleet/lorry-receipts", {
        method: "POST",
        body: JSON.stringify(values),
      });
      const data = await response.json();
      if (!response.ok)
        throw new Error(
          typeof data?.error === "string"
            ? data.error
            : Object.values(data || {})
                .flat()
                .join(" ") || "Could not issue the lorry receipt.",
        );
      setReceipts((current) => [data as LorryReceipt, ...current]);
      setPreview(data as LorryReceipt);
      setNotice(`Lorry receipt ${data.lr_number} issued.`);
      form.reset();
      setShowForm(false);
    } catch (cause) {
      setActionError(
        cause instanceof Error
          ? cause.message
          : "Could not issue the lorry receipt.",
      );
    } finally {
      setBusy(false);
    }
  }

  async function cancelReceipt(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!cancelTarget || busy) return;
    const reason = String(
      new FormData(event.currentTarget).get("reason") || "",
    ).trim();
    if (reason.length < 3) {
      setActionError("Enter a cancellation reason of at least 3 characters.");
      return;
    }
    setBusy(true);
    setActionError("");
    setNotice("");
    try {
      const response = await apiFetch(
        `/fleet/lorry-receipts/${cancelTarget.id}/cancel`,
        { method: "POST", body: JSON.stringify({ reason }) },
      );
      const data = await response.json();
      if (!response.ok)
        throw new Error(apiError(data, "Could not cancel the lorry receipt."));
      setReceipts((current) =>
        current.map((item) =>
          item.id === cancelTarget.id
            ? { ...item, status: "CANCELLED", cancellation_reason: reason }
            : item,
        ),
      );
      if (preview?.id === cancelTarget.id)
        setPreview({
          ...preview,
          status: "CANCELLED",
          cancellation_reason: reason,
        });
      setNotice(
        `Lorry receipt ${cancelTarget.lr_number} cancelled and recorded in the audit log.`,
      );
      setCancelTarget(null);
    } catch (cause) {
      setActionError(
        cause instanceof Error
          ? cause.message
          : "Could not cancel the lorry receipt.",
      );
    } finally {
      setBusy(false);
    }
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
        containerName: "lr-register",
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
            {t("LR management")}
          </Typography>
          <Typography sx={{ mt: 0.5, fontSize: ".875rem", color: "#D7E9DC" }}>
            {t(
              "Issue, review, and print lorry receipts linked to transport orders.",
            )}
          </Typography>
        </Box>
        <Button
          type="button"
          variant="contained"
          startIcon={<FilePlus2 size={17} aria-hidden />}
          onClick={openIssue}
          disabled={!loaded || busy}
          sx={{
            minHeight: 42,
            flexShrink: 0,
            bgcolor: "#ECF4E9",
            color: "#193B2B",
            "&:hover": { bgcolor: "#D7EBDD" },
            "&.Mui-focusVisible": { outlineColor: "#FFFFFF" },
            "&.Mui-disabled": { bgcolor: "#D7E9DC", color: "#395849" },
          }}
        >
          {t("Issue lorry receipt")}
        </Button>
      </Box>

      <Box
        component="section"
        aria-label={t("Filter receipts by status")}
        sx={{
          display: "grid",
          gridTemplateColumns: "repeat(3, minmax(0, 1fr))",
          gap: { xs: 0.75, sm: 1.5 },
        }}
      >
        {metrics.map(({ label, value, filter, icon: Icon }) => (
          <ButtonBase
            key={filter}
            type="button"
            aria-pressed={statusFilter === filter}
            disabled={!loaded}
            onClick={() => setStatusFilter(filter)}
            sx={{
              ...panel,
              minHeight: 68,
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
                display: { xs: "none", sm: "grid" },
                ...(filter === "CANCELLED" && {
                  bgcolor: "#F7E6DF",
                  color: "#8A372C",
                }),
              }}
            >
              <Icon size={17} aria-hidden />
            </Box>
            <Box component="span" sx={{ minWidth: 0 }}>
              <Typography
                component="span"
                sx={{
                  display: "block",
                  color: "#53685C",
                  fontSize: ".8125rem",
                  fontWeight: 600,
                  lineHeight: 1.2,
                }}
              >
                {label}
              </Typography>
              <Typography
                component="span"
                sx={{
                  display: "block",
                  mt: 0.25,
                  fontSize: { xs: "1.0625rem", sm: "1.375rem" },
                  fontWeight: 750,
                  lineHeight: 1.15,
                  fontVariantNumeric: "tabular-nums",
                }}
              >
                {loaded ? number.format(value) : "—"}
              </Typography>
            </Box>
          </ButtonBase>
        ))}
      </Box>

      {loadError && (
        <Alert severity="warning">
          <ProviderMessage message={loadError} />
          {loaded ? t(" Showing the previously loaded receipts.") : ""}
        </Alert>
      )}
      {notice && (
        <Alert severity="success" onClose={() => setNotice("")}>
          <ProviderMessage message={notice} />
        </Alert>
      )}

      <Box
        component="section"
        aria-labelledby="lr-register-heading"
        aria-busy={loading}
        sx={{ ...panel, overflow: "hidden" }}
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
                id="lr-register-heading"
                component="h2"
                sx={{ fontSize: "1.0625rem", fontWeight: 750 }}
              >
                {t("Receipt register")}
              </Typography>
              {loaded && (
                <Typography variant="caption" color="text.secondary">
                  {number.format(filtered.length)}{" "}
                  {filtered.length === 1 ? t("receipt") : t("receipts")}
                  {t(" · Most recent first")}
                </Typography>
              )}
            </Box>
            <Box sx={{ display: "flex", gap: 0.5 }}>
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
              <Button
                type="button"
                size="small"
                disabled={loading || busy}
                onClick={() => void load()}
                startIcon={<RefreshCw size={15} aria-hidden />}
              >
                {loading ? t("Refreshing…") : t("Refresh")}
              </Button>
            </Box>
          </Box>
          <TextField
            fullWidth
            size="small"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder={t("LR number, order, customer, route, or e-way bill")}
            sx={{ ...inputSx, mt: 1.25 }}
            slotProps={{
              htmlInput: { "aria-label": "Search lorry receipts" },
              input: {
                startAdornment: (
                  <InputAdornment position="start">
                    <Search size={16} aria-hidden />
                  </InputAdornment>
                ),
              },
            }}
          />
        </Box>
        {loading && !loaded ? (
          <ContentSkeleton
            variant="table"
            rows={4}
            label={t("Loading lorry receipts")}
          />
        ) : pagination.rows.length ? (
          <>
            <Box
              sx={{
                ...rowGrid,
                display: "none",
                py: 0.75,
                bgcolor: "#F6F8F2",
                borderTop: "1px solid",
                borderColor: "divider",
                color: "#53685C",
                fontSize: ".75rem",
                fontWeight: 700,
                [wideRegister]: { ...rowGrid[wideRegister], display: "grid" },
              }}
            >
              <span>{t("LR number")}</span>
              <span>{t("Customer & route")}</span>
              <span>{t("Consignor → consignee")}</span>
              <span>{t("Freight")}</span>
              <span>{t("Status")}</span>
              <Box component="span" sx={{ textAlign: "right" }}>
                {t("Actions")}
              </Box>
            </Box>
            <Box component="ul" sx={{ m: 0, p: 0, listStyle: "none" }}>
              {pagination.rows.map((item) => (
                <Box
                  component="li"
                  key={item.id}
                  sx={{
                    ...rowGrid,
                    py: 1.25,
                    borderTop: "1px solid",
                    borderColor: "divider",
                    "&:hover, &:focus-within": { bgcolor: "#FAFCF8" },
                  }}
                >
                  <Box
                    sx={{
                      minWidth: 0,
                      display: "flex",
                      alignItems: "flex-start",
                      gap: 1,
                    }}
                  >
                    <Box sx={iconTile}>
                      <FileText size={16} aria-hidden />
                    </Box>
                    <Box sx={{ minWidth: 0, overflowWrap: "anywhere" }}>
                      <Typography
                        component="h3"
                        variant="body2"
                        sx={{ fontWeight: 750 }}
                      >
                        {item.lr_number}
                      </Typography>
                      <Typography
                        component="time"
                        dateTime={item.lr_date}
                        variant="caption"
                        color="text.secondary"
                      >
                        {new Date(
                          item.lr_date + "T12:00:00",
                        ).toLocaleDateString("en-IN", { dateStyle: "medium" })}
                      </Typography>
                    </Box>
                  </Box>
                  <Box
                    sx={{
                      gridColumn: "1 / -1",
                      gridRow: 2,
                      minWidth: 0,
                      overflowWrap: "anywhere",
                      [wideRegister]: { gridColumn: "auto", gridRow: "auto" },
                    }}
                  >
                    <Typography variant="body2" sx={{ fontWeight: 700 }}>
                      {item.customer}
                    </Typography>
                    <Typography
                      variant="caption"
                      color="text.secondary"
                      sx={{ display: "block" }}
                    >
                      {item.origin} → {item.destination}
                    </Typography>
                    <Typography variant="caption" color="text.secondary">
                      {t("Order ")}
                      {item.order_number}
                    </Typography>
                  </Box>
                  <Box sx={{ minWidth: 0, overflowWrap: "anywhere" }}>
                    <Typography
                      variant="caption"
                      color="text.secondary"
                      sx={{
                        display: "block",
                        [wideRegister]: { display: "none" },
                      }}
                    >
                      {t("Consignor → consignee")}
                    </Typography>
                    <Typography variant="body2">
                      {item.consignor_name} → {item.consignee_name}
                    </Typography>
                  </Box>
                  <Box sx={{ minWidth: 0, overflowWrap: "anywhere" }}>
                    <Typography
                      variant="caption"
                      color="text.secondary"
                      sx={{
                        display: "block",
                        [wideRegister]: { display: "none" },
                      }}
                    >
                      {t("Freight")}
                    </Typography>
                    <Typography
                      variant="body2"
                      sx={{
                        fontWeight: 750,
                        fontVariantNumeric: "tabular-nums",
                      }}
                    >
                      {formatMoney(item.freight_amount)}
                    </Typography>
                    <Typography variant="caption" color="text.secondary">
                      {paymentLabels[item.payment_type] || item.payment_type}
                    </Typography>
                  </Box>
                  <Chip
                    size="small"
                    label={
                      item.status === "ISSUED" ? t("Issued") : t("Cancelled")
                    }
                    sx={{
                      gridColumn: 2,
                      gridRow: 1,
                      justifySelf: "end",
                      [wideRegister]: {
                        gridColumn: "auto",
                        gridRow: "auto",
                        justifySelf: "start",
                      },
                      bgcolor: item.status === "ISSUED" ? "#E2F0E5" : "#F7E6DF",
                      color: item.status === "ISSUED" ? "#174C35" : "#8A372C",
                      fontWeight: 700,
                    }}
                  />
                  <Box
                    sx={{
                      gridColumn: "1 / -1",
                      display: "flex",
                      justifyContent: "flex-end",
                      flexWrap: "wrap",
                      gap: 0.5,
                      [wideRegister]: { gridColumn: 6 },
                    }}
                  >
                    <Button
                      size="small"
                      startIcon={<Download size={14} aria-hidden />}
                      disabled={downloadingId === item.id}
                      onClick={() => downloadPdf(item.id, item.lr_number)}
                      aria-label={"Download PDF " + item.lr_number}
                      sx={{
                        bgcolor: "#F0F5ED",
                        color: "#174C35",
                        whiteSpace: "nowrap",
                      }}
                    >
                      {downloadingId === item.id ? "…" : "PDF"}
                    </Button>
                    <Button
                      size="small"
                      startIcon={<Printer size={14} aria-hidden />}
                      onClick={() => setPreview(item)}
                      aria-label={"View or print " + item.lr_number}
                      sx={{
                        bgcolor: "#F0F5ED",
                        color: "#174C35",
                        whiteSpace: "nowrap",
                      }}
                    >
                      {t("View / print")}
                    </Button>
                    {item.status === "ISSUED" && (
                      <Button
                        size="small"
                        color="error"
                        aria-label={"Cancel " + item.lr_number}
                        onClick={() => {
                          setActionError("");
                          setCancelTarget(item);
                        }}
                      >
                        {t("Cancel")}
                      </Button>
                    )}
                  </Box>
                </Box>
              ))}
            </Box>
            {pagination.controls}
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
                ...iconTile,
                mx: "auto",
                width: 44,
                height: 44,
                borderRadius: 1.5,
              }}
            >
              <FileText size={21} aria-hidden />
            </Box>
            <Typography component="h3" sx={{ mt: 1, fontWeight: 700 }}>
              {!loaded
                ? t("Receipts unavailable")
                : hasFilters
                  ? t("No matching receipts")
                  : t("No lorry receipts yet")}
            </Typography>
            {loaded &&
              (hasFilters ? (
                <Button
                  size="small"
                  onClick={() => {
                    setSearch("");
                    setStatusFilter("");
                  }}
                  sx={{ mt: 0.5 }}
                >
                  {t("Show all receipts")}
                </Button>
              ) : (
                <Typography
                  variant="body2"
                  color="text.secondary"
                  sx={{ mt: 0.5 }}
                >
                  {t("Issue a receipt from a transport order to get started.")}
                </Typography>
              ))}
          </Box>
        )}
      </Box>

      <Dialog
        open={showForm}
        onClose={() => {
          if (!busy) setShowForm(false);
        }}
        fullWidth
        maxWidth="md"
        fullScreen={mobile}
        aria-labelledby="issue-lr-title"
        slotProps={{ paper: { sx: { borderRadius: { xs: 0, sm: 2.5 } } } }}
      >
        <Box
          component="form"
          onSubmit={createReceipt}
          sx={{
            display: "flex",
            minHeight: 0,
            flex: 1,
            flexDirection: "column",
          }}
        >
          <DialogTitle sx={dialogTitle}>
            <Box component="span">
              <Typography
                id="issue-lr-title"
                component="span"
                sx={{ display: "block", fontSize: "1.125rem", fontWeight: 750 }}
              >
                {t("Issue lorry receipt")}
              </Typography>
              <Typography
                component="span"
                variant="body2"
                color="text.secondary"
              >
                {t("A receipt number is assigned when you issue the document.")}
              </Typography>
            </Box>
            <IconButton
              type="button"
              size="small"
              aria-label={t("Close issue form")}
              onClick={() => setShowForm(false)}
              disabled={busy}
            >
              <X size={18} aria-hidden />
            </IconButton>
          </DialogTitle>
          <DialogContent
            dividers
            sx={{ bgcolor: "#FAF9F5", px: { xs: 1.5, sm: 2.5 }, py: 1.5 }}
          >
            {actionError && (
              <Alert severity="error" sx={{ mb: 1.25 }}>
                <ProviderMessage message={actionError} />
              </Alert>
            )}
            {!eligibleOrders.length ? (
              <Alert severity="warning">
                {t(
                  "An eligible transport order is required to issue a lorry receipt.",
                )}
              </Alert>
            ) : (
              <Box sx={{ display: "grid", gap: 1.25 }}>
                <Box component="section" sx={formPanel}>
                  <Typography component="h3" sx={{ fontWeight: 750, mb: 1.25 }}>
                    {t("Transport order")}
                  </Typography>
                  <Box sx={formGrid}>
                    <FormControl
                      required
                      size="small"
                      sx={{ minWidth: 0, ...inputSx }}
                    >
                      <InputLabel id="lr-order">
                        {t("Transport order")}
                      </InputLabel>
                      <Select
                        labelId="lr-order"
                        name="order_id"
                        label={t("Transport order")}
                        defaultValue=""
                      >
                        <MenuItem value="" disabled>
                          {t("Select an order")}
                        </MenuItem>
                        {eligibleOrders.map((order) => (
                          <MenuItem
                            key={order.id}
                            value={order.id}
                            sx={{ whiteSpace: "normal" }}
                          >
                            {order.order_number} · {order.customer.name} ·{" "}
                            {order.origin} → {order.destination}
                          </MenuItem>
                        ))}
                      </Select>
                    </FormControl>
                    <TextField
                      required
                      size="small"
                      type="date"
                      name="lr_date"
                      label={t("Receipt date")}
                      defaultValue={localToday()}
                      slotProps={{ inputLabel: { shrink: true } }}
                      sx={inputSx}
                    />
                  </Box>
                </Box>
                <Box component="section" sx={formPanel}>
                  <Typography component="h3" sx={{ fontWeight: 750, mb: 1.25 }}>
                    {t("Consignor and consignee")}
                  </Typography>
                  <Box sx={formGrid}>
                    <Box sx={{ minWidth: 0, display: "grid", gap: 1.25 }}>
                      <TextField
                        required
                        size="small"
                        name="consignor_name"
                        label={t("Consignor name")}
                        sx={inputSx}
                      />
                      <TextField
                        size="small"
                        name="consignor_address"
                        label={t("Consignor address")}
                        sx={inputSx}
                      />
                    </Box>
                    <Box sx={{ minWidth: 0, display: "grid", gap: 1.25 }}>
                      <TextField
                        required
                        size="small"
                        name="consignee_name"
                        label={t("Consignee name")}
                        sx={inputSx}
                      />
                      <TextField
                        size="small"
                        name="consignee_address"
                        label={t("Consignee address")}
                        sx={inputSx}
                      />
                    </Box>
                  </Box>
                </Box>
                <Box component="section" sx={formPanel}>
                  <Typography component="h3" sx={{ fontWeight: 750, mb: 1.25 }}>
                    {t("Goods and freight")}
                  </Typography>
                  <Box sx={formGrid}>
                    <TextField
                      required
                      size="small"
                      name="goods_description"
                      label={t("Goods description")}
                      sx={{ ...inputSx, gridColumn: "1 / -1" }}
                    />
                    <TextField
                      required
                      size="small"
                      name="package_count"
                      label={t("Packages")}
                      type="number"
                      defaultValue="1"
                      slotProps={{ htmlInput: { min: 1, step: 1 } }}
                      sx={inputSx}
                    />
                    <TextField
                      size="small"
                      name="weight_kg"
                      label={t("Weight (kg), optional")}
                      type="number"
                      slotProps={{ htmlInput: { min: 0, step: "0.001" } }}
                      sx={inputSx}
                    />
                    <TextField
                      required
                      size="small"
                      name="freight_amount"
                      label={t("Freight amount (₹)")}
                      type="number"
                      slotProps={{ htmlInput: { min: 0, step: "0.01" } }}
                      sx={inputSx}
                    />
                    <FormControl size="small" sx={inputSx}>
                      <InputLabel id="lr-payment">
                        {t("Freight payment")}
                      </InputLabel>
                      <Select
                        labelId="lr-payment"
                        name="payment_type"
                        label={t("Freight payment")}
                        defaultValue="TO_BE_BILLED"
                      >
                        {Object.entries(paymentLabels).map(([value, label]) => (
                          <MenuItem key={value} value={value}>
                            {label}
                          </MenuItem>
                        ))}
                      </Select>
                    </FormControl>
                  </Box>
                </Box>
                <Box component="section" sx={formPanel}>
                  <Typography component="h3" sx={{ fontWeight: 750, mb: 1.25 }}>
                    {t("References and instructions")}
                  </Typography>
                  <Box sx={formGrid}>
                    <TextField
                      size="small"
                      name="eway_bill_number"
                      label={t("E-way bill number, optional")}
                      sx={inputSx}
                    />
                    <TextField
                      size="small"
                      name="invoice_reference"
                      label={t("Invoice reference, optional")}
                      sx={inputSx}
                    />
                    <TextField
                      size="small"
                      name="delivery_instructions"
                      label={t("Delivery instructions, optional")}
                      sx={{ ...inputSx, gridColumn: "1 / -1" }}
                    />
                  </Box>
                </Box>
              </Box>
            )}
          </DialogContent>
          <DialogActions sx={{ px: 2.5, py: 1.25 }}>
            <Button
              type="button"
              variant="outlined"
              onClick={() => setShowForm(false)}
              disabled={busy}
            >
              {t("Close")}
            </Button>
            {eligibleOrders.length > 0 && (
              <Button
                type="submit"
                variant="contained"
                disabled={busy}
                startIcon={<FilePlus2 size={16} aria-hidden />}
              >
                {busy ? t("Issuing…") : t("Issue receipt")}
              </Button>
            )}
          </DialogActions>
        </Box>
      </Dialog>

      <Dialog
        open={Boolean(preview)}
        onClose={() => setPreview(null)}
        fullWidth
        maxWidth="md"
        fullScreen={mobile}
        aria-labelledby="lr-preview-title"
        slotProps={{ paper: { sx: { borderRadius: { xs: 0, sm: 2.5 } } } }}
      >
        {preview && (
          <>
            <DialogTitle sx={{ ...dialogTitle, alignItems: "center" }}>
              <Box component="span">
                <Typography
                  id="lr-preview-title"
                  component="span"
                  sx={{
                    display: "block",
                    fontSize: "1.125rem",
                    fontWeight: 750,
                  }}
                >
                  {t("Lorry receipt preview")}
                </Typography>
                <Typography
                  component="span"
                  variant="caption"
                  color="text.secondary"
                >
                  {preview.lr_number}
                </Typography>
              </Box>
              <Box sx={{ display: "flex", alignItems: "center", gap: 1 }}>
                {preview.status === "ISSUED" && !preview.eway_bill_number && (
                  <Button
                    variant="outlined"
                    disabled={generatingEwbId === preview.id}
                    onClick={() => generateEwayBill(preview.id)}
                  >
                    {generatingEwbId === preview.id
                      ? t("Generating…")
                      : t("Generate E-Way")}
                  </Button>
                )}
                <Button
                  variant="outlined"
                  startIcon={<Download size={15} aria-hidden />}
                  disabled={downloadingId === preview.id}
                  onClick={() => downloadPdf(preview.id, preview.lr_number)}
                >
                  {downloadingId === preview.id
                    ? t("Downloading…")
                    : t("Download PDF")}
                </Button>
                <Button
                  variant="contained"
                  startIcon={<Printer size={15} aria-hidden />}
                  onClick={() => window.print()}
                >
                  {t("Print")}
                </Button>
              </Box>
            </DialogTitle>
            <DialogContent dividers>
              <Box
                className="lr-print-root"
                sx={{ p: { xs: 1, sm: 3 }, color: "#16231c", bgcolor: "#fff" }}
              >
                <Box
                  sx={{
                    display: "flex",
                    justifyContent: "space-between",
                    gap: 2,
                    borderBottom: "2px solid #16734A",
                    pb: 2,
                  }}
                >
                  <Box>
                    <Typography
                      variant="overline"
                      sx={{
                        color: "#16734A",
                        fontWeight: 700,
                        letterSpacing: ".12em",
                      }}
                    >
                      {t("KriyoPay · Transport document")}
                    </Typography>
                    <Typography
                      component="h2"
                      sx={{ mt: 0.5, fontSize: 25, fontWeight: 700 }}
                    >
                      {t("Lorry Receipt")}
                    </Typography>
                  </Box>
                  <Box sx={{ textAlign: "right" }}>
                    <Typography variant="body2" sx={{ fontWeight: 650 }}>
                      {preview.lr_number}
                    </Typography>
                    <Typography variant="body2" color="text.secondary">
                      {new Date(
                        `${preview.lr_date}T12:00:00`,
                      ).toLocaleDateString("en-IN", { dateStyle: "long" })}
                    </Typography>
                    <Chip
                      size="small"
                      label={preview.status}
                      color={
                        preview.status === "ISSUED" ? "success" : "default"
                      }
                      sx={{ mt: 1 }}
                    />
                  </Box>
                </Box>
                <Box
                  sx={{
                    display: "grid",
                    gridTemplateColumns: "1fr 1fr",
                    gap: 2,
                    py: 2,
                  }}
                >
                  <Box>
                    <Typography variant="caption" color="text.secondary">
                      CONSIGNOR
                    </Typography>
                    <Typography sx={{ mt: 0.5, fontWeight: 650 }}>
                      {preview.consignor_name}
                    </Typography>
                    <Typography variant="body2" sx={{ whiteSpace: "pre-wrap" }}>
                      {preview.consignor_address || "—"}
                    </Typography>
                  </Box>
                  <Box>
                    <Typography variant="caption" color="text.secondary">
                      CONSIGNEE
                    </Typography>
                    <Typography sx={{ mt: 0.5, fontWeight: 650 }}>
                      {preview.consignee_name}
                    </Typography>
                    <Typography variant="body2" sx={{ whiteSpace: "pre-wrap" }}>
                      {preview.consignee_address || "—"}
                    </Typography>
                  </Box>
                </Box>
                <Divider />
                <Box
                  sx={{
                    display: "grid",
                    gridTemplateColumns: "1fr 1fr",
                    gap: 2,
                    py: 2,
                  }}
                >
                  <Box>
                    <Typography variant="caption" color="text.secondary">
                      ORIGIN
                    </Typography>
                    <Typography variant="body2">{preview.origin}</Typography>
                  </Box>
                  <Box>
                    <Typography variant="caption" color="text.secondary">
                      DESTINATION
                    </Typography>
                    <Typography variant="body2">
                      {preview.destination}
                    </Typography>
                  </Box>
                  <Box>
                    <Typography variant="caption" color="text.secondary">
                      {t("TRANSPORT ORDER")}
                    </Typography>
                    <Typography variant="body2">
                      {preview.order_number} · {preview.customer}
                    </Typography>
                  </Box>
                  <Box>
                    <Typography variant="caption" color="text.secondary">
                      {t("VEHICLE / DRIVER")}
                    </Typography>
                    <Typography variant="body2">
                      {preview.vehicle || t("Not assigned")} ·{" "}
                      {preview.driver || t("Not assigned")}
                    </Typography>
                  </Box>
                </Box>
                <Divider />
                <Box sx={{ py: 2 }}>
                  <Typography variant="caption" color="text.secondary">
                    GOODS
                  </Typography>
                  <Typography variant="body2" sx={{ mt: 0.5 }}>
                    {preview.goods_description}
                  </Typography>
                  <Typography variant="body2" color="text.secondary">
                    {preview.package_count}
                    {t(" packages")}
                    {preview.weight_kg
                      ? t(" · {value1} kg", {
                          value1: String(preview.weight_kg),
                        })
                      : ""}
                  </Typography>
                </Box>
                <Box
                  sx={{
                    display: "grid",
                    gridTemplateColumns: "1fr 1fr",
                    gap: 2,
                    p: 2,
                    borderRadius: 1.5,
                    bgcolor: "#f4f7f5",
                  }}
                >
                  <Box>
                    <Typography variant="caption" color="text.secondary">
                      FREIGHT
                    </Typography>
                    <Typography sx={{ fontWeight: 650 }}>
                      ₹
                      {Number(preview.freight_amount).toLocaleString("en-IN", {
                        minimumFractionDigits: 2,
                      })}
                    </Typography>
                  </Box>
                  <Box>
                    <Typography variant="caption" color="text.secondary">
                      {t("PAYMENT TERMS")}
                    </Typography>
                    <Typography sx={{ fontWeight: 650 }}>
                      {paymentLabels[preview.payment_type]}
                    </Typography>
                  </Box>
                </Box>
                {(preview.eway_bill_number ||
                  preview.invoice_reference ||
                  preview.delivery_instructions) && (
                  <Box sx={{ pt: 2 }}>
                    <Typography variant="caption" color="text.secondary">
                      {t("REFERENCES AND INSTRUCTIONS")}
                    </Typography>
                    {preview.eway_bill_number && (
                      <Typography variant="body2">
                        {t("E-way bill: ")}
                        {preview.eway_bill_number}
                      </Typography>
                    )}
                    {preview.invoice_reference && (
                      <Typography variant="body2">
                        {t("Invoice: ")}
                        {preview.invoice_reference}
                      </Typography>
                    )}
                    {preview.delivery_instructions && (
                      <Typography variant="body2" sx={{ mt: 0.5 }}>
                        {preview.delivery_instructions}
                      </Typography>
                    )}
                  </Box>
                )}
                {preview.status === "CANCELLED" && (
                  <Alert severity="error" sx={{ mt: 2 }}>
                    {t("Cancelled: ")}
                    {preview.cancellation_reason}
                  </Alert>
                )}
                <Box
                  sx={{
                    display: "grid",
                    gridTemplateColumns: "1fr 1fr",
                    gap: 5,
                    mt: 8,
                  }}
                >
                  <Box sx={{ borderTop: "1px solid #9aa79f", pt: 1 }}>
                    <Typography variant="caption">
                      {t("Consignor signature")}
                    </Typography>
                  </Box>
                  <Box sx={{ borderTop: "1px solid #9aa79f", pt: 1 }}>
                    <Typography variant="caption">
                      {t("Receiver signature and date")}
                    </Typography>
                  </Box>
                </Box>
              </Box>
            </DialogContent>
            <DialogActions>
              <Button onClick={() => setPreview(null)}>{t("Close")}</Button>
            </DialogActions>
          </>
        )}
      </Dialog>

      <Dialog
        open={Boolean(cancelTarget)}
        onClose={() => {
          if (!busy) setCancelTarget(null);
        }}
        fullWidth
        maxWidth="xs"
        aria-labelledby="cancel-lr-title"
      >
        <Box component="form" onSubmit={cancelReceipt}>
          <DialogTitle sx={{ ...dialogTitle, bgcolor: "#FAEFE9" }}>
            <Box component="span">
              <Typography
                id="cancel-lr-title"
                component="span"
                sx={{ display: "block", fontSize: "1.125rem", fontWeight: 750 }}
              >
                {t("Cancel lorry receipt")}
              </Typography>
              {cancelTarget && (
                <Typography
                  component="span"
                  variant="caption"
                  color="text.secondary"
                >
                  {cancelTarget.lr_number}
                </Typography>
              )}
            </Box>
          </DialogTitle>
          <DialogContent dividers>
            {actionError && (
              <Alert severity="error" sx={{ mb: 1.25 }}>
                <ProviderMessage message={actionError} />
              </Alert>
            )}
            <Typography variant="body2" color="text.secondary" sx={{ mb: 1.5 }}>
              {t(
                "Cancellation is permanent and will be recorded in the audit log.",
              )}
            </Typography>
            <TextField
              name="reason"
              required
              fullWidth
              multiline
              minRows={2}
              label={t("Cancellation reason")}
              slotProps={{ htmlInput: { minLength: 3, maxLength: 300 } }}
              sx={inputSx}
            />
          </DialogContent>
          <DialogActions sx={{ px: 2.5, py: 1.25 }}>
            <Button
              type="button"
              variant="outlined"
              onClick={() => setCancelTarget(null)}
              disabled={busy}
            >
              {t("Keep receipt")}
            </Button>
            <Button
              type="submit"
              color="error"
              variant="contained"
              disabled={busy}
            >
              {busy ? t("Cancelling…") : t("Cancel receipt")}
            </Button>
          </DialogActions>
        </Box>
      </Dialog>
    </Box>
  );
}
