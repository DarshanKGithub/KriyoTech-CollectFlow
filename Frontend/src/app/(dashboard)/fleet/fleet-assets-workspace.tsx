"use client";
import { ProviderMessage } from "@/components/provider-message";
import { useLanguage, translateLabel } from "@/components/language-provider";

import { ContentSkeleton } from "@/components/content-skeleton";
import { EmptyState } from "@/components/empty-state";
import { UiForm, UiInput, UiLabel, UiSelect } from "@/components/product-ui";
import { WorkflowFeedback } from "@/components/workflow-feedback";
import {
  Alert,
  Box,
  Button,
  ButtonBase,
  Chip,
  Dialog,
  DialogContent,
  DialogTitle,
  InputAdornment,
  TextField,
  Typography,
} from "@mui/material";
import {
  CircleCheck,
  Plus,
  RefreshCw,
  Search,
  Truck,
  UserRound,
  UsersRound,
} from "lucide-react";
import { useState, type FormEvent, type ReactNode } from "react";

export type Vehicle = {
  id: string;
  registration_number: string;
  status: string;
  make_model?: string;
  vehicle_type?: string;
  capacity?: string | null;
  capacity_unit?: string;
  expected_km_per_litre?: string | null;
  ownership_type?: string;
};

export type Driver = {
  id: string;
  name: string;
  status: string;
  account_email?: string | null;
  contact_phone?: string;
  reference_code?: string;
};

export type Member = {
  id: string;
  email: string;
  name: string;
  role: string;
  is_active: boolean;
};

export type AssetView = "vehicles" | "drivers";

const panel = {
  bgcolor: "#FFFFFF",
  border: "1px solid",
  borderColor: "divider",
  borderRadius: 2.5,
  boxShadow: "0 2px 6px #20372B08",
  minWidth: 0,
};
const iconTile = {
  flexShrink: 0,
  width: 36,
  height: 36,
  display: "grid",
  placeItems: "center",
  borderRadius: 2,
  bgcolor: "#E5EFE6",
  color: "#214735",
};
const wideRegister = "@container fleet-assets (min-width: 760px)";
const number = new Intl.NumberFormat("en-IN");
const vehicleTypes = {
  LCV: "LCV",
  RIGID: "Rigid",
  TRAILER: "Trailer",
  TANKER: "Tanker",
  REFRIGERATED: "Refrigerated",
};
const capacityUnits = { TONNE: "tonne", KG: "kg", CBM: "m³", PALLET: "pallet" };

const viewOptions = [
  { view: "vehicles", label: "Vehicles", icon: Truck },
  { view: "drivers", label: "Drivers", icon: UsersRound },
] as const;

export function FleetAssetsWorkspace({
  vehicles,
  drivers,
  members,
  loading,
  saving,
  message,
  form,
  onForm,
  onSubmit,
  onRefresh,
  initialView = "vehicles",
}: {
  vehicles: Vehicle[];
  drivers: Driver[];
  members: Member[];
  loading: boolean;
  saving: boolean;
  message: string;
  form: AssetView | null;
  onForm: (form: AssetView | null) => void;
  onSubmit: (event: FormEvent<HTMLFormElement>, view: AssetView) => void;
  onRefresh: () => Promise<void>;
  initialView?: AssetView;
}) {
  const { t } = useLanguage();
  const [view, setView] = useState<AssetView>(initialView);
  const [query, setQuery] = useState("");
  const [refreshing, setRefreshing] = useState(false);
  const isVehicleView = view === "vehicles";
  const formView = form ?? view;
  const isVehicleForm = formView === "vehicles";
  const singular = isVehicleView ? "vehicle" : "driver";
  const searching = query.trim().toLowerCase();
  const disabled = loading || saving || refreshing;
  const loadError =
    message.startsWith("Could not load fleet data") ||
    message.startsWith("Could not refresh the fleet directory");
  const headings = isVehicleView
    ? ["Vehicle", "Type and capacity", "Fuel benchmark", "Ownership", "Status"]
    : ["Driver", "Phone number", "Driver account", "Status"];

  const metrics = [
    { label: "Registered vehicles", value: vehicles.length, icon: Truck },
    {
      label: "Active vehicles",
      value: vehicles.filter((vehicle) => vehicle.status === "ACTIVE").length,
      icon: CircleCheck,
    },
    { label: "Registered drivers", value: drivers.length, icon: UsersRound },
    {
      label: "Active drivers",
      value: drivers.filter((driver) => driver.status === "ACTIVE").length,
      icon: UserRound,
    },
  ];
  const matches = (values: (string | null | undefined)[]) =>
    values.filter(Boolean).join(" ").toLowerCase().includes(searching);
  const visible = isVehicleView
    ? vehicles
        .filter((vehicle) =>
          matches([
            vehicle.registration_number,
            vehicle.make_model,
            vehicle.vehicle_type,
          ]),
        )
        .map((vehicle) => ({
          id: vehicle.id,
          title: vehicle.registration_number,
          detail: vehicle.make_model,
          status: vehicle.status,
          specification: [
            <>
              <span>
                {vehicleTypes[
                  vehicle.vehicle_type as keyof typeof vehicleTypes
                ] ||
                  vehicle.vehicle_type ||
                  t("Type pending")}
              </span>
              <Box
                component="span"
                sx={{ display: "block", color: "#53685C", fontSize: ".75rem" }}
              >
                {vehicle.capacity
                  ? [
                      vehicle.capacity,
                      capacityUnits[
                        vehicle.capacity_unit as keyof typeof capacityUnits
                      ] || vehicle.capacity_unit,
                    ]
                      .filter(Boolean)
                      .join(" ")
                  : t("Capacity pending")}
              </Box>
            </>,
            vehicle.expected_km_per_litre
              ? `${vehicle.expected_km_per_litre} km/L`
              : "—",
            vehicle.ownership_type || "—",
          ],
        }))
    : drivers
        .filter((driver) =>
          matches([
            driver.name,
            driver.contact_phone,
            driver.reference_code,
            driver.account_email,
          ]),
        )
        .map((driver) => ({
          id: driver.id,
          title: driver.name,
          detail: driver.reference_code,
          status: driver.status,
          specification: [
            driver.contact_phone || "—",
            driver.account_email || "No sign-in account",
          ],
        }));
  const total = isVehicleView ? vehicles.length : drivers.length;

  async function refresh() {
    setRefreshing(true);
    try {
      await onRefresh();
    } finally {
      setRefreshing(false);
    }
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
        containerName: "fleet-assets",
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
            {t("Fleet directory")}
          </Typography>
          <Typography sx={{ mt: 0.5, fontSize: ".875rem", color: "#D7E9DC" }}>
            {t("Manage vehicles and drivers for trip assignment.")}
          </Typography>
        </Box>
        <Button
          variant="outlined"
          disabled={disabled}
          onClick={() => void refresh()}
          startIcon={<RefreshCw size={16} aria-hidden />}
          sx={{
            color: "#FFFFFF",
            borderColor: "#86A592",
            "&:hover": { bgcolor: "#FFFFFF18" },
            "&.Mui-disabled": { color: "#CADAD0", borderColor: "#6E927C" },
          }}
        >
          {refreshing ? t("Refreshing…") : t("Refresh data")}
        </Button>
      </Box>

      <Box
        component="dl"
        aria-label={t("Fleet asset summary")}
        sx={{
          mt: 0,
          mb: 0,
          display: "grid",
          gridTemplateColumns: "repeat(2, minmax(0, 1fr))",
          gap: { xs: 1, sm: 1.5 },
          "@container fleet-assets (min-width: 660px)": {
            gridTemplateColumns: "repeat(4, minmax(0, 1fr))",
          },
        }}
      >
        {metrics.map(({ label, value, icon: Icon }) => (
          <Box
            key={label}
            sx={{
              ...panel,
              display: "flex",
              alignItems: "center",
              gap: { xs: 0.75, sm: 1.25 },
              p: { xs: 1, sm: 1.5 },
            }}
          >
            <Box
              aria-hidden
              sx={{
                ...iconTile,
                width: { xs: 28, sm: 36 },
                height: { xs: 28, sm: 36 },
              }}
            >
              <Icon size={17} />
            </Box>
            <Box sx={{ minWidth: 0 }}>
              <Typography
                component="dt"
                sx={{
                  color: "#53685C",
                  fontSize: ".8125rem",
                  fontWeight: 600,
                  lineHeight: 1.25,
                }}
              >
                {label}
              </Typography>
              <Typography
                component="dd"
                sx={{
                  m: 0,
                  mt: 0.25,
                  fontVariantNumeric: "tabular-nums",
                  fontWeight: 750,
                  fontSize: "1.25rem",
                  lineHeight: 1.15,
                }}
              >
                {loading || (loadError && !value) ? "—" : number.format(value)}
              </Typography>
            </Box>
          </Box>
        ))}
      </Box>

      {message && !form && (
        <WorkflowFeedback
          message={message}
          severity={
            message.startsWith("Saved successfully, but")
              ? "warning"
              : message === "Saved successfully."
                ? "success"
                : "error"
          }
        />
      )}

      <Box
        component="section"
        aria-labelledby="fleet-asset-register"
        aria-busy={loading || refreshing}
        sx={panel}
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
          <Box
            role="group"
            aria-label={t("Fleet directory view")}
            sx={{
              display: "inline-flex",
              flexWrap: "wrap",
              gap: 0.5,
              p: 0.5,
              border: "1px solid #DEE7DF",
              borderRadius: 2,
              bgcolor: "#F4F7F1",
            }}
          >
            {viewOptions.map(({ view: option, label, icon: Icon }) => (
              <ButtonBase
                key={option}
                aria-pressed={view === option}
                disabled={saving}
                onClick={() => {
                  if (view === option) return;
                  setView(option);
                  setQuery("");
                }}
                sx={{
                  minHeight: 36,
                  borderRadius: 1.5,
                  gap: 0.75,
                  px: 1.25,
                  py: 0.5,
                  fontSize: ".875rem",
                  fontWeight: 700,
                  color: "#53685C",
                  "&[aria-pressed=true]": {
                    bgcolor: "#FFFFFF",
                    color: "#214735",
                    boxShadow: "0 1px 3px #20372B18",
                  },
                  "&.Mui-focusVisible": {
                    outline: "2px solid #16734A",
                    outlineOffset: -2,
                  },
                }}
              >
                <Icon size={16} aria-hidden />
                {label}
              </ButtonBase>
            ))}
          </Box>
          <Box
            sx={{
              display: "flex",
              alignItems: "center",
              flexWrap: "wrap",
              gap: 1,
              flex: "1 1 320px",
              justifyContent: "flex-end",
            }}
          >
            <TextField
              size="small"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder={
                isVehicleView
                  ? t("Registration, model, or type")
                  : t("Name, phone, or account")
              }
              slotProps={{
                htmlInput: { "aria-label": `Search ${view}` },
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
                flex: "1 1 180px",
                [wideRegister]: { flex: "0 1 300px" },
              }}
            />
            <Button
              variant="contained"
              disableElevation
              disabled={disabled}
              onClick={() => onForm(view)}
              aria-haspopup="dialog"
              startIcon={<Plus size={17} aria-hidden />}
              sx={{ minHeight: 40 }}
            >
              {t("Add {value1}", { value1: String(singular) })}
            </Button>
          </Box>
        </Box>

        <Box sx={{ px: { xs: 1.5, sm: 2 }, pb: 1.25 }}>
          <Typography
            component="h2"
            id="fleet-asset-register"
            sx={{ fontSize: "1.0625rem", fontWeight: 750 }}
          >
            {isVehicleView ? t("Vehicle register") : t("Driver register")}
          </Typography>
          {!loading && (!loadError || total > 0) && (
            <Typography
              aria-live="polite"
              sx={{ fontSize: ".8125rem", color: "#53685C" }}
            >
              {searching
                ? t("{value1} of {value2} {value3}", {
                    value1: String(number.format(visible.length)),
                    value2: String(number.format(total)),
                    value3: String(view),
                  })
                : `${number.format(total)} ${total === 1 ? singular : view}`}
            </Typography>
          )}
        </Box>
        {loading ? (
          <ContentSkeleton
            variant="table"
            rows={5}
            label={t("Loading {value1}", { value1: String(view) })}
          />
        ) : visible.length > 0 ? (
          <AssetRegister
            headings={headings}
            entries={visible}
            vehicleView={isVehicleView}
          />
        ) : (
          <Box sx={{ borderTop: "1px solid", borderColor: "divider" }}>
            <EmptyState
              kind={
                loadError && total === 0
                  ? "error"
                  : searching
                    ? "search"
                    : "empty"
              }
              title={
                loadError && total === 0
                  ? t("Could not load {value1}", { value1: String(view) })
                  : searching
                    ? t("No {value1} match your search", {
                        value1: String(view),
                      })
                    : t("No {value1} registered", { value1: String(view) })
              }
              description={
                loadError && total === 0
                  ? t("Refresh the directory to try again.")
                  : searching
                    ? isVehicleView
                      ? t("Try another registration, model, or type.")
                      : t("Try another name, phone number, or account.")
                    : t(
                        "Add a {value1} to make them available for trip assignment.",
                        { value1: String(singular) },
                      )
              }
              actionLabel={
                loadError && total === 0
                  ? t("Retry")
                  : searching
                    ? t("Clear search")
                    : t("Add {value1}", { value1: String(singular) })
              }
              onAction={() => {
                if (disabled) return;
                if (loadError && total === 0) {
                  void refresh();
                  return;
                }
                if (searching) setQuery("");
                else onForm(view);
              }}
            />
          </Box>
        )}
      </Box>
      <Dialog
        open={form !== null}
        onClose={() => {
          if (!saving) onForm(null);
        }}
        fullWidth
        maxWidth="sm"
        aria-labelledby="fleet-asset-registration-title"
      >
        <DialogTitle
          id="fleet-asset-registration-title"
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
            {isVehicleForm ? (
              <Truck size={18} aria-hidden />
            ) : (
              <UserRound size={18} aria-hidden />
            )}
          </Box>
          {isVehicleForm ? t("Register a vehicle") : t("Add a driver")}
        </DialogTitle>
        <DialogContent dividers>
          {message && (
            <Alert severity="error" sx={{ mb: 1.5 }}>
              <ProviderMessage message={message} />
            </Alert>
          )}
          <AssetForm
            view={formView}
            members={members}
            drivers={drivers}
            saving={saving}
            onSubmit={onSubmit}
            onClose={() => onForm(null)}
          />
        </DialogContent>
      </Dialog>
    </Box>
  );
}

function AssetRegister({
  headings,
  entries,
  vehicleView,
}: {
  headings: string[];
  entries: {
    id: string;
    title: string;
    detail?: string;
    status: string;
    specification: ReactNode[];
  }[];
  vehicleView: boolean;
}) {
  const { t } = useLanguage();
  const columns = vehicleView
    ? "minmax(0, 1.35fr) minmax(0, 1.12fr) minmax(0, .8fr) minmax(0, .8fr) 112px"
    : "minmax(0, 1.2fr) minmax(0, 1fr) minmax(0, 1.5fr) 112px";
  const Icon = vehicleView ? Truck : UserRound;
  const row = {
    display: "grid",
    gridTemplateColumns: "repeat(2, minmax(0, 1fr))",
    gap: { xs: 1, sm: 1.5 },
    alignItems: "center",
    px: { xs: 1.5, sm: 2 },
    [wideRegister]: { gridTemplateColumns: columns },
  };
  return (
    <Box
      role="table"
      aria-labelledby="fleet-asset-register"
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
          [wideRegister]: {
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
            ...row,
            py: 0.9,
            bgcolor: "#F4F7F1",
            color: "#53685C",
            fontSize: ".8125rem",
            fontWeight: 700,
          }}
        >
          {headings.map((heading) => (
            <Box role="columnheader" key={heading}>
              {translateLabel(heading, t)}
            </Box>
          ))}
        </Box>
      </Box>
      <Box role="rowgroup">
        {entries.map((entry) => (
          <Box
            role="row"
            key={entry.id}
            sx={{
              ...row,
              py: 1.25,
              "& + &": { borderTop: "1px solid", borderColor: "divider" },
              [wideRegister]: {
                ...row[wideRegister],
                py: 1,
                "&:hover": { bgcolor: "#F8FAF6" },
              },
            }}
          >
            <Box
              role="rowheader"
              sx={{
                gridColumn: "1 / -1",
                [wideRegister]: { gridColumn: "auto" },
                display: "flex",
                alignItems: "center",
                gap: 1,
                minWidth: 0,
                overflowWrap: "anywhere",
              }}
            >
              <Box sx={iconTile}>
                <Icon size={17} aria-hidden />
              </Box>
              <Box>
                <Typography
                  sx={{
                    fontSize: ".9375rem",
                    fontWeight: 750,
                    lineHeight: 1.3,
                  }}
                >
                  {translateLabel(entry.title, t)}
                </Typography>
                {entry.detail && (
                  <Typography
                    sx={{ mt: 0.25, color: "#53685C", fontSize: ".8125rem" }}
                  >
                    {entry.detail}
                  </Typography>
                )}
              </Box>
            </Box>
            {entry.specification.map((value, index) => (
              <Box
                role="cell"
                key={headings[index + 1]}
                sx={{
                  minWidth: 0,
                  overflowWrap: "anywhere",
                  fontSize: ".875rem",
                }}
              >
                <Typography
                  aria-hidden
                  sx={{
                    color: "#53685C",
                    fontSize: ".75rem",
                    fontWeight: 650,
                    [wideRegister]: { display: "none" },
                  }}
                >
                  {headings[index + 1]}
                </Typography>
                {value}
              </Box>
            ))}
            <Box role="cell">
              <Typography
                aria-hidden
                sx={{
                  mb: 0.25,
                  color: "#53685C",
                  fontSize: ".75rem",
                  fontWeight: 650,
                  [wideRegister]: { display: "none" },
                }}
              >
                {t("Status")}
              </Typography>
              <Chip
                size="small"
                label={
                  entry.status === "ACTIVE"
                    ? t("Active")
                    : entry.status === "INACTIVE"
                      ? t("Inactive")
                      : entry.status.replaceAll("_", " ")
                }
                sx={{
                  bgcolor: entry.status === "ACTIVE" ? "#E2F0E5" : "#EEF0ED",
                  color: entry.status === "ACTIVE" ? "#174C35" : "#48564D",
                  fontWeight: 700,
                }}
              />
            </Box>
          </Box>
        ))}
      </Box>
    </Box>
  );
}

function AssetForm({
  view,
  members,
  drivers,
  saving,
  onSubmit,
  onClose,
}: {
  view: AssetView;
  members: Member[];
  drivers: Driver[];
  saving: boolean;
  onSubmit: (event: FormEvent<HTMLFormElement>, view: AssetView) => void;
  onClose: () => void;
}) {
  const { t } = useLanguage();
  const vehicle = view === "vehicles";
  const accounts = members.filter(
    (member) =>
      member.role === "DRIVER" &&
      member.is_active &&
      !drivers.some((driver) => driver.account_email === member.email),
  );
  return (
    <Box
      sx={{
        "& .asset-field": {
          minWidth: 0,
          display: "grid",
          alignContent: "start",
          gap: 0.5,
        },
        "& .MuiOutlinedInput-root": { bgcolor: "#FFFFFF" },
      }}
    >
      <UiForm onSubmit={(event) => onSubmit(event, view)}>
        <Box
          sx={{
            display: "grid",
            gridTemplateColumns:
              "repeat(auto-fit, minmax(min(100%, 14rem), 1fr))",
            gap: 1.25,
          }}
        >
          {vehicle ? (
            <>
              <AssetField
                id="registration_number"
                label={t("Registration number")}
                required
              >
                <UiInput
                  name="registration_number"
                  id="registration_number"
                  required
                  placeholder={t("KA 01 AB 1234")}
                />
              </AssetField>
              <AssetField id="make_model" label={t("Make and model")}>
                <UiInput
                  name="make_model"
                  id="make_model"
                  placeholder={t("e.g. Tata 407")}
                />
              </AssetField>
              <AssetField id="vehicle_type" label={t("Vehicle type")}>
                <UiSelect
                  name="vehicle_type"
                  id="vehicle_type"
                  aria-label="Vehicle type"
                  defaultValue=""
                >
                  <option value="">{t("Select type")}</option>
                  {Object.entries(vehicleTypes).map(([value, label]) => (
                    <option key={value} value={value}>
                      {label}
                    </option>
                  ))}
                </UiSelect>
              </AssetField>
              <AssetField id="ownership_type" label={t("Ownership")}>
                <UiInput
                  name="ownership_type"
                  id="ownership_type"
                  placeholder={t("Owned or leased")}
                />
              </AssetField>
              <AssetField id="capacity" label={t("Capacity")}>
                <UiInput
                  name="capacity"
                  id="capacity"
                  type="number"
                  step="0.001"
                  min="0"
                />
              </AssetField>
              <AssetField id="capacity_unit" label={t("Capacity unit")}>
                <UiSelect
                  name="capacity_unit"
                  id="capacity_unit"
                  defaultValue=""
                >
                  <option value="">{t("Select unit")}</option>
                  {Object.entries(capacityUnits).map(([value, label]) => (
                    <option key={value} value={value}>
                      {label}
                    </option>
                  ))}
                </UiSelect>
              </AssetField>
              <AssetField
                id="expected_km_per_litre"
                label={t("Expected fuel efficiency (km/L)")}
              >
                <UiInput
                  name="expected_km_per_litre"
                  id="expected_km_per_litre"
                  type="number"
                  step="0.1"
                  min="0.1"
                />
              </AssetField>
            </>
          ) : (
            <>
              <AssetField id="name" label={t("Full name")} required>
                <UiInput
                  name="name"
                  id="name"
                  required
                  placeholder={t("Driver name")}
                />
              </AssetField>
              <AssetField id="contact_phone" label={t("Phone number")}>
                <UiInput name="contact_phone" id="contact_phone" type="tel" />
              </AssetField>
              <AssetField
                id="reference_code"
                label={t("Staff ID or reference")}
              >
                <UiInput name="reference_code" id="reference_code" />
              </AssetField>
              <AssetField id="user_id" label={t("Driver sign-in account")}>
                <UiSelect name="user_id" id="user_id" defaultValue="">
                  <option value="">{t("No account linked")}</option>
                  {accounts.map((member) => (
                    <option key={member.id} value={member.id}>
                      {member.name
                        ? `${member.name} · ${member.email}`
                        : member.email}
                    </option>
                  ))}
                </UiSelect>
              </AssetField>
            </>
          )}
        </Box>
        <Box
          sx={{
            display: "flex",
            flexWrap: "wrap",
            justifyContent: "flex-end",
            gap: 1,
            mt: 1.5,
          }}
        >
          <Button type="button" disabled={saving} onClick={onClose}>
            {t("Cancel")}
          </Button>
          <Button
            type="submit"
            variant="contained"
            disableElevation
            disabled={saving}
          >
            {saving
              ? t("Saving…")
              : vehicle
                ? t("Save vehicle")
                : t("Save driver")}
          </Button>
        </Box>
      </UiForm>
    </Box>
  );
}

function AssetField({
  id,
  label,
  required,
  children,
}: {
  id: string;
  label: string;
  required?: boolean;
  children: ReactNode;
}) {
  return (
    <div className="asset-field">
      <UiLabel htmlFor={id}>
        {label}
        {required && <span aria-hidden> *</span>}
      </UiLabel>
      {children}
    </div>
  );
}
