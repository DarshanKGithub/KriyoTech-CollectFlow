"use client";
import { ProviderMessage } from "@/components/provider-message";
import { useLanguage, translateLabel } from "@/components/language-provider";

import { useCallback, useEffect, useState } from "react";
import {
  Alert,
  Box,
  Button,
  ButtonBase,
  Checkbox,
  Chip,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  FormControlLabel,
  InputAdornment,
  TextField,
  Typography,
} from "@mui/material";
import {
  BellRing,
  CheckCircle2,
  ChevronDown,
  Clock3,
  Mail,
  Map,
  MessageCircle,
  RefreshCw,
  Search,
  TriangleAlert,
} from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useListPagination } from "@/components/list-pagination";
import { ContentSkeleton } from "@/components/content-skeleton";
import { EmptyState } from "@/components/empty-state";

type Notice = {
  id: string;
  channel: string;
  status: string;
  event: string;
  attempts: number;
  last_error: string;
  provider_reference: string;
  trip_number?: string;
  order_number?: string;
  updated_at?: string;
};
type NotificationState = {
  email_configured: boolean;
  whatsapp_configured: boolean;
  google_routes_configured: boolean;
  notice: string;
  notices: Notice[];
};
const outcomes = [
  {
    label: "Sent",
    statuses: ["SENT", "DELIVERED", "READ"],
    bgcolor: "#E2F0E5",
    color: "#174C35",
    icon: CheckCircle2,
  },
  {
    label: "Failed",
    statuses: ["FAILED"],
    bgcolor: "#F9E7E6",
    color: "#932F36",
    icon: TriangleAlert,
  },
  {
    label: "Provider accepted",
    statuses: ["ACCEPTED"],
    bgcolor: "#E9F0F4",
    color: "#31586A",
    icon: Mail,
  },
  {
    label: "Other",
    statuses: ["PENDING", "PROCESSING", "UNKNOWN", "CANCELLED"],
    bgcolor: "#EEF0ED",
    color: "#48564D",
    icon: Clock3,
  },
] as const;
const outcomeFor = (status: string) =>
  outcomes.find((outcome) =>
    outcome.statuses.some((value) => value === status),
  ) ?? outcomes[3];
const labels: Record<string, string> = {
  SENT: "Sent",
  DELIVERED: "Delivered",
  READ: "Read",
  FAILED: "Failed",
  ACCEPTED: "Provider accepted",
  PENDING: "Queued",
  PROCESSING: "Sending",
  UNKNOWN: "Needs verification",
  CANCELLED: "Cancelled",
};
const labelText = (value: string) =>
  value
    .replaceAll("_", " ")
    .toLowerCase()
    .replace(/^./, (first) => first.toUpperCase());
const eventLabel = (event: string) =>
  event.startsWith("delay:")
    ? "Possible delivery delay"
    : labelText(event.replace(/^status:/, ""));
const channelLabel = (channel: string) =>
  channel === "WHATSAPP" ? "WhatsApp" : labelText(channel);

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
const wide = "@container customer-notifications (min-width: 1040px)";
const registerRow = {
  display: "grid",
  gridTemplateColumns: "repeat(2, minmax(0, 1fr))",
  alignItems: "start",
  px: { xs: 1.5, sm: 2 },
  gap: { xs: 1, sm: 1.5 },
  [wide]: {
    gridTemplateColumns:
      "minmax(0, 1.55fr) minmax(80px, .65fr) minmax(135px, .95fr) 74px minmax(130px, .9fr) 125px",
    alignItems: "center",
  },
};
const mobileLabel = {
  ...muted,
  fontSize: ".75rem",
  fontWeight: 700,
  [wide]: { display: "none" },
};

export default function CustomerNotifications() {
  const { t } = useLanguage();
  const [data, setData] = useState<NotificationState | null>(null);
  const [error, setError] = useState("");
  const [noticeMessage, setNoticeMessage] = useState("");
  const [retryError, setRetryError] = useState("");
  const [target, setTarget] = useState<Notice | null>(null);
  const [filter, setFilter] = useState("");
  const [search, setSearch] = useState("");
  const [reason, setReason] = useState("");
  const [checked, setChecked] = useState(false);
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const response = await apiFetch("/fleet/customer-notifications");
      const result = await response.json();
      if (!response.ok)
        throw new Error(result.error || "Could not load notification status.");
      setData(result);
    } catch (cause) {
      setError(
        cause instanceof Error
          ? cause.message
          : "Could not load notification status.",
      );
    } finally {
      setLoading(false);
    }
  }, []);
  useEffect(() => {
    void load();
  }, [load]);
  async function retry(id: string) {
    if (busy || !checked || !reason.trim()) return;
    setBusy(true);
    setRetryError("");
    setNoticeMessage("");
    try {
      const response = await apiFetch("/fleet/customer-notifications", {
        method: "POST",
        body: JSON.stringify({
          notice_id: id,
          reason: reason.trim(),
          provider_checked: checked,
        }),
      });
      const result = await response.json();
      if (!response.ok)
        throw new Error(result.error || "Retry was not authorized.");
      setData(
        (current) =>
          current && {
            ...current,
            notices: current.notices.map((notice) =>
              notice.id === id ? { ...notice, status: result.status } : notice,
            ),
          },
      );
      setTarget(null);
      setNoticeMessage("Another delivery attempt has been queued.");
      await load();
    } catch (cause) {
      setRetryError(cause instanceof Error ? cause.message : "Retry failed.");
    } finally {
      setBusy(false);
    }
  }

  const notices = data?.notices ?? [];
  const query = search.trim().toLowerCase();
  const filtered = notices.filter(
    (notice) =>
      (!filter || outcomeFor(notice.status).label === filter) &&
      [
        eventLabel(notice.event),
        channelLabel(notice.channel),
        notice.order_number,
        notice.trip_number,
        notice.provider_reference,
      ]
        .join(" ")
        .toLowerCase()
        .includes(query),
  );
  const page = useListPagination(
    filtered,
    `${filter}:${query}`,
    "Shipment updates",
  );
  const services = [
    { label: "Email", configured: data?.email_configured, icon: Mail },
    {
      label: "WhatsApp",
      configured: data?.whatsapp_configured,
      icon: MessageCircle,
    },
    {
      label: "Google Maps Routes",
      configured: data?.google_routes_configured,
      icon: Map,
    },
  ];

  const hasFilters = Boolean(filter || query);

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
        containerName: "customer-notifications",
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
            {t("Customer Notifications")}
          </Typography>
          <Typography sx={{ mt: 0.5, fontSize: ".875rem", color: "#D7E9DC" }}>
            {t(
              "Track email and WhatsApp shipment updates and review delivery attempts.",
            )}
          </Typography>
        </Box>
        <Button
          variant="outlined"
          startIcon={<RefreshCw size={16} aria-hidden />}
          onClick={() => void load()}
          disabled={loading || busy}
          sx={{
            color: "#FFFFFF",
            borderColor: "#86A592",
            "&:hover": { bgcolor: "#FFFFFF18" },
            "&.Mui-disabled": { color: "#CADAD0", borderColor: "#6E927C" },
          }}
        >
          {loading && data ? t("Refreshing…") : t("Refresh")}
        </Button>
      </Box>

      <Box
        role="group"
        aria-label={t("Filter shipment updates by outcome")}
        sx={{
          display: "grid",
          gridTemplateColumns: "repeat(2, minmax(0, 1fr))",
          gap: { xs: 1, sm: 1.5 },
          "@container customer-notifications (min-width: 650px)": {
            gridTemplateColumns: "repeat(4, minmax(0, 1fr))",
          },
        }}
      >
        {outcomes.map(({ label, bgcolor, color, icon: Icon }) => (
          <ButtonBase
            key={label}
            type="button"
            disabled={!data}
            aria-pressed={filter === label}
            onClick={() => setFilter(filter === label ? "" : label)}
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
                {data
                  ? number.format(
                      notices.filter(
                        (notice) => outcomeFor(notice.status).label === label,
                      ).length,
                    )
                  : "—"}
              </Typography>
            </Box>
          </ButtonBase>
        ))}
      </Box>

      {error && (
        <Alert severity={data ? "warning" : "error"}>
          <ProviderMessage message={error} />
          {data ? t(" Showing the last loaded updates.") : ""}
        </Alert>
      )}
      {noticeMessage && (
        <Alert severity="success" onClose={() => setNoticeMessage("")}>
          <ProviderMessage message={noticeMessage} />
        </Alert>
      )}

      <Box
        component="section"
        aria-labelledby="shipment-update-register"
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
              id="shipment-update-register"
              component="h2"
              sx={{ fontSize: "1.0625rem", fontWeight: 750 }}
            >
              {t("Shipment updates")}
            </Typography>
            {data && (
              <Typography aria-live="polite" sx={muted}>
                {hasFilters
                  ? t("{value1} of {value2} recent updates", {
                      value1: String(number.format(filtered.length)),
                      value2: String(number.format(notices.length)),
                    })
                  : t("{value1} recent {value2}", {
                      value1: String(number.format(notices.length)),
                      value2: String(
                        notices.length === 1 ? "update" : "updates",
                      ),
                    })}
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
              placeholder={t("Order, trip, event, or channel")}
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              slotProps={{
                htmlInput: { "aria-label": "Search updates" },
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
                  setFilter("");
                  setSearch("");
                }}
              >
                {t("Clear filters")}
              </Button>
            )}
          </Box>
        </Box>

        {loading && !data ? (
          <ContentSkeleton
            variant="table"
            rows={5}
            label={t("Loading shipment updates")}
          />
        ) : page.rows.length ? (
          <>
            <Box
              role="table"
              aria-labelledby="shipment-update-register"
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
                    "Event and shipment",
                    "Channel",
                    "Outcome",
                    "Attempts",
                    "Last updated",
                    "Actions",
                  ].map((label) => (
                    <Box role="columnheader" key={label}>
                      {label}
                    </Box>
                  ))}
                </Box>
              </Box>
              {page.rows.map((notice) => (
                <NoticeRow
                  key={notice.id}
                  notice={notice}
                  busy={busy || loading}
                  onRetry={() => {
                    setReason("");
                    setChecked(false);
                    setRetryError("");
                    setTarget(notice);
                  }}
                />
              ))}
            </Box>
            {filtered.length > 10 && page.controls}
          </>
        ) : (
          <Box sx={{ borderTop: "1px solid", borderColor: "divider" }}>
            {!data ? (
              <EmptyState
                kind="error"
                title={t("Could not load shipment updates")}
                actionLabel={t("Retry")}
                onAction={() => void load()}
              />
            ) : hasFilters ? (
              <EmptyState
                kind="search"
                title={t("No matching updates")}
                description={t("Try a different search or delivery outcome.")}
              />
            ) : (
              <EmptyState
                title={t("No shipment updates yet")}
                description={t(
                  "Email and WhatsApp updates appear here once they’re queued for a shipment.",
                )}
              />
            )}
          </Box>
        )}
      </Box>

      <Box
        component="details"
        sx={{
          ...panel,
          overflow: "hidden",
          "&[open] summary .provider-chevron": { transform: "rotate(180deg)" },
        }}
      >
        <Box
          component="summary"
          sx={{
            display: "flex",
            flexWrap: "wrap",
            alignItems: "center",
            justifyContent: "space-between",
            gap: 1,
            listStyle: "none",
            px: { xs: 1.5, sm: 2 },
            py: 1.25,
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
              <BellRing size={17} aria-hidden />
            </Box>
            <Typography
              component="span"
              sx={{ fontSize: ".9375rem", fontWeight: 750 }}
            >
              {t("Provider setup and delivery status")}
            </Typography>
          </Box>
          <ChevronDown className="provider-chevron" size={17} aria-hidden />
        </Box>
        <Box
          sx={{
            p: { xs: 1.5, sm: 2 },
            borderTop: "1px solid",
            borderColor: "divider",
          }}
        >
          <Typography sx={{ ...muted, mb: 1.25 }}>
            {translateLabel(data?.notice, t) ||
              t(
                "Provider acceptance confirms submission. Delivery confirmation appears when the provider reports it.",
              )}
          </Typography>
          <Box
            sx={{
              display: "grid",
              gridTemplateColumns:
                "repeat(auto-fit, minmax(min(100%, 15rem), 1fr))",
              gap: 1,
            }}
          >
            {services.map(({ label, configured, icon: Icon }) => (
              <Box
                key={label}
                sx={{
                  minWidth: 0,
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "space-between",
                  flexWrap: "wrap",
                  gap: 0.75,
                  p: 1,
                  borderRadius: 1.75,
                  bgcolor: "#F6F8F3",
                  border: "1px solid",
                  borderColor: "divider",
                }}
              >
                <Box sx={{ display: "flex", alignItems: "center", gap: 0.75 }}>
                  <Icon size={17} color="#214735" aria-hidden />
                  <Typography sx={{ fontSize: ".875rem", fontWeight: 700 }}>
                    {label}
                  </Typography>
                </Box>
                <Chip
                  size="small"
                  label={
                    configured === undefined
                      ? t("Status unavailable")
                      : configured
                        ? t("Configured")
                        : t("Needs setup")
                  }
                  sx={{
                    bgcolor: configured
                      ? "#E2F0E5"
                      : configured === false
                        ? "#F8ECD9"
                        : "#EEF0ED",
                    color: configured
                      ? "#174C35"
                      : configured === false
                        ? "#794310"
                        : "#48564D",
                    fontWeight: 700,
                  }}
                />
              </Box>
            ))}
          </Box>
        </Box>
      </Box>

      <Dialog
        open={Boolean(target)}
        onClose={() => {
          if (!busy) setTarget(null);
        }}
        fullWidth
        maxWidth="sm"
        aria-labelledby="notification-retry-title"
      >
        <DialogTitle
          id="notification-retry-title"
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
            <RefreshCw size={18} aria-hidden />
          </Box>
          {t(" Review delivery retry")}
        </DialogTitle>
        <DialogContent dividers>
          <Box sx={{ display: "grid", gap: 1.5 }}>
            {retryError && (
              <Alert severity="error">
                <ProviderMessage message={retryError} />
              </Alert>
            )}
            {target && (
              <Box
                sx={{
                  bgcolor: "#F6F8F3",
                  borderRadius: 1.75,
                  p: 1.25,
                  overflowWrap: "anywhere",
                }}
              >
                <Typography sx={{ fontSize: ".9375rem", fontWeight: 750 }}>
                  {eventLabel(target.event)} · {channelLabel(target.channel)}
                </Typography>
                <Typography sx={muted}>
                  {[
                    target.order_number && `Order ${target.order_number}`,
                    target.trip_number && `Trip ${target.trip_number}`,
                  ]
                    .filter(Boolean)
                    .join(" · ")}
                </Typography>
                {target.last_error && (
                  <Typography sx={{ ...muted, mt: 0.5 }}>
                    <ProviderMessage message={target.last_error} />
                  </Typography>
                )}
                {target.provider_reference && (
                  <Typography sx={muted}>
                    {t("Provider reference · ")}
                    {target.provider_reference}
                  </Typography>
                )}
              </Box>
            )}
            <TextField
              size="small"
              multiline
              minRows={2}
              label={t("Reason for retry")}
              value={reason}
              onChange={(event) => setReason(event.target.value)}
              slotProps={{ htmlInput: { maxLength: 500 } }}
            />
            <FormControlLabel
              control={
                <Checkbox
                  size="small"
                  checked={checked}
                  onChange={(event) => setChecked(event.target.checked)}
                />
              }
              label={t(
                "I checked the provider logs and confirmed this message was not sent.",
              )}
              sx={{
                m: 0,
                "& .MuiFormControlLabel-label": {
                  fontSize: ".8125rem",
                  fontWeight: 650,
                },
              }}
            />
          </Box>
        </DialogContent>
        <DialogActions sx={{ px: 3, py: 1.5 }}>
          <Button disabled={busy} onClick={() => setTarget(null)}>
            {t("Cancel")}
          </Button>
          <Button
            variant="contained"
            disableElevation
            disabled={busy || !target || !checked || !reason.trim()}
            onClick={() => {
              if (target) void retry(target.id);
            }}
          >
            {busy ? t("Queuing…") : t("Queue retry")}
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
}

function NoticeRow({
  notice,
  busy,
  onRetry,
}: {
  notice: Notice;
  busy: boolean;
  onRetry: () => void;
}) {
  const { t } = useLanguage();
  const canRetry = notice.status === "FAILED" || notice.status === "UNKNOWN";
  const tone =
    notice.status === "UNKNOWN"
      ? { bgcolor: "#F8ECD9", color: "#794310" }
      : outcomeFor(notice.status);
  const Icon = notice.channel === "WHATSAPP" ? MessageCircle : Mail;
  const shipment = [
    notice.order_number && `Order ${notice.order_number}`,
    notice.trip_number && `Trip ${notice.trip_number}`,
  ]
    .filter(Boolean)
    .join(" · ");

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
            <Icon size={17} aria-hidden />
          </Box>
          <Box>
            <Typography sx={{ fontSize: ".9375rem", fontWeight: 750 }}>
              {eventLabel(notice.event)}
            </Typography>
            {shipment && <Typography sx={muted}>{shipment}</Typography>}
          </Box>
        </Box>
        <Box role="cell">
          <Typography aria-hidden sx={mobileLabel}>
            {t("Channel")}
          </Typography>
          <Typography sx={{ fontSize: ".875rem", fontWeight: 650 }}>
            {channelLabel(notice.channel)}
          </Typography>
        </Box>
        <Box role="cell">
          <Typography aria-hidden sx={{ ...mobileLabel, mb: 0.25 }}>
            {t("Outcome")}
          </Typography>
          <Chip
            size="small"
            label={labels[notice.status] || labelText(notice.status)}
            sx={{
              bgcolor: tone.bgcolor,
              color: tone.color,
              fontWeight: 700,
              maxWidth: "100%",
              height: "auto",
              minHeight: 24,
              "& .MuiChip-label": { whiteSpace: "normal", py: 0.35 },
            }}
          />
        </Box>
        <Box role="cell">
          <Typography aria-hidden sx={mobileLabel}>
            {t("Attempts")}
          </Typography>
          <Typography
            sx={{
              fontSize: ".875rem",
              fontWeight: 650,
              fontVariantNumeric: "tabular-nums",
            }}
          >
            {number.format(notice.attempts)}
          </Typography>
        </Box>
        <Box role="cell">
          <Typography aria-hidden sx={mobileLabel}>
            {t("Last updated")}
          </Typography>
          {notice.updated_at ? (
            <Typography
              component="time"
              dateTime={notice.updated_at}
              sx={muted}
            >
              {timestamp.format(new Date(notice.updated_at))}
            </Typography>
          ) : (
            <Typography sx={muted}>—</Typography>
          )}
        </Box>
        <Box
          role="cell"
          sx={{ gridColumn: "1 / -1", [wide]: { gridColumn: "auto" } }}
        >
          {canRetry && (
            <Button
              variant="outlined"
              size="small"
              disabled={busy}
              aria-haspopup="dialog"
              onClick={onRetry}
            >
              {t("Review retry")}
            </Button>
          )}
        </Box>
      </Box>
      {(notice.last_error || notice.provider_reference) && (
        <Box role="row" sx={{ px: { xs: 1.5, sm: 2 }, pb: 1 }}>
          <Box
            role="cell"
            aria-colspan={6}
            sx={{
              display: "flex",
              flexWrap: "wrap",
              alignItems: "start",
              gap: 0.75,
              px: 1,
              py: 0.6,
              borderRadius: 1.5,
              bgcolor: canRetry && notice.last_error ? "#FDF5E8" : "#F6F8F3",
            }}
          >
            {notice.last_error && (
              <Typography
                sx={{
                  ...muted,
                  color: canRetry ? "#794310" : muted.color,
                  flex: "1 1 220px",
                }}
              >
                {!canRetry && t("Last attempt · {value1}", { value1: "" })}
                <ProviderMessage message={notice.last_error} />
              </Typography>
            )}
            {notice.provider_reference && (
              <Typography sx={muted}>
                {t("Provider reference · ")}
                {notice.provider_reference}
              </Typography>
            )}
          </Box>
        </Box>
      )}
    </Box>
  );
}
