"use client";
import { ProviderMessage } from "@/components/provider-message";
import { useLanguage, translateLabel } from "@/components/language-provider";

import {
  useCallback,
  useEffect,
  useState,
  type FormEvent,
  type ReactNode,
} from "react";
import {
  Alert,
  Box,
  Button,
  Checkbox,
  Chip,
  FormControlLabel,
  Switch,
  TextField,
  Typography,
} from "@mui/material";
import {
  ArrowRight,
  Bell,
  Gauge,
  RefreshCw,
  SlidersHorizontal,
} from "lucide-react";
import { ContentSkeleton } from "@/components/content-skeleton";
import Link from "next/link";
import { apiFetch } from "@/lib/api";

type Settings = {
  low_margin_percent: string;
  fuel_efficiency_tolerance_percent: string;
  fuel_price_per_litre_alert: string;
  fuel_cost_per_km_alert: string;
  route_distance_anomaly_factor: string;
  auto_prepare_settlements: boolean;
  recipient_roles: string[];
  escalation_hours: number | string;
  channels: string[];
  dock_free_minutes: number | string;
  detention_rate_per_hour: string;
  route_eta_enabled: boolean;
};

const roles = [
  ["OWNER", "Owner"],
  ["FINANCE", "Finance"],
  ["FLEET", "Fleet operations"],
  ["APPROVER", "Approver"],
  ["PURCHASE", "Purchasing"],
  ["STORE", "Stores"],
  ["AUDITOR", "Auditor"],
];
const channels = [
  ["IN_APP", "In-app notifications"],
  ["EMAIL", "Email"],
];
const sections = {
  reminders: ["escalation_hours", "recipient_roles", "channels"],
  alerts: [
    "low_margin_percent",
    "fuel_efficiency_tolerance_percent",
    "fuel_price_per_litre_alert",
    "fuel_cost_per_km_alert",
    "route_distance_anomaly_factor",
  ],
  operations: [
    "auto_prepare_settlements",
    "route_eta_enabled",
    "dock_free_minutes",
    "detention_rate_per_hour",
  ],
} satisfies Record<string, Array<keyof Settings>>;
type Section = keyof typeof sections;

const panel = {
  minWidth: 0,
  bgcolor: "#FFFFFF",
  border: "1px solid",
  borderColor: "divider",
  borderRadius: 2.5,
  boxShadow: "0 2px 6px #20372B08",
};
const muted = { color: "#53685C", fontSize: ".8125rem", lineHeight: 1.45 };
const fieldGrid = {
  display: "grid",
  gridTemplateColumns: "repeat(auto-fit, minmax(min(100%, 13rem), 1fr))",
  gap: 1.25,
};
const groupStyle = { minWidth: 0, border: 0, m: 0, p: 0 };

function SettingsPanel({
  section,
  title,
  description,
  icon,
  link,
  children,
  onSubmit,
  dirty,
  disabled,
  saving,
  error,
  notice,
}: {
  section: Section;
  title: string;
  description: string;
  icon: ReactNode;
  link?: { href: string; label: string };
  children: ReactNode;
  onSubmit: (event: FormEvent<HTMLFormElement>) => void;
  dirty: boolean;
  disabled: boolean;
  saving: boolean;
  error?: string;
  notice?: string;
}) {
  const { t } = useLanguage();
  const headingId = `fleet-settings-${section}`;
  return (
    <Box
      component="form"
      onSubmit={onSubmit}
      aria-labelledby={headingId}
      aria-busy={saving}
      sx={{
        ...panel,
        display: "flex",
        flexDirection: "column",
        overflow: "hidden",
      }}
    >
      <Box
        component="header"
        sx={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          flexWrap: "wrap",
          gap: 1.25,
          px: { xs: 1.5, sm: 2 },
          py: 1.25,
          bgcolor: "#F4F7F1",
          borderBottom: "1px solid",
          borderColor: "divider",
        }}
      >
        <Box
          sx={{ display: "flex", alignItems: "center", gap: 1, minWidth: 0 }}
        >
          <Box
            sx={{
              flexShrink: 0,
              width: 36,
              height: 36,
              display: "grid",
              placeItems: "center",
              borderRadius: 2,
              bgcolor: "#E5EFE6",
              color: "#214735",
            }}
          >
            {icon}
          </Box>
          <Box>
            <Typography
              component="h2"
              id={headingId}
              sx={{ fontSize: "1.0625rem", fontWeight: 750 }}
            >
              {title}
            </Typography>
            <Typography sx={muted}>{description}</Typography>
          </Box>
        </Box>
        {link && (
          <Button
            component={Link}
            href={link.href}
            size="small"
            endIcon={<ArrowRight size={15} aria-hidden />}
          >
            {translateLabel(link.label, t)}
          </Button>
        )}
      </Box>

      <Box
        component="fieldset"
        aria-labelledby={headingId}
        disabled={disabled}
        sx={{
          ...groupStyle,
          flex: 1,
          display: "flex",
          flexDirection: "column",
          gap: 1.5,
          p: { xs: 1.5, sm: 2 },
        }}
      >
        {children}
        {error && (
          <Alert severity="error">
            <ProviderMessage message={error} />
          </Alert>
        )}
        {notice && (
          <Alert severity="success" role="status">
            <ProviderMessage message={notice} />
          </Alert>
        )}
      </Box>

      <Box
        sx={{
          display: "flex",
          alignItems: "center",
          justifyContent: "flex-end",
          flexWrap: "wrap",
          gap: 1,
          mt: "auto",
          px: { xs: 1.5, sm: 2 },
          py: 1,
          bgcolor: "#FAFBF8",
          borderTop: "1px solid",
          borderColor: "divider",
        }}
      >
        {dirty && !saving && (
          <Chip
            size="small"
            label={t("Unsaved changes")}
            sx={{ bgcolor: "#F8ECD9", color: "#794310", fontWeight: 650 }}
          />
        )}
        <Button
          type="submit"
          variant="contained"
          size="small"
          disableElevation
          disabled={disabled || !dirty}
        >
          {saving ? t("Saving…") : t("Save changes")}
        </Button>
      </Box>
    </Box>
  );
}

function NotificationOptions({
  title,
  options,
  selected,
  onToggle,
}: {
  title: string;
  options: string[][];
  selected: string[];
  onToggle: (value: string) => void;
}) {
  return (
    <Box component="fieldset" sx={groupStyle}>
      <Typography
        component="legend"
        sx={{ mb: 0.75, fontSize: ".875rem", fontWeight: 750 }}
      >
        {title}
      </Typography>
      <Box
        sx={{
          display: "grid",
          gridTemplateColumns: "repeat(auto-fit, minmax(min(100%, 9rem), 1fr))",
          gap: 0.625,
        }}
      >
        {options.map(([value, label]) => {
          const checked = selected.includes(value);
          return (
            <FormControlLabel
              key={value}
              control={
                <Checkbox
                  size="small"
                  checked={checked}
                  onChange={() => onToggle(value)}
                  sx={{ p: 0.75 }}
                />
              }
              label={label}
              sx={{
                m: 0,
                minHeight: 36,
                pr: 0.5,
                border: "1px solid",
                borderColor: checked ? "#ABCBB5" : "divider",
                borderRadius: 1.5,
                bgcolor: checked ? "#F0F7EF" : "#FFFFFF",
                "& .MuiFormControlLabel-label": {
                  fontSize: ".8125rem",
                  fontWeight: 600,
                  overflowWrap: "anywhere",
                },
              }}
            />
          );
        })}
      </Box>
    </Box>
  );
}

function FleetDefault({
  label,
  description,
  checked,
  onChange,
}: {
  label: string;
  description: string;
  checked: boolean;
  onChange: (value: boolean) => void;
}) {
  return (
    <FormControlLabel
      labelPlacement="start"
      control={
        <Switch
          checked={checked}
          onChange={(event) => onChange(event.target.checked)}
          slotProps={{ input: { role: "switch" } }}
        />
      }
      label={
        <Box component="span" sx={{ display: "grid", gap: 0.25 }}>
          <Typography
            component="span"
            sx={{ fontSize: ".875rem", fontWeight: 700 }}
          >
            {label}
          </Typography>
          <Typography component="span" sx={muted}>
            {description}
          </Typography>
        </Box>
      }
      sx={{
        m: 0,
        p: 1,
        gap: 0.75,
        display: "flex",
        justifyContent: "space-between",
        borderRadius: 1.5,
        border: "1px solid",
        borderColor: "divider",
        bgcolor: "#F6F8F3",
        "& .MuiFormControlLabel-label": { minWidth: 0 },
        "& .MuiSwitch-root": { flexShrink: 0 },
      }}
    />
  );
}

export default function FleetSettingsPage() {
  const { t } = useLanguage();
  const [settings, setSettings] = useState<Settings | null>(null);
  const [saved, setSaved] = useState<Settings | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState<Section | null>(null);
  const [loadError, setLoadError] = useState("");
  const [feedback, setFeedback] = useState<{
    section: Section;
    error?: string;
    notice?: string;
  } | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setLoadError("");
    setFeedback(null);
    try {
      const response = await apiFetch("/fleet/reminder-settings");
      const data = await response.json();
      if (!response.ok)
        throw new Error(data.error || "Could not load settings.");
      setSettings(data);
      setSaved(data);
    } catch (cause) {
      setLoadError(
        cause instanceof Error ? cause.message : "Could not load settings.",
      );
    } finally {
      setLoading(false);
    }
  }, []);
  useEffect(() => {
    void load();
  }, [load]);

  function update<K extends keyof Settings>(key: K, value: Settings[K]) {
    setSettings((current) => current && { ...current, [key]: value });
    setFeedback(null);
  }

  function changedKeys(section: Section) {
    return sections[section].filter(
      (key) => JSON.stringify(settings?.[key]) !== JSON.stringify(saved?.[key]),
    );
  }

  async function save(event: FormEvent<HTMLFormElement>, section: Section) {
    event.preventDefault();
    if (!settings || saving || loading) return;
    const keys = changedKeys(section);
    if (!keys.length) return;
    if (
      section === "reminders" &&
      (!settings.recipient_roles.length || !settings.channels.length)
    ) {
      setFeedback({
        section,
        error: "Choose at least one recipient role and one delivery channel.",
      });
      return;
    }
    setSaving(section);
    setFeedback(null);
    try {
      const patch = Object.fromEntries(
        keys.map((key) => [
          key,
          key === "escalation_hours" || key === "dock_free_minutes"
            ? Number(settings[key])
            : settings[key],
        ]),
      );
      const response = await apiFetch("/fleet/reminder-settings", {
        method: "PATCH",
        body: JSON.stringify(patch),
      });
      const data: Settings & { error?: string } = await response.json();
      if (!response.ok)
        throw new Error(data.error || "Could not save settings.");
      const values = Object.fromEntries(
        sections[section].map((key) => [key, data[key]]),
      );
      setSettings((current) => current && { ...current, ...values });
      setSaved((current) => current && { ...current, ...values });
      setFeedback({ section, notice: "Changes saved." });
    } catch (cause) {
      setFeedback({
        section,
        error:
          cause instanceof Error ? cause.message : "Could not save settings.",
      });
    } finally {
      setSaving(null);
    }
  }

  const hasChanges = (Object.keys(sections) as Section[]).some(
    (section) => changedKeys(section).length > 0,
  );
  const panelProps = (section: Section) => ({
    onSubmit: (event: FormEvent<HTMLFormElement>) => void save(event, section),
    dirty: changedKeys(section).length > 0,
    disabled: loading || Boolean(saving),
    saving: saving === section,
    error: feedback?.section === section ? feedback.error : undefined,
    notice: feedback?.section === section ? feedback.notice : undefined,
  });
  const toggle = (key: "recipient_roles" | "channels", value: string) => {
    if (!settings) return;
    const list = settings[key];
    update(
      key,
      list.includes(value)
        ? list.filter((item) => item !== value)
        : [...list, value],
    );
  };
  const numberField = (
    key: keyof Pick<
      Settings,
      | "low_margin_percent"
      | "fuel_efficiency_tolerance_percent"
      | "fuel_price_per_litre_alert"
      | "fuel_cost_per_km_alert"
      | "route_distance_anomaly_factor"
      | "escalation_hours"
      | "dock_free_minutes"
      | "detention_rate_per_hour"
    >,
    label: string,
    min: number,
    max: number,
    step: number | "any" = 1,
  ) => (
    <Box sx={{ minWidth: 0, display: "grid", gap: 0.5 }}>
      <Typography
        component="label"
        htmlFor={key}
        sx={{ fontSize: ".8125rem", fontWeight: 650 }}
      >
        {label}
      </Typography>
      <TextField
        id={key}
        required
        fullWidth
        size="small"
        type="number"
        value={settings?.[key] ?? ""}
        onChange={(event) => update(key, event.target.value)}
        slotProps={{ htmlInput: { min, max, step } }}
      />
    </Box>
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
        containerName: "fleet-settings",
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
            {t("Fleet Settings")}
          </Typography>
          <Typography sx={{ mt: 0.5, fontSize: ".875rem", color: "#D7E9DC" }}>
            {t(
              "Manage fleet notifications, operating thresholds, and day-to-day defaults.",
            )}
          </Typography>
        </Box>
        <Button
          variant="outlined"
          startIcon={<RefreshCw size={16} aria-hidden />}
          disabled={loading || Boolean(saving) || hasChanges}
          onClick={() => void load()}
          sx={{
            color: "#FFFFFF",
            borderColor: "#86A592",
            "&:hover": { bgcolor: "#FFFFFF18" },
            "&.Mui-disabled": { color: "#CADAD0", borderColor: "#6E927C" },
          }}
        >
          {loading && settings ? t("Refreshing…") : t("Refresh settings")}
        </Button>
      </Box>

      {loadError && (
        <Alert severity="error">
          <ProviderMessage message={loadError} />
        </Alert>
      )}
      {loading && !settings && (
        <Box sx={panel}>
          <ContentSkeleton
            variant="cards"
            rows={3}
            label={t("Loading fleet settings")}
          />
        </Box>
      )}
      {settings && (
        <>
          <SettingsPanel
            section="reminders"
            title={t("Reminders and follow-ups")}
            description={t(
              "Choose when reminders repeat and who receives them.",
            )}
            icon={<Bell size={18} aria-hidden />}
            link={{ href: "/fleet/follow-ups", label: "Open follow-ups" }}
            {...panelProps("reminders")}
          >
            <Box
              sx={{
                display: "grid",
                alignItems: "start",
                gap: 1.5,
                "@container fleet-settings (min-width: 680px)": {
                  gridTemplateColumns: "minmax(0, 1.4fr) minmax(0, 1fr)",
                },
                "@container fleet-settings (min-width: 1000px)": {
                  gridTemplateColumns:
                    "minmax(0, 1.65fr) minmax(0, .85fr) minmax(0, .75fr)",
                },
              }}
            >
              <NotificationOptions
                title={t("Recipient roles")}
                options={roles}
                selected={settings.recipient_roles}
                onToggle={(value) => toggle("recipient_roles", value)}
              />
              <NotificationOptions
                title={t("Delivery channels")}
                options={channels}
                selected={settings.channels}
                onToggle={(value) => toggle("channels", value)}
              />
              <Box>
                <Typography
                  sx={{ mb: 0.75, fontSize: ".875rem", fontWeight: 750 }}
                >
                  {t("Escalation")}
                </Typography>
                {numberField(
                  "escalation_hours",
                  "Repeat escalation after (hours)",
                  1,
                  720,
                )}
              </Box>
            </Box>
          </SettingsPanel>

          <Box
            sx={{
              display: "grid",
              gap: { xs: 1.5, sm: 2 },
              minWidth: 0,
              "@container fleet-settings (min-width: 1000px)": {
                gridTemplateColumns: "minmax(0, 1fr) minmax(0, 1fr)",
              },
            }}
          >
            <SettingsPanel
              section="alerts"
              title={t("Alert thresholds")}
              description={t(
                "Set when margins, fuel costs, or route distance need review.",
              )}
              icon={<Gauge size={18} aria-hidden />}
              link={{ href: "/fleet/alerts", label: "Open trip alerts" }}
              {...panelProps("alerts")}
            >
              <Box sx={fieldGrid}>
                {numberField(
                  "low_margin_percent",
                  "Low trip margin (%)",
                  0,
                  100,
                  "any",
                )}
                {numberField(
                  "route_distance_anomaly_factor",
                  "Route distance above typical (×)",
                  1.01,
                  10,
                  "any",
                )}
              </Box>
              <Box
                component="fieldset"
                sx={{
                  ...groupStyle,
                  pt: 1.25,
                  borderTop: "1px solid",
                  borderColor: "divider",
                }}
              >
                <Typography
                  component="legend"
                  sx={{ pr: 1, fontSize: ".875rem", fontWeight: 750 }}
                >
                  {t("Fuel thresholds")}
                </Typography>
                <Box sx={fieldGrid}>
                  {numberField(
                    "fuel_efficiency_tolerance_percent",
                    "Below truck fuel baseline (%)",
                    0,
                    80,
                    "any",
                  )}
                  {numberField(
                    "fuel_price_per_litre_alert",
                    "Fuel price above (₹/L)",
                    1,
                    10000,
                    "any",
                  )}
                  {numberField(
                    "fuel_cost_per_km_alert",
                    "Fuel cost above (₹/km)",
                    1,
                    100000,
                    "any",
                  )}
                </Box>
              </Box>
              <Typography sx={muted}>
                {t(
                  "A 20% fuel tolerance flags efficiency below 80% of the truck’s baseline. Route comparisons use at least three completed trips with odometer readings.",
                )}
              </Typography>
            </SettingsPanel>

            <SettingsPanel
              section="operations"
              title={t("Fleet defaults")}
              description={t(
                "Configure salary drafts, arrival estimates, and dock waiting charges.",
              )}
              icon={<SlidersHorizontal size={18} aria-hidden />}
              {...panelProps("operations")}
            >
              <Box sx={{ display: "grid", gap: 0.75 }}>
                <FleetDefault
                  label={t("Prepare monthly salary drafts automatically")}
                  checked={settings.auto_prepare_settlements}
                  description={t(
                    "Uses pay policies and approved trip earnings. Each draft requires approval.",
                  )}
                  onChange={(value) =>
                    update("auto_prepare_settlements", value)
                  }
                />
                <FleetDefault
                  label={t("Use Google road and traffic estimates")}
                  checked={settings.route_eta_enabled}
                  description={t(
                    "Uses the workspace’s Maps Routes account for dispatch and arrival estimates. Provider charges may apply.",
                  )}
                  onChange={(value) => update("route_eta_enabled", value)}
                />
              </Box>
              <Box
                component="fieldset"
                sx={{
                  ...groupStyle,
                  pt: 1.25,
                  borderTop: "1px solid",
                  borderColor: "divider",
                }}
              >
                <Typography
                  component="legend"
                  sx={{ pr: 1, fontSize: ".875rem", fontWeight: 750 }}
                >
                  {t("Dock waiting charges")}
                </Typography>
                <Box sx={fieldGrid}>
                  {numberField(
                    "dock_free_minutes",
                    "Free dock waiting time (minutes)",
                    0,
                    1440,
                  )}
                  {numberField(
                    "detention_rate_per_hour",
                    "Estimated dock waiting charge (₹/hour)",
                    0,
                    100000,
                    0.01,
                  )}
                </Box>
              </Box>
              <Typography sx={muted}>
                {t(
                  "The dock schedule uses these values to estimate waiting charges.",
                )}
              </Typography>
            </SettingsPanel>
          </Box>
        </>
      )}
    </Box>
  );
}
