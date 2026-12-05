"use client";
import { ProviderMessage } from "@/components/provider-message";
import { useLanguage } from "@/components/language-provider";

import NextLink from "next/link";
import {
  Alert,
  Box,
  Button,
  Chip,
  Skeleton,
  ToggleButton,
  ToggleButtonGroup,
  Typography,
} from "@mui/material";
import {
  ArrowRight,
  CheckCircle2,
  ClipboardList,
  FileText,
  MapPin,
  Route,
  Truck,
  UsersRound,
  Wallet,
  TrendingUp,
  TrendingDown,
  Minus,
  type LucideIcon,
} from "lucide-react";
import { LiveData } from "@/components/live-data";
import {
  OverviewCharts,
  type DashboardAnalytics,
} from "@/components/overview-charts";
import {
  canShowNavigation,
  type NavigationAccess,
} from "@/lib/navigation-access";
import { decimalAmount, formatMoney, minorUnits } from "@/lib/finance";
import { memo, useMemo } from "react";

export type OverviewSummary = {
  analytics?: DashboardAnalytics;
  by_status: Record<string, number>;
  monthly_volume: number;
  exceptions: number;
  exception_breakdown?: { code: string; count: number }[];
  pending_approvals: number;
};

export type FleetSnapshot = {
  active_vehicles: number;
  active_drivers: number;
  trips_in_progress: number;
  trips_awaiting_review: number;
  open_follow_ups: number;
  approved_trip_margin: string;
  tracking_available: boolean;
  live_locations: number | null;
  stale_locations: number | null;
  waiting_locations: number | null;
};

const metricGrid = {
  display: "grid",
  gap: { xs: 1.5, sm: 2 },
  gridTemplateColumns: "repeat(2, minmax(0, 1fr))",
  "@container workspace-overview (min-width: 640px)": {
    gridTemplateColumns: "repeat(4, minmax(0, 1fr))",
  },
};

const sectionSxDefault = {
  minWidth: 0,
  borderRadius: 3,
  bgcolor: "background.paper",
  border: "1px solid",
  borderColor: "divider",
  boxShadow: "0 2px 8px #20372B08",
  p: { xs: 2, sm: 2.5 },
  display: "flex",
  flexDirection: "column",
} as const;

const sectionSxElevated = {
  minWidth: 0,
  borderRadius: 3,
  bgcolor: "background.paper",
  border: "1px solid",
  borderColor: "divider",
  boxShadow: "0 4px 20px #20372B0A, 0 1px 3px #20372B08",
  p: { xs: 2, sm: 2.5 },
  display: "flex",
  flexDirection: "column",
  transition: "box-shadow 0.2s ease, border-color 0.2s ease",
  "&:hover": { boxShadow: "0 8px 30px #20372B10, 0 2px 6px #20372B0A" },
} as const;

interface SectionProps {
  title: string;
  icon: LucideIcon;
  action?: React.ReactNode;
  children: React.ReactNode;
  variant?: "default" | "elevated";
}

const Section = memo(function Section({
  title,
  icon: Icon,
  action,
  children,
  variant = "default",
}: SectionProps) {
  return (
    <Box
      component="section"
      sx={variant === "elevated" ? sectionSxElevated : sectionSxDefault}
    >
      <Box
        sx={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          mb: 2,
          flexWrap: "wrap",
          gap: 1,
        }}
      >
        <Box sx={{ display: "flex", alignItems: "center", gap: 1 }}>
          <Box
            sx={{
              display: "grid",
              placeItems: "center",
              width: 36,
              height: 36,
              borderRadius: 1.25,
              bgcolor: "#EDF3E9",
              color: "#234A37",
            }}
          >
            <Icon size={18} aria-hidden />
          </Box>
          <Typography
            component="h2"
            sx={{
              fontFamily: "var(--font-display)",
              fontWeight: 700,
              fontSize: "1.0625rem",
              letterSpacing: "-.015em",
            }}
          >
            {title}
          </Typography>
        </Box>
        {action && <Box>{action}</Box>}
      </Box>
      <Box sx={{ flex: 1, minHeight: 0 }}>{children}</Box>
    </Box>
  );
});

Section.displayName = "Section";

const metricSxBase = {
  minWidth: 0,
  minHeight: { xs: 100, sm: 84 },
  display: "grid",
  gap: { xs: 1, sm: 1.5 },
  gridTemplateColumns: { xs: "minmax(0, 1fr)", sm: "auto minmax(0, 1fr)" },
  gridAutoFlow: { xs: "row", sm: "column" },
  alignItems: "center",
  p: { xs: 1.5, sm: 2 },
  bgcolor: "background.paper",
  color: "#20372B",
  border: "1px solid",
  borderColor: "divider",
  borderRadius: 2.5,
  textDecoration: "none",
  boxShadow: "0 2px 8px #20372B08",
  transition: "all 0.2s ease",
} as const;

const metricSxHover = {
  "&:hover": {
    bgcolor: "#FCFDF9",
    borderColor: "#ABCBB5",
    boxShadow: "0 4px 16px #20372B0A",
    transform: "translateY(-2px)",
  },
} as const;

interface MetricProps {
  label: string;
  value: React.ReactNode;
  href?: string;
  icon: LucideIcon;
  trend?: "up" | "down" | "neutral";
  trendLabel?: string;
}

const Metric = memo(function Metric({
  label,
  value,
  href,
  icon: Icon,
  trend,
  trendLabel,
}: MetricProps) {
  const TrendIcon =
    trend === "up" ? TrendingUp : trend === "down" ? TrendingDown : Minus;
  const trendColor =
    trend === "up" ? "#16734A" : trend === "down" ? "#C24145" : "#85928A";

  return (
    <Box
      component={href ? NextLink : "div"}
      href={href}
      sx={{ ...metricSxBase, ...(href ? metricSxHover : {}) }}
    >
      <Box
        sx={{
          display: "grid",
          placeItems: "center",
          width: { xs: 32, sm: 40 },
          height: { xs: 32, sm: 40 },
          borderRadius: 1.25,
          bgcolor: "#E8F1E8",
          color: "#234A37",
          flexShrink: 0,
        }}
      >
        <Icon size={18} aria-hidden />
      </Box>
      <Box
        sx={{
          minWidth: 0,
          display: "flex",
          flexDirection: "column",
          gap: 0.25,
        }}
      >
        <Typography
          sx={{
            fontFamily: "var(--font-industrial)",
            color: "#53685C",
            fontSize: ".75rem",
            fontWeight: 600,
            lineHeight: 1.25,
            textTransform: "uppercase",
            letterSpacing: "0.06em",
          }}
        >
          {label}
        </Typography>
        <Box
          sx={{
            display: "flex",
            alignItems: "baseline",
            flexWrap: "wrap",
            gap: 0.5,
          }}
        >
          <Typography
            sx={{
              fontFamily: "var(--font-display)",
              fontSize: { xs: "1.375rem", sm: "2rem" },
              lineHeight: 1.05,
              fontWeight: 700,
              letterSpacing: "-.02em",
              overflowWrap: "anywhere",
              fontVariantNumeric: "tabular-nums",
            }}
          >
            {typeof value === "number" ? value.toLocaleString("en-IN") : value}
          </Typography>
          {trend && trendLabel && (
            <Box
              sx={{
                display: "flex",
                alignItems: "center",
                gap: 0.25,
                color: trendColor,
                fontSize: "0.7rem",
                fontWeight: 600,
                fontFamily: "var(--font-industrial)",
              }}
            >
              <TrendIcon size={11} aria-hidden />
              <span>{trendLabel}</span>
            </Box>
          )}
        </Box>
      </Box>
      {href && (
        <Box
          sx={{
            display: "none",
            color: "#53685C",
            "@container workspace-overview (min-width: 1040px)": {
              display: "flex",
            },
          }}
        >
          <ArrowRight size={15} aria-hidden />
        </Box>
      )}
    </Box>
  );
});

Metric.displayName = "Metric";

const statCardSx = {
  display: "flex",
  alignItems: "center",
  gap: 1.5,
  p: 1.5,
  bgcolor: "background.paper",
  border: "1px solid",
  borderColor: "divider",
  borderRadius: 2,
  minWidth: 0,
} as const;

interface StatCardProps {
  label: string;
  value: number | string;
  color: string;
  icon: LucideIcon;
}

const StatCard = memo(function StatCard({
  label,
  value,
  color,
  icon: Icon,
}: StatCardProps) {
  return (
    <Box sx={statCardSx}>
      <Box
        sx={{
          display: "grid",
          placeItems: "center",
          width: 40,
          height: 40,
          borderRadius: 1.25,
          bgcolor: `${color}15`,
          color: color,
        }}
      >
        <Icon size={18} aria-hidden />
      </Box>
      <Box sx={{ minWidth: 0 }}>
        <Typography
          variant="caption"
          color="text.secondary"
          sx={{
            fontFamily: "var(--font-industrial)",
            fontWeight: 600,
            textTransform: "uppercase",
            letterSpacing: "0.06em",
            fontSize: "0.6875rem",
          }}
        >
          {label}
        </Typography>
        <Typography
          variant="h6"
          sx={{
            fontFamily: "var(--font-display)",
            fontWeight: 700,
            lineHeight: 1.15,
            overflowWrap: "anywhere",
            fontVariantNumeric: "tabular-nums",
          }}
        >
          {typeof value === "number" ? value.toLocaleString("en-IN") : value}
        </Typography>
      </Box>
    </Box>
  );
});

StatCard.displayName = "StatCard";

interface TaskItemProps {
  task: {
    label: string;
    count: number;
    href: string;
    icon: LucideIcon;
    color: string;
  };
  profile: NavigationAccess | null;
  t: (s: string) => string;
  canShowNavigation: (
    path: string,
    profile: NavigationAccess | null,
  ) => boolean;
}

const TaskItem = memo(function TaskItem({
  task,
  profile,
  t,
  canShowNavigation,
}: TaskItemProps) {
  const Icon = task.icon;
  const canNavigate = canShowNavigation(task.href, profile);
  const content = (
    <>
      <Box
        sx={{
          display: "flex",
          alignItems: "center",
          gap: 1,
          flex: 1,
          minWidth: 0,
        }}
      >
        <Box
          sx={{
            display: "grid",
            placeItems: "center",
            width: 32,
            height: 32,
            borderRadius: 1,
            bgcolor: `${task.color}15`,
            color: task.color,
            flexShrink: 0,
          }}
        >
          <Icon size={16} aria-hidden />
        </Box>
        <Box sx={{ minWidth: 0 }}>
          <Typography
            variant="body2"
            sx={{
              fontWeight: 600,
              lineHeight: 1.3,
              fontFamily: "var(--font-sans)",
            }}
          >
            {t(task.label)}
          </Typography>
        </Box>
      </Box>
      <Chip
        size="small"
        label={task.count}
        sx={{
          bgcolor: task.count > 0 ? "#F8ECD9" : "#EEF1EA",
          color: task.count > 0 ? "#794310" : "#53685C",
          fontWeight: 700,
          fontVariantNumeric: "tabular-nums",
          fontSize: "0.75rem",
          height: 24,
          fontFamily: "var(--font-mono)",
        }}
      />
      {canNavigate && <ArrowRight size={14} aria-hidden />}
    </>
  );
  const rowStyle = {
    display: "flex",
    alignItems: "center",
    gap: 1.5,
    minHeight: 48,
    px: 1,
    borderRadius: 1.5,
  };
  return (
    <Box component="li" key={task.href}>
      {canNavigate ? (
        <Box
          component={NextLink}
          href={task.href}
          sx={{
            ...rowStyle,
            color: "inherit",
            textDecoration: "none",
            "&:hover": { bgcolor: "action.hover" },
          }}
        >
          {content}
        </Box>
      ) : (
        <Box sx={rowStyle}>{content}</Box>
      )}
    </Box>
  );
});

TaskItem.displayName = "TaskItem";

interface AttentionSectionProps {
  summary: OverviewSummary | null;
  profile: NavigationAccess | null;
  fleet: FleetSnapshot | null;
  loading: boolean;
  t: (s: string) => string;
  canShowNavigation: (
    path: string,
    profile: NavigationAccess | null,
  ) => boolean;
  hasFleet: boolean;
}

const AttentionSection = memo(function AttentionSection({
  summary,
  profile,
  fleet,
  loading,
  t,
  canShowNavigation,
  hasFleet,
}: AttentionSectionProps) {
  const tasks = useMemo(() => {
    if (!summary) return [];
    return [
      {
        label: "Invoice issues",
        count: summary.exceptions,
        href: "/exceptions",
        icon: ClipboardList,
        color: "#C24145",
      },
      ...(canShowNavigation("/approvals", profile)
        ? [
            {
              label: "Invoices to approve",
              count: summary.pending_approvals,
              href: "/approvals",
              icon: FileText,
              color: "#786B45",
            },
          ]
        : []),
      ...(hasFleet && fleet
        ? [
            {
              label: "Trips to review or follow up",
              count: fleet.trips_awaiting_review + fleet.open_follow_ups,
              href: "/attention",
              icon: ClipboardList,
              color: "#234A37",
            },
          ]
        : []),
    ];
  }, [summary, profile, fleet, hasFleet, canShowNavigation]);

  const allCaughtUp =
    tasks.length > 0 && tasks.every((task) => task.count === 0);

  return (
    <Section
      title={t("Needs attention")}
      icon={ClipboardList}
      variant="elevated"
      action={
        canShowNavigation("/exceptions", profile) && (
          <Button
            component={NextLink}
            href="/exceptions"
            size="small"
            startIcon={<ArrowRight size={13} />}
          >
            {t("View all")}
          </Button>
        )
      }
    >
      {loading ? (
        <Box sx={{ display: "flex", flexDirection: "column", gap: 1 }}>
          {[0, 1, 2].map((i) => (
            <Skeleton key={i} variant="rectangular" height={48} width="100%" />
          ))}
        </Box>
      ) : !summary ? (
        <Typography
          variant="body2"
          color="text.secondary"
          sx={{ fontFamily: "var(--font-sans)" }}
        >
          {t("Task counts are unavailable.")}
        </Typography>
      ) : allCaughtUp ? (
        <Box
          sx={{
            display: "flex",
            alignItems: "center",
            gap: 1,
            color: "#234A37",
            bgcolor: "#F1F6EF",
            borderRadius: 1.5,
            p: 2,
          }}
        >
          <Box
            sx={{
              display: "grid",
              placeItems: "center",
              width: 40,
              height: 40,
              borderRadius: "50%",
              bgcolor: "#EDF3E9",
            }}
          >
            <CheckCircle2 size={20} aria-hidden />
          </Box>
          <Typography
            variant="body2"
            sx={{ fontWeight: 600, fontFamily: "var(--font-sans)" }}
          >
            {t("You're all caught up.")}
          </Typography>
        </Box>
      ) : (
        <Box
          component="ul"
          sx={{
            listStyle: "none",
            m: 0,
            p: 0,
            display: "flex",
            flexDirection: "column",
            gap: 1,
          }}
        >
          {tasks.map((task) => (
            <TaskItem
              key={task.href}
              task={task}
              profile={profile}
              t={t}
              canShowNavigation={canShowNavigation}
            />
          ))}
        </Box>
      )}
    </Section>
  );
});

AttentionSection.displayName = "AttentionSection";

interface TruckTrackingProps {
  fleet: FleetSnapshot | null;
  fleetMessage: string;
  loading: boolean;
  profile: NavigationAccess | null;
  t: (s: string) => string;
  canShowNavigation: (
    path: string,
    profile: NavigationAccess | null,
  ) => boolean;
}

const TruckTracking = memo(function TruckTracking({
  fleet,
  fleetMessage,
  loading,
  profile,
  t,
  canShowNavigation,
}: TruckTrackingProps) {
  const tracking = useMemo(
    () => [
      {
        id: "live",
        label: t("Live location"),
        value: fleet?.live_locations ?? 0,
        color: "#16734A",
      },
      {
        id: "stale",
        label: t("Location out of date"),
        value: fleet?.stale_locations ?? 0,
        color: "#AA6D26",
      },
      {
        id: "waiting",
        label: t("No GPS yet"),
        value: fleet?.waiting_locations ?? 0,
        color: "#85928A",
      },
    ],
    [fleet, t],
  );

  const trackedTrips = tracking.reduce((sum, row) => sum + row.value, 0);
  const trackingAvailable = fleet?.tracking_available ?? false;

  if (!trackingAvailable) {
    return (
      <Section
        title={t("Truck tracking")}
        icon={MapPin}
        variant="elevated"
        action={
          canShowNavigation("/fleet/live-tracking", profile) && (
            <Button
              component={NextLink}
              href="/fleet/live-tracking"
              size="small"
              aria-label={t("Open live tracking")}
              endIcon={<ArrowRight size={13} />}
            >
              {t("Open live map")}
            </Button>
          )
        }
      >
        {loading ? (
          <Skeleton variant="rounded" height={80} />
        ) : (
          <Typography
            role="status"
            variant="body2"
            color="text.secondary"
            sx={{ fontFamily: "var(--font-sans)" }}
          >
            {t(fleetMessage) || t("Trip location status is unavailable.")}
          </Typography>
        )}
      </Section>
    );
  }

  if (trackedTrips === 0) {
    return (
      <Section
        title={t("Truck tracking")}
        icon={MapPin}
        variant="elevated"
        action={
          canShowNavigation("/fleet/live-tracking", profile) && (
            <Button
              component={NextLink}
              href="/fleet/live-tracking"
              size="small"
              aria-label={t("Open live tracking")}
              endIcon={<ArrowRight size={13} />}
            >
              {t("Open live map")}
            </Button>
          )
        }
      >
        {loading ? (
          <Skeleton variant="rounded" height={80} />
        ) : (
          <Typography
            variant="body2"
            color="text.secondary"
            sx={{ fontFamily: "var(--font-sans)" }}
          >
            {t("No trips in the tracking feed.")}
          </Typography>
        )}
      </Section>
    );
  }

  return (
    <Section
      title={t("Truck tracking")}
      icon={MapPin}
      variant="elevated"
      action={
        canShowNavigation("/fleet/live-tracking", profile) && (
          <Button
            component={NextLink}
            href="/fleet/live-tracking"
            size="small"
            aria-label={t("Open live tracking")}
            endIcon={<ArrowRight size={13} />}
          >
            {t("Open live map")}
          </Button>
        )
      }
    >
      {loading ? (
        <Skeleton variant="rounded" height={80} />
      ) : (
        <Box>
          <Box
            sx={{
              display: "flex",
              alignItems: "baseline",
              gap: 1,
              mb: 1.5,
              flexWrap: "wrap",
            }}
          >
            <Typography
              sx={{
                fontFamily: "var(--font-display)",
                fontSize: 28,
                lineHeight: 1.1,
                fontWeight: 800,
              }}
            >
              {trackedTrips}
            </Typography>
            <Typography
              variant="body2"
              color="text.secondary"
              sx={{ fontFamily: "var(--font-sans)" }}
            >
              {t("Trips with tracking enabled")}
            </Typography>
          </Box>
          <Box
            aria-hidden="true"
            sx={{
              display: "flex",
              height: 8,
              borderRadius: 4,
              overflow: "hidden",
              my: 1.5,
            }}
          >
            {tracking
              .filter((row) => row.value > 0)
              .map((row) => (
                <Box
                  key={row.id}
                  sx={{ flex: row.value, bgcolor: row.color }}
                />
              ))}
          </Box>
          <Box
            component="ul"
            aria-label={t("Trip location counts")}
            sx={{
              listStyle: "none",
              m: 0,
              p: 0,
              display: "flex",
              flexWrap: "wrap",
              gap: 1.5,
            }}
          >
            {tracking.map((row) => (
              <Box
                component="li"
                key={row.id}
                sx={{
                  display: "flex",
                  alignItems: "center",
                  gap: 0.75,
                  py: 0.25,
                }}
              >
                <Box
                  sx={{
                    width: 10,
                    height: 10,
                    borderRadius: "50%",
                    bgcolor: row.color,
                    flexShrink: 0,
                  }}
                />
                <Typography
                  variant="body2"
                  sx={{ flex: 1, fontFamily: "var(--font-sans)" }}
                >
                  {t(row.label)}
                </Typography>
                <Typography
                  variant="body2"
                  sx={{
                    fontWeight: 700,
                    fontVariantNumeric: "tabular-nums",
                    fontFamily: "var(--font-mono)",
                  }}
                >
                  {row.value}
                </Typography>
              </Box>
            ))}
          </Box>
        </Box>
      )}
    </Section>
  );
});

TruckTracking.displayName = "TruckTracking";

interface OverviewVisualDashboardProps {
  summary: OverviewSummary | null;
  profile: NavigationAccess | null;
  loading: boolean;
  fleet: FleetSnapshot | null;
  fleetMessage: string;
  refreshing: boolean;
  message: string;
  days: 7 | 30 | 90;
  onDaysChange: (days: 7 | 30 | 90) => void;
  onRefresh: (silent?: boolean) => Promise<void>;
}

export const OverviewVisualDashboard = memo(function OverviewVisualDashboard({
  summary,
  profile,
  fleet,
  fleetMessage,
  loading,
  refreshing,
  message,
  days,
  onDaysChange,
  onRefresh,
}: OverviewVisualDashboardProps) {
  const { t } = useLanguage();
  const hasFleet = canShowNavigation("/fleet", profile);
  const canCreateTrip = canShowNavigation("/fleet/create-trip", profile);
  const finance = canShowNavigation("/payments", profile);
  const aging = finance ? summary?.analytics?.payable_aging : undefined;
  const outstanding = useMemo(
    () =>
      aging
        ? decimalAmount(
            aging.reduce((sum, row) => sum + minorUnits(row.amount), 0n),
          )
        : null,
    [aging],
  );
  const canViewInvoices = canShowNavigation("/invoices", profile);
  const canReviewAttention = canShowNavigation("/attention", profile);
  const chartPaths = useMemo(
    () =>
      ["/invoices", "/payments", "/exceptions"].filter((path) =>
        canShowNavigation(path, profile),
      ),
    [profile],
  );
  const analytics = summary?.analytics;
  const chartAnalytics = useMemo(
    () =>
      finance || !analytics
        ? analytics
        : { ...analytics, payable_aging: undefined },
    [finance, analytics],
  );
  const invoiceStatuses = summary?.by_status || {};
  const pendingReview =
    (invoiceStatuses.REVIEW_REQUIRED || 0) +
    (invoiceStatuses.EXTRACTION_FAILED || 0) +
    (invoiceStatuses.EXCEPTION || 0);
  const signIn = /sign in|session/i.test(message);

  const uploadRange = useMemo(
    () => (
      <ToggleButtonGroup
        size="small"
        exclusive
        value={days}
        aria-label={t("Invoice upload date range")}
        sx={{
          bgcolor: "#F4F6EF",
          borderRadius: 1.5,
          p: 0.25,
          "& .MuiToggleButton-root": {
            border: 0,
            px: 1.5,
            minHeight: 32,
            textTransform: "none",
            color: "#53685C",
            fontWeight: 500,
            borderRadius: 1,
            fontFamily: "var(--font-industrial)",
            fontSize: "0.8125rem",
          },
          "& .MuiToggleButton-root.Mui-selected": {
            borderRadius: 1,
            bgcolor: "#DFEDE1",
            color: "#174C35",
            fontWeight: 700,
          },
        }}
        disabled={refreshing && analytics?.days !== days}
        onChange={(_, value: 7 | 30 | 90 | null) => {
          if (value !== null) onDaysChange(value);
        }}
      >
        <ToggleButton value={7}>{t("7 days")}</ToggleButton>
        <ToggleButton value={30}>{t("30 days")}</ToggleButton>
        <ToggleButton value={90}>{t("90 days")}</ToggleButton>
      </ToggleButtonGroup>
    ),
    [days, refreshing, analytics, t, onDaysChange],
  );

  const statusCards = useMemo(
    () => (
      <>
        <AttentionSection
          summary={summary}
          profile={profile}
          fleet={fleet}
          loading={loading}
          t={t}
          canShowNavigation={canShowNavigation}
          hasFleet={hasFleet}
        />
        {hasFleet && (
          <TruckTracking
            fleet={fleet}
            fleetMessage={fleetMessage}
            loading={loading}
            profile={profile}
            t={t}
            canShowNavigation={canShowNavigation}
          />
        )}
      </>
    ),
    [summary, profile, fleet, fleetMessage, loading, t, hasFleet],
  );

  const metricColumns = finance || (hasFleet && canViewInvoices) ? 4 : 3;

  return (
    <Box
      component="main"
      sx={{
        minWidth: 0,
        minHeight: "calc(100dvh - var(--workspace-navbar-height, 0px))",
        bgcolor: "#FAF9F5",
        color: "#20372B",
        px: { xs: 1.5, sm: 2.5, lg: 3 },
        py: { xs: 1.5, sm: 2.5 },
        fontFamily: "var(--font-sans)",
        "& .MuiChartsAxis-tickLabel": {
          fill: "#53685C",
          fontFamily: "var(--font-mono)",
          fontSize: 11,
        },
        "& .MuiChartsAxis-line, & .MuiChartsAxis-tick, & .MuiChartsGrid-line": {
          stroke: "#DDE5DC",
        },
      }}
    >
      <Box
        sx={{
          display: "grid",
          gap: { xs: 1.5, sm: 2 },
          containerType: "inline-size",
          containerName: "workspace-overview",
        }}
      >
        {refreshing && analytics && analytics.days !== days && (
          <span role="status" className="sr-only">
            {t("Loading ")}
            {days}
            {t(" days of invoice uploads")}
          </span>
        )}
        {message && (
          <Alert
            severity="warning"
            sx={{ borderRadius: 2 }}
            action={
              signIn ? (
                <Button component={NextLink} href="/login">
                  {t("Sign in")}
                </Button>
              ) : (
                <Button disabled={refreshing} onClick={() => void onRefresh()}>
                  {t("Try again")}
                </Button>
              )
            }
          >
            <ProviderMessage message={message} />
            {summary ? t(" Showing the last loaded data.") : ""}
          </Alert>
        )}

        <Box
          component="header"
          sx={{
            display: "flex",
            alignItems: { xs: "flex-start", sm: "center" },
            justifyContent: "space-between",
            flexDirection: { xs: "column", sm: "row" },
            gap: 1.5,
            borderRadius: 3,
            background: "linear-gradient(135deg, #193B2B 0%, #234A37 100%)",
            color: "#FFFFFF",
            px: { xs: 2.5, sm: 3 },
            py: { xs: 2.5, sm: 3 },
            minHeight: { sm: 120 },
            boxShadow: "0 4px 24px #20372B15",
            position: "relative",
            overflow: "hidden",
            "&::before": {
              content: '""',
              position: "absolute",
              top: 0,
              right: 0,
              bottom: 0,
              left: 0,
              background:
                "radial-gradient(ellipse at 90% -20%, rgba(53,97,71,0.4) 0%, transparent 60%)",
              pointerEvents: "none",
            },
          }}
        >
          <Box sx={{ position: "relative", zIndex: 1 }}>
            <Typography
              component="h1"
              sx={{
                fontFamily: "var(--font-display)",
                fontSize: { xs: "1.625rem", sm: "2.125rem" },
                fontWeight: 800,
                letterSpacing: "-.035em",
                lineHeight: 1.15,
                mb: 0.5,
              }}
            >
              {t("Workspace overview")}
            </Typography>
            {profile && (
              <Typography
                sx={{
                  mt: 0.5,
                  fontSize: ".9375rem",
                  color: "#D7E9DC",
                  fontWeight: 400,
                  fontFamily: "var(--font-sans)",
                }}
              >
                {hasFleet && canViewInvoices
                  ? t("Fleet operations and invoice activity")
                  : hasFleet
                    ? t("Fleet operations and trip tracking")
                    : canViewInvoices || finance
                      ? t("Invoice activity and approval workload")
                      : t("Review items that need attention")}
              </Typography>
            )}
          </Box>
          {(canCreateTrip || canViewInvoices) && (
            <Box sx={{ position: "relative", zIndex: 1 }}>
              <Button
                component={NextLink}
                href={canCreateTrip ? "/fleet/create-trip" : "/invoices"}
                variant="contained"
                startIcon={
                  canCreateTrip ? <Route size={17} /> : <FileText size={17} />
                }
                endIcon={<ArrowRight size={15} />}
                sx={{
                  flexShrink: 0,
                  minHeight: 44,
                  px: 2,
                  borderRadius: 1.5,
                  bgcolor: "#ECF4E9",
                  color: "#193B2B",
                  "&:hover": { bgcolor: "#D7EBDD" },
                  "&.Mui-focusVisible": { outlineColor: "#FFFFFF" },
                  fontWeight: 600,
                  fontSize: "0.875rem",
                  fontFamily: "var(--font-industrial)",
                  textTransform: "none",
                  boxShadow: "0 2px 8px #20372B10",
                }}
              >
                {canCreateTrip ? t("Create trip") : t("Open invoices")}
              </Button>
            </Box>
          )}
        </Box>

        {loading ? (
          <Box aria-label={t("Loading key metrics")} sx={metricGrid}>
            {[0, 1, 2, 3].map((key) => (
              <Skeleton
                key={key}
                variant="rounded"
                sx={{ height: { xs: 100, sm: 84 } }}
              />
            ))}
          </Box>
        ) : (
          <Box
            component="section"
            aria-label={t("Key metrics")}
            sx={{
              ...metricGrid,
              "--overview-metric-columns": metricColumns,
            }}
          >
            {hasFleet && (
              <>
                <Metric
                  icon={Route}
                  label={t("Trips underway")}
                  value={fleet?.trips_in_progress ?? "—"}
                  href={
                    canShowNavigation("/fleet/trips", profile)
                      ? "/fleet/trips"
                      : undefined
                  }
                  trend="neutral"
                />
                <Metric
                  icon={Truck}
                  label={t("Active vehicles")}
                  value={fleet?.active_vehicles ?? "—"}
                  href={
                    canShowNavigation("/fleet/trucks", profile)
                      ? "/fleet/trucks"
                      : undefined
                  }
                  trend="neutral"
                />
                <Metric
                  icon={UsersRound}
                  label={t("Active drivers")}
                  value={fleet?.active_drivers ?? "—"}
                  href={
                    canShowNavigation("/fleet/drivers", profile)
                      ? "/fleet/drivers"
                      : undefined
                  }
                  trend="neutral"
                />
                {finance ? (
                  <Metric
                    icon={Wallet}
                    label={t("Supplier balance")}
                    value={
                      outstanding === null ? "—" : formatMoney(outstanding)
                    }
                    href="/payments"
                    trend="neutral"
                  />
                ) : (
                  canViewInvoices && (
                    <Metric
                      icon={FileText}
                      label={t("Invoices this month")}
                      value={summary?.monthly_volume ?? "—"}
                      href="/invoices"
                      trend="neutral"
                    />
                  )
                )}
              </>
            )}
            {!hasFleet && (
              <>
                <Metric
                  icon={FileText}
                  label={t("Invoices this month")}
                  value={summary?.monthly_volume ?? "—"}
                  href={canViewInvoices ? "/invoices" : undefined}
                  trend="neutral"
                />
                <Metric
                  icon={ClipboardList}
                  label={t("Needs review")}
                  value={summary ? pendingReview : "—"}
                  href={canReviewAttention ? "/attention" : undefined}
                  trend="neutral"
                />
                <Metric
                  icon={ClipboardList}
                  label={t("Pending approvals")}
                  value={summary?.pending_approvals ?? "—"}
                  href={
                    canShowNavigation("/approvals", profile)
                      ? "/approvals"
                      : undefined
                  }
                  trend="neutral"
                />
                {finance && (
                  <Metric
                    icon={Wallet}
                    label={t("Outstanding balance")}
                    value={
                      outstanding === null ? "—" : formatMoney(outstanding)
                    }
                    href="/payments"
                    trend="neutral"
                  />
                )}
              </>
            )}
          </Box>
        )}

        <Box
          aria-label={t("Workspace activity")}
          sx={{
            display: "grid",
            gap: 1.5,
            gridTemplateColumns: "minmax(0, 1fr)",
          }}
        >
          {(canViewInvoices || finance) && summary ? (
            <OverviewCharts
              byStatus={invoiceStatuses}
              exceptions={summary.exception_breakdown ?? []}
              analytics={chartAnalytics}
              allowedPaths={chartPaths}
              statusCards={statusCards}
              uploadRange={uploadRange}
            />
          ) : (
            <Box
              sx={{
                display: "grid",
                gap: 1.5,
                gridTemplateColumns:
                  "repeat(auto-fit, minmax(min(100%, 320px), 1fr))",
              }}
            >
              {statusCards}
            </Box>
          )}
        </Box>

        <Box
          component="footer"
          sx={{
            px: 0.5,
            borderTop: "1px solid",
            borderColor: "divider",
            "& > div": { mt: 0.5 },
          }}
        >
          <LiveData
            compact
            onRefresh={() => onRefresh(true)}
            interval={30000}
            paused={refreshing}
          />
        </Box>
      </Box>
    </Box>
  );
});

OverviewVisualDashboard.displayName = "OverviewVisualDashboard";
