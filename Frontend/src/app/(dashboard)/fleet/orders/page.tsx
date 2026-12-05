"use client";
import { ProviderMessage } from "@/components/provider-message";
import { useLanguage, translateLabel } from "@/components/language-provider";

import {
  Alert,
  Box,
  Button,
  ButtonBase,
  IconButton,
  InputAdornment,
  TextField,
  Typography,
} from "@mui/material";
import { UiForm, UiInput, UiSelect, UiTextarea } from "@/components/product-ui";
import { ContentSkeleton } from "@/components/content-skeleton";
import { useListPagination } from "@/components/list-pagination";
import {
  FormEvent,
  Suspense,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";
import NextLink from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { WorkspaceAccessContext } from "@/components/workspace-access-context";
import {
  commercialRequest,
  useCommercialWriteAccess,
  type QuoteDetail,
} from "@/features/commercial/workspace";
import { apiFetch } from "@/lib/api";
import { apiError, formatMoney } from "@/lib/finance";
import { canShowNavigation } from "@/lib/navigation-access";
import Dialog from "@mui/material/Dialog";
import DialogActions from "@mui/material/DialogActions";
import DialogContent from "@mui/material/DialogContent";
import DialogTitle from "@mui/material/DialogTitle";
import useMediaQuery from "@mui/material/useMediaQuery";
import {
  ArrowRight,
  CalendarCheck,
  CalendarClock,
  ClipboardList,
  PackageCheck,
  Plus,
  RefreshCw,
  Route,
  Search,
  Truck,
  X,
} from "lucide-react";

type Customer = { id: string; name: string; status: string };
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
  customer_reference: string;
  quotation_reference?: string | null;
  status: string;
  trip_id: string | null;
};

const input = "w-full";
const orderStatuses: Record<string, string> = {
  OPEN: "Open",
  ASSIGNED: "Assigned",
  PARTIALLY_ASSIGNED: "Partially assigned",
  LOADING: "At pickup",
  IN_TRANSIT: "In transit",
  PARTIALLY_DELIVERED: "Partially delivered",
  DELIVERED: "Delivered",
  CANCELLED: "Cancelled",
};
const inProgress = new Set([
  "ASSIGNED",
  "PARTIALLY_ASSIGNED",
  "LOADING",
  "IN_TRANSIT",
  "PARTIALLY_DELIVERED",
]);
const orderDate = (value: string | null) =>
  value
    ? new Date(value).toLocaleString("en-IN", {
        dateStyle: "medium",
        timeStyle: "short",
      })
    : "Not scheduled";
const count = new Intl.NumberFormat("en-IN");
const wideRegister = "@container order-workspace (min-width: 800px)";
const registerRow = {
  display: "grid",
  gridTemplateColumns: "repeat(2, minmax(0, 1fr))",
  alignItems: "center",
  gap: { xs: 1.125, sm: 1.5 },
  px: { xs: 1.5, sm: 2 },
  [wideRegister]: {
    gridTemplateColumns:
      "minmax(0, 1.65fr) minmax(170px, 1fr) minmax(130px, .75fr) 11rem",
  },
};
const formGrid = {
  display: "grid",
  gridTemplateColumns: {
    xs: "minmax(0, 1fr)",
    sm: "repeat(2, minmax(0, 1fr))",
  },
  gap: 1.25,
};

function OrderField({
  label,
  children,
  wide = false,
}: {
  label: string;
  children: ReactNode;
  wide?: boolean;
}) {
  return (
    <Box
      component="label"
      sx={{
        display: "grid",
        gap: 0.5,
        minWidth: 0,
        ...(wide && { gridColumn: "1 / -1" }),
      }}
    >
      <Typography
        component="span"
        sx={{ color: "#53685C", fontSize: ".8125rem", fontWeight: 600 }}
      >
        {label}
      </Typography>
      {children}
    </Box>
  );
}

function FormSection({
  title,
  children,
}: {
  title: string;
  children: ReactNode;
}) {
  return (
    <Box
      component="section"
      sx={{
        bgcolor: "#FFFFFF",
        border: "1px solid",
        borderColor: "divider",
        borderRadius: 1.5,
        p: 1.5,
      }}
    >
      <Typography
        component="h3"
        sx={{ fontSize: ".9375rem", fontWeight: 700, mb: 1.25 }}
      >
        {title}
      </Typography>
      <Box sx={formGrid}>{children}</Box>
    </Box>
  );
}

function TransportOrders() {
  const { t } = useLanguage();
  const access = useContext(WorkspaceAccessContext);
  const router = useRouter();
  const params = useSearchParams();
  const quotationId = params.get("quotation") ?? "";
  const selectedOrder = params.get("order") ?? "";
  const canConvert = useCommercialWriteAccess();
  const canCreate = Boolean(
    access?.role &&
    ["OWNER", "FINANCE", "FLEET", "PURCHASE"].includes(access.role),
  );
  const mobileDialog = useMediaQuery("(max-width: 639px)");
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [orders, setOrders] = useState<Order[]>([]);
  const [loadError, setLoadError] = useState("");
  const [createError, setCreateError] = useState("");
  const [created, setCreated] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [createOpen, setCreateOpen] = useState(false);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [quotation, setQuotation] = useState<QuoteDetail | null>(null);
  const [quotationError, setQuotationError] = useState("");
  const registerRequest = useRef<AbortController | null>(null);

  const refresh = useCallback(async () => {
    registerRequest.current?.abort();
    const controller = new AbortController();
    registerRequest.current = controller;
    const options = { signal: controller.signal };
    setLoading(true);
    try {
      const [customerResponse, orderResponse] = await Promise.all([
        apiFetch("/fleet/customers", options),
        apiFetch("/fleet/orders", options),
      ]);
      if (!customerResponse.ok || !orderResponse.ok)
        throw new Error(
          "Orders could not be loaded. Check your workspace access and try again.",
        );
      const [customerData, orderData] = await Promise.all([
        customerResponse.json(),
        orderResponse.json(),
      ]);
      if (controller.signal.aborted) return;
      setCustomers(customerData);
      setOrders(orderData);
      setLoaded(true);
      setLoadError("");
    } catch (error) {
      const detail =
        error instanceof Error
          ? error.message
          : "Could not load orders. Try again.";
      if (!controller.signal.aborted) setLoadError(detail);
    } finally {
      if (!controller.signal.aborted) setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refresh();
    return () => registerRequest.current?.abort();
  }, [refresh]);

  useEffect(() => {
    setQuotation(null);
    setQuotationError("");
    if (!quotationId || !canConvert) return;
    const controller = new AbortController();
    commercialRequest<QuoteDetail>(
      `quotations/${encodeURIComponent(quotationId)}`,
      { signal: controller.signal },
    )
      .then((quote) => {
        if (controller.signal.aborted) return;
        if (quote.transport_order)
          router.replace(`/fleet/orders?order=${quote.transport_order.id}`);
        else if (quote.status !== "ACCEPTED")
          setQuotationError(
            "Accept the quotation before creating its transport order.",
          );
        else {
          setQuotation(quote);
          setCreateError("");
          setCreateOpen(true);
        }
      })
      .catch((failure: Error) => {
        if (!controller.signal.aborted) setQuotationError(failure.message);
      });
    function resetBranch() {
      controller.abort();
      setCreateOpen(false);
      router.replace("/fleet/orders");
    }
    window.addEventListener("kriyopay:branch-change", resetBranch);
    return () => {
      controller.abort();
      window.removeEventListener("kriyopay:branch-change", resetBranch);
    };
  }, [quotationId, canConvert, router]);

  useEffect(() => {
    function resetRegister() {
      setOrders([]);
      setCustomers([]);
      setLoaded(false);
      setLoadError("");
      setCreated(false);
      setCreateOpen(false);
      void refresh();
    }
    window.addEventListener("kriyopay:branch-change", resetRegister);
    return () =>
      window.removeEventListener("kriyopay:branch-change", resetRegister);
  }, [refresh]);

  function openCreate() {
    if (quotationId) router.replace("/fleet/orders");
    setQuotation(null);
    setCreateError("");
    setCreated(false);
    setCreateOpen(true);
  }

  function closeCreate() {
    setCreateOpen(false);
    if (quotationId) router.replace("/fleet/orders");
  }

  async function createOrder(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (saving) return;
    setSaving(true);
    setCreateError("");
    const form = event.currentTarget;
    const raw = Object.fromEntries(new FormData(form).entries());
    for (const key of [
      "pickup_due_at",
      "delivery_due_at",
      "load_quantity",
      "load_unit",
      "agreed_amount",
      "customer_reference",
      "cargo_description",
      "notes",
      "origin_latitude",
      "origin_longitude",
      "destination_latitude",
      "destination_longitude",
    ])
      if (!raw[key]) delete raw[key];
    try {
      if (quotation) {
        const { customer_id, ...details } = raw;
        const order = await commercialRequest<Order>(
          `quotations/${quotation.id}/order`,
          {
            method: "POST",
            body: JSON.stringify({
              ...details,
              ...(customer_id === "quotation-customer"
                ? { create_customer: true }
                : { customer_id }),
            }),
          },
        );
        clearFilters();
        router.replace(`/fleet/orders?order=${order.id}`);
      } else {
        const response = await apiFetch("/fleet/orders", {
          method: "POST",
          body: JSON.stringify(raw),
        });
        const result = await response.json().catch(() => null);
        if (!response.ok)
          throw new Error(
            apiError(
              result,
              "Could not save this order. Check the required details and try again.",
            ),
          );
      }
      form.reset();
      setCreateOpen(false);
      setCreated(true);
      await refresh();
    } catch (error) {
      setCreateError(
        error instanceof Error
          ? error.message
          : "Could not create the order. Please try again.",
      );
    } finally {
      setSaving(false);
    }
  }

  const activeCustomers = customers.filter(
    (customer) => customer.status === "ACTIVE",
  );
  const matchingCustomers = quotation
    ? activeCustomers.filter(
        (customer) =>
          customer.name.toLowerCase() === quotation.company_name.toLowerCase(),
      )
    : [];
  const customerDefault =
    matchingCustomers.length === 1 ? matchingCustomers[0].id : "";
  const canSubmit = Boolean(quotation || activeCustomers.length);
  const filteredOrders = useMemo(() => {
    const query = search.trim().toLowerCase();
    return orders.filter((order) => {
      const matchesStatus =
        !statusFilter ||
        (statusFilter === "MOVING"
          ? inProgress.has(order.status)
          : order.status === statusFilter);
      const matchesSearch =
        !query ||
        [
          order.order_number,
          order.customer.name,
          order.origin,
          order.destination,
          order.customer_reference,
          order.cargo_description,
          order.quotation_reference,
        ].some((value) => value?.toLowerCase().includes(query));
      return (
        (!selectedOrder || selectedOrder === order.id) &&
        matchesStatus &&
        matchesSearch
      );
    });
  }, [orders, search, statusFilter, selectedOrder]);
  const pagination = useListPagination(
    filteredOrders,
    statusFilter + ":" + search + ":" + selectedOrder,
    "Transport orders pagination",
  );
  const summaries = [
    {
      filter: "",
      label: "All orders",
      value: orders.length,
      icon: ClipboardList,
    },
    {
      filter: "OPEN",
      label: "Ready for dispatch",
      value: orders.filter((order) => order.status === "OPEN").length,
      icon: Truck,
      attention: true,
    },
    {
      filter: "MOVING",
      label: "In progress",
      value: orders.filter((order) => inProgress.has(order.status)).length,
      icon: Route,
    },
    {
      filter: "DELIVERED",
      label: "Delivered",
      value: orders.filter((order) => order.status === "DELIVERED").length,
      icon: PackageCheck,
    },
  ];
  const canOpenDispatch = canShowNavigation("/fleet/dispatch", access);
  const canOpenTrips = canShowNavigation("/fleet/trips", access);
  const canOpenCustomers = canShowNavigation("/fleet/customers", access);
  const hasFilters = Boolean(search.trim() || statusFilter);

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
        containerName: "order-workspace",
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
            {t("Transport orders")}
          </Typography>
          <Typography sx={{ mt: 0.5, fontSize: ".875rem", color: "#D7E9DC" }}>
            {t(
              "Create customer bookings and track pickup, delivery, and agreed freight.",
            )}
          </Typography>
        </Box>
        <Box sx={{ display: "flex", flexWrap: "wrap", gap: 1 }}>
          {canConvert && (
            <Button
              component={NextLink}
              href="/quotations?status=ACCEPTED"
              variant="outlined"
              sx={{ color: "#FFFFFF", borderColor: "#A7C5B3" }}
            >
              {t("Create from quotation")}
            </Button>
          )}
          {canCreate && (
            <Button
              type="button"
              onClick={openCreate}
              variant="contained"
              disabled={!loaded || saving}
              startIcon={<Plus size={17} aria-hidden />}
              sx={{
                flexShrink: 0,
                minHeight: 42,
                bgcolor: "#ECF4E9",
                color: "#193B2B",
                "&:hover": { bgcolor: "#D7EBDD" },
                "&.Mui-focusVisible": { outlineColor: "#FFFFFF" },
                "&.Mui-disabled": { bgcolor: "#D7E9DC", color: "#395849" },
              }}
            >
              {t("Create order")}
            </Button>
          )}
        </Box>
      </Box>

      <Box
        component="section"
        aria-label={t("Filter orders by stage")}
        sx={{
          display: "grid",
          gridTemplateColumns: "repeat(2, minmax(0, 1fr))",
          gap: { xs: 1, sm: 1.5 },
          "@container order-workspace (min-width: 700px)": {
            gridTemplateColumns: "repeat(4, minmax(0, 1fr))",
          },
        }}
      >
        {summaries.map(({ filter, label, value, icon: Icon, attention }) => {
          const urgent = attention && value > 0;
          return (
            <ButtonBase
              key={filter}
              type="button"
              aria-pressed={statusFilter === filter}
              disabled={!loaded}
              onClick={() => setStatusFilter(filter)}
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
                  bgcolor: urgent ? "#F8ECD9" : "#E8F1E8",
                  color: urgent ? "#794310" : "#234A37",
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
          );
        })}
      </Box>

      {created && (
        <Alert severity="success" onClose={() => setCreated(false)}>
          {t("Order created and ready for dispatch.")}
        </Alert>
      )}
      {quotationError && (
        <Alert severity="warning">
          <ProviderMessage message={quotationError} />
        </Alert>
      )}
      {loadError && (
        <Alert severity="warning">
          <ProviderMessage message={loadError} />
          {loaded ? t(" Showing the previously loaded orders.") : ""}
        </Alert>
      )}

      <Box
        component="section"
        aria-labelledby="order-register-heading"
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
            }}
          >
            <Box>
              <Typography
                id="order-register-heading"
                component="h2"
                sx={{ fontSize: "1.0625rem", fontWeight: 700 }}
              >
                {t("Order register")}
              </Typography>
              {loaded && (
                <Typography variant="caption" color="text.secondary">
                  {count.format(filteredOrders.length)}{" "}
                  {filteredOrders.length === 1 ? t("order") : t("orders")}
                  {hasFilters
                    ? t(" match your filters")
                    : t(" in this workspace")}
                </Typography>
              )}
            </Box>
            <Box sx={{ display: "flex", flexWrap: "wrap", gap: 0.5 }}>
              {selectedOrder && (
                <Button
                  component={NextLink}
                  href="/fleet/orders"
                  size="small"
                  onClick={clearFilters}
                >
                  {t("Show all orders")}
                </Button>
              )}
              <Button
                type="button"
                size="small"
                onClick={() => void refresh()}
                disabled={loading || saving}
                startIcon={<RefreshCw size={15} aria-hidden />}
              >
                {loading ? t("Refreshing…") : t("Refresh")}
              </Button>
            </Box>
          </Box>
          <Box
            sx={{
              display: "grid",
              gridTemplateColumns: {
                xs: "minmax(0, 1fr)",
                sm: "minmax(0, 1fr) minmax(190px, 24%)",
              },
              gap: 1,
              mt: 1.25,
            }}
          >
            <TextField
              fullWidth
              size="small"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder={t("Order, customer, route, or reference")}
              slotProps={{
                htmlInput: { "aria-label": "Search orders", maxLength: 150 },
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
              value={statusFilter}
              onChange={(event) => setStatusFilter(event.target.value)}
              aria-label="Filter orders by status"
            >
              <option value="">{t("All statuses")}</option>
              <option value="MOVING">{t("In progress")}</option>
              {Object.entries(orderStatuses).map(([status, label]) => (
                <option key={status} value={status}>
                  {label}
                </option>
              ))}
            </UiSelect>
          </Box>
        </Box>

        {loading && !loaded ? (
          <ContentSkeleton
            variant="table"
            label={t("Loading orders")}
            rows={4}
          />
        ) : pagination.rows.length ? (
          <>
            <Box
              sx={{
                ...registerRow,
                display: "none",
                py: 0.75,
                bgcolor: "#F6F8F2",
                borderTop: "1px solid",
                borderColor: "divider",
                color: "#53685C",
                fontSize: ".75rem",
                fontWeight: 700,
                [wideRegister]: {
                  ...registerRow[wideRegister],
                  display: "grid",
                },
              }}
            >
              <span>{t("Order / route")}</span>
              <span>{t("Schedule")}</span>
              <span>{t("Freight")}</span>
              <Box component="span" sx={{ textAlign: "right" }}>
                {t("Action")}
              </Box>
            </Box>
            <Box component="ul" sx={{ m: 0, p: 0, listStyle: "none" }}>
              {pagination.rows.map((order) => {
                const isOpen = order.status === "OPEN";
                const delivered = order.status === "DELIVERED";
                const pickupScheduled = Boolean(order.pickup_due_at);
                const PickupIcon = pickupScheduled
                  ? CalendarCheck
                  : CalendarClock;
                const action = order.trip_id
                  ? canOpenTrips
                    ? { href: "/fleet/trips", label: "Open trip register" }
                    : null
                  : isOpen && canOpenDispatch
                    ? { href: "/fleet/dispatch", label: "Dispatch" }
                    : null;
                return (
                  <Box
                    component="li"
                    key={order.id}
                    sx={{
                      ...registerRow,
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
                        [wideRegister]: { gridColumn: "auto" },
                      }}
                    >
                      <Box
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
                      <Box sx={{ minWidth: 0, overflowWrap: "anywhere" }}>
                        <Box
                          sx={{
                            display: "flex",
                            flexWrap: "wrap",
                            alignItems: "center",
                            gap: 0.75,
                          }}
                        >
                          <Typography
                            component="h3"
                            sx={{ fontSize: ".9375rem", fontWeight: 750 }}
                          >
                            {order.order_number}
                          </Typography>
                          <Box
                            component="span"
                            sx={{
                              px: 0.75,
                              py: 0.25,
                              borderRadius: 99,
                              fontSize: ".75rem",
                              fontWeight: 700,
                              bgcolor: isOpen
                                ? "#F8ECD9"
                                : delivered
                                  ? "#E8F1E8"
                                  : "#EEF2EC",
                              color: isOpen
                                ? "#794310"
                                : delivered
                                  ? "#174C35"
                                  : "#53685C",
                            }}
                          >
                            {orderStatuses[order.status] ||
                              order.status.replaceAll("_", " ")}
                          </Box>
                        </Box>
                        <Typography variant="body2" sx={{ mt: 0.25 }}>
                          {order.origin} → {order.destination}
                        </Typography>
                        <Typography variant="caption" color="text.secondary">
                          {order.customer.name}
                          {order.cargo_description &&
                            " · " + order.cargo_description}
                          {order.customer_reference &&
                            " · Ref " + order.customer_reference}
                        </Typography>
                        {order.quotation_reference && (
                          <Typography
                            variant="caption"
                            color="text.secondary"
                            sx={{ display: "block" }}
                          >
                            {t("Quotation")} {order.quotation_reference}
                          </Typography>
                        )}
                      </Box>
                    </Box>
                    <Box sx={{ minWidth: 0, alignSelf: "start" }}>
                      <Box
                        sx={{
                          display: "flex",
                          flexWrap: "wrap",
                          alignItems: "center",
                          gap: 0.5,
                          minHeight: 21,
                        }}
                      >
                        <Typography variant="caption" color="text.secondary">
                          {t("Pickup")}
                        </Typography>
                        <Box
                          component="span"
                          sx={{
                            display: "inline-flex",
                            alignItems: "center",
                            gap: 0.375,
                            px: 0.65,
                            py: 0.25,
                            borderRadius: 99,
                            fontSize: ".6875rem",
                            fontWeight: 700,
                            lineHeight: 1.3,
                            bgcolor: pickupScheduled ? "#E2F0E5" : "#F8ECD9",
                            color: pickupScheduled ? "#174C35" : "#794310",
                          }}
                        >
                          <PickupIcon size={12} aria-hidden />
                          {pickupScheduled
                            ? t("Scheduled")
                            : t("Not scheduled")}
                        </Box>
                      </Box>
                      {pickupScheduled && (
                        <Typography
                          component="time"
                          dateTime={order.pickup_due_at ?? undefined}
                          variant="body2"
                          sx={{ display: "block", fontWeight: 600 }}
                        >
                          {orderDate(order.pickup_due_at)}
                        </Typography>
                      )}
                      <Typography variant="caption" color="text.secondary">
                        {t("Delivery · ")}
                        {orderDate(order.delivery_due_at)}
                      </Typography>
                    </Box>
                    <Box sx={{ minWidth: 0, alignSelf: "start" }}>
                      <Typography
                        variant="caption"
                        color="text.secondary"
                        sx={{
                          display: "flex",
                          alignItems: "center",
                          minHeight: 21,
                        }}
                      >
                        {t("Agreed freight")}
                      </Typography>
                      <Typography
                        variant="body2"
                        sx={{
                          fontWeight: 750,
                          fontVariantNumeric: "tabular-nums",
                          overflowWrap: "anywhere",
                        }}
                      >
                        {order.agreed_amount
                          ? formatMoney(order.agreed_amount)
                          : t("Not set")}
                      </Typography>
                      <Typography variant="caption" color="text.secondary">
                        {order.load_quantity
                          ? order.load_quantity +
                            " " +
                            (order.load_unit || "units")
                          : t("Load quantity not set")}
                      </Typography>
                    </Box>
                    {action && (
                      <Button
                        component={NextLink}
                        href={action.href}
                        size="small"
                        aria-label={action.label + " for " + order.order_number}
                        endIcon={<ArrowRight size={14} aria-hidden />}
                        sx={{
                          gridColumn: "1 / -1",
                          justifySelf: "end",
                          bgcolor: "#F0F5ED",
                          color: "#174C35",
                          px: 1.25,
                          [wideRegister]: { gridColumn: 4, maxWidth: "100%" },
                        }}
                      >
                        {translateLabel(action.label, t)}
                      </Button>
                    )}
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
                ? t("Orders unavailable")
                : hasFilters
                  ? t("No matching orders")
                  : selectedOrder
                    ? t("Transport order unavailable")
                    : t("No orders yet")}
            </Typography>
            {loaded && hasFilters ? (
              <Button size="small" onClick={clearFilters} sx={{ mt: 0.5 }}>
                {t("Clear filters")}
              </Button>
            ) : (
              loaded &&
              !selectedOrder &&
              canCreate && (
                <>
                  <Typography
                    variant="body2"
                    color="text.secondary"
                    sx={{ mt: 0.5 }}
                  >
                    {t("Create a customer booking to start planning its trip.")}
                  </Typography>
                  <Button
                    size="small"
                    onClick={openCreate}
                    startIcon={<Plus size={15} aria-hidden />}
                    sx={{ mt: 0.75 }}
                  >
                    {t("Create order")}
                  </Button>
                </>
              )
            )}
          </Box>
        )}
      </Box>

      <Dialog
        open={createOpen}
        onClose={() => {
          if (!saving) closeCreate();
        }}
        fullWidth
        maxWidth="md"
        fullScreen={mobileDialog}
        aria-labelledby="create-order-title"
        slotProps={{ paper: { sx: { borderRadius: { xs: 0, sm: 2.5 } } } }}
      >
        <UiForm
          key={quotation?.id ?? "manual"}
          onSubmit={createOrder}
          className="flex min-h-0 flex-1 flex-col"
        >
          <DialogTitle
            sx={{
              display: "flex",
              justifyContent: "space-between",
              alignItems: "flex-start",
              gap: 1,
              px: { xs: 2, sm: 3 },
              py: 1.75,
              bgcolor: "#F0F6ED",
              color: "#20372B",
            }}
          >
            <Box component="span" sx={{ minWidth: 0 }}>
              <Typography
                id="create-order-title"
                component="span"
                sx={{ display: "block", fontSize: "1.125rem", fontWeight: 750 }}
              >
                {t("Create transport order")}
              </Typography>
              <Typography
                component="span"
                variant="body2"
                sx={{ display: "block", color: "#53685C", mt: 0.25 }}
              >
                {t(
                  "Add the customer booking now and assign resources in Dispatch.",
                )}
              </Typography>
            </Box>
            <IconButton
              type="button"
              aria-label={t("Close create order")}
              onClick={closeCreate}
              disabled={saving}
              size="small"
            >
              <X size={19} aria-hidden />
            </IconButton>
          </DialogTitle>
          <DialogContent
            dividers
            sx={{ bgcolor: "#FAF9F5", px: { xs: 1.5, sm: 2.5 }, py: 1.5 }}
          >
            {createError && (
              <Alert severity="error" sx={{ mb: 1.5 }}>
                <ProviderMessage message={createError} />
              </Alert>
            )}
            {!canSubmit ? (
              <Alert
                severity="warning"
                action={
                  canOpenCustomers && (
                    <Button
                      component={NextLink}
                      href="/fleet/customers"
                      color="inherit"
                      endIcon={<ArrowRight size={14} aria-hidden />}
                    >
                      {t("Open customers")}
                    </Button>
                  )
                }
              >
                {t("Add an active customer before creating an order.")}
              </Alert>
            ) : (
              <Box sx={{ display: "grid", gap: 1.25 }}>
                {quotation && (
                  <Alert severity="info" sx={{ overflowWrap: "anywhere" }}>
                    {quotation.company_name} · {quotation.title} ·{" "}
                    {quotation.reference}
                  </Alert>
                )}
                <FormSection title={t("Booking details")}>
                  <OrderField label={t("Order number")}>
                    <UiInput
                      className={input}
                      name="order_number"
                      required
                      maxLength={64}
                      defaultValue={
                        quotation ? `ORD-${quotation.reference}` : ""
                      }
                      placeholder={t("e.g. ORD-2026-001")}
                    />
                  </OrderField>
                  <OrderField label={t("Customer")}>
                    <UiSelect
                      key={customerDefault}
                      className={input}
                      name="customer_id"
                      aria-label={t("Customer")}
                      required
                      defaultValue={customerDefault}
                    >
                      <option value="" disabled>
                        {t("Select a customer")}
                      </option>
                      {activeCustomers.map((customer) => (
                        <option key={customer.id} value={customer.id}>
                          {customer.name}
                        </option>
                      ))}
                      {quotation && !matchingCustomers.length && (
                        <option value="quotation-customer">
                          {t("Add customer from quotation")} ·{" "}
                          {quotation.company_name}
                        </option>
                      )}
                    </UiSelect>
                  </OrderField>
                  <OrderField label={t("Cargo description")}>
                    <UiInput
                      className={input}
                      name="cargo_description"
                      maxLength={240}
                      defaultValue={quotation?.title}
                      placeholder={t("Goods or load")}
                    />
                  </OrderField>
                  <OrderField label={t("Customer reference")}>
                    <UiInput
                      className={input}
                      name="customer_reference"
                      maxLength={100}
                      placeholder={t("Optional reference")}
                    />
                  </OrderField>
                </FormSection>
                <FormSection title={t("Route and schedule")}>
                  <OrderField label={t("Pickup location")}>
                    <UiInput
                      className={input}
                      name="origin"
                      required
                      maxLength={180}
                      placeholder={t("City, address, or site")}
                    />
                  </OrderField>
                  <OrderField label={t("Delivery location")}>
                    <UiInput
                      className={input}
                      name="destination"
                      required
                      maxLength={180}
                      placeholder={t("City, address, or site")}
                    />
                  </OrderField>
                  <OrderField label={t("Pickup due")}>
                    <UiInput
                      className={input}
                      name="pickup_due_at"
                      type="datetime-local"
                    />
                  </OrderField>
                  <OrderField label={t("Delivery due")}>
                    <UiInput
                      className={input}
                      name="delivery_due_at"
                      type="datetime-local"
                    />
                  </OrderField>
                  <Box
                    component="details"
                    sx={{
                      gridColumn: "1 / -1",
                      p: 1,
                      borderRadius: 1,
                      bgcolor: "#F6F8F2",
                    }}
                  >
                    <Box
                      component="summary"
                      sx={{
                        cursor: "pointer",
                        color: "#234A37",
                        fontSize: ".8125rem",
                        fontWeight: 700,
                      }}
                    >
                      {t("Route coordinates (optional)")}
                    </Box>
                    <Box sx={{ ...formGrid, mt: 1 }}>
                      <OrderField label={t("Pickup latitude")}>
                        <UiInput
                          className={input}
                          name="origin_latitude"
                          type="number"
                          min="-90"
                          max="90"
                          step="0.000001"
                          placeholder={t("e.g. 19.076000")}
                        />
                      </OrderField>
                      <OrderField label={t("Pickup longitude")}>
                        <UiInput
                          className={input}
                          name="origin_longitude"
                          type="number"
                          min="-180"
                          max="180"
                          step="0.000001"
                          placeholder={t("e.g. 72.877700")}
                        />
                      </OrderField>
                      <OrderField label={t("Delivery latitude")}>
                        <UiInput
                          className={input}
                          name="destination_latitude"
                          type="number"
                          min="-90"
                          max="90"
                          step="0.000001"
                          placeholder={t("e.g. 18.520400")}
                        />
                      </OrderField>
                      <OrderField label={t("Delivery longitude")}>
                        <UiInput
                          className={input}
                          name="destination_longitude"
                          type="number"
                          min="-180"
                          max="180"
                          step="0.000001"
                          placeholder={t("e.g. 73.856700")}
                        />
                      </OrderField>
                    </Box>
                  </Box>
                </FormSection>
                <FormSection title={t("Freight and vehicle")}>
                  <OrderField label={t("Load quantity")}>
                    <UiInput
                      className={input}
                      name="load_quantity"
                      type="number"
                      min="0.001"
                      step="0.001"
                      placeholder={t("Optional")}
                    />
                  </OrderField>
                  <OrderField label={t("Load unit")}>
                    <UiInput
                      className={input}
                      name="load_unit"
                      maxLength={32}
                      placeholder={t("tonne, pallet, unit")}
                    />
                  </OrderField>
                  <OrderField label={t("Agreed freight (₹)")}>
                    {quotation ? (
                      <UiInput
                        className={input}
                        value={formatMoney(quotation.total)}
                        readOnly
                      />
                    ) : (
                      <UiInput
                        className={input}
                        name="agreed_amount"
                        type="number"
                        min="0.01"
                        step="0.01"
                        placeholder={t("Optional")}
                      />
                    )}
                  </OrderField>
                  <OrderField label={t("Required vehicle type")}>
                    <UiSelect
                      name="required_vehicle_type"
                      className={input}
                      defaultValue=""
                    >
                      <option value="">{t("Any configured type")}</option>
                      {[
                        "LCV",
                        "RIGID",
                        "TRAILER",
                        "TANKER",
                        "REFRIGERATED",
                      ].map((type) => (
                        <option key={type} value={type}>
                          {type}
                        </option>
                      ))}
                    </UiSelect>
                  </OrderField>
                  <OrderField label={t("Notes")} wide>
                    <UiTextarea
                      className={input}
                      name="notes"
                      rows={2}
                      maxLength={1000}
                      placeholder={t("Optional instructions for operations")}
                    />
                  </OrderField>
                </FormSection>
              </Box>
            )}
          </DialogContent>
          <DialogActions
            sx={{
              px: { xs: 1.5, sm: 2.5 },
              py: 1.25,
              gap: 0.75,
              bgcolor: "#FFFFFF",
            }}
          >
            <Button
              type="button"
              variant="outlined"
              onClick={closeCreate}
              disabled={saving}
            >
              {t("Cancel")}
            </Button>
            {canSubmit && (
              <Button
                type="submit"
                variant="contained"
                disabled={saving}
                startIcon={<Plus size={16} aria-hidden />}
              >
                {saving ? t("Creating…") : t("Create order")}
              </Button>
            )}
          </DialogActions>
        </UiForm>
      </Dialog>
    </Box>
  );
}

export default function TransportOrdersPage() {
  return (
    <Suspense
      fallback={
        <ContentSkeleton variant="table" label="Loading orders" rows={4} />
      }
    >
      <TransportOrders />
    </Suspense>
  );
}
