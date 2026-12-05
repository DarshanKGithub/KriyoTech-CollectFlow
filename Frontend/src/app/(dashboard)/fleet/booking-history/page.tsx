"use client";
import { ProviderMessage } from "@/components/provider-message";
import { useLanguage } from "@/components/language-provider";

import { useCallback, useEffect, useState } from "react";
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
  ArrowLeft,
  ChevronDown,
  CircleCheck,
  Clock3,
  History,
  RefreshCw,
  Search,
  Truck,
  XCircle,
  Ban,
} from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useListPagination } from "@/components/list-pagination";
import { ContentSkeleton } from "@/components/content-skeleton";
import { EmptyState } from "@/components/empty-state";
import Link from "next/link";

type Booking = {
  id: string;
  status: string;
  order: string;
  customer: string;
  truck: string;
  proposed_amount: string;
  accepted_amount: string | null;
  trip: string | null;
  notes: string;
  updated_at?: string;
};

const currency = new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
});
const number = new Intl.NumberFormat("en-IN");
const timestamp = new Intl.DateTimeFormat("en-IN", {
  dateStyle: "medium",
  timeStyle: "short",
});
const money = (value: string | null) =>
  value ? currency.format(Number(value)) : "—";
const statuses = {
  BOOKED: {
    label: "Booked",
    bgcolor: "#E2F0E5",
    color: "#174C35",
    icon: CircleCheck,
  },
  OFFERED: {
    label: "Waiting for customer",
    bgcolor: "#F8ECD9",
    color: "#794310",
    icon: Clock3,
  },
  DECLINED: {
    label: "Declined",
    bgcolor: "#E9F0F4",
    color: "#31586A",
    icon: Ban,
  },
  CANCELLED: {
    label: "Cancelled",
    bgcolor: "#EEF0ED",
    color: "#48564D",
    icon: XCircle,
  },
} as const;
const bookingStatus = (status: string) =>
  statuses[status as keyof typeof statuses] ?? {
    label: status.replaceAll("_", " ").toLowerCase(),
    bgcolor: "#EEF0ED",
    color: "#48564D",
  };

const metrics = [
  {
    value: "",
    label: "All bookings",
    icon: History,
    bgcolor: "#E5EFE6",
    color: "#214735",
  },
  ...Object.entries(statuses).map(([value, status]) => ({ value, ...status })),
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
const wide = "@container booking-history (min-width: 1030px)";
const registerRow = {
  display: "grid",
  gridTemplateColumns: "repeat(2, minmax(0, 1fr))",
  alignItems: "start",
  px: { xs: 1.5, sm: 2 },
  gap: { xs: 1, sm: 1.5 },
  [wide]: {
    gridTemplateColumns:
      "minmax(0, 1.45fr) minmax(0, 1.15fr) minmax(0, 1.15fr) repeat(2, minmax(0, .85fr)) minmax(0, .95fr)",
    alignItems: "center",
  },
};
const mobileLabel = {
  ...muted,
  fontSize: ".75rem",
  fontWeight: 700,
  [wide]: {
    position: "absolute",
    width: "1px",
    height: "1px",
    overflow: "hidden",
    clipPath: "inset(50%)",
  },
};

export default function BookingHistory() {
  const { t } = useLanguage();
  const [rows, setRows] = useState<Booking[]>([]);
  const [error, setError] = useState("");
  const [reason, setReason] = useState("");
  const [cancelTarget, setCancelTarget] = useState<Booking | null>(null);
  const [cancelError, setCancelError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [query, setQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [loaded, setLoaded] = useState(false);
  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const response = await apiFetch("/fleet/booking-history");
      const data = await response.json();
      if (!response.ok)
        throw new Error(data.error || "Could not load booking history.");
      setRows(data);
      setLoaded(true);
    } catch (cause) {
      setError(
        cause instanceof Error
          ? cause.message
          : "Could not load booking history.",
      );
    } finally {
      setLoading(false);
    }
  }, []);
  useEffect(() => {
    void load();
  }, [load]);
  async function cancel(id: string) {
    if (busy || !reason.trim()) return;
    setBusy(true);
    setCancelError("");
    setNotice("");
    try {
      const response = await apiFetch(`/fleet/booking-history/${id}/cancel`, {
        method: "POST",
        body: JSON.stringify({ reason: reason.trim() }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || "Cancellation failed.");
      setRows((current) =>
        current.map((row) =>
          row.id === id ? { ...row, status: "CANCELLED" } : row,
        ),
      );
      setCancelTarget(null);
      setNotice("Booking cancelled. The order is open again.");
      await load();
    } catch (cause) {
      setCancelError(
        cause instanceof Error ? cause.message : "Cancellation failed.",
      );
    } finally {
      setBusy(false);
    }
  }
  const search = query.trim().toLowerCase();
  const filtered = rows.filter((row) => {
    const matchesStatus = !statusFilter || row.status === statusFilter;
    const text = [
      row.order,
      row.customer,
      row.truck,
      row.trip,
      row.status,
      bookingStatus(row.status).label,
    ].join(" ");
    return matchesStatus && text.toLowerCase().includes(search);
  });
  const page = useListPagination(
    filtered,
    `${search}:${statusFilter}`,
    "Booking history pages",
  );

  const counts = rows.reduce<Record<string, number>>((totals, row) => {
    totals[row.status] = (totals[row.status] ?? 0) + 1;
    return totals;
  }, {});
  const hasFilters = Boolean(search || statusFilter);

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
        containerName: "booking-history",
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
            href="/fleet/return-loads"
            size="small"
            startIcon={<ArrowLeft size={15} aria-hidden />}
            sx={{
              color: "#D7E9DC",
              px: 0,
              mb: 0.5,
              "&:hover": { color: "#FFFFFF", bgcolor: "transparent" },
            }}
          >
            {t("Return loads")}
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
            {t("Booking History")}
          </Typography>
          <Typography sx={{ mt: 0.5, fontSize: ".875rem", color: "#D7E9DC" }}>
            {t("Review return-load offers, agreed rates, and assigned trips.")}
          </Typography>
        </Box>
        <Button
          startIcon={<RefreshCw size={16} aria-hidden />}
          variant="outlined"
          onClick={() => void load()}
          disabled={loading || busy}
          sx={{
            color: "#FFFFFF",
            borderColor: "#86A592",
            "&:hover": { bgcolor: "#FFFFFF18" },
            "&.Mui-disabled": { color: "#CADAD0", borderColor: "#6E927C" },
          }}
        >
          {loading && loaded ? t("Refreshing…") : t("Refresh")}
        </Button>
      </Box>

      <Box
        role="group"
        aria-label={t("Filter bookings by status")}
        sx={{
          display: "grid",
          gridTemplateColumns: "repeat(2, minmax(0, 1fr))",
          gap: { xs: 1, sm: 1.5 },
          "@container booking-history (min-width: 790px)": {
            gridTemplateColumns: "repeat(5, minmax(0, 1fr))",
          },
        }}
      >
        {metrics.map(({ value, label, icon: Icon, color, bgcolor }) => (
          <ButtonBase
            key={value}
            type="button"
            disabled={!loaded}
            aria-pressed={statusFilter === value}
            onClick={() => setStatusFilter(value)}
            sx={{
              ...panel,
              minHeight: 62,
              justifyContent: "flex-start",
              gap: 1,
              p: { xs: 1, sm: 1.5 },
              textAlign: "left",
              ...(!value && {
                gridColumn: "1 / -1",
                "@container booking-history (min-width: 790px)": {
                  gridColumn: "auto",
                },
              }),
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
                  ? number.format(value ? (counts[value] ?? 0) : rows.length)
                  : "—"}
              </Typography>
            </Box>
          </ButtonBase>
        ))}
      </Box>

      {error && (
        <Alert severity={loaded ? "warning" : "error"}>
          <ProviderMessage message={error} />
          {loaded ? t(" Showing the previously loaded bookings.") : ""}
        </Alert>
      )}
      {notice && (
        <Alert severity="success" onClose={() => setNotice("")}>
          <ProviderMessage message={notice} />
        </Alert>
      )}

      <Box
        component="section"
        aria-labelledby="booking-register"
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
              id="booking-register"
              component="h2"
              sx={{ fontSize: "1.0625rem", fontWeight: 750 }}
            >
              {t("Return-load bookings")}
            </Typography>
            {loaded && (
              <Typography aria-live="polite" sx={muted}>
                {hasFilters
                  ? t("{value1} of {value2} bookings", {
                      value1: String(number.format(filtered.length)),
                      value2: String(number.format(rows.length)),
                    })
                  : `${number.format(rows.length)} ${rows.length === 1 ? "booking" : "bookings"}`}
              </Typography>
            )}
          </Box>
          <Box
            sx={{
              display: "flex",
              justifyContent: "flex-end",
              alignItems: "center",
              flexWrap: "wrap",
              gap: 1,
              flex: "1 1 290px",
            }}
          >
            <TextField
              size="small"
              placeholder={t("Order, customer, truck, or trip")}
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              slotProps={{
                htmlInput: { "aria-label": "Search bookings" },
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
                  setQuery("");
                  setStatusFilter("");
                }}
              >
                {t("Clear filters")}
              </Button>
            )}
          </Box>
        </Box>

        {loading && !loaded ? (
          <ContentSkeleton
            variant="table"
            rows={5}
            label={t("Loading booking history")}
          />
        ) : page.rows.length > 0 ? (
          <>
            <Box
              aria-hidden
              sx={{
                ...registerRow,
                display: "none",
                [wide]: { ...registerRow[wide], display: "grid" },
                py: 0.9,
                bgcolor: "#F4F7F1",
                borderTop: "1px solid",
                borderColor: "divider",
                color: "#53685C",
                fontSize: ".8125rem",
                fontWeight: 700,
              }}
            >
              {[
                "Customer and order",
                "Status",
                "Trip and truck",
                "Offered rate",
                "Accepted rate",
                "Last updated",
              ].map((label) => (
                <Box key={label}>{label}</Box>
              ))}
            </Box>
            {page.rows.map((row) => (
              <BookingRow
                key={row.id}
                row={row}
                busy={loading || busy}
                onCancel={() => {
                  setReason("");
                  setCancelError("");
                  setCancelTarget(row);
                }}
              />
            ))}
            {filtered.length > 10 && page.controls}
          </>
        ) : (
          <Box sx={{ borderTop: "1px solid", borderColor: "divider" }}>
            {!loaded ? (
              <EmptyState
                kind="error"
                title={t("Could not load booking history")}
                actionLabel={t("Retry")}
                onAction={() => void load()}
              />
            ) : hasFilters ? (
              <EmptyState
                kind="search"
                title={t("No matching bookings")}
                description={t("Try a different search or booking status.")}
              />
            ) : (
              <EmptyState
                title={t("No return-load offers yet")}
                description={t(
                  "Offers and assigned trips appear here as you work on return loads.",
                )}
              />
            )}
          </Box>
        )}
      </Box>

      <Dialog
        open={Boolean(cancelTarget)}
        onClose={() => {
          if (!busy) setCancelTarget(null);
        }}
        fullWidth
        maxWidth="sm"
        aria-labelledby="cancel-booking-title"
      >
        <DialogTitle
          id="cancel-booking-title"
          sx={{
            display: "flex",
            alignItems: "center",
            gap: 1.25,
            bgcolor: "#FDF3F0",
            color: "#932F36",
            fontWeight: 750,
          }}
        >
          <Box
            component="span"
            sx={{ ...iconTile, bgcolor: "#F9E7E6", color: "#932F36" }}
          >
            <XCircle size={18} aria-hidden />
          </Box>
          {t(" Cancel booking?")}
        </DialogTitle>
        <DialogContent dividers>
          {cancelTarget && (
            <>
              <Typography sx={{ fontSize: ".9375rem", fontWeight: 750 }}>
                {cancelTarget.customer} · {cancelTarget.order}
              </Typography>
              <Typography sx={{ ...muted, mt: 0.5, mb: 1.5 }}>
                {t(
                  "Cancelling reopens the order. Only unstarted trips without financial records are eligible.",
                )}
              </Typography>
            </>
          )}
          {cancelError && (
            <Alert severity="error" sx={{ mb: 1.5 }}>
              <ProviderMessage message={cancelError} />
            </Alert>
          )}
          <TextField
            fullWidth
            multiline
            minRows={2}
            label={t("Cancellation reason")}
            value={reason}
            onChange={(event) => setReason(event.target.value)}
            slotProps={{ htmlInput: { maxLength: 500 } }}
          />
        </DialogContent>
        <DialogActions sx={{ px: 3, py: 1.5 }}>
          <Button disabled={busy} onClick={() => setCancelTarget(null)}>
            {t("Keep booking")}
          </Button>
          <Button
            color="error"
            variant="contained"
            disableElevation
            disabled={busy || !reason.trim() || !cancelTarget}
            onClick={() => {
              if (cancelTarget) void cancel(cancelTarget.id);
            }}
          >
            {busy ? t("Cancelling…") : t("Cancel booking")}
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
}

function BookingRow({
  row,
  busy,
  onCancel,
}: {
  row: Booking;
  busy: boolean;
  onCancel: () => void;
}) {
  const { t } = useLanguage();
  const status = bookingStatus(row.status);
  const booked = row.status === "BOOKED";
  return (
    <Box
      component="article"
      sx={{
        borderTop: "1px solid",
        borderColor: "divider",
        overflowWrap: "anywhere",
      }}
    >
      <Box
        sx={{
          ...registerRow,
          py: 1.25,
          [wide]: { ...registerRow[wide], py: 1.1 },
        }}
      >
        <Box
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
            <Truck size={17} aria-hidden />
          </Box>
          <Box>
            <Typography
              component="h3"
              sx={{ fontSize: ".9375rem", fontWeight: 750 }}
            >
              {row.customer}
            </Typography>
            <Typography sx={muted}>
              {t("Order ")}
              {row.order}
            </Typography>
          </Box>
        </Box>
        <Box>
          <Typography sx={mobileLabel}>{t("Status")}</Typography>
          <Chip
            size="small"
            label={status.label}
            sx={{
              bgcolor: status.bgcolor,
              color: status.color,
              fontWeight: 700,
              maxWidth: "100%",
              height: "auto",
              minHeight: 24,
              "& .MuiChip-label": { whiteSpace: "normal", py: 0.35 },
            }}
          />
        </Box>
        <Box sx={{ minWidth: 0 }}>
          <Typography sx={mobileLabel}>{t("Trip and truck")}</Typography>
          <Typography sx={{ fontSize: ".875rem", fontWeight: 750 }}>
            {row.trip
              ? row.status === "CANCELLED"
                ? t("{value1} · Cancelled trip", { value1: String(row.trip) })
                : row.trip
              : t("No trip assigned")}
          </Typography>
          {row.truck && (
            <Typography sx={muted}>
              {row.trip ? t("Truck") : t("Suggested truck")} · {row.truck}
            </Typography>
          )}
        </Box>
        <BookingValue
          label={t("Offered rate")}
          value={money(row.proposed_amount)}
        />
        <BookingValue
          label={t("Accepted rate")}
          value={money(row.accepted_amount)}
          bold={booked}
        />
        <Box>
          <Typography sx={mobileLabel}>{t("Last updated")}</Typography>
          {row.updated_at ? (
            <Typography component="time" dateTime={row.updated_at} sx={muted}>
              {timestamp.format(new Date(row.updated_at))}
            </Typography>
          ) : (
            <Typography sx={muted}>—</Typography>
          )}
        </Box>
      </Box>
      {(row.notes || booked) && (
        <Box
          component="details"
          sx={{ "&[open] summary svg": { transform: "rotate(180deg)" } }}
        >
          <Box
            component="summary"
            aria-label={t("Booking details for {value1}", {
              value1: String(row.order),
            })}
            sx={{
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
              gap: 1,
              listStyle: "none",
              cursor: "pointer",
              px: { xs: 1.5, sm: 2 },
              py: 0.75,
              color: "#214735",
              fontSize: ".8125rem",
              fontWeight: 700,
              "&::-webkit-details-marker": { display: "none" },
              "&:hover": { bgcolor: "#F4F7F1" },
              "&:focus-visible": {
                outline: "2px solid #16734A",
                outlineOffset: -2,
              },
            }}
          >
            {t("Booking details ")}
            <ChevronDown size={16} aria-hidden />
          </Box>
          <Box
            sx={{
              display: "flex",
              alignItems: "center",
              flexWrap: "wrap",
              gap: 1,
              borderTop: "1px solid",
              borderColor: "divider",
              bgcolor: "#F6F8F3",
              px: { xs: 1.5, sm: 2 },
              py: 1,
            }}
          >
            {row.notes && (
              <Typography
                sx={{ ...muted, flex: "1 1 200px", whiteSpace: "pre-line" }}
              >
                {row.notes}
              </Typography>
            )}
            {booked && (
              <Button
                size="small"
                color="error"
                variant="outlined"
                disabled={busy}
                aria-haspopup="dialog"
                onClick={onCancel}
                sx={{ ml: { sm: "auto" } }}
              >
                {t("Cancel unstarted booking")}
              </Button>
            )}
          </Box>
        </Box>
      )}
    </Box>
  );
}

function BookingValue({
  label,
  value,
  bold,
}: {
  label: string;
  value: string;
  bold?: boolean;
}) {
  return (
    <Box sx={{ minWidth: 0 }}>
      <Typography sx={mobileLabel}>{label}</Typography>
      <Typography
        sx={{
          fontSize: ".875rem",
          fontWeight: bold ? 750 : 650,
          fontVariantNumeric: "tabular-nums",
        }}
      >
        {value}
      </Typography>
    </Box>
  );
}
