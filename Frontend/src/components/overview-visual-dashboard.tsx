"use client";

import NextLink from "next/link";
import { Alert, Box, Button, Chip, Skeleton, ToggleButton, ToggleButtonGroup, Typography } from "@mui/material";
import { ArrowRight, CheckCircle2, ClipboardList, FileText, MapPin, Route, Truck, UsersRound, Wallet, type LucideIcon } from "lucide-react";
import { LiveData } from "@/components/live-data";
import { OverviewCharts, type DashboardAnalytics } from "@/components/overview-charts";
import { canShowNavigation, type NavigationAccess } from "@/lib/navigation-access";
import { decimalAmount, formatMoney, minorUnits } from "@/lib/finance";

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
  display: "grid", gap: { xs: 1, sm: 1.5 },
  gridTemplateColumns: "repeat(2, minmax(0, 1fr))",
  "@container workspace-overview (min-width: 820px)": {
    gridTemplateColumns: "repeat(var(--overview-metric-columns, 4), minmax(0, 1fr))",
  },
};

function Section({ title, icon: Icon, action, children }: {
  title: string;
  icon: LucideIcon;
  action?: React.ReactNode;
  children: React.ReactNode;
}) {
  return <Box component="section" sx={{
    minWidth: 0, borderRadius: 2, bgcolor: "background.paper", border: "1px solid",
    borderColor: "divider", boxShadow: "0 2px 6px #20372B08", p: 2,
    display: "flex", flexDirection: "column",
  }}>
    <Box sx={{ display: "flex", alignItems: "center", gap: 1, mb: 1.25 }}>
      <Box sx={{ display: "grid", placeItems: "center", width: 32, height: 32, borderRadius: 1, bgcolor: "#EDF3E9", color: "#234A37" }}>
        <Icon size={17} aria-hidden />
      </Box>
      <Typography component="h2" sx={{ fontWeight: 700, fontSize: "1rem", letterSpacing: "-.015em" }}>{title}</Typography>
    </Box>
    <Box sx={{ flex: 1, minHeight: 0 }}>{children}</Box>
    {action && <Box sx={{ display: "flex", justifyContent: "flex-end", mt: .5 }}>{action}</Box>}
  </Box>;
}

function Metric({ label, value, href, icon: Icon }: { label: string; value: React.ReactNode; href?: string; icon: LucideIcon }) {
  return <Box component={href ? NextLink : "div"} href={href} sx={{
    minWidth: 0, minHeight: { xs: 90, sm: 74 }, display: "grid", alignItems: "center", gap: { xs: .5, sm: 1.25 },
    gridTemplateColumns: { xs: "minmax(0, 1fr)", sm: "auto minmax(0, 1fr)" },
    gridAutoFlow: { xs: "row", sm: "column" },
    p: { xs: 1.125, sm: 1.5 }, bgcolor: "background.paper", color: "#20372B",
    border: "1px solid", borderColor: "divider", borderRadius: 2, textDecoration: "none",
    boxShadow: "0 2px 6px #20372B08",
    ...(href && { "&:hover": { bgcolor: "#FCFDF9", borderColor: "#ABCBB5" } }),
  }}>
    <Box sx={{
      display: "grid", placeItems: "center", width: { xs: 26, sm: 36 }, height: { xs: 26, sm: 36 },
      borderRadius: 1, bgcolor: "#E8F1E8", color: "#234A37",
    }}>
      <Icon size={17} aria-hidden />
    </Box>
    <Box sx={{ minWidth: 0 }}>
      <Typography sx={{ color: "#53685C", fontSize: ".8125rem", fontWeight: 600, lineHeight: 1.25, mb: .25 }}>{label}</Typography>
      <Typography sx={{
        fontSize: { xs: "1.125rem", sm: "1.5rem" }, lineHeight: 1.14, fontWeight: 750,
        letterSpacing: "-.025em", overflowWrap: "anywhere", fontVariantNumeric: "tabular-nums",
      }}>{typeof value === "number" ? value.toLocaleString("en-IN") : value}</Typography>
    </Box>
    {href && <Box sx={{ display: "none", color: "#53685C", "@container workspace-overview (min-width: 1040px)": { display: "flex" } }}>
      <ArrowRight size={15} aria-hidden />
    </Box>}
  </Box>;
}

export function OverviewVisualDashboard({ summary, profile, fleet, fleetMessage, loading, refreshing, message, days, onDaysChange, onRefresh }: {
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
}) {
  const hasFleet = canShowNavigation("/fleet", profile);
  const canCreateTrip = canShowNavigation("/fleet/create-trip", profile);
  const finance = canShowNavigation("/payments", profile);
  const aging = finance ? summary?.analytics?.payable_aging : undefined;
  const outstanding = aging ? decimalAmount(aging.reduce((sum, row) => sum + minorUnits(row.amount), 0n)) : null;
  const tracking = [
    { id: "live", label: "Live location", value: fleet?.live_locations ?? 0, color: "#16734A" },
    { id: "stale", label: "Location out of date", value: fleet?.stale_locations ?? 0, color: "#AA6D26" },
    { id: "waiting", label: "No GPS yet", value: fleet?.waiting_locations ?? 0, color: "#85928A" },
  ];
  const trackedTrips = tracking.reduce((sum, row) => sum + row.value, 0);
  const canViewInvoices = canShowNavigation("/invoices", profile);
  const canReviewAttention = canShowNavigation("/attention", profile);
  const chartPaths = ["/invoices", "/payments", "/exceptions"].filter(path => canShowNavigation(path, profile));
  const analytics = summary?.analytics;
  const chartAnalytics = finance || !analytics ? analytics : { ...analytics, payable_aging: undefined };
  const invoiceStatuses = summary?.by_status || {};
  const pendingReview = (invoiceStatuses.REVIEW_REQUIRED || 0) + (invoiceStatuses.EXTRACTION_FAILED || 0) + (invoiceStatuses.EXCEPTION || 0);
  const signIn = /sign in|session/i.test(message);

  const tasks = summary ? [
    { label: "Invoice issues", count: summary.exceptions, href: "/exceptions" },
    ...(canShowNavigation("/approvals", profile) ? [{ label: "Invoices to approve", count: summary.pending_approvals, href: "/approvals" }] : []),
    ...(hasFleet && fleet ? [{ label: "Trips to review or follow up", count: fleet.trips_awaiting_review + fleet.open_follow_ups, href: "/attention" }] : []),
  ] : [];
  const attention = <Section title="Needs attention" icon={ClipboardList}>
    {loading ? <Skeleton variant="rounded" height={48} />
      : !summary ? <Typography variant="body2" color="text.secondary">Task counts are unavailable.</Typography>
      : tasks.every(task => task.count === 0) ? <Box sx={{ display: "flex", alignItems: "center", gap: 1, color: "#234A37", bgcolor: "#F1F6EF", borderRadius: 1, p: 1 }}>
        <CheckCircle2 size={17} aria-hidden />
        <Typography variant="body2" sx={{ fontWeight: 600 }}>You’re all caught up.</Typography>
      </Box>
      : <Box component="ul" sx={{ listStyle: "none", m: 0, p: 0 }}>
        {tasks.map(task => {
          const content = <>
            <Typography variant="body2" sx={{ flex: 1, fontWeight: 600 }}>{task.label}</Typography>
            <Chip size="small" label={task.count} sx={{
              bgcolor: task.count > 0 ? "#F8ECD9" : "#EEF1EA", color: task.count > 0 ? "#794310" : "#53685C",
              fontWeight: 700, fontVariantNumeric: "tabular-nums",
            }} />
            {canShowNavigation(task.href, profile) && <ArrowRight size={14} aria-hidden />}
          </>;
          const rowStyle = { display: "flex", alignItems: "center", gap: 1, minHeight: 42, px: .75, borderRadius: 1 };
          return <Box component="li" key={task.href}>
            {canShowNavigation(task.href, profile)
              ? <Box component={NextLink} href={task.href} sx={{ ...rowStyle, color: "inherit", textDecoration: "none", "&:hover": { bgcolor: "action.hover" } }}>{content}</Box>
              : <Box sx={rowStyle}>{content}</Box>}
          </Box>;
        })}
      </Box>}
  </Section>;

  const uploadRange = <ToggleButtonGroup size="small" exclusive value={days} aria-label="Invoice upload date range" sx={{
    bgcolor: "#F4F6EF", borderRadius: 1.25, p: .25,
    "& .MuiToggleButton-root": { border: 0, px: 1, minHeight: 30, textTransform: "none", color: "#53685C" },
    "& .MuiToggleButton-root.Mui-selected": { borderRadius: 1, bgcolor: "#DFEDE1", color: "#174C35", fontWeight: 700 },
  }}
          disabled={refreshing && analytics?.days !== days} onChange={(_, value: 7 | 30 | 90 | null) => { if (value !== null) onDaysChange(value); }}>
          <ToggleButton value={7}>7 days</ToggleButton>
          <ToggleButton value={30}>30 days</ToggleButton>
          <ToggleButton value={90}>90 days</ToggleButton>
        </ToggleButtonGroup>;

  const statusCards = <>
    {attention}
    {hasFleet && <Section title="Truck tracking" icon={MapPin} action={canShowNavigation("/fleet/live-tracking", profile) && <Button component={NextLink} href="/fleet/live-tracking" size="small" aria-label="Open live tracking" endIcon={<ArrowRight size={13}/>}>Open live map</Button>}>
        {loading ? <Skeleton variant="rounded" height={72} /> : fleet?.tracking_available ? trackedTrips > 0
          ? <Box>
              <Typography sx={{ fontSize: 20, lineHeight: 1.2, fontWeight: 700 }}>{trackedTrips}</Typography>
              <Typography variant="caption" color="text.secondary">Trips with tracking enabled</Typography>
              <Box aria-hidden="true" sx={{ display: "flex", height: 7, borderRadius: 4, overflow: "hidden", my: 1.25 }}>
                {tracking.filter(row => row.value > 0).map(row => <Box key={row.id} sx={{ flex: row.value, bgcolor: row.color }} />)}
              </Box>
              <Box component="ul" aria-label="Trip location counts" sx={{ listStyle: "none", m: 0, p: 0 }}>
                {tracking.map(row => <Box component="li" key={row.id} sx={{ display: "flex", alignItems: "center", gap: .75, py: .35 }}>
                  <Box sx={{ width: 8, height: 8, borderRadius: "50%", bgcolor: row.color }} />
                  <Typography variant="body2" sx={{ flex: 1 }}>{row.label}</Typography>
                  <Typography variant="body2" sx={{ fontWeight: 700 }}>{row.value}</Typography>
                </Box>)}
              </Box>
            </Box>
          : <Typography variant="body2" color="text.secondary">No trips in the tracking feed.</Typography>
          : <Typography role="status" variant="body2" color="text.secondary">{fleetMessage || "Trip location status is unavailable."}</Typography>}
      </Section>}
  </>;

  return <Box component="main" sx={{
    minWidth: 0, minHeight: "calc(100dvh - var(--workspace-navbar-height, 0px))",
    bgcolor: "#FAF9F5", color: "#20372B", px: { xs: 1.5, sm: 2.5, lg: 3 }, py: { xs: 1.5, sm: 2.5 },
    "& .MuiChartsAxis-tickLabel": { fill: "#53685C" },
    "& .MuiChartsAxis-line, & .MuiChartsAxis-tick, & .MuiChartsGrid-line": { stroke: "#DDE5DC" },
  }}>
   <Box sx={{ display: "grid", gap: { xs: 1.5, sm: 2 }, containerType: "inline-size", containerName: "workspace-overview" }}>
    {refreshing && analytics && analytics.days !== days && <span role="status" className="sr-only">Loading {days} days of invoice uploads</span>}
    {message && <Alert severity="warning" action={signIn ? <Button component={NextLink} href="/login">Sign in</Button> : <Button disabled={refreshing} onClick={() => void onRefresh()}>Try again</Button>}>{message}{summary ? " Showing the last loaded data." : ""}</Alert>}

    <Box component="header" sx={{
      display: "flex", alignItems: { xs: "flex-start", sm: "center" }, justifyContent: "space-between",
      flexDirection: { xs: "column", sm: "row" }, gap: 1.5, borderRadius: 2.5,
      background: "radial-gradient(ellipse at 92% 0%, #356147, transparent 61%), linear-gradient(110deg, #193B2B, #234A37)",
      color: "#FFFFFF", px: { xs: 2, sm: 3 }, py: { xs: 2, sm: 2.5 }, minHeight: { sm: 110 },
    }}>
      <Box>
        <Typography component="h1" sx={{ fontSize: { xs: "1.5rem", sm: "2rem" }, fontWeight: 750, letterSpacing: "-.035em", lineHeight: 1.15 }}>Workspace overview</Typography>
        {profile && <Typography sx={{ mt: .5, fontSize: ".875rem", color: "#D7E9DC" }}>
          {hasFleet && canViewInvoices ? "Fleet operations and invoice activity"
            : hasFleet ? "Fleet operations and trip tracking"
            : canViewInvoices || finance ? "Invoice activity and approval workload"
            : "Review items that need attention"}
        </Typography>}
      </Box>
      {(canCreateTrip || canViewInvoices) && <Button
        component={NextLink} href={canCreateTrip ? "/fleet/create-trip" : "/invoices"}
        variant="contained" startIcon={canCreateTrip ? <Route size={17} /> : <FileText size={17} />}
        endIcon={<ArrowRight size={15} />}
        sx={{
          flexShrink: 0, minHeight: 42, px: 1.75, borderRadius: 1.25, bgcolor: "#ECF4E9",
          color: "#193B2B", "&:hover": { bgcolor: "#D7EBDD" },
          "&.Mui-focusVisible": { outlineColor: "#FFFFFF" },
        }}>
        {canCreateTrip ? "Create trip" : "Open invoices"}
      </Button>}
    </Box>

    {loading ? <Box aria-label="Loading key metrics" sx={metricGrid}>
      {[0, 1, 2, 3].map(key => <Skeleton key={key} variant="rounded" sx={{ height: { xs: 90, sm: 74 } }} />)}
    </Box> : <Box component="section" aria-label="Key metrics" sx={{
      ...metricGrid, "--overview-metric-columns": finance || (hasFleet && canViewInvoices) ? 4 : 3,
    }}>
      {hasFleet && <>
        <Metric icon={Route} label="Trips underway" value={fleet?.trips_in_progress ?? "—"} href={canShowNavigation("/fleet/trips", profile) ? "/fleet/trips" : undefined}/>
        <Metric icon={Truck} label="Active vehicles" value={fleet?.active_vehicles ?? "—"} href={canShowNavigation("/fleet/trucks", profile) ? "/fleet/trucks" : undefined}/>
        <Metric icon={UsersRound} label="Active drivers" value={fleet?.active_drivers ?? "—"} href={canShowNavigation("/fleet/drivers", profile) ? "/fleet/drivers" : undefined}/>
        {finance ? <Metric icon={Wallet} label="Supplier balance" value={outstanding === null ? "—" : formatMoney(outstanding)} href="/payments"/> : canViewInvoices && <Metric icon={FileText} label="Invoices this month" value={summary?.monthly_volume ?? "—"} href="/invoices"/>}
      </>}
      {!hasFleet && <>
        <Metric icon={FileText} label="Invoices this month" value={summary?.monthly_volume ?? "—"} href={canViewInvoices ? "/invoices" : undefined}/>
        <Metric icon={ClipboardList} label="Needs review" value={summary ? pendingReview : "—"} href={canReviewAttention ? "/attention" : undefined}/>
        <Metric icon={ClipboardList} label="Pending approvals" value={summary?.pending_approvals ?? "—"} href={canShowNavigation("/approvals", profile) ? "/approvals" : undefined}/>
        {finance && <Metric icon={Wallet} label="Outstanding balance" value={outstanding === null ? "—" : formatMoney(outstanding)} href="/payments"/>}
      </>}
    </Box>}

    <Box aria-label="Workspace activity" sx={{ display: "grid", gap: 1.5, gridTemplateColumns: "minmax(0, 1fr)" }}>
      {(canViewInvoices || finance) && summary
        ? <OverviewCharts byStatus={invoiceStatuses} exceptions={summary.exception_breakdown ?? []} analytics={chartAnalytics} allowedPaths={chartPaths} uploadRange={uploadRange} statusCards={statusCards} />
        : <Box sx={{ display: "grid", gap: 1.5, gridTemplateColumns: "repeat(auto-fit, minmax(min(100%, 320px), 1fr))" }}>{statusCards}</Box>}
    </Box>

    <Box component="footer" sx={{ px: .5, borderTop: "1px solid", borderColor: "divider", "& > div": { mt: .5 } }}>
      <LiveData compact onRefresh={() => onRefresh(true)} interval={30000} paused={refreshing}/>
    </Box>
   </Box>
  </Box>;
}
