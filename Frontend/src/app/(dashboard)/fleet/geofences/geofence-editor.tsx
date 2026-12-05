"use client";
import { useLanguage, translateLabel } from "@/components/language-provider";

import { UiForm, UiInput, UiLabel, UiSelect } from "@/components/product-ui";
import { Alert, Box, Button, Typography } from "@mui/material";
import { MapPin } from "lucide-react";
import {
  useEffect,
  useRef,
  useState,
  type FormEvent,
  type ReactNode,
} from "react";
import { GeofenceMapEditor } from "./geofence-map-editor";

export const siteTypes = {
  FACTORY: "Factory",
  WAREHOUSE: "Warehouse",
  CUSTOMER: "Customer",
  OTHER: "Other",
};
type Shape = "CIRCLE" | "POLYGON";
type Point = [number, number];
export type Geofence = {
  id: string;
  name: string;
  site_type: keyof typeof siteTypes;
  active: boolean;
  current_version: number;
  dwell_alert_minutes: number;
  shape: Shape;
  geometry: { center?: Point; radius_m?: number; coordinates?: Point[][] };
};
export type FenceDraft = {
  name: string;
  site_type: keyof typeof siteTypes;
  shape: Shape;
  geometry:
    | { center: Point; radius_m: number }
    | { type: "Polygon"; coordinates: Point[][] };
  reason: string;
  dwell_alert_minutes: number;
};

function editablePoints(fence: Geofence | null): Point[] {
  const points = [...(fence?.geometry?.coordinates?.[0] ?? [])];
  const first = points[0];
  const last = points.at(-1);
  if (points.length > 1 && last && first[0] === last[0] && first[1] === last[1])
    points.pop();
  return points;
}

export function GeofenceEditor({
  fence,
  saving,
  loading,
  error,
  onSave,
  onClose,
}: {
  fence: Geofence | null;
  saving: boolean;
  loading: boolean;
  error: string;
  onSave: (draft: FenceDraft) => Promise<void>;
  onClose: () => void;
}) {
  const { t } = useLanguage();
  const heading = useRef<HTMLHeadingElement>(null);
  const [name, setName] = useState(fence?.name ?? "");
  const [siteType, setSiteType] = useState(fence?.site_type ?? "WAREHOUSE");
  const [shape, setShape] = useState<Shape>(fence?.shape ?? "CIRCLE");
  const [longitude, setLongitude] = useState(
    String(fence?.geometry?.center?.[0] ?? ""),
  );
  const [latitude, setLatitude] = useState(
    String(fence?.geometry?.center?.[1] ?? ""),
  );
  const [radius, setRadius] = useState(
    String(fence?.geometry?.radius_m ?? 300),
  );
  const [points, setPoints] = useState(() => editablePoints(fence));
  const [dwell, setDwell] = useState(String(fence?.dwell_alert_minutes ?? 60));
  const [reason, setReason] = useState("");
  const [geometryError, setGeometryError] = useState("");

  useEffect(() => {
    heading.current?.focus();
  }, []);

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (saving || loading) return;
    if (shape === "POLYGON" && points.length < 3) {
      setGeometryError("Add at least three map points to draw this polygon.");
      return;
    }
    setGeometryError("");
    const geometry: FenceDraft["geometry"] =
      shape === "CIRCLE"
        ? {
            center: [Number(longitude), Number(latitude)],
            radius_m: Number(radius),
          }
        : { type: "Polygon", coordinates: [points] };
    void onSave({
      name,
      site_type: siteType,
      shape,
      geometry,
      reason,
      dwell_alert_minutes: Number(dwell),
    });
  }

  return (
    <Box
      component="section"
      id="geofence-editor"
      aria-labelledby="geofence-editor-title"
      sx={{
        minWidth: 0,
        bgcolor: "#FFFFFF",
        border: "1px solid",
        borderColor: "divider",
        borderRadius: 2.5,
        overflow: "hidden",
      }}
    >
      <Box
        component="header"
        sx={{
          display: "flex",
          alignItems: "center",
          gap: 1,
          bgcolor: "#F4F7F1",
          color: "#214735",
          px: 2,
          py: 1.25,
        }}
      >
        <MapPin size={18} aria-hidden />
        <Typography
          ref={heading}
          tabIndex={-1}
          component="h2"
          id="geofence-editor-title"
          sx={{
            fontSize: "1.0625rem",
            fontWeight: 750,
            scrollMarginTop: "calc(var(--workspace-navbar-height, 0px) + 12px)",
          }}
        >
          {fence
            ? t("Edit {value1} boundary", { value1: String(fence.name) })
            : t("Create a site boundary")}
        </Typography>
      </Box>
      <UiForm onSubmit={submit}>
        <Box sx={{ p: { xs: 1.5, sm: 2 }, display: "grid", gap: 1.5 }}>
          {(geometryError || error) && (
            <Alert severity="error">
              {translateLabel(geometryError, t) || translateLabel(error, t)}
            </Alert>
          )}
          <Box
            sx={{
              display: "grid",
              alignItems: "start",
              gap: 2,
              "@container geofences (min-width: 920px)": {
                gridTemplateColumns: "minmax(0, 1.9fr) minmax(0, 1fr)",
              },
            }}
          >
            <Box sx={{ minWidth: 0, display: "grid", gap: 1.25 }}>
              <GeofenceMapEditor
                key={shape}
                shape={shape}
                center={
                  latitude !== "" && longitude !== ""
                    ? {
                        latitude: Number(latitude),
                        longitude: Number(longitude),
                      }
                    : null
                }
                radiusM={Number(radius) || 300}
                points={points}
                onPickCenter={(lat, lon) => {
                  setLatitude(lat.toFixed(6));
                  setLongitude(lon.toFixed(6));
                }}
                onAddPoint={(lon, lat) => {
                  setGeometryError("");
                  setPoints((current) => [...current, [lon, lat]]);
                }}
                onUndoPoint={() => setPoints((current) => current.slice(0, -1))}
              />
              {shape === "CIRCLE" ? (
                <Box
                  sx={{
                    display: "grid",
                    gridTemplateColumns: {
                      xs: "minmax(0, 1fr)",
                      sm: "repeat(3, minmax(0, 1fr))",
                    },
                    gap: 1,
                  }}
                >
                  <Field id="fence-latitude" label={t("Centre latitude")}>
                    <UiInput
                      id="fence-latitude"
                      required
                      type="number"
                      min="-90"
                      max="90"
                      step="any"
                      value={latitude}
                      onChange={(event) => setLatitude(event.target.value)}
                    />
                  </Field>
                  <Field id="fence-longitude" label={t("Centre longitude")}>
                    <UiInput
                      id="fence-longitude"
                      required
                      type="number"
                      min="-180"
                      max="180"
                      step="any"
                      value={longitude}
                      onChange={(event) => setLongitude(event.target.value)}
                    />
                  </Field>
                  <Field id="fence-radius" label={t("Radius (m)")}>
                    <UiInput
                      id="fence-radius"
                      required
                      type="number"
                      min="25"
                      max="100000"
                      value={radius}
                      onChange={(event) => setRadius(event.target.value)}
                    />
                  </Field>
                </Box>
              ) : (
                <Box
                  sx={{
                    display: "flex",
                    flexWrap: "wrap",
                    alignItems: "center",
                    justifyContent: "space-between",
                    gap: 0.75,
                  }}
                >
                  <Typography sx={{ color: "#53685C", fontSize: ".8125rem" }}>
                    {t(
                      "Add at least three distinct points. The boundary closes automatically.",
                    )}
                  </Typography>
                  <Button
                    type="button"
                    size="small"
                    variant="outlined"
                    onClick={() => setPoints([])}
                    disabled={!points.length}
                  >
                    {t("Clear points")}
                  </Button>
                </Box>
              )}
            </Box>
            <Box
              sx={{
                display: "grid",
                gap: 1.25,
                minWidth: 0,
                bgcolor: "#F6F8F3",
                border: "1px solid #DBE6DC",
                borderRadius: 2,
                p: { xs: 1.25, sm: 1.5 },
                "& .MuiOutlinedInput-root": { bgcolor: "#FFFFFF" },
              }}
            >
              <Field id="fence-name" label={t("Site name")}>
                <UiInput
                  id="fence-name"
                  required
                  maxLength={160}
                  value={name}
                  onChange={(event) => setName(event.target.value)}
                  placeholder={t("Pune distribution centre")}
                />
              </Field>
              <Field id="fence-site-type" label={t("Site type")}>
                <UiSelect
                  id="fence-site-type"
                  value={siteType}
                  onChange={(event) =>
                    setSiteType(event.target.value as Geofence["site_type"])
                  }
                >
                  {Object.entries(siteTypes).map(([value, label]) => (
                    <option key={value} value={value}>
                      {label}
                    </option>
                  ))}
                </UiSelect>
              </Field>
              <Field id="fence-shape" label={t("Boundary shape")}>
                <UiSelect
                  id="fence-shape"
                  value={shape}
                  onChange={(event) => {
                    setShape(event.target.value as Shape);
                    setGeometryError("");
                  }}
                >
                  <option value="CIRCLE">{t("Circle around a point")}</option>
                  <option value="POLYGON">{t("Draw a polygon")}</option>
                </UiSelect>
              </Field>
              <Field id="fence-dwell" label={t("Dwell alert (minutes)")}>
                <UiInput
                  id="fence-dwell"
                  required
                  type="number"
                  min="0"
                  max="10080"
                  value={dwell}
                  onChange={(event) => setDwell(event.target.value)}
                  helperText={t("Enter 0 to turn off dwell alerts.")}
                />
              </Field>
              <Field
                id="fence-reason"
                label={
                  fence
                    ? t("Reason for boundary change")
                    : t("Reason for setup")
                }
              >
                <UiInput
                  id="fence-reason"
                  required
                  minLength={8}
                  maxLength={300}
                  value={reason}
                  onChange={(event) => setReason(event.target.value)}
                  placeholder={
                    fence
                      ? t("Adjust to current facility perimeter")
                      : t("Initial site boundary setup")
                  }
                />
              </Field>
            </Box>
          </Box>
        </Box>
        <Box
          sx={{
            display: "flex",
            flexWrap: "wrap",
            justifyContent: "flex-end",
            gap: 1,
            px: 2,
            py: 1.25,
            borderTop: "1px solid",
            borderColor: "divider",
          }}
        >
          <Button type="button" onClick={onClose} disabled={saving}>
            {t("Cancel")}
          </Button>
          <Button
            type="submit"
            variant="contained"
            disableElevation
            disabled={saving || loading}
          >
            {saving
              ? t("Saving…")
              : fence
                ? t("Save new boundary version")
                : t("Save geofence")}
          </Button>
        </Box>
      </UiForm>
    </Box>
  );
}

function Field({
  id,
  label,
  children,
}: {
  id: string;
  label: string;
  children: ReactNode;
}) {
  return (
    <Box sx={{ minWidth: 0, display: "grid", alignContent: "start", gap: 0.5 }}>
      <UiLabel htmlFor={id}>{label}</UiLabel>
      {children}
    </Box>
  );
}
