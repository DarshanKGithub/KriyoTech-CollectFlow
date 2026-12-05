"use client";
import { ProviderMessage } from "@/components/provider-message";
import { useLanguage, translateLabel } from "@/components/language-provider";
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
import NextLink from "next/link";
import { UiForm, UiInput, UiSelect } from "@/components/product-ui";
import { ContentSkeleton } from "@/components/content-skeleton";
import { useListPagination } from "@/components/list-pagination";
import { LiveData } from "@/components/live-data";
import {
  FormEvent,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";
import { WorkspaceAccessContext } from "@/components/workspace-access-context";
import { apiFetch } from "@/lib/api";
import { canShowNavigation } from "@/lib/navigation-access";
import {
  ArrowRight,
  ChevronDown,
  ClipboardList,
  FileCheck2,
  PackageCheck,
  Route,
  Search,
  Truck,
} from "lucide-react";
type Customer = {
  id: string;
  name: string;
};
type Order = {
  id: string;
  order_number: string;
  customer: Customer;
  origin: string;
  destination: string;
  pickup_due_at: string | null;
  delivery_due_at: string | null;
  cargo_description: string;
  load_quantity: string | null;
  load_unit: string;
  agreed_amount: string | null;
  status: string;
  trip_id: string | null;
};
type Vehicle = {
  id: string;
  registration_number: string;
  status: string;
};
type Driver = {
  id: string;
  name: string;
  status: string;
};
type Trip = {
  id: string;
  trip_number: string;
  transport_order: {
    id: string;
    order_number: string;
    customer_name: string;
  } | null;
  vehicle: {
    registration_number: string;
  };
  driver: {
    name: string;
  };
  status: string;
  pickup_at: string | null;
  loaded_at: string | null;
  delivery_at: string | null;
  delivery_proof_name: string | null;
  delivery_signature_name: string;
  created_at: string;
};
type FollowUp = {
  id: string;
  trip_id: string | null;
  category: string;
  description: string;
  due_at: string | null;
  status: string;
};
type DispatchVehicleSuggestion = {
  vehicle_id: string;
  registration_number: string;
  vehicle_type: string;
  capacity: string | null;
  capacity_unit: string;
  score: number;
  score_basis: string;
  reasons: string[];
  warnings: string[];
};
type DispatchSuggestions = {
  vehicles: DispatchVehicleSuggestion[];
  drivers: { id: string; name: string }[];
  excluded: Record<string, number>;
  maintenance_conflicts?: {
    vehicle_id: string;
    truck: string;
    reason: string;
  }[];
  limitations: string[];
};
const input = "w-full";
const lanes = [
  { id: "OPEN", title: "Needs dispatch", hint: "Order has no truck or driver" },
  {
    id: "ASSIGNED",
    title: "Assigned",
    hint: "Trip created; awaiting pickup check-in",
  },
  {
    id: "PARTIALLY_ASSIGNED",
    title: "Partly assigned",
    hint: "Some cargo still needs a truck",
  },
  {
    id: "LOADING",
    title: "At pickup",
    hint: "Driver checked in; confirm the load",
  },
  {
    id: "IN_TRANSIT",
    title: "In transit",
    hint: "Load confirmed; delivery is pending",
  },
  {
    id: "PARTIALLY_DELIVERED",
    title: "Partly delivered",
    hint: "Some cargo is still due for delivery",
  },
  { id: "DELIVERED", title: "Delivered", hint: "Check proof of delivery" },
  { id: "CANCELLED", title: "Cancelled", hint: "Cancelled orders" },
];
const activeFollowUp = (item: FollowUp) =>
  ["OPEN", "IN_PROGRESS"].includes(item.status);
const labelTime = (value: string | null) =>
  value ? new Date(value).toLocaleString() : null;
const count = new Intl.NumberFormat("en-IN");
const detailPanel = {
  minWidth: 0,
  bgcolor: "#FFFFFF",
  border: "1px solid",
  borderColor: "divider",
  borderRadius: 1.5,
  p: 1.5,
};
const orderRow = {
  display: "grid",
  gridTemplateColumns: "minmax(0, 1fr) auto",
  columnGap: 1.5,
  rowGap: 0.75,
  alignItems: "center",
  px: { xs: 1.5, sm: 2 },
  "@container dispatch-workspace (min-width: 820px)": {
    gridTemplateColumns:
      "minmax(0, 1.35fr) minmax(0, 1fr) minmax(150px, .8fr) minmax(110px, auto)",
  },
};
export default function FleetDispatchPage() {
  const { t } = useLanguage();
  const access = useContext(WorkspaceAccessContext);
  const [statusFilter, setStatusFilter] = useState("");
  const [search, setSearch] = useState("");
  const [orders, setOrders] = useState<Order[]>([]);
  const [trips, setTrips] = useState<Trip[]>([]);
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [drivers, setDrivers] = useState<Driver[]>([]);
  const [followUps, setFollowUps] = useState<FollowUp[]>([]);
  const [message, setMessage] = useState<{
    text: string;
    severity: "success" | "error";
  } | null>(null);
  const [loading, setLoading] = useState(true);
  const [loaded, setLoaded] = useState(false);
  const [loadError, setLoadError] = useState("");
  const [busy, setBusy] = useState("");
  const [exceptionTrip, setExceptionTrip] = useState("");
  const [dispatchSuggestions, setDispatchSuggestions] = useState<
    Record<string, DispatchSuggestions>
  >({});
  const [selectedResources, setSelectedResources] = useState<
    Record<string, { vehicleId: string; driverId: string }>
  >({});
  const tripsByOrder = useMemo(
    () =>
      new Map(
        trips
          .filter((trip) => trip.transport_order)
          .map((trip) => [trip.transport_order!.id, trip]),
      ),
    [trips],
  );
  const tripsById = useMemo(
    () => new Map(trips.map((trip) => [trip.id, trip])),
    [trips],
  );
  const refresh = useCallback(async () => {
    const [
      ordersResponse,
      tripsResponse,
      vehiclesResponse,
      driversResponse,
      followUpsResponse,
    ] = await Promise.all([
      apiFetch("/fleet/orders"),
      apiFetch("/fleet/trips"),
      apiFetch("/fleet/vehicles"),
      apiFetch("/fleet/drivers"),
      apiFetch("/fleet/follow-ups"),
    ]);
    if (
      ![
        ordersResponse,
        tripsResponse,
        vehiclesResponse,
        driversResponse,
        followUpsResponse,
      ].every((response) => response.ok)
    )
      throw new Error(
        "Could not load dispatch data. Check your workspace access.",
      );
    const [nextOrders, nextTrips, nextVehicles, nextDrivers, nextFollowUps] =
      await Promise.all(
        [
          ordersResponse,
          tripsResponse,
          vehiclesResponse,
          driversResponse,
          followUpsResponse,
        ].map((response) => response.json()),
      );
    setOrders(nextOrders);
    setTrips(nextTrips);
    setVehicles(nextVehicles);
    setDrivers(nextDrivers);
    setFollowUps(nextFollowUps);
    setLoaded(true);
    setLoadError("");
  }, []);
  const load = useCallback(async () => {
    setLoading(true);
    try {
      await refresh();
    } catch (error) {
      setLoadError(
        error instanceof Error
          ? error.message
          : "Could not load dispatch data.",
      );
    } finally {
      setLoading(false);
    }
  }, [refresh]);
  useEffect(() => {
    void load();
  }, [load]);
  async function suggestResources(order: Order) {
    setBusy(`suggest:${order.id}`);
    setMessage(null);
    try {
      const response = await apiFetch(
        `/fleet/dispatch-recommendations?order_id=${encodeURIComponent(order.id)}`,
      );
      const result = await response.json().catch(() => null);
      if (!response.ok)
        throw new Error(
          typeof result?.error === "string"
            ? result.error
            : "Could not create dispatch suggestions.",
        );
      setDispatchSuggestions((previous) => ({
        ...previous,
        [order.id]: result as DispatchSuggestions,
      }));
    } catch (error) {
      setMessage({
        text:
          error instanceof Error
            ? error.message
            : "Could not create dispatch suggestions.",
        severity: "error",
      });
    } finally {
      setBusy("");
    }
  }
  async function assignOrder(event: FormEvent<HTMLFormElement>, order: Order) {
    event.preventDefault();
    setMessage(null);
    const form = event.currentTarget;
    const data = Object.fromEntries(new FormData(form).entries());
    data.transport_order_id = order.id;
    setBusy(order.id);
    try {
      const response = await apiFetch("/fleet/trips", {
        method: "POST",
        body: JSON.stringify(data),
      });
      const result = await response.json().catch(() => null);
      if (!response.ok)
        throw new Error(
          typeof result?.error === "string"
            ? result.error
            : JSON.stringify(result) || "Could not assign this order.",
        );
      setMessage({
        text: `${order.order_number} assigned to the selected truck and driver.`,
        severity: "success",
      });
      await refresh().catch(() =>
        setLoadError(
          "The assignment was saved, but the queue could not refresh.",
        ),
      );
    } catch (error) {
      setMessage({
        text:
          error instanceof Error
            ? error.message
            : "Could not assign this order.",
        severity: "error",
      });
    } finally {
      setBusy("");
    }
  }
  async function reportException(
    event: FormEvent<HTMLFormElement>,
    trip: Trip,
  ) {
    event.preventDefault();
    setMessage(null);
    const form = event.currentTarget;
    const data = Object.fromEntries(new FormData(form).entries());
    data.trip_id = trip.id;
    data.category = `DISPATCH_${String(data.category)}`;
    setBusy(`exception:${trip.id}`);
    try {
      const response = await apiFetch("/fleet/follow-ups", {
        method: "POST",
        body: JSON.stringify(data),
      });
      const result = await response.json().catch(() => null);
      if (!response.ok)
        throw new Error(
          typeof result?.error === "string"
            ? result.error
            : "Could not record the trip issue.",
        );
      setMessage({
        text: "Trip issue added to follow-ups.",
        severity: "success",
      });
      setExceptionTrip("");
      await refresh().catch(() =>
        setLoadError(
          "The follow-up was saved, but the queue could not refresh.",
        ),
      );
    } catch (error) {
      setMessage({
        text:
          error instanceof Error
            ? error.message
            : "Could not record the trip issue.",
        severity: "error",
      });
    } finally {
      setBusy("");
    }
  }
  function milestone(order: Order, trip: Trip | undefined) {
    if (!trip)
      return order.status === "CANCELLED"
        ? "Order cancelled"
        : "Order received · awaiting dispatch";
    if (trip.delivery_at)
      return trip.delivery_proof_name || trip.delivery_signature_name
        ? `Delivered · POD received ${labelTime(trip.delivery_at)}`
        : `Delivered · POD needed ${labelTime(trip.delivery_at)}`;
    if (trip.loaded_at)
      return `Load confirmed ${labelTime(trip.loaded_at)} · in transit`;
    if (trip.pickup_at)
      return `Pickup check-in ${labelTime(trip.pickup_at)} · awaiting load confirmation`;
    return `Trip ${trip.trip_number} assigned · ${labelTime(trip.created_at)}`;
  }
  const needsProof = (order: Order) => {
    const trip = tripsByOrder.get(order.id);
    return (
      order.status === "DELIVERED" &&
      Boolean(
        trip?.delivery_at &&
        !trip.delivery_proof_name &&
        !trip.delivery_signature_name,
      )
    );
  };
  const moving = (order: Order) =>
    [
      "ASSIGNED",
      "PARTIALLY_ASSIGNED",
      "LOADING",
      "IN_TRANSIT",
      "PARTIALLY_DELIVERED",
    ].includes(order.status);
  const awaitingDispatch = (order: Order) =>
    order.status === "OPEN" && !order.trip_id && !tripsByOrder.has(order.id);
  const queues = [
    {
      value: "",
      title: "All orders",
      count: orders.length,
      icon: ClipboardList,
    },
    {
      value: "TO_ASSIGN",
      title: "Needs assignment",
      count: orders.filter(awaitingDispatch).length,
      icon: Truck,
      attention: true,
    },
    {
      value: "MOVING",
      title: "In progress",
      count: orders.filter(moving).length,
      icon: Route,
    },
    {
      value: "NEEDS_PROOF",
      title: "Missing delivery proof",
      count: orders.filter(needsProof).length,
      icon: FileCheck2,
      attention: true,
    },
    {
      value: "DELIVERED",
      title: "Delivered",
      count: orders.filter((order) => order.status === "DELIVERED").length,
      icon: PackageCheck,
    },
  ];
  const visibleOrders = orders.filter((order) => {
    const matchesStatus =
      !statusFilter ||
      (statusFilter === "TO_ASSIGN"
        ? awaitingDispatch(order)
        : statusFilter === "MOVING"
          ? moving(order)
          : statusFilter === "NEEDS_PROOF"
            ? needsProof(order)
            : order.status === statusFilter);
    const query = search.trim().toLowerCase();
    const trip =
      tripsByOrder.get(order.id) || tripsById.get(order.trip_id || "");
    const matchesSearch =
      !query ||
      [
        order.order_number,
        order.customer.name,
        order.origin,
        order.destination,
        order.cargo_description,
        trip?.trip_number,
        trip?.vehicle.registration_number,
        trip?.driver.name,
      ].some((value) => value?.toLowerCase().includes(query));
    return matchesStatus && matchesSearch;
  });
  const pagination = useListPagination(
    visibleOrders,
    statusFilter + ":" + search,
    "Dispatch order pagination",
  );
  const canPlan = canShowNavigation("/fleet/dispatch-planner", access);
  const canOpenOrders = canShowNavigation("/fleet/orders", access);
  const canOpenTrips = canShowNavigation("/fleet/trips", access);
  const filtered = Boolean(search.trim() || statusFilter);

  function clearFilters() {
    setSearch("");
    setStatusFilter("");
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
        containerName: "dispatch-workspace",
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
            {t("Dispatch & trips")}
          </Typography>
          <Typography sx={{ mt: 0.5, fontSize: ".875rem", color: "#D7E9DC" }}>
            {t(
              "Assign trucks and drivers, track orders in transit, and check delivery proof.",
            )}
          </Typography>
        </Box>
        {(canPlan || canOpenOrders) && (
          <Box sx={{ display: "flex", flexWrap: "wrap", gap: 0.75 }}>
            {canPlan && (
              <Button
                component={NextLink}
                href="/fleet/dispatch-planner"
                variant="contained"
                startIcon={<Route size={16} aria-hidden />}
                sx={{
                  minHeight: 42,
                  bgcolor: "#ECF4E9",
                  color: "#193B2B",
                  "&:hover": { bgcolor: "#D7EBDD" },
                  "&.Mui-focusVisible": { outlineColor: "#FFFFFF" },
                }}
              >
                {t("Plan multi-stop trip")}
              </Button>
            )}
            {canOpenOrders && (
              <Button
                component={NextLink}
                href="/fleet/orders"
                variant="outlined"
                sx={{
                  minHeight: 42,
                  color: "#FFFFFF",
                  borderColor: "#9EB9A7",
                  "&:hover": { borderColor: "#FFFFFF", bgcolor: "#FFFFFF12" },
                  "&.Mui-focusVisible": { outlineColor: "#FFFFFF" },
                }}
              >
                {t("Transport orders")}
              </Button>
            )}
          </Box>
        )}
      </Box>

      <Box
        component="section"
        aria-label={t("Dispatch queues")}
        sx={{
          display: "grid",
          gridTemplateColumns: "repeat(2, minmax(0, 1fr))",
          gap: { xs: 1, sm: 1.5 },
          "& > :last-child": { gridColumn: "span 2" },
          "@container dispatch-workspace (min-width: 590px)": {
            gridTemplateColumns: "repeat(6, minmax(0, 1fr))",
            "& > *": { gridColumn: "span 2" },
            "& > :nth-last-child(-n+2)": { gridColumn: "span 3" },
          },
          "@container dispatch-workspace (min-width: 920px)": {
            gridTemplateColumns: "repeat(5, minmax(0, 1fr))",
            "& > *, & > :nth-last-child(-n+2)": { gridColumn: "auto" },
          },
        }}
      >
        {queues.map(({ value, title, count: total, icon: Icon, attention }) => {
          const needsAttention = attention && total > 0;
          return (
            <ButtonBase
              key={value}
              type="button"
              aria-pressed={statusFilter === value}
              onClick={() => setStatusFilter(value)}
              sx={{
                minWidth: 0,
                minHeight: 68,
                justifyContent: "flex-start",
                gap: 1,
                p: { xs: 1, sm: 1.5 },
                textAlign: "left",
                borderRadius: 2,
                bgcolor: "#FFFFFF",
                border: "1px solid",
                borderColor: "divider",
                boxShadow: "0 2px 6px #20372B08",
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
                  display: "grid",
                  placeItems: "center",
                  flexShrink: 0,
                  width: { xs: 28, sm: 34 },
                  height: { xs: 28, sm: 34 },
                  borderRadius: 1,
                  bgcolor: needsAttention ? "#F8ECD9" : "#E8F1E8",
                  color: needsAttention ? "#794310" : "#234A37",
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
                  {title}
                </Typography>
                <Typography
                  component="span"
                  sx={{
                    display: "block",
                    mt: 0.25,
                    fontSize: { xs: "1.0625rem", sm: "1.375rem" },
                    color: "#20372B",
                    fontWeight: 750,
                    lineHeight: 1.15,
                    fontVariantNumeric: "tabular-nums",
                  }}
                >
                  {loaded ? count.format(total) : "—"}
                </Typography>
              </Box>
            </ButtonBase>
          );
        })}
      </Box>

      {loadError && (
        <Alert
          severity="warning"
          action={
            <Button
              color="inherit"
              disabled={loading}
              onClick={() => void load()}
            >
              {t("Retry")}
            </Button>
          }
        >
          <ProviderMessage message={loadError} />
        </Alert>
      )}
      {message && <Alert severity={message.severity}>{message.text}</Alert>}

      <Box
        component="section"
        aria-labelledby="dispatch-orders"
        aria-busy={loading}
        sx={{
          minWidth: 0,
          overflow: "hidden",
          bgcolor: "#FFFFFF",
          border: "1px solid",
          borderColor: "divider",
          borderRadius: 2,
          boxShadow: "0 2px 6px #20372B08",
        }}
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
            <Box sx={{ display: "flex", alignItems: "center", gap: 1 }}>
              <Typography
                id="dispatch-orders"
                component="h2"
                sx={{ fontSize: "1.0625rem", fontWeight: 700 }}
              >
                {t("Order queue")}
              </Typography>
              {loaded && (
                <Chip
                  size="small"
                  label={count.format(visibleOrders.length)}
                  sx={{
                    bgcolor: "#E8F1E8",
                    color: "#234A37",
                    fontVariantNumeric: "tabular-nums",
                  }}
                />
              )}
            </Box>
            <LiveData
              compact
              onRefresh={refresh}
              paused={Boolean(loading || busy || exceptionTrip)}
              interval={20000}
            />
          </Box>
          <Box
            sx={{
              display: "grid",
              gridTemplateColumns: {
                xs: "minmax(0, 1fr)",
                sm: "minmax(0, 1fr) minmax(190px, 24%)",
              },
              gap: 1,
              mt: 1,
            }}
          >
            <TextField
              fullWidth
              size="small"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder={t("Order, customer, trip, or truck")}
              slotProps={{
                htmlInput: { "aria-label": "Search dispatch orders" },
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
              className={input}
              aria-label="Filter orders by status"
              value={statusFilter}
              onChange={(event) => setStatusFilter(event.target.value)}
            >
              <option value="">{t("All statuses")}</option>
              <option value="TO_ASSIGN">{t("Needs assignment")}</option>
              <option value="MOVING">{t("In progress")}</option>
              <option value="NEEDS_PROOF">{t("Missing delivery proof")}</option>
              {lanes.map((lane) => (
                <option key={lane.id} value={lane.id}>
                  {lane.title}
                </option>
              ))}
            </UiSelect>
          </Box>
        </Box>

        {loading && !loaded ? (
          <ContentSkeleton
            variant="table"
            label={t("Loading dispatch orders")}
            rows={4}
          />
        ) : visibleOrders.length > 0 ? (
          <>
            <Box
              sx={{
                ...orderRow,
                display: "none",
                py: 0.75,
                borderTop: "1px solid",
                borderColor: "divider",
                bgcolor: "#F6F8F2",
                color: "#53685C",
                fontSize: ".75rem",
                fontWeight: 700,
                "@container dispatch-workspace (min-width: 820px)": {
                  ...orderRow[
                    "@container dispatch-workspace (min-width: 820px)"
                  ],
                  display: "grid",
                },
              }}
            >
              <span>{t("Order / route")}</span>
              <span>{t("Truck & driver")}</span>
              <span>{t("Status")}</span>
              <Box component="span" sx={{ textAlign: "right" }}>
                {t("Action")}
              </Box>
            </Box>
            <Box component="ul" sx={{ m: 0, p: 0, listStyle: "none" }}>
              {pagination.rows.map((order) => {
                const trip = tripsByOrder.get(order.id);
                const assignedTrip = trip || tripsById.get(order.trip_id || "");
                const proofMissing = needsProof(order);
                const awaitingAssignment = awaitingDispatch(order);
                const lane = lanes.find((item) => item.id === order.status);
                const exceptions = followUps.filter(
                  (item) =>
                    item.trip_id === assignedTrip?.id && activeFollowUp(item),
                );
                const suggestions = dispatchSuggestions[order.id];
                const resources = selectedResources[order.id];
                const activeVehicles = vehicles.filter(
                  (vehicle) => vehicle.status === "ACTIVE",
                );
                const activeDrivers = drivers.filter(
                  (driver) => driver.status === "ACTIVE",
                );
                const availableTrucks = suggestions
                  ? suggestions.vehicles.map((candidate) => ({
                      id: candidate.vehicle_id,
                      registration_number: candidate.registration_number,
                    }))
                  : activeVehicles;
                const availableDrivers = suggestions
                  ? suggestions.drivers
                  : activeDrivers;
                const requiresAttention = proofMissing || awaitingAssignment;
                const tone = requiresAttention
                  ? { background: "#F8ECD9", color: "#794310" }
                  : order.status === "DELIVERED"
                    ? { background: "#E8F1E8", color: "#174C35" }
                    : { background: "#EEF2EC", color: "#53685C" };
                return (
                  <Box
                    component="li"
                    key={order.id}
                    sx={{ borderTop: "1px solid", borderColor: "divider" }}
                  >
                    <Box component="details" className="group">
                      <Box
                        component="summary"
                        sx={{
                          ...orderRow,
                          py: 1.25,
                          cursor: "pointer",
                          listStyle: "none",
                          "&::-webkit-details-marker": { display: "none" },
                          "&:hover, .group[open] &": { bgcolor: "#F3F7EF" },
                          "&:focus-visible": { outlineOffset: -2 },
                        }}
                      >
                        <Box
                          component="span"
                          sx={{
                            display: "flex",
                            alignItems: "center",
                            gap: 1,
                            minWidth: 0,
                            gridColumn: "1 / -1",
                            "@container dispatch-workspace (min-width: 820px)":
                              { gridColumn: "auto" },
                          }}
                        >
                          <Box
                            component="span"
                            sx={{
                              display: "grid",
                              placeItems: "center",
                              width: 35,
                              height: 35,
                              flexShrink: 0,
                              borderRadius: 1,
                              bgcolor: "#E8F1E8",
                              color: "#234A37",
                            }}
                          >
                            <Route size={17} aria-hidden />
                          </Box>
                          <Box
                            component="span"
                            sx={{ minWidth: 0, overflowWrap: "anywhere" }}
                          >
                            <Typography
                              component="strong"
                              sx={{ mr: 0.75, fontWeight: 750 }}
                            >
                              {order.order_number}
                            </Typography>
                            <Typography
                              component="span"
                              variant="caption"
                              color="text.secondary"
                            >
                              {order.customer.name}
                            </Typography>
                            <Typography
                              component="span"
                              variant="body2"
                              sx={{ display: "block" }}
                            >
                              {order.origin || t("Pickup not set")} →{" "}
                              {order.destination ||
                                t("Delivery location not set")}
                            </Typography>
                          </Box>
                        </Box>
                        <Box
                          component="span"
                          sx={{ minWidth: 0, overflowWrap: "anywhere" }}
                        >
                          <Typography
                            component="span"
                            variant="body2"
                            sx={{ display: "block", fontWeight: 700 }}
                          >
                            {assignedTrip
                              ? "Trip " + assignedTrip.trip_number
                              : order.trip_id
                                ? t("Trip assigned")
                                : t("No trip assigned")}
                          </Typography>
                          {assignedTrip && (
                            <Typography
                              component="span"
                              variant="caption"
                              color="text.secondary"
                            >
                              {assignedTrip.vehicle.registration_number} ·{" "}
                              {assignedTrip.driver.name}
                            </Typography>
                          )}
                        </Box>
                        <Box
                          component="span"
                          sx={{
                            display: "flex",
                            alignItems: "center",
                            flexWrap: "wrap",
                            gap: 0.5,
                          }}
                        >
                          <Box
                            component="span"
                            sx={{
                              px: 0.75,
                              py: 0.25,
                              borderRadius: 99,
                              bgcolor: tone.background,
                              color: tone.color,
                              fontWeight: 700,
                              fontSize: ".75rem",
                            }}
                          >
                            {proofMissing
                              ? t("Delivery proof missing")
                              : lane?.title ||
                                order.status.replaceAll("_", " ")}
                          </Box>
                          {exceptions.length > 0 && (
                            <Box
                              component="span"
                              sx={{
                                color: "#794310",
                                fontSize: ".75rem",
                                fontWeight: 700,
                              }}
                            >
                              {exceptions.length}{" "}
                              {exceptions.length === 1
                                ? t("follow-up")
                                : t("follow-ups")}
                            </Box>
                          )}
                        </Box>
                        <Box
                          component="span"
                          sx={{
                            gridColumn: "1 / -1",
                            display: "inline-flex",
                            alignItems: "center",
                            justifySelf: "end",
                            gap: 0.5,
                            color: "#174C35",
                            fontSize: ".8125rem",
                            fontWeight: 700,
                            "@container dispatch-workspace (min-width: 820px)":
                              { gridColumn: "auto" },
                          }}
                        >
                          {awaitingAssignment
                            ? t("Assign resources")
                            : t("View details")}
                          <ChevronDown
                            size={16}
                            className="transition group-open:rotate-180"
                            aria-hidden
                          />
                        </Box>
                      </Box>
                      <Box
                        sx={{
                          display: "grid",
                          gap: 1.5,
                          borderTop: "1px solid",
                          borderColor: "divider",
                          bgcolor: "#F6F8F2",
                          p: { xs: 1.5, sm: 2 },
                          ...(awaitingAssignment && {
                            "@container dispatch-workspace (min-width: 960px)":
                              {
                                gridTemplateColumns:
                                  "minmax(230px, .8fr) minmax(0, 1.6fr)",
                                alignItems: "start",
                              },
                          }),
                        }}
                      >
                        <Box sx={detailPanel}>
                          <Typography
                            component="h3"
                            sx={{ fontWeight: 700, mb: 0.5 }}
                          >
                            {t("Order details")}
                          </Typography>
                          <Typography variant="body2" color="text.secondary">
                            {[
                              order.cargo_description,
                              order.load_quantity &&
                                (
                                  order.load_quantity +
                                  " " +
                                  order.load_unit
                                ).trim(),
                            ]
                              .filter(Boolean)
                              .join(" · ") || t("Cargo details not set")}
                          </Typography>
                          {(order.pickup_due_at || order.delivery_due_at) && (
                            <Box
                              component="dl"
                              sx={{
                                display: "flex",
                                gap: 2,
                                flexWrap: "wrap",
                                m: 0,
                                mt: 1,
                              }}
                            >
                              {order.pickup_due_at && (
                                <Box>
                                  <Typography
                                    component="dt"
                                    variant="caption"
                                    color="text.secondary"
                                  >
                                    {t("Pickup by")}
                                  </Typography>
                                  <Typography
                                    component="dd"
                                    variant="body2"
                                    sx={{ m: 0 }}
                                  >
                                    {labelTime(order.pickup_due_at)}
                                  </Typography>
                                </Box>
                              )}
                              {order.delivery_due_at && (
                                <Box>
                                  <Typography
                                    component="dt"
                                    variant="caption"
                                    color="text.secondary"
                                  >
                                    {t("Deliver by")}
                                  </Typography>
                                  <Typography
                                    component="dd"
                                    variant="body2"
                                    sx={{ m: 0 }}
                                  >
                                    {labelTime(order.delivery_due_at)}
                                  </Typography>
                                </Box>
                              )}
                            </Box>
                          )}
                          {trip && (
                            <>
                              <Typography
                                variant="body2"
                                sx={{ mt: 1, fontWeight: 700 }}
                              >
                                {trip.vehicle.registration_number} ·{" "}
                                {trip.driver.name}
                              </Typography>
                              <Typography
                                variant="body2"
                                color="text.secondary"
                              >
                                {milestone(order, trip)}
                              </Typography>
                              {exceptions.length > 0 && (
                                <Box
                                  sx={{
                                    mt: 1,
                                    p: 1,
                                    borderRadius: 1,
                                    bgcolor: "#F8ECD9",
                                    color: "#794310",
                                  }}
                                >
                                  {exceptions.map((item) => (
                                    <Typography variant="body2" key={item.id}>
                                      <strong>{t("Needs attention:")}</strong>{" "}
                                      {translateLabel(item.description, t)}
                                    </Typography>
                                  ))}
                                </Box>
                              )}
                              {trip.delivery_at &&
                                !trip.delivery_proof_name &&
                                !trip.delivery_signature_name && (
                                  <Typography
                                    variant="body2"
                                    sx={{
                                      mt: 0.75,
                                      color: "#8A372C",
                                      fontWeight: 700,
                                    }}
                                  >
                                    {t("Proof of delivery is missing.")}
                                  </Typography>
                                )}
                              {!trip.delivery_at && (
                                <Button
                                  size="small"
                                  onClick={() =>
                                    setExceptionTrip(
                                      exceptionTrip === trip.id ? "" : trip.id,
                                    )
                                  }
                                  aria-expanded={exceptionTrip === trip.id}
                                  sx={{ mt: 0.5 }}
                                >
                                  {exceptionTrip === trip.id
                                    ? t("Close issue form")
                                    : t("Report a trip issue")}
                                </Button>
                              )}
                              {exceptionTrip === trip.id && (
                                <UiForm
                                  onSubmit={(event) =>
                                    void reportException(event, trip)
                                  }
                                  className="mt-2 grid items-start gap-2 sm:grid-cols-[minmax(9rem,1fr)_minmax(0,2fr)_auto]"
                                >
                                  <UiSelect
                                    className={input}
                                    name="category"
                                    aria-label="Issue category"
                                  >
                                    <option value="DELAY">{t("Delay")}</option>
                                    <option value="CUSTOMER_UNAVAILABLE">
                                      {t("Customer unavailable")}
                                    </option>
                                    <option value="VEHICLE_ISSUE">
                                      {t("Vehicle issue")}
                                    </option>
                                    <option value="CARGO_ISSUE">
                                      {t("Cargo issue")}
                                    </option>
                                    <option value="ROUTE_ISSUE">
                                      {t("Route issue")}
                                    </option>
                                    <option value="OTHER">
                                      {t("Other issue")}
                                    </option>
                                  </UiSelect>
                                  <UiInput
                                    className={input}
                                    name="description"
                                    aria-label={t("Issue description")}
                                    required
                                    maxLength={240}
                                    placeholder={t(
                                      "Briefly describe the issue",
                                    )}
                                  />
                                  <Button
                                    type="submit"
                                    variant="contained"
                                    disabled={busy === "exception:" + trip.id}
                                  >
                                    {busy === "exception:" + trip.id
                                      ? t("Saving…")
                                      : t("Add to follow-ups")}
                                  </Button>
                                </UiForm>
                              )}
                            </>
                          )}
                          {!trip && assignedTrip && canOpenTrips && (
                            <Button
                              component={NextLink}
                              href="/fleet/trips"
                              size="small"
                              endIcon={<ArrowRight size={14} aria-hidden />}
                              sx={{ mt: 0.5 }}
                            >
                              {t("Open trip register")}
                            </Button>
                          )}
                        </Box>
                        {awaitingAssignment && (
                          <Box sx={{ display: "grid", gap: 1.25, minWidth: 0 }}>
                            <Box sx={detailPanel}>
                              <Box
                                sx={{
                                  display: "flex",
                                  alignItems: "center",
                                  justifyContent: "space-between",
                                  flexWrap: "wrap",
                                  gap: 0.75,
                                }}
                              >
                                <Box>
                                  <Typography
                                    component="h3"
                                    sx={{ fontWeight: 700 }}
                                  >
                                    {t("Resource suggestions")}
                                  </Typography>
                                  <Typography
                                    variant="caption"
                                    color="text.secondary"
                                  >
                                    {t(
                                      "Review the suggested resources before assigning.",
                                    )}
                                  </Typography>
                                </Box>
                                <Button
                                  type="button"
                                  size="small"
                                  variant="outlined"
                                  onClick={() => void suggestResources(order)}
                                  disabled={busy === "suggest:" + order.id}
                                >
                                  {busy === "suggest:" + order.id
                                    ? t("Checking availability…")
                                    : suggestions
                                      ? t("Refresh suggestions")
                                      : t("Suggest truck and driver")}
                                </Button>
                              </Box>
                              {suggestions && (
                                <>
                                  {suggestions.maintenance_conflicts?.map(
                                    (conflict) => (
                                      <Alert
                                        key={conflict.vehicle_id}
                                        severity="warning"
                                        sx={{ mt: 1 }}
                                      >
                                        <strong>{conflict.truck}</strong> ·{" "}
                                        {conflict.reason}
                                      </Alert>
                                    ),
                                  )}
                                  <Box
                                    component="ul"
                                    sx={{
                                      listStyle: "none",
                                      m: 0,
                                      p: 0,
                                      mt: 1,
                                    }}
                                  >
                                    {suggestions.vehicles
                                      .slice(0, 5)
                                      .map((candidate, index) => (
                                        <Box
                                          component="li"
                                          key={candidate.vehicle_id}
                                          sx={{
                                            display: "flex",
                                            flexWrap: "wrap",
                                            alignItems: "center",
                                            justifyContent: "space-between",
                                            gap: 0.75,
                                            py: 0.75,
                                            borderTop: "1px solid",
                                            borderColor: "divider",
                                          }}
                                        >
                                          <Box
                                            sx={{
                                              flex: "1 1 180px",
                                              minWidth: 0,
                                            }}
                                          >
                                            <Typography
                                              variant="body2"
                                              sx={{ fontWeight: 700 }}
                                            >
                                              {index === 0
                                                ? t("Best fit · ")
                                                : ""}
                                              {candidate.registration_number}{" "}
                                              <Typography
                                                component="span"
                                                variant="caption"
                                                color="text.secondary"
                                              >
                                                {candidate.score}/100
                                              </Typography>
                                            </Typography>
                                            <Typography
                                              variant="caption"
                                              color="text.secondary"
                                            >
                                              {candidate.reasons.join(" ")}
                                            </Typography>
                                            {candidate.warnings.map(
                                              (warning) => (
                                                <Typography
                                                  key={warning}
                                                  variant="caption"
                                                  sx={{
                                                    display: "block",
                                                    color: "#794310",
                                                  }}
                                                >
                                                  <ProviderMessage
                                                    message={warning}
                                                  />
                                                </Typography>
                                              ),
                                            )}
                                          </Box>
                                          <Button
                                            type="button"
                                            size="small"
                                            aria-pressed={
                                              resources?.vehicleId ===
                                              candidate.vehicle_id
                                            }
                                            onClick={() =>
                                              setSelectedResources(
                                                (previous) => ({
                                                  ...previous,
                                                  [order.id]: {
                                                    vehicleId:
                                                      candidate.vehicle_id,
                                                    driverId:
                                                      previous[order.id]
                                                        ?.driverId || "",
                                                  },
                                                }),
                                              )
                                            }
                                          >
                                            {resources?.vehicleId ===
                                            candidate.vehicle_id
                                              ? t("Truck selected")
                                              : t("Use truck")}
                                          </Button>
                                        </Box>
                                      ))}
                                  </Box>
                                  {!suggestions.vehicles.length && (
                                    <Typography
                                      variant="body2"
                                      sx={{ mt: 0.75, color: "#794310" }}
                                    >
                                      {t(
                                        "No compatible available truck was found. Review vehicle status, active work, breakdowns, and capacity settings.",
                                      )}
                                    </Typography>
                                  )}
                                  <Typography
                                    variant="caption"
                                    color="text.secondary"
                                    sx={{ display: "block", mt: 0.5 }}
                                  >
                                    {suggestions.drivers.length}
                                    {t(
                                      " driver(s) are free of recorded active trips. Shift, leave, and driver-hours checks are not available yet.",
                                    )}
                                  </Typography>
                                  {suggestions.limitations[0] && (
                                    <Typography
                                      variant="caption"
                                      color="text.secondary"
                                    >
                                      {suggestions.limitations[0]}
                                    </Typography>
                                  )}
                                </>
                              )}
                            </Box>
                            <Box sx={detailPanel}>
                              <Typography
                                component="h3"
                                sx={{ fontWeight: 700, mb: 1 }}
                              >
                                {t("Confirm assignment")}
                              </Typography>
                              <UiForm
                                onSubmit={(event) =>
                                  void assignOrder(event, order)
                                }
                                className="grid items-start gap-2 sm:grid-cols-2"
                              >
                                <UiInput
                                  className={input}
                                  name="trip_number"
                                  aria-label={t("Trip number")}
                                  required
                                  maxLength={64}
                                  placeholder={t("Trip number (e.g. TR-204)")}
                                />
                                <UiSelect
                                  className={input}
                                  name="vehicle_id"
                                  aria-label="Select truck"
                                  required
                                  value={resources?.vehicleId || ""}
                                  onChange={(event) =>
                                    setSelectedResources((previous) => ({
                                      ...previous,
                                      [order.id]: {
                                        vehicleId: event.target.value,
                                        driverId:
                                          previous[order.id]?.driverId || "",
                                      },
                                    }))
                                  }
                                >
                                  <option value="" disabled>
                                    {t("Select truck")}
                                  </option>
                                  {availableTrucks.map((vehicle) => (
                                    <option key={vehicle.id} value={vehicle.id}>
                                      {vehicle.registration_number}
                                    </option>
                                  ))}
                                </UiSelect>
                                <UiSelect
                                  className={input}
                                  name="driver_id"
                                  aria-label="Select driver"
                                  required
                                  value={resources?.driverId || ""}
                                  onChange={(event) =>
                                    setSelectedResources((previous) => ({
                                      ...previous,
                                      [order.id]: {
                                        vehicleId:
                                          previous[order.id]?.vehicleId || "",
                                        driverId: event.target.value,
                                      },
                                    }))
                                  }
                                >
                                  <option value="" disabled>
                                    {t("Select driver")}
                                  </option>
                                  {availableDrivers.map((driver) => (
                                    <option key={driver.id} value={driver.id}>
                                      {driver.name}
                                    </option>
                                  ))}
                                </UiSelect>
                                <Button
                                  type="submit"
                                  variant="contained"
                                  disabled={
                                    busy === order.id ||
                                    !activeVehicles.length ||
                                    !activeDrivers.length ||
                                    !availableTrucks.length ||
                                    !availableDrivers.length
                                  }
                                >
                                  {busy === order.id
                                    ? t("Assigning…")
                                    : t("Create trip and assign")}
                                </Button>
                              </UiForm>
                            </Box>
                          </Box>
                        )}
                      </Box>
                    </Box>
                  </Box>
                );
              })}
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
                mx: "auto",
                display: "grid",
                placeItems: "center",
                width: 44,
                height: 44,
                borderRadius: 1.5,
                bgcolor: "#E8F1E8",
                color: "#234A37",
              }}
            >
              <ClipboardList size={21} aria-hidden />
            </Box>
            <Typography component="h3" sx={{ mt: 1, fontWeight: 700 }}>
              {!loaded
                ? t("Dispatch orders unavailable")
                : filtered
                  ? t("No matching orders")
                  : t("No dispatch orders yet")}
            </Typography>
            {loaded && filtered ? (
              <Button size="small" onClick={clearFilters} sx={{ mt: 0.5 }}>
                {t("Clear filters")}
              </Button>
            ) : (
              loaded && (
                <Typography
                  variant="body2"
                  color="text.secondary"
                  sx={{ mt: 0.5 }}
                >
                  {t("New transport orders will appear here.")}
                </Typography>
              )
            )}
          </Box>
        )}
      </Box>
    </Box>
  );
}
