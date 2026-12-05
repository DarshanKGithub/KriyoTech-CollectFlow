"use client";
import { ProviderMessage } from "@/components/provider-message";
import { useLanguage, translateLabel } from "@/components/language-provider";

import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type FormEvent,
  type ReactNode,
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
  Pagination,
  TextField,
  Typography,
} from "@mui/material";
import {
  AlertTriangle,
  CheckCircle2,
  ChevronDown,
  ClipboardList,
  Clock3,
  Download,
  ScanSearch,
  Search,
  UserRound,
} from "lucide-react";
import { apiFetch } from "@/lib/api";
import { ContentSkeleton } from "@/components/content-skeleton";
import { EmptyState } from "@/components/empty-state";
import { UiSelect } from "@/components/product-ui";

type Case = {
  id: string;
  category: string;
  status: string;
  owner_id: string | null;
  owner: string | null;
  due_at: string | null;
  overdue: boolean;
  review_note: string;
  public_resolution: string;
  updated_at: string;
  evidence: {
    message?: string;
    trip_number?: string;
    order_number?: string;
    next_action?: string;
  } & Record<string, unknown>;
};
type History = {
  action: string;
  actor: string | null;
  at: string;
  details: { note?: string; previous_note?: string };
};
type Owner = { id: string; email: string };
const queues = [
  {
    value: "active",
    label: "Needs attention",
    icon: AlertTriangle,
    bgcolor: "#F8ECD9",
    color: "#794310",
  },
  {
    value: "overdue",
    label: "Overdue",
    icon: Clock3,
    bgcolor: "#F9E7E6",
    color: "#932F36",
  },
  {
    value: "unassigned",
    label: "Unassigned",
    icon: UserRound,
    bgcolor: "#E9F0F4",
    color: "#31586A",
  },
  {
    value: "closed",
    label: "Closed",
    icon: CheckCircle2,
    bgcolor: "#E2F0E5",
    color: "#174C35",
  },
] as const;
const decisions = {
  assign: "Assign owner",
  confirm: "Confirm issue",
  dismiss: "Dismiss case",
  resolve: "Resolve case",
  reopen: "Reopen case",
} as const;
type Decision = keyof typeof decisions;
const statusLabels: Record<string, string> = {
  OPEN: "Open",
  CONFIRMED: "Confirmed",
  DISMISSED: "Dismissed",
  RESOLVED: "Resolved",
};
const evidenceFields = [
  "trip_number",
  "order_number",
  "vehicle",
  "registration_number",
  "customer",
  "reference_sample_count",
  "distance_km",
  "load_kg",
  "litres_per_km",
  "baseline_litres_per_km",
  "efficiency_km_per_litre",
  "baseline_km_per_litre",
  "fuel_litres",
  "monthly_budget",
  "trip_budget",
  "trip_fuel_spend",
  "expected_efficiency_km_per_litre",
  "monthly_spend",
  "approved_monthly_spend",
  "over_budget_amount",
  "month",
  "reference_interval_count",
  "from_date",
  "to_date",
  "synthetic_demo",
  "reference_trips",
  "expected_amount",
  "approved_trip_revenue",
  "invoice_amount",
  "paid_amount",
  "outstanding_amount",
  "collection_amount",
  "reasons",
  "next_action",
];
const label = (value: string) =>
  value
    .replaceAll("_", " ")
    .toLowerCase()
    .replace(/^./, (first) => first.toUpperCase());
const timestamp = new Intl.DateTimeFormat("en-IN", {
  dateStyle: "medium",
  timeStyle: "short",
});
const date = (value: string) => timestamp.format(new Date(value));
const activeCase = (row: Case) =>
  row.status === "OPEN" || row.status === "CONFIRMED";
const decisionLabel = (action: Decision, row: Case) =>
  action === "confirm" && row.category.includes("FUEL_")
    ? "Confirm review signal"
    : decisions[action];

const number = new Intl.NumberFormat("en-IN");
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
const statusTones: Record<string, { bgcolor: string; color: string }> = {
  OPEN: { bgcolor: "#F8ECD9", color: "#794310" },
  CONFIRMED: { bgcolor: "#E9F0F4", color: "#31586A" },
  DISMISSED: { bgcolor: "#EEF0ED", color: "#48564D" },
  RESOLVED: { bgcolor: "#E2F0E5", color: "#174C35" },
};
const wide = "@container exception-center (min-width: 990px)";
const registerRow = {
  display: "grid",
  gridTemplateColumns: "repeat(2, minmax(0, 1fr))",
  alignItems: "start",
  px: { xs: 1.5, sm: 2 },
  gap: { xs: 1, sm: 1.5 },
  [wide]: {
    gridTemplateColumns:
      "minmax(0, 1.9fr) minmax(110px, .65fr) minmax(0, 1fr) minmax(140px, .9fr) 133px",
    alignItems: "center",
  },
};
const mobileLabel = {
  ...muted,
  fontSize: ".75rem",
  fontWeight: 700,
  [wide]: { display: "none" },
};

export default function ExceptionCenter() {
  const { t } = useLanguage();
  const [rows, setRows] = useState<Case[]>([]);
  const [owners, setOwners] = useState<Owner[]>([]);
  const [summary, setSummary] = useState<Record<string, number>>({});
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [queue, setQueue] = useState("active");
  const [status, setStatus] = useState("");
  const [query, setQuery] = useState("");
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [loaded, setLoaded] = useState(false);
  const [scanning, setScanning] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [selected, setSelected] = useState<Case | null>(null);
  const [history, setHistory] = useState<History[] | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState("");
  const [saving, setSaving] = useState(false);
  const [action, setAction] = useState<Decision | "">("");
  const [note, setNote] = useState("");
  const [owner, setOwner] = useState("");
  const [due, setDue] = useState("");
  const [publicReply, setPublicReply] = useState("");
  const listVersion = useRef(0);
  const detailVersion = useRef(0);

  const load = useCallback(async () => {
    const version = ++listVersion.current;
    setLoading(true);
    setError("");
    try {
      const params = new URLSearchParams({
        page: String(page),
        page_size: "50",
        queue,
        status,
        search,
      });
      const response = await apiFetch(`/fleet/exceptions?${params}`);
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || "Could not load cases.");
      if (version !== listVersion.current) return;
      const lastPage = Math.max(1, Math.ceil(data.count / 50));
      if (page > lastPage) {
        setPage(lastPage);
        return;
      }
      setRows(data.items);
      setOwners(data.owners);
      setCount(data.count);
      setSummary(data.summary || {});
      setLoaded(true);
    } catch (cause) {
      if (version === listVersion.current)
        setError(
          cause instanceof Error ? cause.message : "Could not load cases.",
        );
    } finally {
      if (version === listVersion.current) setLoading(false);
    }
  }, [page, queue, status, search]);

  useEffect(() => {
    void load();
  }, [load]);

  async function sync() {
    setScanning(true);
    setError("");
    setNotice("");
    try {
      const response = await apiFetch("/fleet/exceptions", {
        method: "POST",
        body: "{}",
      });
      const data = await response.json();
      if (!response.ok)
        throw new Error(data.error || "Could not scan for exceptions.");
      setNotice(
        data.created
          ? `Scan complete. New cases added: ${data.created}.`
          : "Scan complete. No new cases were added.",
      );
      await load();
    } catch (cause) {
      setError(
        cause instanceof Error
          ? cause.message
          : "Could not scan for exceptions.",
      );
    } finally {
      setScanning(false);
    }
  }

  async function open(row: Case) {
    const version = ++detailVersion.current;
    setSelected(row);
    setDetailLoading(true);
    setDetailError("");
    setHistory(null);
    setAction("");
    setNote("");
    try {
      const response = await apiFetch(`/fleet/exceptions/${row.id}`);
      const data: Case & { history: History[]; error?: string } =
        await response.json();
      if (!response.ok)
        throw new Error(data.error || "Could not load case details.");
      if (version !== detailVersion.current) return;
      setSelected(data);
      setHistory(data.history);
      setOwner(data.owner_id || "");
      const deadline = data.due_at ? new Date(data.due_at) : null;
      setDue(
        deadline
          ? new Date(deadline.getTime() - deadline.getTimezoneOffset() * 60000)
              .toISOString()
              .slice(0, 16)
          : "",
      );
      setPublicReply(data.public_resolution || "");
    } catch (cause) {
      if (version === detailVersion.current)
        setDetailError(
          cause instanceof Error
            ? cause.message
            : "Could not load case details.",
        );
    } finally {
      if (version === detailVersion.current) setDetailLoading(false);
    }
  }

  function closeReview() {
    detailVersion.current++;
    setSelected(null);
  }

  const needsPublicReply =
    action === "resolve" && selected?.category === "CUSTOMER_DELIVERY_DISPUTE";
  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selected || !action || !history || saving) return;
    setSaving(true);
    setDetailError("");
    setNotice("");
    try {
      const response = await apiFetch(`/fleet/exceptions/${selected.id}`, {
        method: "PATCH",
        body: JSON.stringify({
          action,
          note: note.trim(),
          expected_updated_at: selected.updated_at,
          ...(action === "assign"
            ? { owner_id: owner, due_at: new Date(due).toISOString() }
            : {}),
          ...(needsPublicReply
            ? { public_resolution: publicReply.trim() }
            : {}),
        }),
      });
      const data = await response.json();
      if (!response.ok)
        throw new Error(data.error || "Could not save the case.");
      closeReview();
      setNotice("Case updated.");
      await load();
    } catch (cause) {
      setDetailError(
        cause instanceof Error ? cause.message : "Could not save the case.",
      );
    } finally {
      setSaving(false);
    }
  }

  async function download() {
    try {
      const response = await apiFetch("/fleet/exceptions?export=csv");
      if (!response.ok) throw new Error("Could not export cases.");
      const url = URL.createObjectURL(await response.blob());
      const link = document.createElement("a");
      link.href = url;
      link.download = "fleet-exceptions.csv";
      link.click();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (cause) {
      setError(
        cause instanceof Error ? cause.message : "Could not export cases.",
      );
    }
  }

  function changeQueue(value: string) {
    setQueue(value);
    setStatus("");
    setPage(1);
  }

  const availableActions: Decision[] =
    selected && activeCase(selected)
      ? [
          "assign",
          "confirm",
          "resolve",
          "dismiss",
          ...(selected.status === "CONFIRMED" ? ["reopen" as const] : []),
        ]
      : ["reopen", "assign"];

  const controlsDisabled = scanning || saving;
  const currentQueue =
    queues.find((item) => item.value === queue)?.label || "All exceptions";
  const canSubmit = Boolean(
    action &&
    selected &&
    history &&
    note.trim() &&
    !saving &&
    !detailLoading &&
    (action !== "assign" ||
      (owners.some((item) => item.id === owner) && due)) &&
    (!needsPublicReply || publicReply.trim()),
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
        containerName: "exception-center",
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
            {t("Exception Center")}
          </Typography>
          <Typography sx={{ mt: 0.5, fontSize: ".875rem", color: "#D7E9DC" }}>
            {t(
              "Review trip, fuel, billing, and delivery issues and track them through resolution.",
            )}
          </Typography>
        </Box>
        <Box sx={{ display: "flex", flexWrap: "wrap", gap: 1 }}>
          <Button
            variant="outlined"
            startIcon={<Download size={16} aria-hidden />}
            onClick={() => void download()}
            sx={{
              color: "#FFFFFF",
              borderColor: "#86A592",
              "&:hover": { bgcolor: "#FFFFFF18" },
            }}
          >
            {t("Export all cases")}
          </Button>
          <Button
            variant="contained"
            disableElevation
            startIcon={<ScanSearch size={16} aria-hidden />}
            disabled={controlsDisabled || loading}
            onClick={() => void sync()}
            sx={{
              bgcolor: "#ECF4E9",
              color: "#193B2B",
              "&:hover": { bgcolor: "#FFFFFF" },
              "&.Mui-disabled": { bgcolor: "#FFFFFF20", color: "#CADAD0" },
            }}
          >
            {scanning ? t("Scanning…") : t("Find new exceptions")}
          </Button>
        </Box>
      </Box>

      <Box
        role="group"
        aria-label={t("Exception queues")}
        sx={{
          display: "grid",
          gridTemplateColumns: "repeat(2, minmax(0, 1fr))",
          gap: { xs: 1, sm: 1.5 },
          "@container exception-center (min-width: 640px)": {
            gridTemplateColumns: "repeat(4, minmax(0, 1fr))",
          },
        }}
      >
        {queues.map(({ value, label, icon: Icon, bgcolor, color }) => (
          <ButtonBase
            key={value}
            type="button"
            aria-pressed={queue === value}
            disabled={controlsDisabled}
            onClick={() => changeQueue(queue === value ? "" : value)}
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
                {summary[value] === undefined
                  ? "—"
                  : number.format(summary[value])}
              </Typography>
            </Box>
          </ButtonBase>
        ))}
      </Box>

      {error && (
        <Alert
          severity="error"
          action={
            <Button
              size="small"
              color="inherit"
              disabled={loading || controlsDisabled}
              onClick={() => void load()}
            >
              {t("Refresh cases")}
            </Button>
          }
        >
          <ProviderMessage message={error} />
        </Alert>
      )}
      {notice && (
        <Alert severity="success" onClose={() => setNotice("")}>
          <ProviderMessage message={notice} />
        </Alert>
      )}

      <Box
        component="section"
        aria-labelledby="exception-register"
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
              id="exception-register"
              component="h2"
              sx={{ fontSize: "1.0625rem", fontWeight: 750 }}
            >
              {currentQueue}
            </Typography>
            {!loading && loaded && (
              <Typography aria-live="polite" sx={muted}>
                {number.format(count)}
                {t(" matching ")}
                {count === 1 ? t("case") : t("cases")}
              </Typography>
            )}
          </Box>
          <Box
            component="form"
            role="search"
            aria-label={t("Search cases")}
            onSubmit={(event) => {
              event.preventDefault();
              setSearch(query.trim());
              setPage(1);
            }}
            sx={{
              flex: "1 1 400px",
              display: "flex",
              flexWrap: "wrap",
              alignItems: "center",
              justifyContent: "flex-end",
              gap: 0.75,
            }}
          >
            <TextField
              size="small"
              type="search"
              placeholder={t("Trip, order, issue, or owner")}
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              slotProps={{
                htmlInput: { "aria-label": "Search cases", maxLength: 200 },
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
                [wide]: { flex: "0 1 275px" },
              }}
            />
            <Button
              type="submit"
              variant="outlined"
              disabled={controlsDisabled}
              sx={{ minHeight: 40 }}
            >
              {t("Search")}
            </Button>
            <UiSelect
              aria-label="Case status"
              value={status}
              disabled={controlsDisabled}
              onChange={(event) => {
                setQueue("");
                setStatus(event.target.value);
                setPage(1);
              }}
            >
              <option value="">{t("All statuses")}</option>
              {Object.entries(statusLabels).map(([value, text]) => (
                <option key={value} value={value}>
                  {text}
                </option>
              ))}
            </UiSelect>
            {(query || search || status || queue) && (
              <Button
                size="small"
                disabled={controlsDisabled}
                onClick={() => {
                  setQuery("");
                  setSearch("");
                  changeQueue("");
                }}
              >
                {t("Show all cases")}
              </Button>
            )}
          </Box>
        </Box>

        {loading ? (
          <ContentSkeleton
            variant="table"
            rows={5}
            label={t("Loading exceptions")}
          />
        ) : rows.length ? (
          <Box
            role="table"
            aria-labelledby="exception-register"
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
                  "Case and shipment",
                  "Status",
                  "Owner",
                  "Deadline",
                  "Actions",
                ].map((label) => (
                  <Box key={label} role="columnheader">
                    {label}
                  </Box>
                ))}
              </Box>
            </Box>
            {rows.map((row) => (
              <ExceptionRow
                key={row.id}
                row={row}
                disabled={controlsDisabled}
                onOpen={() => void open(row)}
              />
            ))}
          </Box>
        ) : (
          <Box sx={{ borderTop: "1px solid", borderColor: "divider" }}>
            {!loaded ? (
              <EmptyState
                kind="error"
                title={t("Could not load cases")}
                actionLabel={t("Retry")}
                onAction={() => void load()}
              />
            ) : (
              <EmptyState
                kind={search ? "search" : "empty"}
                title={t("No cases in this view")}
                description={t(
                  "Choose another queue, clear your search, or scan for new exceptions.",
                )}
              />
            )}
          </Box>
        )}
        {!loading && count > 50 && (
          <Box
            sx={{
              borderTop: "1px solid",
              borderColor: "divider",
              px: 2,
              py: 1.25,
            }}
          >
            <Pagination
              aria-label={t("Exception pages")}
              count={Math.ceil(count / 50)}
              page={page}
              disabled={controlsDisabled}
              onChange={(_, value) => setPage(value)}
            />
          </Box>
        )}
      </Box>

      <Dialog
        open={Boolean(selected)}
        onClose={() => {
          if (!saving) closeReview();
        }}
        fullWidth
        maxWidth="lg"
        aria-labelledby="exception-review-title"
      >
        <DialogTitle
          id="exception-review-title"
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
            <ClipboardList size={18} aria-hidden />
          </Box>
          {selected ? label(selected.category) : t("Review exception")}
        </DialogTitle>
        <DialogContent dividers>
          {selected && (
            <Box sx={{ display: "grid", gap: 1.5, overflowWrap: "anywhere" }}>
              <Box
                sx={{
                  bgcolor: "#F6F8F3",
                  p: 1.25,
                  borderRadius: 1.75,
                  display: "flex",
                  justifyContent: "space-between",
                  flexWrap: "wrap",
                  gap: 0.75,
                }}
              >
                <Box>
                  <Typography sx={{ fontSize: ".875rem", fontWeight: 650 }}>
                    {translateLabel(selected.evidence.message, t) ||
                      t("Review the case details and choose a next step.")}
                  </Typography>
                  {selected.review_note && (
                    <Typography sx={{ ...muted, mt: 0.5 }}>
                      {t("Last review note · ")}
                      {selected.review_note}
                    </Typography>
                  )}
                </Box>
                <CaseBadge row={selected} />
              </Box>
              {selected.category.includes("FUEL_") && (
                <Alert severity="warning">
                  {t(
                    "Review the receipt, truck reading, route, load, vehicle, and credits before confirming the signal.",
                  )}
                </Alert>
              )}
              {detailError && (
                <Alert
                  severity="error"
                  action={
                    <Button
                      size="small"
                      color="inherit"
                      disabled={saving || detailLoading}
                      onClick={() => void open(selected)}
                    >
                      {t("Reload case")}
                    </Button>
                  }
                >
                  <ProviderMessage message={detailError} />
                </Alert>
              )}
              <Box
                sx={{
                  display: "grid",
                  alignItems: "start",
                  gap: 1.5,
                  gridTemplateColumns: {
                    md: "minmax(0, 1.15fr) minmax(0, 1fr)",
                  },
                }}
              >
                <Box sx={{ display: "grid", gap: 1 }}>
                  <ReviewDisclosure title={t("Case evidence")} open>
                    <Box
                      component="dl"
                      sx={{
                        m: 0,
                        display: "grid",
                        gridTemplateColumns: {
                          sm: "repeat(2, minmax(0, 1fr))",
                        },
                        gap: 0.75,
                      }}
                    >
                      {Object.entries(selected.evidence)
                        .filter(([key]) => evidenceFields.includes(key))
                        .map(([key, value]) => (
                          <Box
                            key={key}
                            sx={{
                              p: 0.875,
                              bgcolor: "#F6F8F3",
                              borderRadius: 1.5,
                            }}
                          >
                            <Typography component="dt" sx={muted}>
                              {label(key)}
                            </Typography>
                            <Typography
                              component="dd"
                              sx={{ m: 0, fontSize: ".875rem" }}
                            >
                              {Array.isArray(value)
                                ? value.join(" · ")
                                : String(value ?? "Not recorded")}
                            </Typography>
                          </Box>
                        ))}
                    </Box>
                    {!Object.keys(selected.evidence).some((key) =>
                      evidenceFields.includes(key),
                    ) && (
                      <Typography sx={muted}>
                        {t("No structured evidence recorded.")}
                      </Typography>
                    )}
                  </ReviewDisclosure>
                  {history && (
                    <ReviewDisclosure
                      title={t("Case history ({value1})", {
                        value1: String(number.format(history.length)),
                      })}
                    >
                      {history.map((entry, index) => (
                        <Box
                          key={`${entry.at}-${index}`}
                          sx={{
                            py: 0.75,
                            "& + &": {
                              borderTop: "1px solid",
                              borderColor: "divider",
                            },
                          }}
                        >
                          <Typography
                            sx={{ fontSize: ".875rem", fontWeight: 700 }}
                          >
                            {label(
                              entry.action.replace(/^FLEET_EXCEPTION_/, ""),
                            )}
                          </Typography>
                          <Typography sx={muted}>
                            {entry.actor || t("Automation")} · {date(entry.at)}
                          </Typography>
                          {(entry.details.note ||
                            entry.details.previous_note) && (
                            <Typography sx={{ fontSize: ".875rem", mt: 0.25 }}>
                              {entry.details.note ||
                                entry.details.previous_note}
                            </Typography>
                          )}
                        </Box>
                      ))}
                      {!history.length && (
                        <Typography sx={muted}>
                          {t("No decisions recorded.")}
                        </Typography>
                      )}
                    </ReviewDisclosure>
                  )}
                </Box>
                {detailLoading && (
                  <Box sx={panel}>
                    <ContentSkeleton
                      variant="table"
                      rows={3}
                      label={t("Loading case history")}
                    />
                  </Box>
                )}
                {history && (
                  <Box
                    id="exception-review-form"
                    component="form"
                    onSubmit={save}
                    sx={{
                      ...panel,
                      boxShadow: "none",
                      display: "grid",
                      alignContent: "start",
                      gap: 1.25,
                      p: 1.25,
                    }}
                  >
                    <Typography
                      component="h3"
                      sx={{ fontSize: ".9375rem", fontWeight: 750 }}
                    >
                      {t("Review decision")}
                    </Typography>
                    <TextField
                      select
                      size="small"
                      label={t("Case action")}
                      value={action}
                      disabled={saving}
                      onChange={(event) =>
                        setAction(event.target.value as Decision | "")
                      }
                    >
                      <MenuItem value="">{t("Choose an action")}</MenuItem>
                      {availableActions.map((value) => (
                        <MenuItem key={value} value={value}>
                          {decisionLabel(value, selected)}
                        </MenuItem>
                      ))}
                    </TextField>
                    {action === "assign" && (
                      <Box
                        sx={{
                          display: "grid",
                          gridTemplateColumns: {
                            sm: "repeat(2, minmax(0, 1fr))",
                          },
                          gap: 1.25,
                        }}
                      >
                        <TextField
                          select
                          size="small"
                          fullWidth
                          required
                          label={t("Owner")}
                          value={owner}
                          onChange={(event) => setOwner(event.target.value)}
                        >
                          {owner &&
                            !owners.some((item) => item.id === owner) && (
                              <MenuItem disabled value={owner}>
                                {selected.owner || t("Unavailable owner")}
                              </MenuItem>
                            )}
                          {owners.map((item) => (
                            <MenuItem key={item.id} value={item.id}>
                              {item.email}
                            </MenuItem>
                          ))}
                        </TextField>
                        <TextField
                          required
                          size="small"
                          fullWidth
                          type="datetime-local"
                          label={t("Deadline")}
                          value={due}
                          onChange={(event) => setDue(event.target.value)}
                          slotProps={{ inputLabel: { shrink: true } }}
                        />
                      </Box>
                    )}
                    {action && (
                      <TextField
                        size="small"
                        required
                        multiline
                        minRows={2}
                        label={t("Review note")}
                        value={note}
                        onChange={(event) => setNote(event.target.value)}
                        slotProps={{ htmlInput: { maxLength: 1000 } }}
                      />
                    )}
                    {needsPublicReply && (
                      <TextField
                        required
                        size="small"
                        multiline
                        minRows={2}
                        label={t("Response for the customer")}
                        helperText={t(
                          "The customer can see this response after you resolve the case.",
                        )}
                        value={publicReply}
                        onChange={(event) => setPublicReply(event.target.value)}
                        slotProps={{ htmlInput: { maxLength: 1000 } }}
                      />
                    )}
                  </Box>
                )}
              </Box>
            </Box>
          )}
        </DialogContent>
        <DialogActions sx={{ px: 3, py: 1.5 }}>
          <Button disabled={saving} onClick={closeReview}>
            {t("Close")}
          </Button>
          {action && selected && (
            <Button
              type="submit"
              form="exception-review-form"
              variant="contained"
              disableElevation
              disabled={!canSubmit}
            >
              {saving ? t("Saving…") : decisionLabel(action, selected)}
            </Button>
          )}
        </DialogActions>
      </Dialog>
    </Box>
  );
}

function CaseBadge({ row }: { row: Case }) {
  const tone = statusTones[row.status] ?? statusTones.DISMISSED;
  return (
    <Chip
      size="small"
      label={statusLabels[row.status] || label(row.status)}
      sx={{ ...tone, fontWeight: 700 }}
    />
  );
}

function ExceptionRow({
  row,
  disabled,
  onOpen,
}: {
  row: Case;
  disabled: boolean;
  onOpen: () => void;
}) {
  const { t } = useLanguage();
  const shipment = [
    row.evidence.trip_number && `Trip ${row.evidence.trip_number}`,
    row.evidence.order_number && `Order ${row.evidence.order_number}`,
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
            <ClipboardList size={17} aria-hidden />
          </Box>
          <Box sx={{ minWidth: 0 }}>
            <Typography sx={{ fontSize: ".9375rem", fontWeight: 750 }}>
              {label(row.category)}
            </Typography>
            {row.evidence.message && (
              <Typography sx={{ fontSize: ".8125rem", mt: 0.25 }}>
                <ProviderMessage message={row.evidence.message} />
              </Typography>
            )}
            {shipment && <Typography sx={muted}>{shipment}</Typography>}
            {Boolean(row.evidence.synthetic_demo) && (
              <Chip
                size="small"
                variant="outlined"
                label={t("Simulation")}
                sx={{ mt: 0.5 }}
              />
            )}
          </Box>
        </Box>
        <Box role="cell">
          <Typography aria-hidden sx={{ ...mobileLabel, mb: 0.25 }}>
            {t("Status")}
          </Typography>
          <CaseBadge row={row} />
        </Box>
        <Box role="cell">
          <Typography aria-hidden sx={mobileLabel}>
            {t("Owner")}
          </Typography>
          <Typography
            sx={{
              fontSize: ".875rem",
              fontWeight: 650,
              color: row.owner ? "inherit" : "#53685C",
            }}
          >
            {row.owner || t("Unassigned")}
          </Typography>
        </Box>
        <Box role="cell">
          <Typography aria-hidden sx={mobileLabel}>
            {t("Deadline")}
          </Typography>
          {row.due_at ? (
            <Typography
              component="time"
              dateTime={row.due_at}
              sx={{
                ...muted,
                display: "block",
                color: row.overdue ? "#932F36" : muted.color,
              }}
            >
              {date(row.due_at)}
            </Typography>
          ) : (
            <Typography sx={muted}>{t("No deadline")}</Typography>
          )}
          {row.overdue && (
            <Chip
              size="small"
              label={t("Overdue")}
              sx={{
                mt: 0.35,
                bgcolor: "#F9E7E6",
                color: "#932F36",
                fontWeight: 700,
              }}
            />
          )}
        </Box>
        <Box role="cell">
          <Button
            variant="outlined"
            size="small"
            aria-haspopup="dialog"
            disabled={disabled}
            onClick={onOpen}
          >
            {activeCase(row) ? t("Review case") : t("View case")}
          </Button>
        </Box>
      </Box>
      {activeCase(row) && row.evidence.next_action && (
        <Box role="row" sx={{ px: { xs: 1.5, sm: 2 }, pb: 1 }}>
          <Typography
            role="cell"
            aria-colspan={5}
            sx={{
              ...muted,
              px: 1,
              py: 0.6,
              borderRadius: 1.5,
              bgcolor: "#F6F8F3",
            }}
          >
            <strong>{t("Suggested next step")}</strong> ·{" "}
            {row.evidence.next_action}
          </Typography>
        </Box>
      )}
    </Box>
  );
}

function ReviewDisclosure({
  title,
  open,
  children,
}: {
  title: string;
  open?: boolean;
  children: ReactNode;
}) {
  return (
    <Box
      component="details"
      open={open}
      sx={{
        ...panel,
        boxShadow: "none",
        overflow: "hidden",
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
          px: 1.25,
          py: 0.9,
          color: "#214735",
          fontSize: ".875rem",
          fontWeight: 750,
          cursor: "pointer",
          "&::-webkit-details-marker": { display: "none" },
          "&:hover": { bgcolor: "#F4F7F1" },
          "&:focus-visible": {
            outline: "2px solid #16734A",
            outlineOffset: -2,
          },
        }}
      >
        {title}
        <ChevronDown size={16} aria-hidden />
      </Box>
      <Box sx={{ p: 1.25, borderTop: "1px solid", borderColor: "divider" }}>
        {children}
      </Box>
    </Box>
  );
}
