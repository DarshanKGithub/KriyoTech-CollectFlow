"use client";
import { ProviderMessage } from "@/components/provider-message";
import { useLanguage } from "@/components/language-provider";

import {
  Alert,
  Box,
  Button,
  ButtonBase,
  InputAdornment,
  TextField,
  Typography,
} from "@mui/material";
import NextLink from "next/link";
import {
  ArrowRight,
  CheckCircle2,
  CircleAlert,
  ClipboardCheck,
  ClipboardList,
  Clock3,
  Flag,
  MapPin,
  Plus,
  RefreshCw,
  Route,
  Search,
  Truck,
  UserRound,
  Wallet,
} from "lucide-react";
import { useContext, useState, type ReactNode } from "react";
import { CollectionExplorer } from "@/components/collection-explorer";
import { ContentSkeleton } from "@/components/content-skeleton";
import { UiSelect } from "@/components/product-ui";
import { WorkflowFeedback } from "@/components/workflow-feedback";
import { WorkspaceAccessContext } from "@/components/workspace-access-context";
import { formatMoney } from "@/lib/finance";
import { canShowNavigation } from "@/lib/navigation-access";

export const tripStatusLabel: Record<string, string> = {
  DRAFT: "Not started",
  IN_PROGRESS: "On the road",
  COMPLETED: "Delivery finished",
  SUBMITTED: "Waiting for manager",
  APPROVED: "Finished",
  REJECTED: "Needs changes",
};
const statusTones: Record<string, { bg: string; color: string }> = {
  DRAFT: { bg: "#EDF0EB", color: "#53685C" },
  IN_PROGRESS: { bg: "#E2F0E5", color: "#174C35" },
  COMPLETED: { bg: "#F8ECD9", color: "#794310" },
  SUBMITTED: { bg: "#ECEAF6", color: "#52407F" },
  APPROVED: { bg: "#E8F1E8", color: "#234A37" },
  REJECTED: { bg: "#F7E6DF", color: "#8A372C" },
};
const panel = {
  minWidth: 0,
  bgcolor: "#FFFFFF",
  border: "1px solid",
  borderColor: "divider",
  borderRadius: 2,
  boxShadow: "0 2px 6px #20372B08",
};
const iconTile = {
  display: "grid",
  placeItems: "center",
  width: 34,
  height: 34,
  flexShrink: 0,
  borderRadius: 1,
  bgcolor: "#E8F1E8",
  color: "#234A37",
};
const number = new Intl.NumberFormat("en-IN");
const needsAttention = ["COMPLETED", "REJECTED"];

type WorkspaceProps = {
  statuses: string[];
  rows: Record<string, unknown>[];
  query: string;
  status: string;
  filtered: boolean;
  loading: boolean;
  busy: boolean;
  message: string;
  etaDifference: number | null;
  etaSamples: number;
  onQuery: (value: string) => void;
  onStatus: (value: string) => void;
  onClear: () => void;
  onRefresh: () => Promise<void>;
  onOpen: (id: string) => void;
  children: ReactNode;
};

export function TripRegisterWorkspace({
  statuses,
  rows,
  query,
  status,
  filtered,
  loading,
  busy,
  message,
  etaDifference,
  etaSamples,
  onQuery,
  onStatus,
  onClear,
  onRefresh,
  onOpen,
  children,
}: WorkspaceProps) {
  const { t } = useLanguage();
  const access = useContext(WorkspaceAccessContext);
  const canCreate = canShowNavigation("/fleet/create-trip", access);
  const [refreshing, setRefreshing] = useState(false);
  const [refreshError, setRefreshError] = useState("");
  const unavailable =
    statuses.length === 0 && message.startsWith("Could not load");
  const counts = new Map<string, number>();
  for (const state of statuses) counts.set(state, (counts.get(state) ?? 0) + 1);
  const metrics = [
    {
      label: "All trips",
      value: statuses.length,
      filter: "",
      icon: ClipboardList,
    },
    {
      label: "To start",
      value: counts.get("DRAFT") ?? 0,
      filter: "DRAFT",
      icon: Truck,
    },
    {
      label: "On the road",
      value: counts.get("IN_PROGRESS") ?? 0,
      filter: "IN_PROGRESS",
      icon: Route,
    },
    {
      label: "Needs attention",
      value: needsAttention.reduce(
        (sum, state) => sum + (counts.get(state) ?? 0),
        0,
      ),
      filter: "NEEDS_ACTION",
      icon: CircleAlert,
      alert: true,
    },
    {
      label: "With manager",
      value: counts.get("SUBMITTED") ?? 0,
      filter: "SUBMITTED",
      icon: ClipboardCheck,
    },
    {
      label: "Finished",
      value: counts.get("APPROVED") ?? 0,
      filter: "APPROVED",
      icon: CheckCircle2,
    },
  ];

  async function reload() {
    setRefreshing(true);
    setRefreshError("");
    try {
      await onRefresh();
    } catch {
      setRefreshError("Could not refresh the trip register. Try again.");
    } finally {
      setRefreshing(false);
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
        containerName: "trip-register",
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
            {t("Trip register")}
          </Typography>
          <Typography sx={{ mt: 0.5, fontSize: ".875rem", color: "#D7E9DC" }}>
            {t(
              "Track trip progress, record proof of delivery, and review earnings and costs.",
            )}
          </Typography>
        </Box>
        {canCreate && (
          <Button
            component={NextLink}
            href="/fleet/create-trip"
            variant="contained"
            startIcon={<Plus size={17} aria-hidden />}
            sx={{
              minHeight: 42,
              flexShrink: 0,
              bgcolor: "#ECF4E9",
              color: "#193B2B",
              "&:hover": { bgcolor: "#D7EBDD" },
              "&.Mui-focusVisible": { outlineColor: "#FFFFFF" },
            }}
          >
            {t("Create a trip")}
          </Button>
        )}
      </Box>

      <Box
        component="section"
        aria-label={t("Filter trips by progress")}
        sx={{
          display: "grid",
          gridTemplateColumns: "repeat(2, minmax(0, 1fr))",
          gap: { xs: 1, sm: 1.5 },
          "@container trip-register (min-width: 570px)": {
            gridTemplateColumns: "repeat(3, minmax(0, 1fr))",
          },
          "@container trip-register (min-width: 1020px)": {
            gridTemplateColumns: "repeat(6, minmax(0, 1fr))",
          },
        }}
      >
        {metrics.map(({ label, value, filter, icon: Icon, alert }) => (
          <ButtonBase
            key={filter}
            type="button"
            disabled={loading || unavailable}
            aria-pressed={status === filter}
            onClick={() => onStatus(status === filter ? "" : filter)}
            sx={{
              ...panel,
              justifyContent: "flex-start",
              gap: 1,
              minHeight: 68,
              p: { xs: 1, sm: 1.375 },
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
                width: { xs: 28, sm: 34 },
                height: { xs: 28, sm: 34 },
                ...(alert &&
                  value > 0 && { bgcolor: "#F8ECD9", color: "#794310" }),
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
                {loading || unavailable ? "—" : number.format(value)}
              </Typography>
            </Box>
          </ButtonBase>
        ))}
      </Box>

      {message && <WorkflowFeedback message={message} />}
      {refreshError && (
        <Alert severity="warning">
          <ProviderMessage message={refreshError} />
        </Alert>
      )}

      <Box
        component="section"
        id="trips"
        aria-labelledby="register-heading"
        aria-busy={loading || refreshing}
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
                id="register-heading"
                component="h2"
                sx={{ fontSize: "1.0625rem", fontWeight: 750 }}
              >
                {t("Trips")}
              </Typography>
              {!loading && !unavailable && (
                <Typography variant="caption" color="text.secondary">
                  {number.format(rows.length)}{" "}
                  {rows.length === 1 ? t("trip") : t("trips")}{" "}
                  {filtered
                    ? rows.length === 1
                      ? t("matches your filters")
                      : t("match your filters")
                    : t("in the register")}
                </Typography>
              )}
            </Box>
            <Button
              type="button"
              size="small"
              disabled={loading || busy || refreshing}
              onClick={() => void reload()}
              startIcon={<RefreshCw size={15} aria-hidden />}
            >
              {refreshing ? t("Refreshing…") : t("Refresh")}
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
              value={query}
              onChange={(event) => onQuery(event.target.value)}
              placeholder={t("Trip number, truck, driver, or route")}
              slotProps={{
                htmlInput: { "aria-label": "Find a trip" },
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
              className="w-full"
              value={status}
              onChange={(event) => onStatus(event.target.value)}
              aria-label="Filter trips by status"
            >
              <option value="">{t("All statuses")}</option>
              <option value="NEEDS_ACTION">{t("Needs attention")}</option>
              {Object.entries(tripStatusLabel).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </UiSelect>
          </Box>
          {(filtered || etaDifference !== null) && (
            <Box
              sx={{
                display: "flex",
                flexWrap: "wrap",
                alignItems: "center",
                justifyContent: "space-between",
                gap: 0.5,
                mt: 0.75,
              }}
            >
              {etaDifference !== null && (
                <Typography
                  variant="caption"
                  sx={{
                    display: "flex",
                    alignItems: "center",
                    gap: 0.5,
                    color: "#53685C",
                  }}
                >
                  <Clock3 size={14} aria-hidden />
                  {t(" Average past delivery estimate difference: ")}
                  {etaDifference.toFixed(0)}
                  {t(" min across ")}
                  {number.format(etaSamples)}{" "}
                  {etaSamples === 1 ? t("trip") : t("trips")}
                </Typography>
              )}
              {filtered && (
                <Button size="small" onClick={onClear} sx={{ ml: "auto" }}>
                  {t("Clear filters")}
                </Button>
              )}
            </Box>
          )}
        </Box>
        {loading ? (
          <ContentSkeleton
            variant="table"
            rows={4}
            label={t("Loading trips")}
          />
        ) : rows.length ? (
          <Box
            sx={{
              px: { xs: 1.25, sm: 1.75 },
              pt: 1.25,
              bgcolor: "#F6F8F2",
              borderTop: "1px solid",
              borderColor: "divider",
              "& .MuiToggleButtonGroup-root": { bgcolor: "#FFFFFF" },
              "& .MuiToggleButton-root.Mui-selected": {
                bgcolor: "#E2F0E5",
                color: "#174C35",
              },
            }}
          >
            <CollectionExplorer
              rows={rows}
              recordPrefix="trip-record-"
              onOpen={onOpen}
            >
              {children}
            </CollectionExplorer>
          </Box>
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
              <Route size={21} aria-hidden />
            </Box>
            <Typography component="h3" sx={{ mt: 1, fontWeight: 700 }}>
              {unavailable
                ? t("Trips unavailable")
                : filtered
                  ? t("No matching trips")
                  : t("No trips yet")}
            </Typography>
            {!unavailable &&
              (filtered ? (
                <Button size="small" onClick={onClear} sx={{ mt: 0.5 }}>
                  {t("Show all trips")}
                </Button>
              ) : (
                <Typography
                  variant="body2"
                  color="text.secondary"
                  sx={{ mt: 0.5 }}
                >
                  {t("Create a trip to start tracking a truck and driver.")}
                </Typography>
              ))}
          </Box>
        )}
      </Box>
    </Box>
  );
}

export function TripRegisterCard({
  trip,
  nextStep,
  actions,
  children,
}: {
  trip: {
    id: string;
    trip_number: string;
    status: string;
    origin: string;
    destination: string;
    vehicle: { registration_number: string };
    driver: { name: string };
    transport_order: { order_number: string; customer_name: string } | null;
    ends_at: string | null;
    odometer_end: string | null;
    review_note: string;
    revenue_total: string;
    expense_total: string;
    margin: string | null;
  };
  nextStep?: string;
  actions: ReactNode;
  children: ReactNode;
}) {
  const { t } = useLanguage();
  const tone = statusTones[trip.status] ?? statusTones.DRAFT;
  return (
    <Box
      component="article"
      id={`trip-record-${trip.id}`}
      tabIndex={-1}
      sx={{
        ...panel,
        scrollMarginTop: "calc(var(--workspace-navbar-height, 68px) + 62px)",
        "&:focus-visible": { outlineOffset: -2 },
      }}
    >
      <Box
        sx={{
          display: "flex",
          flexWrap: "wrap",
          alignItems: "center",
          gap: 1,
          px: { xs: 1.5, sm: 2 },
          py: 1.25,
          borderBottom: "1px solid",
          borderColor: "divider",
        }}
      >
        <Box sx={iconTile}>
          <Route size={17} aria-hidden />
        </Box>
        <Typography
          component="h3"
          sx={{
            minWidth: 0,
            fontSize: "1.0625rem",
            fontWeight: 750,
            overflowWrap: "anywhere",
          }}
        >
          {trip.trip_number}
        </Typography>
        <Box
          component="span"
          sx={{
            borderRadius: 99,
            px: 0.875,
            py: 0.375,
            bgcolor: tone.bg,
            color: tone.color,
            fontSize: ".75rem",
            fontWeight: 700,
          }}
        >
          {tripStatusLabel[trip.status] || trip.status.replaceAll("_", " ")}
        </Box>
        {trip.transport_order && (
          <Typography
            variant="caption"
            color="text.secondary"
            sx={{ flex: "1 1 180px", overflowWrap: "anywhere" }}
          >
            {t("Order ")}
            {trip.transport_order.order_number} ·{" "}
            {trip.transport_order.customer_name}
          </Typography>
        )}
      </Box>

      <Box
        sx={{
          display: "grid",
          gridTemplateColumns: "minmax(0, 1fr)",
          alignItems: "start",
          gap: 1.5,
          p: { xs: 1.5, sm: 2 },
          "@container trip-register (min-width: 770px)": {
            gridTemplateColumns: "minmax(0, 1fr) minmax(220px, 26%)",
          },
        }}
      >
        <Box sx={{ minWidth: 0, display: "grid", gap: 1.125 }}>
          <Box
            component="dl"
            sx={{
              m: 0,
              position: "relative",
              display: "grid",
              gridTemplateColumns: "repeat(2, minmax(0, 1fr))",
              alignItems: "center",
              gap: 3,
              p: 1,
              borderRadius: 1.25,
              bgcolor: "#F4F7F0",
            }}
          >
            <Box sx={{ minWidth: 0 }}>
              <Typography
                component="dt"
                variant="caption"
                sx={{
                  display: "flex",
                  alignItems: "center",
                  gap: 0.5,
                  color: "#53685C",
                }}
              >
                <MapPin size={14} aria-hidden />
                {t("Pickup")}
                <Box
                  component="span"
                  aria-hidden
                  sx={{
                    position: "absolute",
                    left: "50%",
                    top: "50%",
                    transform: "translate(-50%, -50%)",
                    display: "flex",
                  }}
                >
                  <ArrowRight size={15} />
                </Box>
              </Typography>
              <Typography
                component="dd"
                variant="body2"
                sx={{ m: 0, fontWeight: 700, overflowWrap: "anywhere" }}
              >
                {trip.origin || t("Not set")}
              </Typography>
            </Box>
            <Box sx={{ minWidth: 0 }}>
              <Typography
                component="dt"
                variant="caption"
                sx={{
                  display: "flex",
                  alignItems: "center",
                  gap: 0.5,
                  color: "#53685C",
                }}
              >
                <Flag size={14} aria-hidden />
                {t("Delivery")}
              </Typography>
              <Typography
                component="dd"
                variant="body2"
                sx={{ m: 0, fontWeight: 700, overflowWrap: "anywhere" }}
              >
                {trip.destination || t("Not set")}
              </Typography>
            </Box>
          </Box>
          <Box
            sx={{
              display: "flex",
              flexWrap: "wrap",
              gap: { xs: 1, sm: 2 },
              color: "#53685C",
            }}
          >
            <Typography
              variant="body2"
              sx={{ display: "flex", alignItems: "center", gap: 0.5 }}
            >
              <Truck size={15} aria-hidden />
              {t(" Truck ")}
              <strong>{trip.vehicle.registration_number}</strong>
            </Typography>
            <Typography
              variant="body2"
              sx={{ display: "flex", alignItems: "center", gap: 0.5 }}
            >
              <UserRound size={15} aria-hidden />
              {t(" Driver ")}
              <strong>{trip.driver.name}</strong>
            </Typography>
          </Box>
          {nextStep && (
            <Typography
              variant="body2"
              sx={{
                bgcolor: "#EAF4EA",
                color: "#234A37",
                borderRadius: 1,
                px: 1,
                py: 0.75,
                fontWeight: 600,
              }}
            >
              {nextStep}
            </Typography>
          )}
          <Box
            sx={{
              display: "flex",
              flexWrap: "wrap",
              gap: 0.75,
              "&:empty": { display: "none" },
            }}
          >
            {actions}
          </Box>
          {trip.ends_at && (
            <Typography variant="caption" color="text.secondary">
              {t("Delivery finished ")}
              {new Date(trip.ends_at).toLocaleString()}
              {trip.odometer_end
                ? " · Ending odometer " + trip.odometer_end
                : ""}
            </Typography>
          )}
          {trip.review_note && (
            <Alert severity="warning">
              {t("Manager’s note: ")}
              {trip.review_note}
            </Alert>
          )}
        </Box>
        <Box
          component="section"
          aria-label={t("Trip financial summary")}
          sx={{
            minWidth: 0,
            border: "1px solid",
            borderColor: "divider",
            borderRadius: 1.5,
            bgcolor: "#FAF9F5",
            p: 1.25,
          }}
        >
          <Typography
            variant="body2"
            sx={{
              display: "flex",
              alignItems: "center",
              gap: 0.625,
              fontWeight: 750,
              color: "#234A37",
              mb: 0.75,
            }}
          >
            <Wallet size={16} aria-hidden />
            {t(" Approved amounts")}
          </Typography>
          <Box component="dl" sx={{ m: 0, display: "grid", gap: 0.5 }}>
            {[
              { label: "Earned", value: trip.revenue_total },
              { label: "Spent", value: trip.expense_total },
            ].map(({ label, value }) => (
              <Box
                key={label}
                sx={{
                  display: "flex",
                  justifyContent: "space-between",
                  gap: 0.75,
                }}
              >
                <Typography
                  component="dt"
                  variant="body2"
                  color="text.secondary"
                >
                  {label}
                </Typography>
                <Typography
                  component="dd"
                  variant="body2"
                  sx={{
                    m: 0,
                    fontWeight: 700,
                    fontVariantNumeric: "tabular-nums",
                    overflowWrap: "anywhere",
                  }}
                >
                  {formatMoney(value)}
                </Typography>
              </Box>
            ))}
            <Box
              sx={{
                display: "flex",
                justifyContent: "space-between",
                gap: 0.75,
                mt: 0.25,
                pt: 0.75,
                borderTop: "1px solid",
                borderColor: "divider",
              }}
            >
              <Typography
                component="dt"
                variant="body2"
                sx={{ fontWeight: 700 }}
              >
                {t("Balance")}
              </Typography>
              <Typography
                component="dd"
                variant="body2"
                sx={{
                  m: 0,
                  fontWeight: 750,
                  color:
                    trip.margin === null
                      ? "#53685C"
                      : Number(trip.margin) < 0
                        ? "#8A372C"
                        : "#234A37",
                  fontVariantNumeric: "tabular-nums",
                  textAlign: "right",
                  overflowWrap: "anywhere",
                }}
              >
                {trip.margin === null
                  ? t("After approval")
                  : formatMoney(trip.margin)}
              </Typography>
            </Box>
          </Box>
        </Box>
      </Box>
      {children}
    </Box>
  );
}
