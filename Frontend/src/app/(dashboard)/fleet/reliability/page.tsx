"use client";
import { ProviderMessage } from "@/components/provider-message";
import { useLanguage } from "@/components/language-provider";

import { useCallback, useEffect, useState, type FormEvent } from "react";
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
  AlertTriangle,
  ChevronDown,
  RefreshCw,
  Search,
  ShieldAlert,
  Truck,
  Wrench,
} from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useListPagination } from "@/components/list-pagination";
import { ContentSkeleton } from "@/components/content-skeleton";
import { EmptyState } from "@/components/empty-state";

type Vehicle = {
  vehicle_id: string;
  registration_number: string;
  maintenance_cost: string;
  cost_per_km: string | null;
  downtime_hours: number;
  failure_counts: Record<string, number>;
  assignment_risk_reasons: string[];
  basis: string;
  fuel_efficiency: {
    fill_record_count: number;
    undated_fill_count: number;
    interval_count: number;
    latest_efficiency_km_per_litre: string | null;
    status: "CALCULATED" | "REVIEW_REQUIRED" | "INSUFFICIENT_DATA";
    intervals: {
      from_date: string;
      to_date: string;
      distance_km: string | null;
      fuel_litres: string | null;
      efficiency_km_per_litre: string | null;
      status: string;
    }[];
    basis: string;
  };
  odometer_integrity: {
    status: "CONSISTENT" | "REVIEW_REQUIRED" | "INSUFFICIENT_DATA";
    event_count: number;
    latest_reading_km: string | null;
    issues: {
      evidence: string;
      previous_evidence: string;
      reading_km: string;
      previous_reading_km: string;
      message: string;
    }[];
  };
};
const currency = new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
});
const number = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 2 });
const money = (value: string) => currency.format(Number(value));
type TruckProfile = Vehicle & {
  vehicle_type?: string;
  capacity?: string | null;
  capacity_unit?: string;
};
const filters = [
  {
    value: "attention",
    label: "Needs attention",
    icon: AlertTriangle,
    tone: { bgcolor: "#F8ECD9", color: "#794310" },
  },
  {
    value: "dispatch",
    label: "Dispatch risks",
    icon: ShieldAlert,
    tone: { bgcolor: "#F9E7E6", color: "#932F36" },
  },
  { value: "all", label: "All trucks", icon: Truck, tone: {} },
] as const;
type Filter = (typeof filters)[number]["value"];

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
const wide = "@container fleet-reliability (min-width: 900px)";
const registerColumns = "minmax(0, 1.65fr) repeat(4, minmax(0, 1fr)) 150px";
const metricLabels = [
  "Maintenance cost",
  "Cost per km",
  "Fuel efficiency",
  "Downtime",
];

function reasonsFor(row: Vehicle) {
  const reasons = [...row.assignment_risk_reasons];
  if (
    row.odometer_integrity?.status === "REVIEW_REQUIRED" &&
    !reasons.some((reason) => /out of sequence/i.test(reason))
  ) {
    reasons.push("Truck readings are out of sequence.");
  }
  if (row.fuel_efficiency?.status === "REVIEW_REQUIRED")
    reasons.push(
      "Fuel fill records are incomplete. Check litres, fill type, date, and truck reading.",
    );
  return reasons;
}

export default function Reliability() {
  const { t } = useLanguage();
  const [rows, setRows] = useState<TruckProfile[]>([]);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(true);
  const [loaded, setLoaded] = useState(false);
  const [busy, setBusy] = useState(false);
  const [filter, setFilter] = useState<Filter>("attention");
  const [search, setSearch] = useState("");
  const [profileId, setProfileId] = useState("");
  const [profileError, setProfileError] = useState("");
  const profile = rows.find((row) => row.vehicle_id === profileId);
  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const response = await apiFetch("/fleet/reliability");
      const data = await response.json();
      if (!response.ok)
        throw new Error(data.error || "Could not load reliability data.");
      setRows(data.vehicles);
      setLoaded(true);
    } catch (cause) {
      setError(
        cause instanceof Error
          ? cause.message
          : "Could not load reliability data.",
      );
    } finally {
      setLoading(false);
    }
  }, []);
  useEffect(() => {
    void load();
  }, [load]);
  async function configure(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!profile || busy || loading) return;
    setBusy(true);
    setMessage("");
    setProfileError("");
    const form = event.currentTarget;
    const data = Object.fromEntries(new FormData(form).entries());
    try {
      const response = await apiFetch(`/fleet/vehicles/${profile.vehicle_id}`, {
        method: "PATCH",
        body: JSON.stringify(data),
      });
      const result = await response.json();
      if (!response.ok)
        throw new Error(
          result.error || "Could not save vehicle compatibility.",
        );
      setProfileId("");
      setMessage("Truck assignment profile saved.");
      await load();
    } catch (cause) {
      setProfileError(
        cause instanceof Error
          ? cause.message
          : "Could not save vehicle compatibility.",
      );
    } finally {
      setBusy(false);
    }
  }
  const trucks = rows.map((row) => ({ row, reasons: reasonsFor(row) }));
  const counts = {
    attention: trucks.filter((item) => item.reasons.length).length,
    dispatch: rows.filter((row) => row.assignment_risk_reasons.length).length,
    all: rows.length,
  };
  const query = search.trim().toLowerCase();
  const filtered = trucks
    .filter(
      ({ row, reasons }) =>
        (filter === "all" ||
          (filter === "dispatch"
            ? row.assignment_risk_reasons.length > 0
            : reasons.length > 0)) &&
        [row.registration_number, ...reasons]
          .join(" ")
          .toLowerCase()
          .includes(query),
    )
    .sort(
      (a, b) => Number(b.reasons.length > 0) - Number(a.reasons.length > 0),
    );
  const page = useListPagination(
    filtered,
    `${filter}:${search}`,
    "Truck reliability records",
  );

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
        containerName: "fleet-reliability",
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
            {t("Fleet Reliability")}
          </Typography>
          <Typography sx={{ mt: 0.5, fontSize: ".875rem", color: "#D7E9DC" }}>
            {t(
              "Review truck readiness, maintenance costs, downtime, and the records behind each flag.",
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
          {loading && loaded ? t("Refreshing…") : t("Refresh")}
        </Button>
      </Box>

      <Box
        role="group"
        aria-label={t("Truck health filters")}
        sx={{
          display: "grid",
          gridTemplateColumns: "repeat(2, minmax(0, 1fr))",
          gap: { xs: 1, sm: 1.5 },
          "@container fleet-reliability (min-width: 490px)": {
            gridTemplateColumns: "repeat(3, minmax(0, 1fr))",
          },
        }}
      >
        {filters.map(({ value, label, icon: Icon, tone }) => (
          <ButtonBase
            key={value}
            type="button"
            disabled={!loaded}
            aria-pressed={filter === value}
            onClick={() => setFilter(value)}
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
                ...tone,
              }}
            >
              <Icon size={17} aria-hidden />
            </Box>
            <Box component="span">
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
                {loaded ? number.format(counts[value]) : "—"}
              </Typography>
            </Box>
          </ButtonBase>
        ))}
      </Box>

      {error && (
        <Alert severity={loaded ? "warning" : "error"}>
          <ProviderMessage message={error} />
          {loaded ? t(" Showing the previously loaded truck records.") : ""}
        </Alert>
      )}
      {message && (
        <Alert severity="success" onClose={() => setMessage("")}>
          <ProviderMessage message={message} />
        </Alert>
      )}

      <Box
        component="section"
        aria-labelledby="reliability-register"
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
              id="reliability-register"
              component="h2"
              sx={{ fontSize: "1.0625rem", fontWeight: 750 }}
            >
              {t("Truck reliability register")}
            </Typography>
            {loaded && (
              <Typography aria-live="polite" sx={muted}>
                {number.format(filtered.length)}{" "}
                {filtered.length === 1 ? t("truck") : t("trucks")} ·{" "}
                {filters.find((item) => item.value === filter)?.label}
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
              placeholder={t("Registration or reason")}
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              slotProps={{
                htmlInput: { "aria-label": "Search trucks" },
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
                [wide]: { flex: "0 1 290px" },
              }}
            />
            {query && (
              <Button size="small" onClick={() => setSearch("")}>
                {t("Clear search")}
              </Button>
            )}
          </Box>
        </Box>

        {loading && !loaded ? (
          <ContentSkeleton
            variant="table"
            rows={5}
            label={t("Loading fleet reliability")}
          />
        ) : page.rows.length ? (
          <>
            <Box
              aria-hidden
              sx={{
                display: "none",
                [wide]: {
                  display: "grid",
                  gridTemplateColumns: registerColumns,
                },
                gap: 1.25,
                px: 2,
                py: 0.9,
                bgcolor: "#F4F7F1",
                borderTop: "1px solid",
                borderColor: "divider",
                color: "#53685C",
                fontSize: ".8125rem",
                fontWeight: 700,
              }}
            >
              {["Truck", ...metricLabels, "Actions"].map((label) => (
                <Box key={label}>{label}</Box>
              ))}
            </Box>
            {page.rows.map(({ row, reasons }) => (
              <TruckReliabilityRow
                key={row.vehicle_id}
                row={row}
                reasons={reasons}
                busy={loading || busy}
                onProfile={() => {
                  setProfileError("");
                  setProfileId(row.vehicle_id);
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
                title={t("Could not load truck records")}
                actionLabel={t("Retry")}
                onAction={() => void load()}
              />
            ) : !rows.length ? (
              <EmptyState
                title={t("No truck records yet")}
                description={t(
                  "Add trucks and record their maintenance and readings to see their reliability here.",
                )}
              />
            ) : query ? (
              <EmptyState
                kind="search"
                title={t("No matching trucks")}
                description={t("Try another registration or reason.")}
              />
            ) : (
              <EmptyState
                title={t("No trucks flagged in this view")}
                description={t("Open All trucks to review the full fleet.")}
                actionLabel={t("Show all trucks")}
                onAction={() => setFilter("all")}
              />
            )}
          </Box>
        )}
      </Box>

      <Dialog
        open={Boolean(profile)}
        onClose={() => {
          if (!busy) setProfileId("");
        }}
        fullWidth
        maxWidth="sm"
        aria-labelledby="truck-profile-title"
      >
        <DialogTitle
          id="truck-profile-title"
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
            <Wrench size={18} aria-hidden />
          </Box>
          {t("Truck assignment profile")}
        </DialogTitle>
        <DialogContent dividers>
          {profile && (
            <Box
              component="form"
              key={profile.vehicle_id}
              id="truck-profile-form"
              onSubmit={configure}
              sx={{
                display: "grid",
                gridTemplateColumns: {
                  xs: "minmax(0, 1fr)",
                  sm: "repeat(2, minmax(0, 1fr))",
                },
                gap: 1.5,
              }}
            >
              <Box sx={{ gridColumn: "1 / -1" }}>
                <Typography sx={{ fontSize: ".9375rem", fontWeight: 750 }}>
                  {profile.registration_number}
                </Typography>
                <Typography sx={muted}>
                  {t(
                    "Set the truck type and capacity used when planning loads.",
                  )}
                </Typography>
              </Box>
              {profileError && (
                <Alert severity="error" sx={{ gridColumn: "1 / -1" }}>
                  <ProviderMessage message={profileError} />
                </Alert>
              )}
              <TextField
                select
                size="small"
                name="vehicle_type"
                required
                label={t("Vehicle type")}
                defaultValue={profile.vehicle_type || ""}
                sx={{ gridColumn: "1 / -1" }}
              >
                {[
                  ["LCV", "LCV"],
                  ["RIGID", "Rigid"],
                  ["TRAILER", "Trailer"],
                  ["TANKER", "Tanker"],
                  ["REFRIGERATED", "Refrigerated"],
                ].map(([value, label]) => (
                  <MenuItem key={value} value={value}>
                    {label}
                  </MenuItem>
                ))}
              </TextField>
              <TextField
                size="small"
                name="capacity"
                required
                label={t("Load capacity")}
                type="number"
                defaultValue={profile.capacity ?? ""}
                slotProps={{ htmlInput: { min: 0.001, step: 0.001 } }}
              />
              <TextField
                select
                size="small"
                name="capacity_unit"
                required
                label={t("Capacity unit")}
                defaultValue={profile.capacity_unit || ""}
              >
                {[
                  ["TONNE", "tonne"],
                  ["KG", "kg"],
                  ["CBM", "m³"],
                  ["PALLET", "pallet"],
                ].map(([value, label]) => (
                  <MenuItem key={value} value={value}>
                    {label}
                  </MenuItem>
                ))}
              </TextField>
            </Box>
          )}
        </DialogContent>
        <DialogActions sx={{ px: 3, py: 1.5 }}>
          <Button disabled={busy} onClick={() => setProfileId("")}>
            {t("Cancel")}
          </Button>
          <Button
            type="submit"
            form="truck-profile-form"
            variant="contained"
            disableElevation
            disabled={busy || loading}
          >
            {busy ? t("Saving…") : t("Save profile")}
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
}

function TruckReliabilityRow({
  row,
  reasons,
  busy,
  onProfile,
}: {
  row: TruckProfile;
  reasons: string[];
  busy: boolean;
  onProfile: () => void;
}) {
  const { t } = useLanguage();
  const dispatchRisk = row.assignment_risk_reasons.length > 0;
  const status = dispatchRisk
    ? { label: "Review before dispatch", bgcolor: "#F8ECD9", color: "#794310" }
    : reasons.length
      ? {
          label: "Check fuel or truck readings",
          bgcolor: "#E9F0F4",
          color: "#31586A",
        }
      : { label: "No issues flagged", bgcolor: "#E2F0E5", color: "#174C35" };
  const fuel = row.fuel_efficiency?.latest_efficiency_km_per_litre;
  const metrics = [
    money(row.maintenance_cost),
    row.cost_per_km ? money(row.cost_per_km) : "Unavailable",
    fuel ? `${fuel} km/L` : "Unavailable",
    `${number.format(row.downtime_hours)} hr`,
  ];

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
          display: "grid",
          gridTemplateColumns: "repeat(2, minmax(0, 1fr))",
          alignItems: "center",
          gap: 1.25,
          px: { xs: 1.5, sm: 2 },
          py: 1.25,
          [wide]: { gridTemplateColumns: registerColumns },
        }}
      >
        <Box
          sx={{
            display: "flex",
            alignItems: "center",
            gap: 0.75,
            gridColumn: "1 / -1",
            [wide]: { gridColumn: "auto" },
          }}
        >
          <Box sx={iconTile}>
            <Truck size={17} aria-hidden />
          </Box>
          <Box sx={{ minWidth: 0 }}>
            <Typography
              component="h3"
              sx={{ fontSize: ".9375rem", fontWeight: 750 }}
            >
              {row.registration_number}
            </Typography>
            <Chip
              size="small"
              label={status.label}
              sx={{
                mt: 0.25,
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
        </Box>
        {metrics.map((value, index) => (
          <Box key={metricLabels[index]} sx={{ minWidth: 0 }}>
            <Typography
              sx={{
                ...muted,
                [wide]: {
                  position: "absolute",
                  width: "1px",
                  height: "1px",
                  overflow: "hidden",
                  clipPath: "inset(50%)",
                },
              }}
            >
              {metricLabels[index]}
            </Typography>
            <Typography
              sx={{
                fontSize: ".875rem",
                fontWeight: 750,
                fontVariantNumeric: "tabular-nums",
                color: value === "Unavailable" ? "#53685C" : "inherit",
              }}
            >
              {value}
            </Typography>
            {index === 2 && fuel && (
              <Typography sx={muted}>
                {t("Latest valid full-to-full")}
              </Typography>
            )}
          </Box>
        ))}
        <Button
          variant="outlined"
          size="small"
          startIcon={<Wrench size={15} aria-hidden />}
          disabled={busy}
          aria-haspopup="dialog"
          onClick={onProfile}
          sx={{
            gridColumn: "1 / -1",
            justifySelf: "start",
            [wide]: { gridColumn: "auto" },
          }}
        >
          {t("Assignment profile")}
        </Button>
      </Box>

      {reasons.length > 0 && (
        <Box
          component="ul"
          aria-label={t("Issues to review")}
          sx={{
            mt: 0,
            mb: 0.75,
            mx: { xs: 1.5, sm: 2 },
            py: 0.75,
            pr: 1.25,
            pl: 3.5,
            listStyle: "disc",
            borderRadius: 1.5,
            bgcolor: dispatchRisk ? "#FDF5E8" : "#F1F5F8",
            color: dispatchRisk ? "#794310" : "#31586A",
          }}
        >
          {reasons.map((reason, index) => (
            <Typography
              component="li"
              key={`${reason}-${index}`}
              sx={{ fontSize: ".8125rem", "& + &": { mt: 0.35 } }}
            >
              {reason}
            </Typography>
          ))}
        </Box>
      )}
      <Box
        component="details"
        sx={{ "&[open] summary svg": { transform: "rotate(180deg)" } }}
      >
        <Box
          component="summary"
          sx={{
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            gap: 0.75,
            px: { xs: 1.5, sm: 2 },
            py: 0.75,
            listStyle: "none",
            cursor: "pointer",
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
          {t("Maintenance, fuel, and odometer details ")}
          <ChevronDown size={16} aria-hidden />
        </Box>
        <ReliabilityDetails row={row} />
      </Box>
    </Box>
  );
}

function ReliabilityDetails({ row }: { row: TruckProfile }) {
  const { t } = useLanguage();
  const odometer = row.odometer_integrity;
  const fuel = row.fuel_efficiency;
  const failures = Object.entries(row.failure_counts)
    .map(([code, count]) => `${code}: ${count}`)
    .join(" · ");
  return (
    <Box
      sx={{
        display: "grid",
        gap: 1,
        px: { xs: 1.5, sm: 2 },
        py: 1.25,
        bgcolor: "#F6F8F3",
        borderTop: "1px solid",
        borderColor: "divider",
      }}
    >
      <Box
        sx={{
          display: "grid",
          gap: 1,
          [wide]: { gridTemplateColumns: "repeat(2, minmax(0, 1fr))" },
        }}
      >
        <Box sx={{ ...panel, p: 1.25 }}>
          <Typography
            component="h4"
            sx={{ fontSize: ".875rem", fontWeight: 750 }}
          >
            {t("Maintenance and odometer")}
          </Typography>
          <Typography sx={{ ...muted, mt: 0.5 }}>
            {t("Recorded failures · ")}
            {failures || t("No coded failures")}
          </Typography>
          {odometer?.latest_reading_km != null && (
            <Typography sx={muted}>
              {t("Latest reading · ")}
              {number.format(Number(odometer.latest_reading_km))}
              {t(" km")}
            </Typography>
          )}
          {odometer?.status === "REVIEW_REQUIRED" && (
            <Alert severity="warning" sx={{ mt: 1 }}>
              <strong>{t("Odometer sequence needs review.")}</strong>
              {odometer.issues.slice(0, 3).map((issue, index) => (
                <Typography
                  key={`${issue.evidence}-${index}`}
                  sx={{ fontSize: ".8125rem", mt: 0.5 }}
                >
                  {issue.evidence}: {issue.reading_km}
                  {t(" km follows ")}
                  {issue.previous_evidence}
                  {t(" at ")}
                  {issue.previous_reading_km}
                  {t(" km.")}
                </Typography>
              ))}
              <Typography sx={{ fontSize: ".8125rem", mt: 0.5 }}>
                {t(
                  "Distance and cost per km are withheld until conflicting readings are reviewed.",
                )}
              </Typography>
            </Alert>
          )}
          {odometer?.status === "INSUFFICIENT_DATA" && (
            <Typography sx={{ ...muted, mt: 0.5 }}>
              {t("More odometer history is needed to check reading order.")}
            </Typography>
          )}
          <Typography sx={{ ...muted, mt: 0.75 }}>{row.basis}</Typography>
        </Box>

        <Box sx={{ ...panel, p: 1.25 }}>
          <Typography
            component="h4"
            sx={{ fontSize: ".875rem", fontWeight: 750 }}
          >
            {t("Fuel history")}
          </Typography>
          {fuel?.status === "REVIEW_REQUIRED" && (
            <Alert severity="info" sx={{ mt: 0.75 }}>
              {t(
                "Review fill type, litres, date, and odometer for the incomplete intervals. Efficiency is available for valid full-to-full intervals.",
              )}
            </Alert>
          )}
          {fuel?.status === "INSUFFICIENT_DATA" && (
            <Typography sx={{ ...muted, mt: 0.5 }}>
              {t(
                "Full-to-full fuel efficiency needs two recorded full fills with odometer readings and approved fuel records between them.",
              )}
            </Typography>
          )}
          {fuel?.intervals.length > 0 && (
            <Box sx={{ mt: 0.75 }}>
              <Typography sx={{ ...muted, fontWeight: 700 }}>
                {t("Recent full-to-full intervals")}
              </Typography>
              {fuel.intervals
                .slice()
                .reverse()
                .map((interval, index) => (
                  <Box
                    key={`${interval.from_date}-${interval.to_date}-${index}`}
                    sx={{
                      display: "flex",
                      flexWrap: "wrap",
                      justifyContent: "space-between",
                      gap: 0.75,
                      borderTop: "1px solid",
                      borderColor: "divider",
                      py: 0.5,
                    }}
                  >
                    <Typography sx={muted}>
                      {interval.from_date} → {interval.to_date} ·{" "}
                      {interval.distance_km ?? "—"}
                      {t(" km · ")}
                      {interval.fuel_litres ?? "—"} L
                    </Typography>
                    <Typography sx={{ fontSize: ".8125rem", fontWeight: 700 }}>
                      {interval.efficiency_km_per_litre
                        ? t("{value1} km/L", {
                            value1: String(interval.efficiency_km_per_litre),
                          })
                        : t("Review required")}
                    </Typography>
                  </Box>
                ))}
            </Box>
          )}
        </Box>
      </Box>
    </Box>
  );
}
