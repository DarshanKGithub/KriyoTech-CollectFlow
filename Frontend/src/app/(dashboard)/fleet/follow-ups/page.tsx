"use client";
import { ProviderMessage } from "@/components/provider-message";
import { useLanguage, translateLabel } from "@/components/language-provider";

import {
  Alert,
  Box,
  Button,
  ButtonBase,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  InputAdornment,
  TextField,
  Typography,
} from "@mui/material";
import NextLink from "next/link";
import {
  ArrowUpRight,
  CheckCircle2,
  CircleAlert,
  ClipboardList,
  Clock3,
  Play,
  RefreshCw,
  Search,
} from "lucide-react";
import { useCallback, useContext, useEffect, useState } from "react";
import { ContentSkeleton } from "@/components/content-skeleton";
import { useListPagination } from "@/components/list-pagination";
import { WorkspaceAccessContext } from "@/components/workspace-access-context";
import { apiFetch } from "@/lib/api";
import { apiError } from "@/lib/finance";
import { canShowNavigation } from "@/lib/navigation-access";

type FollowUp = {
  id: string;
  trip_number?: string | null;
  truck?: string | null;
  driver_name?: string | null;
  category: string;
  description: string;
  due_at: string | null;
  status: string;
  resolution_note: string;
};
type Filter = "" | "OPEN" | "IN_PROGRESS" | "OVERDUE";
type FollowUpAction = "start" | "resolve" | "waive";
type Decision = { item: FollowUp; action: "resolve" | "waive" };

const categories: Record<string, string> = {
  MISSING_RECEIPT: "Receipt missing",
  BUDGET_VARIANCE: "Cost over budget",
  DELAY: "Trip delay",
  CUSTOMER_UNAVAILABLE: "Customer unavailable",
  VEHICLE_ISSUE: "Truck issue",
  CARGO_ISSUE: "Cargo issue",
  ROUTE_ISSUE: "Route issue",
  OTHER: "Other issue",
};
const actionStatus = {
  start: "IN_PROGRESS",
  resolve: "RESOLVED",
  waive: "WAIVED",
};
const outcome = {
  start: "Work started.",
  resolve: "Follow-up resolved.",
  waive: "Follow-up waived.",
};
const workRoles = new Set([
  "OWNER",
  "FINANCE",
  "PURCHASE",
  "FLEET",
  "APPROVER",
]);
const reviewRoles = new Set(["OWNER", "FINANCE", "APPROVER"]);
const count = new Intl.NumberFormat("en-IN");
const dueFormat = new Intl.DateTimeFormat("en-IN", {
  dateStyle: "medium",
  timeStyle: "short",
});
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
const wideQueue = "@container trip-follow-ups (min-width: 880px)";
const queueRow = {
  display: "grid",
  gridTemplateColumns: "repeat(2, minmax(0, 1fr))",
  alignItems: "start",
  gap: { xs: 1, sm: 1.5 },
  px: { xs: 1.5, sm: 2 },
  [wideQueue]: {
    gridTemplateColumns:
      "minmax(0, 1.5fr) minmax(140px, .85fr) minmax(120px, .7fr) 12rem",
  },
};

function categoryName(category: string) {
  const key = category.replace(/^(DRIVER|DISPATCH)_/, "");
  return (
    categories[key] ||
    key
      .replaceAll("_", " ")
      .toLowerCase()
      .replace(/^./, (letter) => letter.toUpperCase())
  );
}

export default function TripFollowUpsPage() {
  const { t } = useLanguage();
  const access = useContext(WorkspaceAccessContext);
  const canWork = workRoles.has(access?.role ?? "");
  const canWaive = reviewRoles.has(access?.role ?? "");
  const canOpenTrips = canShowNavigation("/fleet/trips", access);
  const [items, setItems] = useState<FollowUp[]>([]);
  const [loading, setLoading] = useState(true);
  const [loaded, setLoaded] = useState(false);
  const [loadError, setLoadError] = useState("");
  const [actionError, setActionError] = useState("");
  const [notice, setNotice] = useState("");
  const [saving, setSaving] = useState("");
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState<Filter>("");
  const [decision, setDecision] = useState<Decision | null>(null);
  const [note, setNote] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const response = await apiFetch("/fleet/follow-ups");
      const body = await response.json();
      if (!response.ok)
        throw new Error(apiError(body, "Could not load trip follow-ups."));
      if (!Array.isArray(body))
        throw new Error("The follow-up queue returned an unexpected response.");
      setItems(body);
      setLoaded(true);
      setLoadError("");
    } catch (error) {
      setLoadError(
        error instanceof Error
          ? error.message
          : "Could not load trip follow-ups.",
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  async function update(item: FollowUp, action: FollowUpAction, reason = "") {
    if (
      saving ||
      !canWork ||
      (action === "waive" && (!canWaive || !reason.trim()))
    )
      return;
    setSaving(item.id);
    setActionError("");
    setNotice("");
    try {
      const response = await apiFetch("/fleet/follow-ups/" + item.id, {
        method: "PATCH",
        body: JSON.stringify({ action, note: reason.trim() }),
      });
      const body = await response.json().catch(() => null);
      if (!response.ok)
        throw new Error(apiError(body, "Could not update this follow-up."));
      setItems((previous) =>
        previous.map((row) =>
          row.id !== item.id
            ? row
            : body?.id === item.id
              ? (body as FollowUp)
              : {
                  ...row,
                  status: actionStatus[action],
                  resolution_note: reason.trim(),
                },
        ),
      );
      setDecision(null);
      setNotice(outcome[action]);
    } catch (error) {
      setActionError(
        error instanceof Error
          ? error.message
          : "Could not update this follow-up.",
      );
    } finally {
      setSaving("");
    }
  }

  function openDecision(item: FollowUp, action: Decision["action"]) {
    setActionError("");
    setNote("");
    setDecision({ item, action });
  }

  function clearFilters() {
    setQuery("");
    setFilter("");
  }

  const now = Date.now();
  const overdue = (item: FollowUp) =>
    Boolean(item.due_at && Date.parse(item.due_at) < now);
  const open = items.filter(
    (item) => item.status === "OPEN" || item.status === "IN_PROGRESS",
  );
  const search = query.trim().toLowerCase();
  const visible = open.filter((item) => {
    const matchesStatus =
      !filter ||
      (filter === "OVERDUE" ? overdue(item) : item.status === filter);
    return (
      matchesStatus &&
      (!search ||
        [
          categoryName(item.category),
          item.description,
          item.trip_number,
          item.truck,
          item.driver_name,
        ].some((value) => value?.toLowerCase().includes(search)))
    );
  });
  const page = useListPagination(
    visible,
    filter + ":" + query,
    "Trip follow-ups pagination",
  );
  const filtered = Boolean(search || filter);
  const metrics = [
    {
      label: "Open follow-ups",
      filter: "" as const,
      value: open.length,
      icon: ClipboardList,
    },
    {
      label: "Not started",
      filter: "OPEN" as const,
      value: open.filter((item) => item.status === "OPEN").length,
      icon: Play,
    },
    {
      label: "In progress",
      filter: "IN_PROGRESS" as const,
      value: open.filter((item) => item.status === "IN_PROGRESS").length,
      icon: Clock3,
    },
    {
      label: "Overdue",
      filter: "OVERDUE" as const,
      value: open.filter(overdue).length,
      icon: CircleAlert,
      warning: true,
    },
  ];
  const waiving = decision?.action === "waive";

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
        containerName: "trip-follow-ups",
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
          {t("Trip follow-ups")}
        </Typography>
        <Typography sx={{ fontSize: ".875rem", color: "#D7E9DC" }}>
          {t(
            "Track open issues, prioritize overdue work, and record how each follow-up was handled.",
          )}
        </Typography>
      </Box>

      <Box
        component="section"
        aria-label={t("Filter follow-ups by status")}
        sx={{
          display: "grid",
          gridTemplateColumns: "repeat(2, minmax(0, 1fr))",
          gap: { xs: 1, sm: 1.5 },
          "@container trip-follow-ups (min-width: 620px)": {
            gridTemplateColumns: "repeat(4, minmax(0, 1fr))",
          },
        }}
      >
        {metrics.map(
          ({ label, value, filter: valueFilter, icon: Icon, warning }) => (
            <ButtonBase
              key={valueFilter}
              type="button"
              disabled={!loaded}
              aria-pressed={filter === valueFilter}
              onClick={() => setFilter(valueFilter)}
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
                  width: { xs: 28, sm: 35 },
                  height: { xs: 28, sm: 35 },
                  ...(warning &&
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
                  {loaded ? count.format(value) : "—"}
                </Typography>
              </Box>
            </ButtonBase>
          ),
        )}
      </Box>

      {loadError && (
        <Alert severity="warning">
          <ProviderMessage message={loadError} />
          {loaded ? t(" Showing the previously loaded follow-ups.") : ""}
        </Alert>
      )}
      {actionError && !decision && (
        <Alert severity="error" onClose={() => setActionError("")}>
          <ProviderMessage message={actionError} />
        </Alert>
      )}
      {notice && (
        <Alert severity="success" onClose={() => setNotice("")}>
          <ProviderMessage message={notice} />
        </Alert>
      )}

      <Box
        component="section"
        aria-labelledby="follow-up-queue"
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
                component="h2"
                id="follow-up-queue"
                sx={{ fontSize: "1.0625rem", fontWeight: 750 }}
              >
                {t("Follow-up queue")}
              </Typography>
              {loaded && (
                <Typography variant="caption" color="text.secondary">
                  {count.format(visible.length)}{" "}
                  {visible.length === 1 ? t("follow-up") : t("follow-ups")}{" "}
                  {filtered ? t("shown") : t("to review")}
                </Typography>
              )}
            </Box>
            <Box sx={{ display: "flex", flexWrap: "wrap", gap: 0.5 }}>
              {filtered && (
                <Button size="small" onClick={clearFilters}>
                  {t("Clear filters")}
                </Button>
              )}
              <Button
                size="small"
                disabled={loading || Boolean(saving)}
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
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder={t("Issue, trip, truck, or driver")}
            sx={{ mt: 1.25 }}
            slotProps={{
              htmlInput: { "aria-label": "Search follow-ups" },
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
            label={t("Loading trip follow-ups")}
          />
        ) : page.rows.length > 0 ? (
          <>
            <Box
              sx={{
                ...queueRow,
                display: "none",
                py: 0.75,
                bgcolor: "#F6F8F2",
                color: "#53685C",
                fontSize: ".75rem",
                fontWeight: 700,
                borderTop: "1px solid",
                borderColor: "divider",
                [wideQueue]: { ...queueRow[wideQueue], display: "grid" },
              }}
            >
              <span>{t("Issue")}</span>
              <span>{t("Trip & assignment")}</span>
              <span>{t("Due date")}</span>
              <Box component="span" sx={{ textAlign: "right" }}>
                {t("Actions")}
              </Box>
            </Box>
            <Box component="ul" sx={{ m: 0, p: 0, listStyle: "none" }}>
              {page.rows.map((item) => {
                const late = overdue(item);
                const started = item.status === "IN_PROGRESS";
                return (
                  <Box
                    component="li"
                    key={item.id}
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
                      <Box
                        sx={{
                          ...iconTile,
                          ...(late && { bgcolor: "#F8ECD9", color: "#794310" }),
                        }}
                      >
                        <ClipboardList size={17} aria-hidden />
                      </Box>
                      <Box sx={{ minWidth: 0, overflowWrap: "anywhere" }}>
                        <Box
                          sx={{
                            display: "flex",
                            flexWrap: "wrap",
                            alignItems: "center",
                            gap: 0.625,
                          }}
                        >
                          <Typography
                            component="h3"
                            sx={{
                              fontSize: ".9375rem",
                              fontWeight: 750,
                              lineHeight: 1.3,
                            }}
                          >
                            {categoryName(item.category)}
                          </Typography>
                          <Box
                            component="span"
                            sx={{
                              borderRadius: 99,
                              px: 0.75,
                              py: 0.25,
                              fontSize: ".75rem",
                              fontWeight: 700,
                              bgcolor: started ? "#E2F0E5" : "#EDF0EB",
                              color: started ? "#174C35" : "#53685C",
                            }}
                          >
                            {started ? t("In progress") : t("Not started")}
                          </Box>
                        </Box>
                        <Typography variant="body2" sx={{ mt: 0.375 }}>
                          {translateLabel(item.description, t)}
                        </Typography>
                        {item.resolution_note && (
                          <Typography variant="caption" color="text.secondary">
                            {t("Last note: ")}
                            {item.resolution_note}
                          </Typography>
                        )}
                      </Box>
                    </Box>
                    <Box sx={{ minWidth: 0, overflowWrap: "anywhere" }}>
                      {item.trip_number ? (
                        canOpenTrips ? (
                          <Box
                            component={NextLink}
                            href={
                              "/fleet/trips?q=" +
                              encodeURIComponent(item.trip_number)
                            }
                            sx={{
                              display: "inline-flex",
                              alignItems: "center",
                              gap: 0.5,
                              fontSize: ".8125rem",
                              fontWeight: 750,
                              color: "#174C35",
                              "&:hover": { textDecoration: "underline" },
                            }}
                          >
                            {item.trip_number}
                            <ArrowUpRight size={13} aria-hidden />
                          </Box>
                        ) : (
                          <Typography variant="body2" sx={{ fontWeight: 700 }}>
                            {item.trip_number}
                          </Typography>
                        )
                      ) : (
                        <Typography variant="caption" color="text.secondary">
                          {t("No trip linked")}
                        </Typography>
                      )}
                      {item.truck && (
                        <Typography
                          variant="caption"
                          color="text.secondary"
                          sx={{ display: "block" }}
                        >
                          {t("Truck · ")}
                          {item.truck}
                        </Typography>
                      )}
                      {item.driver_name && (
                        <Typography
                          variant="caption"
                          color="text.secondary"
                          sx={{ display: "block" }}
                        >
                          {t("Driver · ")}
                          {item.driver_name}
                        </Typography>
                      )}
                    </Box>
                    <Box sx={{ minWidth: 0 }}>
                      {item.due_at ? (
                        <>
                          <Box
                            component="span"
                            sx={{
                              display: "inline-flex",
                              alignItems: "center",
                              gap: 0.5,
                              px: 0.75,
                              py: 0.25,
                              borderRadius: 99,
                              bgcolor: late ? "#F7E6DF" : "#EEF3EB",
                              color: late ? "#8A372C" : "#53685C",
                              fontSize: ".75rem",
                              fontWeight: 700,
                            }}
                          >
                            <Clock3 size={13} aria-hidden />
                            {late ? t("Overdue") : t("Due")}
                          </Box>
                          <Typography
                            component="time"
                            dateTime={item.due_at}
                            variant="caption"
                            sx={{
                              display: "block",
                              mt: 0.25,
                              color: late ? "#8A372C" : "#53685C",
                            }}
                          >
                            {dueFormat.format(new Date(item.due_at))}
                          </Typography>
                        </>
                      ) : (
                        <Typography variant="caption" color="text.secondary">
                          {t("No due date")}
                        </Typography>
                      )}
                    </Box>
                    <Box
                      sx={{
                        display: "flex",
                        flexWrap: "wrap",
                        justifyContent: "flex-end",
                        alignSelf: "center",
                        gap: 0.5,
                        gridColumn: "1 / -1",
                        [wideQueue]: { gridColumn: 4 },
                      }}
                    >
                      {canWork ? (
                        <>
                          {!started && (
                            <Button
                              size="small"
                              variant="outlined"
                              disabled={loading || Boolean(saving)}
                              onClick={() => void update(item, "start")}
                            >
                              {saving === item.id && !decision
                                ? t("Starting…")
                                : t("Start work")}
                            </Button>
                          )}
                          <Button
                            size="small"
                            variant="contained"
                            disabled={loading || Boolean(saving)}
                            onClick={() => openDecision(item, "resolve")}
                          >
                            {t("Mark resolved")}
                          </Button>
                          {canWaive && (
                            <Button
                              size="small"
                              disabled={loading || Boolean(saving)}
                              onClick={() => openDecision(item, "waive")}
                            >
                              {t("Waive")}
                            </Button>
                          )}
                        </>
                      ) : (
                        <Typography variant="caption" color="text.secondary">
                          {t("View only")}
                        </Typography>
                      )}
                    </Box>
                  </Box>
                );
              })}
            </Box>
            {page.controls}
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
              {loaded && !filtered && !loadError ? (
                <CheckCircle2 size={21} aria-hidden />
              ) : (
                <CircleAlert size={21} aria-hidden />
              )}
            </Box>
            <Typography component="h3" sx={{ mt: 1, fontWeight: 700 }}>
              {!loaded
                ? t("Follow-ups unavailable")
                : filtered
                  ? t("No matching follow-ups")
                  : loadError
                    ? t("No open follow-ups in the loaded queue")
                    : t("All caught up")}
            </Typography>
            {loaded &&
              (filtered ? (
                <Button size="small" onClick={clearFilters} sx={{ mt: 0.5 }}>
                  {t("Show all open follow-ups")}
                </Button>
              ) : (
                !loadError && (
                  <Typography
                    variant="body2"
                    color="text.secondary"
                    sx={{ mt: 0.5 }}
                  >
                    {t("There are no open follow-ups to handle.")}
                  </Typography>
                )
              ))}
          </Box>
        )}
      </Box>

      <Dialog
        open={Boolean(decision)}
        onClose={() => {
          if (!saving) setDecision(null);
        }}
        fullWidth
        maxWidth="sm"
        aria-labelledby="follow-up-decision-title"
      >
        <Box
          component="form"
          onSubmit={(event) => {
            event.preventDefault();
            if (decision) void update(decision.item, decision.action, note);
          }}
        >
          <DialogTitle
            id="follow-up-decision-title"
            sx={{ bgcolor: waiving ? "#FCF3E5" : "#F0F6ED", fontWeight: 750 }}
          >
            {waiving ? t("Waive follow-up") : t("Resolve follow-up")}
          </DialogTitle>
          <DialogContent dividers>
            {decision && (
              <Typography
                variant="body2"
                color="text.secondary"
                sx={{ mb: 1.5, overflowWrap: "anywhere" }}
              >
                {decision.item.trip_number &&
                  "Trip " + decision.item.trip_number + " · "}
                {decision.item.description}
              </Typography>
            )}
            {actionError && (
              <Alert severity="error" sx={{ mb: 1.25 }}>
                <ProviderMessage message={actionError} />
              </Alert>
            )}
            <TextField
              fullWidth
              autoFocus
              multiline
              minRows={2}
              required={waiving}
              value={note}
              onChange={(event) => setNote(event.target.value)}
              label={
                waiving
                  ? t("Reason for waiving")
                  : t("Resolution note (optional)")
              }
            />
          </DialogContent>
          <DialogActions sx={{ px: 2.5, py: 1.25 }}>
            <Button
              type="button"
              variant="outlined"
              disabled={Boolean(saving)}
              onClick={() => setDecision(null)}
            >
              {t("Cancel")}
            </Button>
            <Button
              type="submit"
              variant="contained"
              disabled={Boolean(saving) || (waiving && !note.trim())}
            >
              {saving
                ? t("Saving…")
                : waiving
                  ? t("Waive follow-up")
                  : t("Mark resolved")}
            </Button>
          </DialogActions>
        </Box>
      </Dialog>
    </Box>
  );
}
