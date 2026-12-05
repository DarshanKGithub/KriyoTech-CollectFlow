"use client";
import { ProviderMessage } from "@/components/provider-message";
import { useLanguage } from "@/components/language-provider";

import { ContentSkeleton } from "@/components/content-skeleton";
import { EmptyState } from "@/components/empty-state";
import { useListPagination } from "@/components/list-pagination";
import { apiFetch } from "@/lib/api";
import {
  Alert,
  Box,
  Button,
  ButtonBase,
  Chip,
  InputAdornment,
  TextField,
  Typography,
} from "@mui/material";
import {
  Activity,
  ArrowDownLeft,
  ArrowUpRight,
  CircleCheck,
  MapPin,
  Pause,
  Plus,
  RefreshCw,
  Search,
} from "lucide-react";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  GeofenceEditor,
  siteTypes,
  type FenceDraft,
  type Geofence,
} from "./geofence-editor";

type GeofenceEvent = {
  id: string;
  event_type: "ARRIVAL" | "DEPARTURE";
  geofence_name: string;
  geofence_version: number;
  trip_number: string;
  vehicle: string;
  driver: string;
  occurred_at: string;
};
type Sites = { geofences: Geofence[]; has_more: boolean };
type SiteFilter = "" | "active" | "paused";
type FenceChanges = { active: boolean } | { dwell_alert_minutes: number };

const endpoint = "/fleet/geofences";
const number = new Intl.NumberFormat("en-IN");
const coordinates = new Intl.NumberFormat("en-IN", {
  maximumFractionDigits: 5,
  useGrouping: false,
});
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
const positive = { bgcolor: "#E2F0E5", color: "#174C35" };
const neutral = { bgcolor: "#EEF0ED", color: "#48564D" };
const wide = "@container geofences (min-width: 920px)";

async function request<T>(
  path: string,
  errorMessage: string,
  options?: RequestInit,
): Promise<T> {
  const response = await apiFetch(path, options);
  const body = await response.json();
  if (!response.ok) throw new Error(body.error || body.detail || errorMessage);
  return body;
}

export default function FleetGeofencesPage() {
  const { t } = useLanguage();
  const [sites, setSites] = useState<Sites | null>(null);
  const [events, setEvents] = useState<GeofenceEvent[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [loadError, setLoadError] = useState("");
  const [siteError, setSiteError] = useState("");
  const [editorError, setEditorError] = useState("");
  const [notice, setNotice] = useState("");
  const [editor, setEditor] = useState<{ fence: Geofence | null } | null>(null);
  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState<SiteFilter>("");

  const load = useCallback(async () => {
    setLoading(true);
    setLoadError("");
    try {
      const [siteData, eventData] = await Promise.all([
        request<Sites>(
          `${endpoint}?include_inactive=true`,
          "Could not load geofences.",
        ),
        request<{ events: GeofenceEvent[] }>(
          "/fleet/geofence-events?limit=50",
          "Could not load site events.",
        ),
      ]);
      setSites(siteData);
      setEvents(eventData.events ?? []);
    } catch (error) {
      setLoadError(
        error instanceof Error
          ? error.message
          : "Could not load geofence data.",
      );
    } finally {
      setLoading(false);
    }
  }, []);
  useEffect(() => {
    void load();
  }, [load]);

  function openEditor(fence: Geofence | null) {
    setEditorError("");
    setEditor({ fence });
  }

  async function saveFence(draft: FenceDraft) {
    if (!editor || saving || loading) return;
    const fence = editor.fence;
    setSaving(true);
    setEditorError("");
    setNotice("");
    try {
      const body = await request<Geofence>(
        fence ? `${endpoint}/${fence.id}` : endpoint,
        "Could not save the geofence.",
        {
          method: fence ? "PATCH" : "POST",
          body: JSON.stringify(
            fence
              ? { ...draft, expected_version: fence.current_version }
              : draft,
          ),
        },
      );
      setNotice(
        `${fence ? "Updated" : "Created"} ${body.name} as version ${body.current_version}.`,
      );
      setEditor(null);
      await load();
    } catch (error) {
      setEditorError(
        error instanceof Error ? error.message : "Could not save the geofence.",
      );
    } finally {
      setSaving(false);
    }
  }

  async function updateFence(fence: Geofence, changes: FenceChanges) {
    if (saving) return false;
    setSaving(true);
    setSiteError("");
    setNotice("");
    try {
      const body = await request<Geofence>(
        `${endpoint}/${fence.id}`,
        "Could not update the geofence.",
        {
          method: "PATCH",
          body: JSON.stringify({
            expected_version: fence.current_version,
            ...changes,
          }),
        },
      );
      if ("active" in changes)
        setNotice(`${body.name} ${changes.active ? "activated" : "paused"}.`);
      else
        setNotice(
          changes.dwell_alert_minutes
            ? `Dwell review alert for ${body.name} is set to ${changes.dwell_alert_minutes} minutes.`
            : `Dwell alerts disabled for ${body.name}.`,
        );
      await load();
      return true;
    } catch (error) {
      setSiteError(
        error instanceof Error
          ? error.message
          : "Could not update the geofence.",
      );
      return false;
    } finally {
      setSaving(false);
    }
  }

  const fences = sites?.geofences ?? [];
  const activeCount = fences.filter((fence) => fence.active).length;
  const query = search.trim().toLowerCase();
  const filtered = Boolean(query || filter);
  const visible = fences.filter(
    (fence) =>
      (!filter || fence.active === (filter === "active")) &&
      [fence.name, siteTypes[fence.site_type], fence.shape]
        .join(" ")
        .toLowerCase()
        .includes(query),
  );
  const sitePage = useListPagination(
    visible,
    `${filter}:${query}`,
    "Configured site pages",
  );
  const eventPage = useListPagination(events, "", "Site event pages");
  const busy = loading || saving;
  const metrics = [
    {
      label: "Configured sites",
      filter: "",
      value: fences.length,
      icon: MapPin,
      tone: {},
    },
    {
      label: "Active sites",
      filter: "active",
      value: activeCount,
      icon: CircleCheck,
      tone: positive,
    },
    {
      label: "Paused sites",
      filter: "paused",
      value: fences.length - activeCount,
      icon: Pause,
      tone: neutral,
    },
  ] as const;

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
        containerName: "geofences",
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
            {t("Geofences")}
          </Typography>
          <Typography sx={{ mt: 0.5, fontSize: ".875rem", color: "#D7E9DC" }}>
            {t(
              "Set site boundaries and dwell alerts, and review confirmed vehicle arrivals and departures.",
            )}
          </Typography>
        </Box>
        <Box sx={{ display: "flex", flexWrap: "wrap", gap: 1 }}>
          <Button
            variant="outlined"
            disabled={busy}
            onClick={() => void load()}
            startIcon={<RefreshCw size={16} aria-hidden />}
            sx={{
              color: "#FFFFFF",
              borderColor: "#86A592",
              "&:hover": { bgcolor: "#FFFFFF18" },
              "&.Mui-disabled": { color: "#CADAD0", borderColor: "#6E927C" },
            }}
          >
            {loading && sites ? t("Refreshing…") : t("Refresh")}
          </Button>
          <Button
            variant="contained"
            disableElevation
            disabled={busy}
            onClick={() => openEditor(null)}
            startIcon={<Plus size={17} aria-hidden />}
            sx={{
              bgcolor: "#ECF4E9",
              color: "#193B2B",
              "&:hover": { bgcolor: "#FFFFFF" },
              "&.Mui-disabled": { bgcolor: "#FFFFFF20", color: "#CADAD0" },
            }}
          >
            {t("Add site")}
          </Button>
        </Box>
      </Box>

      {loadError && (
        <Alert severity="warning">
          <ProviderMessage message={loadError} />
          {sites ? t(" Showing the previously loaded sites and events.") : ""}
        </Alert>
      )}
      {notice && (
        <Alert severity="success" onClose={() => setNotice("")}>
          <ProviderMessage message={notice} />
        </Alert>
      )}

      {editor && (
        <GeofenceEditor
          key={editor.fence?.id ?? "new"}
          fence={editor.fence}
          saving={saving}
          loading={loading}
          error={editorError}
          onSave={saveFence}
          onClose={() => setEditor(null)}
        />
      )}

      <Box
        component="section"
        aria-label={t("Filter sites by status")}
        sx={{
          display: "grid",
          gridTemplateColumns: "repeat(2, minmax(0, 1fr))",
          gap: { xs: 1, sm: 1.5 },
          "@container geofences (min-width: 490px)": {
            gridTemplateColumns: "repeat(3, minmax(0, 1fr))",
          },
        }}
      >
        {metrics.map(
          ({ label, filter: valueFilter, value, icon: Icon, tone }) => (
            <ButtonBase
              key={label}
              type="button"
              disabled={!sites}
              aria-pressed={filter === valueFilter}
              onClick={() => setFilter(valueFilter)}
              sx={{
                ...panel,
                minHeight: 62,
                gap: 1,
                p: { xs: 1, sm: 1.5 },
                justifyContent: "flex-start",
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
                  {sites ? number.format(value) : "—"}
                </Typography>
              </Box>
            </ButtonBase>
          ),
        )}
      </Box>

      <Box
        component="section"
        aria-labelledby="geofence-sites"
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
              component="h2"
              id="geofence-sites"
              sx={{ fontSize: "1.0625rem", fontWeight: 750 }}
            >
              {t("Site register")}
            </Typography>
            {sites && (
              <Typography aria-live="polite" sx={muted}>
                {filtered
                  ? t("{value1} of {value2} sites", {
                      value1: String(number.format(visible.length)),
                      value2: String(number.format(fences.length)),
                    })
                  : `${number.format(fences.length)} ${fences.length === 1 ? "site" : "sites"}`}
              </Typography>
            )}
          </Box>
          <Box
            sx={{
              display: "flex",
              alignItems: "center",
              justifyContent: "flex-end",
              flexWrap: "wrap",
              gap: 1,
              flex: "1 1 280px",
            }}
          >
            <TextField
              size="small"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder={t("Site name, type, or shape")}
              slotProps={{
                htmlInput: { "aria-label": "Search geofences" },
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
            {filtered && (
              <Button
                size="small"
                onClick={() => {
                  setSearch("");
                  setFilter("");
                }}
              >
                {t("Clear filters")}
              </Button>
            )}
          </Box>
        </Box>
        {siteError && (
          <Alert severity="error" onClose={() => setSiteError("")}>
            <ProviderMessage message={siteError} />
          </Alert>
        )}
        {loading && !sites ? (
          <ContentSkeleton
            variant="table"
            rows={4}
            label={t("Loading fleet geofences")}
          />
        ) : sitePage.rows.length ? (
          <>
            {sitePage.rows.map((fence) => (
              <SiteRow
                key={fence.id}
                fence={fence}
                busy={busy}
                onEdit={() => openEditor(fence)}
                onUpdate={(changes) => updateFence(fence, changes)}
              />
            ))}
            {visible.length > 10 && sitePage.controls}
          </>
        ) : (
          <Box sx={{ borderTop: "1px solid", borderColor: "divider" }}>
            {!sites ? (
              <EmptyState
                kind="error"
                title={t("Could not load sites")}
                actionLabel={t("Retry")}
                onAction={() => void load()}
              />
            ) : filtered ? (
              <EmptyState
                kind="search"
                title={t("No matching sites")}
                description={t("Try another site name, type, or status.")}
              />
            ) : (
              <EmptyState
                title={t("No sites configured")}
                description={t(
                  "Add a site to start recording confirmed arrivals and departures.",
                )}
              />
            )}
          </Box>
        )}
        {sites?.has_more && (
          <Typography
            sx={{
              ...muted,
              px: 2,
              py: 1,
              borderTop: "1px solid",
              borderColor: "divider",
            }}
          >
            {t("Showing the first 1,000 configured sites.")}
          </Typography>
        )}
      </Box>

      {sites && (
        <Box
          component="section"
          aria-labelledby="geofence-events"
          sx={{ ...panel, overflow: "hidden" }}
        >
          <Box
            component="header"
            sx={{
              display: "flex",
              alignItems: "center",
              gap: 1,
              p: { xs: 1.5, sm: 2 },
            }}
          >
            <Box sx={iconTile}>
              <Activity size={17} aria-hidden />
            </Box>
            <Box>
              <Typography
                component="h2"
                id="geofence-events"
                sx={{ fontSize: "1.0625rem", fontWeight: 750 }}
              >
                {t("Recent arrivals and departures")}
              </Typography>
              <Typography sx={muted}>
                {t(
                  "Confirmed by two consistent GPS readings over at least 30 seconds, with accuracy of 100 m or better.",
                )}
              </Typography>
            </Box>
          </Box>
          {eventPage.rows.length ? (
            <>
              {eventPage.rows.map((event) => (
                <EventRow key={event.id} event={event} />
              ))}
              {events.length > 10 && eventPage.controls}
            </>
          ) : (
            <Typography
              sx={{
                ...muted,
                px: 2,
                py: 1.5,
                borderTop: "1px solid",
                borderColor: "divider",
              }}
            >
              {t("No confirmed site events yet.")}
            </Typography>
          )}
        </Box>
      )}
    </Box>
  );
}

function SiteRow({
  fence,
  busy,
  onEdit,
  onUpdate,
}: {
  fence: Geofence;
  busy: boolean;
  onEdit: () => void;
  onUpdate: (changes: FenceChanges) => Promise<boolean>;
}) {
  const { t } = useLanguage();
  const [dwell, setDwell] = useState<string | null>(null);
  const value = dwell ?? String(fence.dwell_alert_minutes);
  const center = fence.geometry?.center;
  const pointCount = Math.max(
    0,
    (fence.geometry?.coordinates?.[0]?.length ?? 0) - 1,
  );
  const isCircle = fence.shape === "CIRCLE";
  const shape = isCircle ? "Circle" : "Polygon";

  async function saveDwell(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!busy && (await onUpdate({ dwell_alert_minutes: Number(value) })))
      setDwell(null);
  }

  return (
    <Box
      component="article"
      sx={{
        display: "grid",
        alignItems: "center",
        gap: 1.25,
        overflowWrap: "anywhere",
        px: { xs: 1.5, sm: 2 },
        py: 1.25,
        borderTop: "1px solid",
        borderColor: "divider",
        [wide]: {
          gridTemplateColumns:
            "minmax(0, 1.2fr) minmax(0, .9fr) minmax(200px, 1fr) minmax(145px, .65fr)",
        },
      }}
    >
      <Box sx={{ display: "flex", alignItems: "center", gap: 1, minWidth: 0 }}>
        <Box sx={iconTile}>
          <MapPin size={17} aria-hidden />
        </Box>
        <Box>
          <Box
            sx={{
              display: "flex",
              alignItems: "center",
              flexWrap: "wrap",
              gap: 0.75,
            }}
          >
            <Typography
              component="h3"
              sx={{ fontSize: ".9375rem", fontWeight: 750 }}
            >
              {fence.name}
            </Typography>
            <Chip
              size="small"
              label={fence.active ? t("Active") : t("Paused")}
              sx={{ ...(fence.active ? positive : neutral), fontWeight: 700 }}
            />
          </Box>
          <Typography sx={muted}>
            {siteTypes[fence.site_type] ?? fence.site_type}
            {t(" · Boundary v")}
            {fence.current_version}
          </Typography>
        </Box>
      </Box>
      <Box>
        <Typography sx={{ fontSize: ".875rem", fontWeight: 700 }}>
          {isCircle && fence.geometry?.radius_m != null
            ? t("{value1} · {value2} m radius", {
                value1: String(shape),
                value2: String(number.format(fence.geometry.radius_m)),
              })
            : !isCircle && pointCount > 0
              ? t("{value1} · {value2} vertices", {
                  value1: String(shape),
                  value2: String(number.format(pointCount)),
                })
              : shape}
        </Typography>
        {isCircle && center && (
          <Typography sx={{ ...muted, fontVariantNumeric: "tabular-nums" }}>
            {coordinates.format(center[1])}, {coordinates.format(center[0])}
          </Typography>
        )}
      </Box>
      <Box component="form" onSubmit={(event) => void saveDwell(event)}>
        <Box
          sx={{
            display: "flex",
            alignItems: "center",
            flexWrap: "wrap",
            gap: 0.75,
          }}
        >
          <TextField
            label={t("Dwell (min)")}
            size="small"
            type="number"
            value={value}
            disabled={busy}
            onChange={(event) => setDwell(event.target.value)}
            required
            slotProps={{
              htmlInput: {
                "aria-label": `Dwell alert minutes for ${fence.name}`,
                min: 0,
                max: 10080,
                step: 1,
              },
            }}
            sx={{ width: 124, maxWidth: "100%" }}
          />
          <Button
            type="submit"
            size="small"
            variant="outlined"
            disabled={busy || value === String(fence.dwell_alert_minutes)}
            aria-label={t("Save dwell for {value1}", {
              value1: String(fence.name),
            })}
            sx={{ minHeight: 38 }}
          >
            {t("Save")}
          </Button>
        </Box>
        <Typography sx={{ ...muted, mt: 0.25 }}>
          {t("0 turns off dwell alerts")}
        </Typography>
      </Box>
      <Box
        sx={{
          display: "flex",
          flexWrap: "wrap",
          gap: 0.5,
          [wide]: { justifyContent: "flex-end" },
        }}
      >
        <Button
          size="small"
          variant="outlined"
          disabled={busy}
          onClick={onEdit}
        >
          {t("Edit boundary")}
        </Button>
        <Button
          size="small"
          disabled={busy}
          onClick={() => void onUpdate({ active: !fence.active })}
        >
          {fence.active ? t("Pause geofence") : t("Activate geofence")}
        </Button>
      </Box>
    </Box>
  );
}

function EventRow({ event }: { event: GeofenceEvent }) {
  const { t } = useLanguage();
  const arrival = event.event_type === "ARRIVAL";
  const Icon = arrival ? ArrowDownLeft : ArrowUpRight;
  const tone = arrival ? positive : { bgcolor: "#E9F0F4", color: "#31586A" };
  return (
    <Box
      component="article"
      sx={{
        display: "grid",
        alignItems: "center",
        gap: 0.75,
        px: { xs: 1.5, sm: 2 },
        py: 1.1,
        overflowWrap: "anywhere",
        borderTop: "1px solid",
        borderColor: "divider",
        [wide]: {
          gridTemplateColumns:
            "minmax(0, 1.05fr) minmax(0, .9fr) minmax(150px, .45fr)",
        },
      }}
    >
      <Box sx={{ display: "flex", alignItems: "center", gap: 1 }}>
        <Box sx={{ ...iconTile, ...tone }}>
          <Icon size={17} aria-hidden />
        </Box>
        <Box>
          <Typography sx={{ fontSize: ".875rem", fontWeight: 750 }}>
            {event.geofence_name}
          </Typography>
          <Typography sx={muted}>
            {arrival ? t("Arrival") : t("Departure")}
            {t(" · Boundary v")}
            {event.geofence_version}
          </Typography>
        </Box>
      </Box>
      <Box>
        <Typography sx={{ fontSize: ".875rem", fontWeight: 700 }}>
          {event.vehicle}
        </Typography>
        <Typography sx={muted}>
          {t("Trip ")}
          {event.trip_number} · {event.driver}
        </Typography>
      </Box>
      <Typography
        component="time"
        dateTime={event.occurred_at}
        sx={{ ...muted, [wide]: { justifySelf: "end" } }}
      >
        {timestamp.format(new Date(event.occurred_at))}
      </Typography>
    </Box>
  );
}
