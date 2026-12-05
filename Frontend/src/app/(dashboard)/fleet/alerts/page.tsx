"use client";
import { ProviderMessage } from "@/components/provider-message";
import { useLanguage, translateLabel } from "@/components/language-provider";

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
  ArrowUpRight,
  CheckCircle2,
  CircleAlert,
  FileText,
  Fuel,
  Route,
  Search,
  Truck,
  Wrench,
} from "lucide-react";
import { useCallback, useContext, useEffect, useMemo, useState } from "react";
import { ContentSkeleton } from "@/components/content-skeleton";
import { useListPagination } from "@/components/list-pagination";
import { LiveData } from "@/components/live-data";
import { UiSelect } from "@/components/product-ui";
import { WorkspaceAccessContext } from "@/components/workspace-access-context";
import { apiFetch } from "@/lib/api";
import { apiError } from "@/lib/finance";
import {
  canShowNavigation,
  type NavigationAccess,
} from "@/lib/navigation-access";
import { alertTypeLabel, type FleetAlert } from "../fleet-alerts";

type Scope = "all" | "trip" | "truck";
const count = new Intl.NumberFormat("en-IN");
const wideQueue = "@container trip-alerts (min-width: 770px)";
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
  width: 35,
  height: 35,
  flexShrink: 0,
  borderRadius: 1,
  bgcolor: "#E8F1E8",
  color: "#234A37",
};
const queueRow = {
  display: "grid",
  gridTemplateColumns: "minmax(0, 1fr) auto",
  alignItems: "center",
  columnGap: 1.5,
  rowGap: 0.75,
  px: { xs: 1.5, sm: 2 },
  [wideQueue]: {
    gridTemplateColumns: "minmax(0, 1.7fr) minmax(155px, .65fr) 10rem",
  },
};
const labelFor = (kind: string) =>
  alertTypeLabel[kind] ||
  kind
    .replaceAll("_", " ")
    .toLowerCase()
    .replace(/^./, (char) => char.toUpperCase());

function alertAction(item: FleetAlert, access: NavigationAccess | null) {
  if (
    item.kind === "TRUCK_MAINTENANCE_DUE" &&
    canShowNavigation("/fleet/maintenance", access)
  ) {
    return { href: "/fleet/maintenance", label: "Open maintenance" };
  }
  if (
    item.kind === "TRUCK_DOCUMENT_EXPIRY" &&
    canShowNavigation("/fleet/truck-documents", access)
  ) {
    return { href: "/fleet/truck-documents", label: "Open truck documents" };
  }
  if (item.vehicle_id && canShowNavigation("/fleet/trucks", access))
    return { href: "/fleet/trucks", label: "Open trucks" };
  if (!item.vehicle_id && canShowNavigation("/fleet/trips", access)) {
    return {
      href: item.trip_number
        ? "/fleet/trips?q=" + encodeURIComponent(item.trip_number)
        : "/fleet/trips",
      label: "Open trip register",
    };
  }
  return null;
}

function AlertRow({
  item,
  access,
}: {
  item: FleetAlert;
  access: NavigationAccess | null;
}) {
  const { t } = useLanguage();
  const action = alertAction(item, access);
  const Icon =
    item.kind === "TRUCK_MAINTENANCE_DUE"
      ? Wrench
      : item.kind === "TRUCK_DOCUMENT_EXPIRY"
        ? FileText
        : item.kind.includes("FUEL")
          ? Fuel
          : item.vehicle_id
            ? Truck
            : CircleAlert;
  const subject = [
    item.trip_number && "Trip " + item.trip_number,
    item.truck && "Truck " + item.truck,
  ].filter(Boolean);
  return (
    <Box
      component="li"
      sx={{
        ...queueRow,
        py: 1.25,
        borderTop: "1px solid",
        borderColor: "divider",
        "&:hover, &:focus-within": { bgcolor: "#FAFCF8" },
      }}
    >
      <Box
        sx={{
          display: "flex",
          alignItems: "flex-start",
          gap: 1,
          minWidth: 0,
          gridColumn: "1 / -1",
          [wideQueue]: { gridColumn: "auto" },
        }}
      >
        <Box sx={{ ...iconTile, bgcolor: "#F8ECD9", color: "#794310" }}>
          <Icon size={17} aria-hidden />
        </Box>
        <Box sx={{ minWidth: 0, overflowWrap: "anywhere" }}>
          <Typography
            component="h3"
            sx={{ fontSize: ".9375rem", fontWeight: 750, lineHeight: 1.3 }}
          >
            {labelFor(item.kind)}
          </Typography>
          <Typography variant="body2" color="text.secondary" sx={{ mt: 0.25 }}>
            <ProviderMessage message={item.message} />
          </Typography>
        </Box>
      </Box>
      <Box
        sx={{
          display: "flex",
          flexWrap: "wrap",
          gap: 0.5,
          alignItems: "center",
          minWidth: 0,
        }}
      >
        {(subject.length
          ? subject
          : [
              item.vehicle_id
                ? "Truck alert"
                : item.trip_id
                  ? "Trip alert"
                  : "Fleet alert",
            ]
        ).map((label) => (
          <Box
            component="span"
            key={label}
            sx={{
              minWidth: 0,
              px: 0.75,
              py: 0.25,
              borderRadius: 1,
              bgcolor: "#EEF3EB",
              color: "#295440",
              fontSize: ".75rem",
              fontWeight: 650,
              overflowWrap: "anywhere",
            }}
          >
            {label}
          </Box>
        ))}
      </Box>
      {action && (
        <Button
          component={NextLink}
          href={action.href}
          size="small"
          endIcon={<ArrowUpRight size={14} aria-hidden />}
          aria-label={
            action.label + " for " + (subject.join(", ") || labelFor(item.kind))
          }
          sx={{
            justifySelf: "end",
            maxWidth: "100%",
            bgcolor: "#F0F5ED",
            color: "#174C35",
            textAlign: "left",
            px: 1.25,
            [wideQueue]: { gridColumn: 3 },
          }}
        >
          {translateLabel(action.label, t)}
        </Button>
      )}
    </Box>
  );
}

export default function TripAlertsPage() {
  const { t } = useLanguage();
  const access = useContext(WorkspaceAccessContext);
  const [alerts, setAlerts] = useState<FleetAlert[]>([]);
  const [loaded, setLoaded] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [scope, setScope] = useState<Scope>("all");
  const [query, setQuery] = useState("");
  const [kind, setKind] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const response = await apiFetch("/fleet/alerts");
      const result = await response.json();
      if (!response.ok)
        throw new Error(apiError(result, "Could not load trip alerts."));
      if (!Array.isArray(result?.alerts))
        throw new Error(
          "The trip alerts feed returned an unexpected response.",
        );
      setAlerts(result.alerts);
      setLoaded(true);
      setError("");
    } catch (cause) {
      setError(
        cause instanceof Error ? cause.message : "Could not load trip alerts.",
      );
      throw cause;
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load().catch(() => undefined);
  }, [load]);

  const kinds = [...new Set(alerts.map((item) => item.kind))].sort((a, b) =>
    labelFor(a).localeCompare(labelFor(b)),
  );
  if (kind && !kinds.includes(kind)) kinds.unshift(kind);
  const visible = useMemo(() => {
    const search = query.trim().toLowerCase();
    return alerts.filter((item) => {
      const matchesScope =
        scope === "all" ||
        (scope === "trip" ? Boolean(item.trip_id) : Boolean(item.vehicle_id));
      const matchesSearch =
        !search ||
        [labelFor(item.kind), item.trip_number, item.truck, item.message].some(
          (value) => value?.toLowerCase().includes(search),
        );
      return matchesScope && matchesSearch && (!kind || item.kind === kind);
    });
  }, [alerts, scope, query, kind]);
  const pagination = useListPagination(
    visible,
    scope + ":" + kind + ":" + query,
    "Trip alerts pagination",
  );
  const filtered = scope !== "all" || Boolean(query.trim() || kind);
  const metrics = [
    {
      scope: "all" as const,
      label: "All alerts",
      value: alerts.length,
      icon: CircleAlert,
    },
    {
      scope: "trip" as const,
      label: "Trip alerts",
      value: alerts.filter((item) => Boolean(item.trip_id)).length,
      icon: Route,
    },
    {
      scope: "truck" as const,
      label: "Truck alerts",
      value: alerts.filter((item) => Boolean(item.vehicle_id)).length,
      icon: Truck,
    },
  ];

  function clearFilters() {
    setScope("all");
    setQuery("");
    setKind("");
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
        containerName: "trip-alerts",
      }}
    >
      <Box
        component="header"
        sx={{
          display: "flex",
          flexDirection: "column",
          justifyContent: "center",
          gap: 0.5,
          minHeight: { sm: 110 },
          borderRadius: 2.5,
          px: { xs: 2, sm: 3 },
          py: { xs: 2, sm: 2.5 },
          color: "#FFFFFF",
          background:
            "radial-gradient(ellipse at 92% 0%, #356147, transparent 61%), linear-gradient(110deg, #193B2B, #234A37)",
        }}
      >
        <Typography
          component="h1"
          sx={{
            fontSize: { xs: "1.5rem", sm: "2rem" },
            fontWeight: 750,
            letterSpacing: "-.035em",
            lineHeight: 1.15,
          }}
        >
          {t("Trip alerts")}
        </Typography>
        <Typography sx={{ fontSize: ".875rem", color: "#D7E9DC" }}>
          {t(
            "Review delivery delays, missing evidence, and issues across your trucks and trips.",
          )}
        </Typography>
      </Box>

      <Box
        component="section"
        aria-label={t("Filter alerts by source")}
        sx={{
          display: "grid",
          gridTemplateColumns: "repeat(3, minmax(0, 1fr))",
          gap: { xs: 0.75, sm: 1.5 },
        }}
      >
        {metrics.map(({ scope: value, label, value: total, icon: Icon }) => (
          <ButtonBase
            key={value}
            type="button"
            disabled={!loaded}
            aria-pressed={scope === value}
            onClick={() => setScope(value)}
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
                ...(value === "all" &&
                  total > 0 && { bgcolor: "#F8ECD9", color: "#794310" }),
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
                {loaded ? count.format(total) : "—"}
              </Typography>
            </Box>
          </ButtonBase>
        ))}
      </Box>

      {error && (
        <Alert severity="warning">
          <ProviderMessage message={error} />
          {loaded ? t(" Showing the previously loaded alerts.") : ""}
        </Alert>
      )}

      <Box
        component="section"
        aria-labelledby="alert-queue-heading"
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
              "& > div": { mt: 0 },
            }}
          >
            <Box>
              <Typography
                id="alert-queue-heading"
                component="h2"
                sx={{ fontSize: "1.0625rem", fontWeight: 750 }}
              >
                {t("Alert queue")}
              </Typography>
              {loaded && (
                <Typography variant="caption" color="text.secondary">
                  {count.format(visible.length)}{" "}
                  {visible.length === 1 ? t("alert") : t("alerts")}{" "}
                  {filtered ? t("shown") : t("to review")}
                </Typography>
              )}
            </Box>
            <LiveData
              compact
              onRefresh={load}
              paused={loading}
              interval={60000}
            />
          </Box>
          <Box
            sx={{
              display: "grid",
              gridTemplateColumns: {
                xs: "minmax(0, 1fr)",
                sm: "minmax(0, 1fr) minmax(185px, 27%)",
              },
              gap: 1,
              mt: 1.25,
            }}
          >
            <TextField
              fullWidth
              size="small"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder={t("Trip number, truck, or problem")}
              slotProps={{
                htmlInput: { "aria-label": "Search alerts" },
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
              aria-label="Filter by issue type"
              value={kind}
              onChange={(event) => setKind(event.target.value)}
            >
              <option value="">{t("All issue types")}</option>
              {kinds.map((option) => (
                <option key={option} value={option}>
                  {labelFor(option)}
                </option>
              ))}
            </UiSelect>
          </Box>
          {filtered && (
            <Box sx={{ display: "flex", justifyContent: "flex-end", mt: 0.5 }}>
              <Button size="small" onClick={clearFilters}>
                {t("Clear filters")}
              </Button>
            </Box>
          )}
        </Box>

        {loading && !loaded ? (
          <ContentSkeleton
            variant="table"
            rows={4}
            label={t("Loading trip alerts")}
          />
        ) : pagination.rows.length ? (
          <>
            <Box
              sx={{
                ...queueRow,
                display: "none",
                py: 0.75,
                bgcolor: "#F6F8F2",
                borderTop: "1px solid",
                borderColor: "divider",
                color: "#53685C",
                fontSize: ".75rem",
                fontWeight: 700,
                [wideQueue]: { ...queueRow[wideQueue], display: "grid" },
              }}
            >
              <span>{t("Issue")}</span>
              <span>{t("Trip or truck")}</span>
              <Box component="span" sx={{ textAlign: "right" }}>
                {t("Action")}
              </Box>
            </Box>
            <Box component="ul" sx={{ m: 0, p: 0, listStyle: "none" }}>
              {pagination.rows.map((item) => (
                <AlertRow key={item.id} item={item} access={access} />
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
              {loaded && !filtered && !error ? (
                <CheckCircle2 size={21} aria-hidden />
              ) : (
                <CircleAlert size={21} aria-hidden />
              )}
            </Box>
            <Typography component="h3" sx={{ mt: 1, fontWeight: 700 }}>
              {!loaded
                ? t("Trip alerts unavailable")
                : filtered
                  ? t("No matching alerts")
                  : error
                    ? t("No alerts in the previously loaded feed")
                    : t("All clear")}
            </Typography>
            {loaded &&
              (filtered ? (
                <Button size="small" onClick={clearFilters} sx={{ mt: 0.5 }}>
                  {t("Show all alerts")}
                </Button>
              ) : (
                !error && (
                  <Typography
                    variant="body2"
                    color="text.secondary"
                    sx={{ mt: 0.5 }}
                  >
                    {t("There are no trip or truck alerts to review.")}
                  </Typography>
                )
              ))}
          </Box>
        )}
      </Box>
    </Box>
  );
}
