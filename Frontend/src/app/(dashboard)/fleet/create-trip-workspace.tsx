"use client";
import { ProviderMessage } from "@/components/provider-message";
import { useLanguage } from "@/components/language-provider";

import { Alert, Box, Button, Typography } from "@mui/material";
import NextLink from "next/link";
import {
  ArrowRight,
  CalendarClock,
  ClipboardList,
  Flag,
  MapPin,
  RefreshCw,
  Route,
  Truck,
  UserRound,
  type LucideIcon,
} from "lucide-react";
import { useContext, useState, type FormEvent, type ReactNode } from "react";
import { ContentSkeleton } from "@/components/content-skeleton";
import { UiForm, UiInput, UiSelect } from "@/components/product-ui";
import { WorkspaceAccessContext } from "@/components/workspace-access-context";
import { canShowNavigation } from "@/lib/navigation-access";

type Props = {
  vehicles: {
    id: string;
    registration_number: string;
    status: string;
    make_model?: string;
  }[];
  drivers: { id: string; name: string; status: string }[];
  orders: {
    id: string;
    order_number: string;
    customer: { name: string };
    origin: string;
    destination: string;
  }[];
  loading: boolean;
  saving: boolean;
  message: string;
  onRefresh: () => Promise<void>;
  onSubmit: (event: FormEvent<HTMLFormElement>) => void;
};

const emptyDraft = {
  tripNumber: "",
  orderId: "",
  vehicleId: "",
  driverId: "",
  pickup: "",
  delivery: "",
  startsAt: "",
};
const input = "w-full";
const panel = {
  minWidth: 0,
  bgcolor: "#FFFFFF",
  border: "1px solid",
  borderColor: "divider",
  borderRadius: 2,
  boxShadow: "0 2px 6px #20372B08",
  overflow: "hidden",
};
const formGrid = {
  display: "grid",
  gridTemplateColumns: {
    xs: "minmax(0, 1fr)",
    sm: "repeat(2, minmax(0, 1fr))",
  },
  gap: 1.5,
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

function TripField({
  label,
  optional = false,
  wide = false,
  children,
}: {
  label: string;
  optional?: boolean;
  wide?: boolean;
  children: ReactNode;
}) {
  const { t } = useLanguage();
  return (
    <Box
      component="label"
      sx={{
        display: "grid",
        alignContent: "start",
        gap: 0.5,
        minWidth: 0,
        ...(wide && { gridColumn: "1 / -1" }),
      }}
    >
      <Typography
        component="span"
        sx={{ color: "#20372B", fontSize: ".8125rem", fontWeight: 700 }}
      >
        {label}
        {optional && (
          <Box
            component="span"
            sx={{
              ml: 0.75,
              color: "#53685C",
              fontSize: ".75rem",
              fontWeight: 400,
            }}
          >
            {t("Optional")}
          </Box>
        )}
      </Typography>
      {children}
    </Box>
  );
}

function TripSection({
  title,
  icon: Icon,
  children,
}: {
  title: string;
  icon: LucideIcon;
  children: ReactNode;
}) {
  return (
    <Box component="section" sx={panel}>
      <Box
        sx={{
          display: "flex",
          alignItems: "center",
          gap: 1,
          px: { xs: 1.5, sm: 2 },
          py: 1.25,
          borderBottom: "1px solid",
          borderColor: "divider",
        }}
      >
        <Box sx={iconTile}>
          <Icon size={17} aria-hidden />
        </Box>
        <Typography
          component="h2"
          sx={{ fontSize: "1.0625rem", fontWeight: 750 }}
        >
          {title}
        </Typography>
      </Box>
      <Box sx={{ ...formGrid, p: { xs: 1.5, sm: 2 } }}>{children}</Box>
    </Box>
  );
}

export function CreateTripWorkspace({
  vehicles,
  drivers,
  orders,
  loading,
  saving,
  message,
  onRefresh,
  onSubmit,
}: Props) {
  const { t } = useLanguage();
  const access = useContext(WorkspaceAccessContext);
  const [draft, setDraft] = useState(emptyDraft);
  const [refreshing, setRefreshing] = useState(false);
  const [refreshError, setRefreshError] = useState("");
  const activeVehicles = vehicles.filter(
    (vehicle) => vehicle.status === "ACTIVE",
  );
  const activeDrivers = drivers.filter((driver) => driver.status === "ACTIVE");
  const selectedVehicle = activeVehicles.find(
    (vehicle) => vehicle.id === draft.vehicleId,
  );
  const selectedDriver = activeDrivers.find(
    (driver) => driver.id === draft.driverId,
  );
  const order = orders.find((item) => item.id === draft.orderId);
  const pickup = draft.pickup.trim() || order?.origin;
  const delivery = draft.delivery.trim() || order?.destination;
  const needsResources = !activeVehicles.length || !activeDrivers.length;
  const canOpenRegister = canShowNavigation("/fleet/trips", access);
  const canOpenDirectory = canShowNavigation("/fleet/trucks", access);
  const plannedStart = draft.startsAt
    ? new Date(draft.startsAt).toLocaleString("en-IN", {
        dateStyle: "medium",
        timeStyle: "short",
      })
    : undefined;

  function updateDraft(field: keyof typeof emptyDraft, value: string) {
    setDraft((previous) => ({ ...previous, [field]: value }));
  }

  async function reload() {
    setRefreshing(true);
    setRefreshError("");
    try {
      await onRefresh();
    } catch {
      setRefreshError("Could not refresh fleet data. Try again.");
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
        containerName: "create-trip",
      }}
    >
      <Box
        component="header"
        sx={{
          display: "flex",
          flexDirection: { xs: "column", sm: "row" },
          alignItems: { xs: "flex-start", sm: "center" },
          justifyContent: "space-between",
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
        <Box sx={{ minWidth: 0 }}>
          <Typography
            component="h1"
            sx={{
              fontSize: { xs: "1.5rem", sm: "2rem" },
              fontWeight: 750,
              letterSpacing: "-.035em",
              lineHeight: 1.15,
            }}
          >
            {t("Create a trip")}
          </Typography>
          <Typography sx={{ mt: 0.5, fontSize: ".875rem", color: "#D7E9DC" }}>
            {t(
              "Assign a truck and driver, then review the route before creating a draft.",
            )}
          </Typography>
        </Box>
        {canOpenRegister && (
          <Button
            component={NextLink}
            href="/fleet/trips"
            variant="outlined"
            endIcon={<ArrowRight size={15} aria-hidden />}
            sx={{
              minHeight: 42,
              flexShrink: 0,
              color: "#FFFFFF",
              borderColor: "#9EB9A7",
              "&:hover": { borderColor: "#FFFFFF", bgcolor: "#FFFFFF12" },
              "&.Mui-focusVisible": { outlineColor: "#FFFFFF" },
            }}
          >
            {t("Trip register")}
          </Button>
        )}
      </Box>

      {message && (
        <Alert
          severity={
            message.startsWith("Trip created")
              ? message.includes("could not refresh")
                ? "warning"
                : "success"
              : "error"
          }
        >
          <ProviderMessage message={message} />
        </Alert>
      )}
      {refreshError && (
        <Alert severity="warning">
          <ProviderMessage message={refreshError} />
        </Alert>
      )}

      {loading ? (
        <Box sx={panel}>
          <ContentSkeleton
            variant="form"
            rows={4}
            label={t("Loading trip resources")}
          />
        </Box>
      ) : (
        <UiForm
          onSubmit={(event) => {
            setRefreshError("");
            onSubmit(event);
          }}
          onReset={() => setDraft(emptyDraft)}
        >
          <Box
            sx={{
              display: "grid",
              gap: { xs: 1.5, sm: 2 },
              gridTemplateColumns: "minmax(0, 1fr)",
              alignItems: "start",
              "@container create-trip (min-width: 760px)": {
                gridTemplateColumns: "minmax(0, 2fr) minmax(270px, 1fr)",
              },
            }}
          >
            <Box sx={{ minWidth: 0, display: "grid", gap: { xs: 1.5, sm: 2 } }}>
              <TripSection title={t("Booking and assignment")} icon={Truck}>
                <TripField label={t("Trip number")}>
                  <UiInput
                    className={input}
                    name="trip_number"
                    required
                    maxLength={64}
                    value={draft.tripNumber}
                    onChange={(event) =>
                      updateDraft("tripNumber", event.target.value)
                    }
                    placeholder={t("e.g. TRIP-1042")}
                  />
                </TripField>
                <TripField label={t("Customer reference")} optional>
                  <UiInput
                    className={input}
                    name="customer_reference"
                    maxLength={120}
                    placeholder={t("Booking or customer reference")}
                  />
                </TripField>
                <TripField label={t("Transport order")} optional wide>
                  <UiSelect
                    className={input}
                    name="transport_order_id"
                    aria-label="Transport order"
                    value={order?.id ?? ""}
                    onChange={(event) =>
                      updateDraft("orderId", event.target.value)
                    }
                  >
                    <option value="">{t("No order linked")}</option>
                    {orders.map((item) => (
                      <option key={item.id} value={item.id}>
                        {item.order_number} · {item.customer.name} ·{" "}
                        {item.origin} → {item.destination}
                      </option>
                    ))}
                  </UiSelect>
                </TripField>
                <TripField label={t("Truck")}>
                  <UiSelect
                    className={input}
                    name="vehicle_id"
                    aria-label="Truck"
                    required
                    value={selectedVehicle?.id ?? ""}
                    onChange={(event) =>
                      updateDraft("vehicleId", event.target.value)
                    }
                  >
                    <option value="" disabled>
                      {t("Select a truck")}
                    </option>
                    {activeVehicles.map((vehicle) => (
                      <option key={vehicle.id} value={vehicle.id}>
                        {vehicle.registration_number}
                        {vehicle.make_model && " · " + vehicle.make_model}
                      </option>
                    ))}
                  </UiSelect>
                </TripField>
                <TripField label={t("Driver")}>
                  <UiSelect
                    className={input}
                    name="driver_id"
                    aria-label="Driver"
                    required
                    value={selectedDriver?.id ?? ""}
                    onChange={(event) =>
                      updateDraft("driverId", event.target.value)
                    }
                  >
                    <option value="" disabled>
                      {t("Select a driver")}
                    </option>
                    {activeDrivers.map((driver) => (
                      <option key={driver.id} value={driver.id}>
                        {driver.name}
                      </option>
                    ))}
                  </UiSelect>
                </TripField>
              </TripSection>
              <TripSection title={t("Route and timing")} icon={Route}>
                {order && (
                  <Typography
                    variant="body2"
                    color="text.secondary"
                    sx={{ gridColumn: "1 / -1" }}
                  >
                    {t(
                      "Blank route fields use the linked order’s pickup and delivery locations.",
                    )}
                  </Typography>
                )}
                <TripField label={t("Pickup location")} optional>
                  <UiInput
                    className={input}
                    name="origin"
                    maxLength={240}
                    value={draft.pickup}
                    onChange={(event) =>
                      updateDraft("pickup", event.target.value)
                    }
                    placeholder={order?.origin || t("City, address, or site")}
                  />
                </TripField>
                <TripField label={t("Delivery location")} optional>
                  <UiInput
                    className={input}
                    name="destination"
                    maxLength={240}
                    value={draft.delivery}
                    onChange={(event) =>
                      updateDraft("delivery", event.target.value)
                    }
                    placeholder={
                      order?.destination || t("City, address, or site")
                    }
                  />
                </TripField>
                <TripField label={t("Planned start")} optional>
                  <UiInput
                    className={input}
                    name="starts_at"
                    type="datetime-local"
                    value={draft.startsAt}
                    onChange={(event) =>
                      updateDraft("startsAt", event.target.value)
                    }
                  />
                </TripField>
                <TripField label={t("Starting odometer (km)")} optional>
                  <UiInput
                    className={input}
                    name="odometer_start"
                    type="number"
                    min="0"
                    step="0.1"
                    placeholder={t("Reading at departure")}
                  />
                </TripField>
              </TripSection>
            </Box>

            <Box
              component="section"
              sx={{
                ...panel,
                borderRadius: 2.5,
                boxShadow: "0 5px 18px #20372B0C",
              }}
              aria-labelledby="trip-preview"
            >
              <Box
                sx={{
                  display: "flex",
                  alignItems: "center",
                  gap: 1.25,
                  px: 2,
                  py: 1.75,
                  background: "linear-gradient(115deg, #E8F1E8, #F7F9F1)",
                  borderBottom: "1px solid",
                  borderColor: "divider",
                }}
              >
                <Box
                  sx={{
                    ...iconTile,
                    width: 40,
                    height: 40,
                    borderRadius: 1.25,
                    bgcolor: "#234A37",
                    color: "#FFFFFF",
                  }}
                >
                  <ClipboardList size={19} aria-hidden />
                </Box>
                <Box sx={{ minWidth: 0, flex: 1 }}>
                  <Typography
                    id="trip-preview"
                    component="h2"
                    sx={{
                      fontSize: "1.125rem",
                      fontWeight: 750,
                      letterSpacing: "-.02em",
                      lineHeight: 1.25,
                    }}
                  >
                    {t("Trip preview")}
                  </Typography>
                  {draft.tripNumber.trim() && (
                    <Typography
                      variant="caption"
                      sx={{
                        display: "block",
                        mt: 0.25,
                        color: "#53685C",
                        fontVariantNumeric: "tabular-nums",
                        overflowWrap: "anywhere",
                      }}
                    >
                      {draft.tripNumber.trim()}
                    </Typography>
                  )}
                </Box>
                <Box
                  component="span"
                  sx={{
                    flexShrink: 0,
                    borderRadius: 99,
                    border: "1px solid #C9DBCA",
                    px: 0.875,
                    py: 0.25,
                    bgcolor: "#FBFCF8",
                    color: "#234A37",
                    fontSize: ".75rem",
                    fontWeight: 700,
                  }}
                >
                  {t("Draft")}
                </Box>
              </Box>
              <Box sx={{ p: 1.75, display: "grid", gap: 1.5 }}>
                <Box
                  component="dl"
                  sx={{
                    m: 0,
                    display: "grid",
                    gap: 1.25,
                    bgcolor: "#FAF9F5",
                    p: 1.25,
                    borderRadius: 1.5,
                    border: "1px solid #E4EBE0",
                  }}
                >
                  {[
                    {
                      label: "Pickup",
                      value: pickup,
                      icon: MapPin,
                      background: "#E2F0E5",
                      color: "#174C35",
                    },
                    {
                      label: "Delivery",
                      value: delivery,
                      icon: Flag,
                      background: "#F8ECD9",
                      color: "#794310",
                    },
                  ].map(({ label, value, icon: Icon, background, color }) => (
                    <Box
                      key={label}
                      sx={{
                        position: "relative",
                        minHeight: 34,
                        pl: 5,
                        "&:not(:last-child)::after": {
                          content: '""',
                          position: "absolute",
                          left: "15px",
                          top: 34,
                          bottom: -8,
                          borderLeft: "1px dashed #9AB29E",
                        },
                      }}
                    >
                      <Typography
                        component="dt"
                        variant="caption"
                        sx={{
                          display: "block",
                          color: "#53685C",
                          fontWeight: 600,
                        }}
                      >
                        <Box
                          component="span"
                          sx={{
                            position: "absolute",
                            left: 0,
                            top: 0,
                            display: "grid",
                            placeItems: "center",
                            width: 32,
                            height: 32,
                            borderRadius: 99,
                            bgcolor: background,
                            color,
                          }}
                        >
                          <Icon size={15} aria-hidden />
                        </Box>
                        {label}
                      </Typography>
                      <Typography
                        component="dd"
                        sx={{
                          m: 0,
                          color: value ? "#20372B" : "#53685C",
                          fontSize: ".9375rem",
                          fontWeight: value ? 750 : 500,
                          lineHeight: 1.3,
                          overflowWrap: "anywhere",
                        }}
                      >
                        {value || t("Not set")}
                      </Typography>
                    </Box>
                  ))}
                </Box>
                <Box
                  component="dl"
                  sx={{
                    m: 0,
                    display: "grid",
                    gridTemplateColumns: "repeat(2, minmax(0, 1fr))",
                    gap: 0.75,
                  }}
                >
                  {[
                    {
                      label: "Truck",
                      value: selectedVehicle?.registration_number,
                      placeholder: "Not selected",
                      icon: Truck,
                    },
                    {
                      label: "Driver",
                      value: selectedDriver?.name,
                      placeholder: "Not selected",
                      icon: UserRound,
                    },
                    {
                      label: "Order",
                      value:
                        order &&
                        order.order_number + " · " + order.customer.name,
                      placeholder: "No order linked",
                      icon: ClipboardList,
                    },
                    {
                      label: "Planned start",
                      value: plannedStart,
                      placeholder: "Not set",
                      icon: CalendarClock,
                    },
                  ].map(({ label, value, placeholder, icon: Icon }) => (
                    <Box
                      key={label}
                      sx={{
                        minWidth: 0,
                        borderRadius: 1.25,
                        border: "1px solid #E4EBE0",
                        px: 1,
                        py: 0.75,
                        bgcolor: "#FCFDF9",
                      }}
                    >
                      <Typography
                        component="dt"
                        variant="caption"
                        sx={{
                          display: "flex",
                          alignItems: "center",
                          gap: 0.5,
                          color: "#53685C",
                          fontWeight: 600,
                        }}
                      >
                        <Icon size={14} aria-hidden />
                        {label}
                      </Typography>
                      <Typography
                        component="dd"
                        variant="body2"
                        sx={{
                          m: 0,
                          mt: 0.375,
                          color: value ? "#20372B" : "#53685C",
                          fontWeight: value ? 700 : 500,
                          overflowWrap: "anywhere",
                          lineHeight: 1.35,
                        }}
                      >
                        {value || placeholder}
                      </Typography>
                    </Box>
                  ))}
                </Box>
                {needsResources && (
                  <Alert severity="warning">
                    {t("An active truck and driver are required.")}
                    {canOpenDirectory && (
                      <Button
                        component={NextLink}
                        href="/fleet/trucks"
                        color="inherit"
                        size="small"
                        endIcon={<ArrowRight size={14} aria-hidden />}
                      >
                        {t("Fleet directory")}
                      </Button>
                    )}
                  </Alert>
                )}
              </Box>
              <Box
                sx={{
                  px: 1.75,
                  py: 1.25,
                  borderTop: "1px solid",
                  borderColor: "divider",
                  display: "grid",
                  gap: 0.75,
                }}
              >
                <Button
                  type="submit"
                  variant="contained"
                  disabled={saving || refreshing || needsResources}
                  endIcon={<ArrowRight size={15} aria-hidden />}
                  sx={{ minHeight: 42 }}
                >
                  {saving ? t("Creating trip…") : t("Create trip")}
                </Button>
                <Button
                  type="button"
                  size="small"
                  disabled={saving || refreshing}
                  onClick={() => void reload()}
                  startIcon={<RefreshCw size={14} aria-hidden />}
                >
                  {refreshing ? t("Refreshing…") : t("Refresh fleet data")}
                </Button>
              </Box>
            </Box>
          </Box>
        </UiForm>
      )}
    </Box>
  );
}
