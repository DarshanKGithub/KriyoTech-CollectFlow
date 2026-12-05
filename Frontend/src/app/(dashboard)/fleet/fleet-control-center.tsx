"use client";
import { ProviderMessage } from "@/components/provider-message";
import { useLanguage, translateLabel } from "@/components/language-provider";

import NextLink from "next/link";
import { Alert, Box, Button, Chip, Typography } from "@mui/material";
import {
  ArrowRight,
  ArrowUpRight,
  CheckCircle2,
  CircleAlert,
  ClipboardList,
  Fuel,
  MapPin,
  Route,
  Truck,
  UsersRound,
  Wallet,
  Wrench,
  type LucideIcon,
} from "lucide-react";
import { LiveData } from "@/components/live-data";
import { formatMoney } from "@/lib/finance";
import {
  canShowNavigation,
  type NavigationAccess,
} from "@/lib/navigation-access";
import {
  FleetLiveMap,
  type FleetMapVehicle,
} from "./live-tracking/fleet-live-map";

export type FleetControlSnapshot = {
  active_vehicles: number;
  active_drivers: number;
  trips_in_progress: number;
  trips_awaiting_review: number;
  open_follow_ups: number;
  approved_trip_margin: string;
  driver_salary_remaining: string;
};

type ControlAlert = {
  id: string;
  kind: string;
  message: string;
  trip_number?: string | null;
  truck?: string | null;
};
type Props = {
  dashboard: FleetControlSnapshot | null;
  access: NavigationAccess | null;
  alerts: ControlAlert[];
  alertLabels: Record<string, string>;
  alertsError: string;
  message: string;
  trackingAccess: boolean;
  trackingMessage: string;
  trackingTrips: FleetMapVehicle[];
  selectedTripId: string | null;
  onSelectTrip: (id: string) => void;
  onRefresh: () => Promise<void>;
  refreshing: boolean;
};

const count = new Intl.NumberFormat("en-IN");
const panel = {
  minWidth: 0,
  bgcolor: "background.paper",
  border: "1px solid",
  borderColor: "divider",
  borderRadius: 2,
  boxShadow: "0 2px 6px #20372B08",
  overflow: "hidden",
};
const iconTile = {
  display: "grid",
  placeItems: "center",
  flexShrink: 0,
  width: 34,
  height: 34,
  borderRadius: 1,
  bgcolor: "#E8F1E8",
  color: "#234A37",
};
const truckStatus = {
  LIVE: { label: "Live", color: "#16734A" },
  STALE: { label: "Out of date", color: "#794310" },
  WAITING_FOR_GPS: { label: "No GPS yet", color: "#53685C" },
};

function PanelHeader({
  icon: Icon,
  title,
  warning = false,
  children,
}: {
  icon: LucideIcon;
  title: string;
  warning?: boolean;
  children?: React.ReactNode;
}) {
  return (
    <Box
      component="header"
      sx={{
        display: "flex",
        flexWrap: "wrap",
        alignItems: "center",
        gap: 0.75,
        px: 1.5,
        py: 1.25,
        borderBottom: "1px solid",
        borderColor: "divider",
      }}
    >
      <Box
        sx={{
          ...iconTile,
          ...(warning && { bgcolor: "#F8ECD9", color: "#794310" }),
        }}
      >
        <Icon size={17} aria-hidden />
      </Box>
      <Typography
        component="h2"
        sx={{
          flex: 1,
          fontSize: "1rem",
          fontWeight: 700,
          letterSpacing: "-.015em",
        }}
      >
        {title}
      </Typography>
      {children}
    </Box>
  );
}

export function FleetControlCenter({
  dashboard,
  access,
  alerts,
  alertLabels,
  alertsError,
  message,
  trackingAccess,
  trackingMessage,
  trackingTrips,
  selectedTripId,
  onSelectTrip,
  onRefresh,
  refreshing,
}: Props) {
  const { t } = useLanguage();
  const canOpen = (href: string) => canShowNavigation(href, access);
  const money = (value: string | undefined) =>
    value == null ? "—" : formatMoney(value);
  const metrics = [
    { label: "Active trucks", value: dashboard?.active_vehicles, icon: Truck },
    {
      label: "Active drivers",
      value: dashboard?.active_drivers,
      icon: UsersRound,
    },
    {
      label: "Trips underway",
      value: dashboard?.trips_in_progress,
      icon: Route,
    },
    {
      label: "Awaiting review",
      value: dashboard?.trips_awaiting_review,
      icon: ClipboardList,
      warning: (dashboard?.trips_awaiting_review ?? 0) > 0,
    },
    {
      label: "Approved balance",
      value: money(dashboard?.approved_trip_margin),
      icon: Wallet,
    },
  ];
  const workItems = [
    {
      label: "Trips awaiting review",
      value: dashboard?.trips_awaiting_review,
      href: "/fleet/trips",
    },
    {
      label: "Open follow-ups",
      value: dashboard?.open_follow_ups,
      href: "/fleet/follow-ups",
    },
    {
      label: "Driver payments remaining",
      value: money(dashboard?.driver_salary_remaining),
      href: "/fleet/driver-salaries",
    },
  ].filter((item) => canOpen(item.href));
  const quickLinks = [
    { label: "Fleet directory", href: "/fleet/trucks", icon: Truck },
    { label: "Maintenance", href: "/fleet/maintenance", icon: Wrench },
    {
      label: "Fuel and trip costs",
      href: "/fleet/operational-reports",
      icon: Fuel,
    },
  ].filter((item) => canOpen(item.href));
  const showMap = trackingAccess && !trackingMessage;

  return (
    <Box
      component="main"
      className="fleet-control-center"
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
        containerName: "fleet-control",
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
            {t("Fleet control center")}
          </Typography>
          <Typography sx={{ mt: 0.5, fontSize: ".875rem", color: "#D7E9DC" }}>
            {t(
              "Monitor active trips, truck locations, and fleet work that needs attention.",
            )}
          </Typography>
        </Box>
        {canOpen("/fleet/dispatch") && (
          <Button
            component={NextLink}
            href="/fleet/dispatch"
            variant="contained"
            startIcon={<Route size={17} aria-hidden />}
            endIcon={<ArrowRight size={15} aria-hidden />}
            sx={{
              minHeight: 42,
              flexShrink: 0,
              bgcolor: "#ECF4E9",
              color: "#193B2B",
              "&:hover": { bgcolor: "#D7EBDD" },
              "&.Mui-focusVisible": { outlineColor: "#FFFFFF" },
            }}
          >
            {t("Open dispatch")}
          </Button>
        )}
      </Box>

      <Box
        component="section"
        aria-label={t("Fleet performance snapshot")}
        sx={{
          display: "grid",
          gridTemplateColumns: "repeat(2, minmax(0, 1fr))",
          gap: { xs: 1, sm: 1.5 },
          "& > :last-child": { gridColumn: "span 2" },
          "@container fleet-control (min-width: 560px)": {
            gridTemplateColumns: "repeat(6, minmax(0, 1fr))",
            "& > *": { gridColumn: "span 2" },
            "& > :nth-last-child(-n+2)": { gridColumn: "span 3" },
          },
          "@container fleet-control (min-width: 950px)": {
            gridTemplateColumns: "repeat(5, minmax(0, 1fr))",
            "& > *, & > :nth-last-child(-n+2)": { gridColumn: "auto" },
          },
        }}
      >
        {metrics.map(({ label, value, icon: Icon, warning }) => (
          <Box
            key={label}
            sx={{
              ...panel,
              display: "flex",
              alignItems: "center",
              gap: 1,
              minHeight: 68,
              px: { xs: 1, sm: 1.5 },
              py: 1,
            }}
          >
            <Box
              sx={{
                ...iconTile,
                width: { xs: 28, sm: 34 },
                height: { xs: 28, sm: 34 },
                ...(warning && { bgcolor: "#F8ECD9", color: "#794310" }),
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
                  letterSpacing: "-.025em",
                  fontVariantNumeric: "tabular-nums",
                  overflowWrap: "anywhere",
                  color: warning ? "#794310" : "inherit",
                }}
              >
                {typeof value === "number"
                  ? count.format(value)
                  : (value ?? "—")}
              </Typography>
            </Box>
          </Box>
        ))}
      </Box>

      {message && (
        <Alert severity="warning" role="status">
          <ProviderMessage message={message} />
        </Alert>
      )}

      <Box
        sx={{
          display: "grid",
          flex: 1,
          alignItems: "stretch",
          gridTemplateColumns: "minmax(0, 1fr)",
          gap: { xs: 1.5, sm: 2 },
          "@container fleet-control (min-width: 790px)": {
            gridTemplateColumns: "minmax(0, 2.2fr) minmax(260px, 1fr)",
          },
        }}
      >
        <Box
          component="section"
          aria-label={t("Live operations")}
          sx={{ ...panel, display: "flex", flexDirection: "column" }}
        >
          <PanelHeader icon={MapPin} title={t("Live operations")}>
            {trackingAccess && (
              <Button
                component={NextLink}
                href="/fleet/live-tracking"
                size="small"
                endIcon={<ArrowUpRight size={14} aria-hidden />}
              >
                {t("Open live tracking")}
              </Button>
            )}
          </PanelHeader>
          {showMap ? (
            <FleetLiveMap
              compact
              fitPanel
              vehicles={trackingTrips}
              selectedTripId={selectedTripId}
              onSelect={onSelectTrip}
            />
          ) : (
            <Box
              role="status"
              sx={{
                flex: 1,
                minHeight: 240,
                display: "grid",
                placeItems: "center",
                px: 2,
                textAlign: "center",
                bgcolor: "#F6F8F2",
              }}
            >
              <Box>
                <MapPin size={22} aria-hidden className="mx-auto text-forest" />
                <Typography sx={{ mt: 1, fontWeight: 700 }}>
                  {t("Live map unavailable")}
                </Typography>
                <Typography variant="body2" color="text.secondary">
                  {translateLabel(trackingMessage, t) ||
                    t("Live locations are unavailable.")}
                </Typography>
              </Box>
            </Box>
          )}
          {showMap && trackingTrips.length > 0 && (
            <Box
              role="group"
              aria-label={t("Select a truck on the map")}
              sx={{
                display: "flex",
                flexWrap: "wrap",
                gap: 0.75,
                px: 1.5,
                py: 1.25,
                borderTop: "1px solid",
                borderColor: "divider",
              }}
            >
              {trackingTrips.slice(0, 4).map((trip) => {
                const status = truckStatus[trip.status];
                return (
                  <Button
                    key={trip.trip_id}
                    onClick={() => onSelectTrip(trip.trip_id)}
                    aria-pressed={trip.trip_id === selectedTripId}
                    sx={{
                      gap: 0.75,
                      minHeight: 34,
                      border: "1px solid",
                      borderColor: "divider",
                      color: "#234A37",
                      "&[aria-pressed=true]": {
                        bgcolor: "#E2F0E5",
                        borderColor: "#ABCBB5",
                      },
                    }}
                  >
                    {trip.vehicle}
                    <Box
                      component="span"
                      sx={{ color: status.color, fontSize: ".6875rem" }}
                    >
                      {status.label}
                    </Box>
                  </Button>
                );
              })}
            </Box>
          )}
        </Box>

        <Box
          sx={{
            minWidth: 0,
            display: "grid",
            alignContent: "start",
            gap: { xs: 1.5, sm: 2 },
          }}
        >
          <Box component="section" aria-label={t("Work queue")} sx={panel}>
            <PanelHeader icon={ClipboardList} title={t("Work queue")} />
            {!workItems.length ? (
              <Typography
                variant="body2"
                color="text.secondary"
                sx={{ p: 1.5 }}
              >
                {t("No work queues available for your role.")}
              </Typography>
            ) : (
              <Box component="ul" sx={{ m: 0, p: 0, listStyle: "none" }}>
                {workItems.map(({ href, label, value }) => (
                  <Box
                    component="li"
                    key={href}
                    sx={{
                      "& + li": {
                        borderTop: "1px solid",
                        borderColor: "divider",
                      },
                    }}
                  >
                    <Box
                      component={NextLink}
                      href={href}
                      sx={{
                        display: "grid",
                        gridTemplateColumns: "minmax(0, 1fr) auto auto",
                        alignItems: "center",
                        gap: 1,
                        minHeight: 46,
                        px: 1.5,
                        py: 0.75,
                        color: "inherit",
                        textDecoration: "none",
                        "&:hover": { bgcolor: "#F4F7F0" },
                      }}
                    >
                      <Typography variant="body2" sx={{ fontWeight: 600 }}>
                        {label}
                      </Typography>
                      <Typography
                        variant="body2"
                        sx={{
                          fontWeight: 750,
                          color: "#234A37",
                          fontVariantNumeric: "tabular-nums",
                        }}
                      >
                        {typeof value === "number"
                          ? count.format(value)
                          : (value ?? "—")}
                      </Typography>
                      <ArrowRight size={14} aria-hidden />
                    </Box>
                  </Box>
                ))}
              </Box>
            )}
          </Box>

          <Box component="section" aria-label={t("Fleet alerts")} sx={panel}>
            <PanelHeader
              icon={CircleAlert}
              title={t("Alerts to check")}
              warning={Boolean(alertsError || alerts.length)}
            >
              {!alertsError && alerts.length > 0 && (
                <Chip
                  size="small"
                  label={count.format(alerts.length)}
                  sx={{ bgcolor: "#F8ECD9", color: "#794310", fontWeight: 700 }}
                />
              )}
              {canOpen("/fleet/alerts") && (
                <Button
                  component={NextLink}
                  href="/fleet/alerts"
                  size="small"
                  endIcon={<ArrowUpRight size={14} aria-hidden />}
                >
                  {t("See all")}
                </Button>
              )}
            </PanelHeader>
            {alertsError ? (
              <Alert severity="warning" sx={{ m: 1.25 }}>
                <ProviderMessage message={alertsError} />
              </Alert>
            ) : alerts.length ? (
              <Box
                component="ul"
                tabIndex={0}
                aria-label={t("Alerts to check")}
                sx={{
                  display: "grid",
                  gap: 0.75,
                  maxHeight: "clamp(170px, 34dvh, 400px)",
                  overflowY: "auto",
                  listStyle: "none",
                  m: 0,
                  p: 1.25,
                  "&:focus-visible": { outlineOffset: -2 },
                }}
              >
                {alerts.map((alert) => (
                  <Box
                    component="li"
                    key={alert.id}
                    sx={{
                      bgcolor: "#FCF7EF",
                      border: "1px solid #F2E8D7",
                      borderRadius: 1.25,
                      px: 1,
                      py: 0.75,
                    }}
                  >
                    <Typography
                      sx={{
                        fontSize: ".8125rem",
                        fontWeight: 700,
                        color: "#794310",
                        overflowWrap: "anywhere",
                      }}
                    >
                      {alertLabels[alert.kind] ||
                        alert.kind.replaceAll("_", " ")}
                      {alert.trip_number
                        ? ` · ${alert.trip_number}`
                        : alert.truck
                          ? ` · ${alert.truck}`
                          : ""}
                    </Typography>
                    <Typography
                      variant="body2"
                      color="text.secondary"
                      sx={{ mt: 0.25, overflowWrap: "anywhere" }}
                    >
                      <ProviderMessage message={alert.message} />
                    </Typography>
                  </Box>
                ))}
              </Box>
            ) : (
              <Box
                sx={{
                  display: "flex",
                  alignItems: "center",
                  gap: 0.75,
                  color: "#234A37",
                  bgcolor: "#F1F6EF",
                  borderRadius: 1.25,
                  m: 1.25,
                  p: 1,
                }}
              >
                <CheckCircle2 size={17} aria-hidden />
                <Typography variant="body2" sx={{ fontWeight: 600 }}>
                  {t("No alerts need checking.")}
                </Typography>
              </Box>
            )}
          </Box>
        </Box>
      </Box>

      <Box
        component="footer"
        sx={{
          display: "flex",
          flexWrap: "wrap",
          alignItems: "center",
          justifyContent: "space-between",
          gap: 1,
          borderTop: "1px solid",
          borderColor: "divider",
          pt: 0.5,
          "& > div": { mt: 0 },
        }}
      >
        {quickLinks.length > 0 && (
          <Box
            component="nav"
            aria-label={t("Fleet quick links")}
            sx={{ display: "flex", flexWrap: "wrap", gap: 0.5 }}
          >
            {quickLinks.map(({ label, href, icon: Icon }) => (
              <Button
                key={href}
                component={NextLink}
                href={href}
                size="small"
                startIcon={<Icon size={15} aria-hidden />}
              >
                {label}
              </Button>
            ))}
          </Box>
        )}
        <LiveData
          compact
          onRefresh={onRefresh}
          paused={refreshing}
          interval={60000}
        />
      </Box>
    </Box>
  );
}
