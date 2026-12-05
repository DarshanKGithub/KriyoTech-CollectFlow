"use client";
import { ProviderMessage } from "@/components/provider-message";
import { useLanguage } from "@/components/language-provider";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  useContext,
  useEffect,
  useState,
  type FormEvent,
  type ReactNode,
  type SelectHTMLAttributes,
} from "react";
import {
  ArrowRight,
  ChevronDown,
  ClipboardCheck,
  FileText,
  Plus,
  Route,
} from "lucide-react";
import { ReadyToBillQueue } from "@/components/ready-to-bill-queue";
import { apiFetch } from "@/lib/api";
import { WorkspaceAccessContext } from "@/components/workspace-access-context";
import { ContentSkeleton } from "@/components/content-skeleton";
import { EmptyState } from "@/components/empty-state";
import { UiForm, UiSelect } from "@/components/product-ui";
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
  Typography,
  TextField,
} from "@mui/material";

type Customer = { id: string; name: string };
type Rate = {
  id: number;
  code: string;
  name: string;
  unit: string;
  unit_rate: string;
};
type Contract = {
  id: number;
  customer: string;
  reference: string;
  starts_on: string;
  ends_on: string | null;
  freight_rate: string;
  payment_days: number;
  terms?: string;
  rates: Rate[];
};
type Order = {
  id: string;
  order_number: string;
  customer: Customer;
  status: string;
  trip_id: string | null;
};
type Trip = {
  id: string;
  trip_number: string;
  status: string;
  manifest_items: { order_id: string }[];
};
type Service = {
  id: number;
  service: string;
  unit: string;
  quantity: string;
  note: string;
};
const money = new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
});
const date = new Intl.DateTimeFormat("en-IN", {
  dateStyle: "medium",
  timeZone: "UTC",
});
const currency = (value: string) => money.format(Number(value));
const displayDate = (value: string) => date.format(new Date(value));
const panel = {
  minWidth: 0,
  bgcolor: "#FFFFFF",
  border: "1px solid",
  borderColor: "divider",
  borderRadius: 2.5,
  boxShadow: "0 2px 6px #20372B08",
};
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
const muted = { color: "#53685C", fontSize: ".8125rem", lineHeight: 1.45 };
const fields = {
  display: "grid",
  gridTemplateColumns: "repeat(auto-fit, minmax(min(100%, 12rem), 1fr))",
  gap: 1.25,
};
const wide = "@container ar-automation (min-width: 870px)";
const tabs = [
  { id: "billing", label: "Ready to Bill", icon: ClipboardCheck },
  { id: "contracts", label: "Contracts & rates", icon: FileText },
  { id: "services", label: "Trip services", icon: Route },
] as const;
type Section = (typeof tabs)[number]["id"];
type Editor = "contract" | "rate";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await apiFetch(path, init);
  const body = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = body?.error?.message ?? body?.error ?? body?.detail;
    throw new Error(
      typeof detail === "string"
        ? detail
        : body
          ? JSON.stringify(body)
          : "Could not complete the request.",
    );
  }
  return body as T;
}

function Field({
  name,
  label,
  type = "text",
  required = true,
  min,
  step,
  maxLength,
}: {
  name: string;
  label: string;
  type?: string;
  required?: boolean;
  min?: string;
  step?: string;
  maxLength?: number;
}) {
  return (
    <TextField
      fullWidth
      size="small"
      {...{ name, label, type, required }}
      slotProps={{
        htmlInput: { min, step, maxLength },
        ...(type === "date" && { inputLabel: { shrink: true } }),
      }}
    />
  );
}

function SelectField({
  label,
  id,
  children,
  ...props
}: SelectHTMLAttributes<HTMLSelectElement> & { label: string; id: string }) {
  return (
    <Box sx={{ minWidth: 0, display: "grid", alignContent: "start", gap: 0.5 }}>
      <Typography
        component="label"
        htmlFor={id}
        sx={{ fontSize: ".8125rem", fontWeight: 650 }}
      >
        {label}
      </Typography>
      <UiSelect id={id} {...props}>
        {children}
      </UiSelect>
    </Box>
  );
}

export default function ArAutomationPage() {
  const { t } = useLanguage();
  const pathname = usePathname();
  const [section, setSection] = useState<Section>(
    pathname === "/fleet/contracts" ? "contracts" : "billing",
  );
  const access = useContext(WorkspaceAccessContext);
  const canManageContracts =
    access?.role === "OWNER" || access?.role === "FINANCE";
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [contracts, setContracts] = useState<Contract[]>([]);
  const [orders, setOrders] = useState<Order[]>([]);
  const [trips, setTrips] = useState<Trip[]>([]);
  const [services, setServices] = useState<Service[]>([]);
  const [tripId, setTripId] = useState("");
  const [orderId, setOrderId] = useState("");
  const [rateContractId, setRateContractId] = useState("");
  const [billingRevision, setBillingRevision] = useState(0);
  const [busy, setBusy] = useState(false);
  const [editor, setEditor] = useState<Editor | null>(null);
  const [writeError, setWriteError] = useState("");
  const [servicesLoading, setServicesLoading] = useState(false);
  const [loading, setLoading] = useState(true);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;
    Promise.all([
      request<Customer[]>("/fleet/customers"),
      request<Contract[]>("/fleet/ar/contracts"),
      request<Order[]>("/fleet/orders"),
      request<Trip[]>("/fleet/trips"),
    ])
      .then(([customerRows, contractRows, orderRows, tripRows]) => {
        if (cancelled) return;
        setCustomers(customerRows);
        setContracts(contractRows);
        setOrders(orderRows);
        setTrips(tripRows);
        const params = new URLSearchParams(window.location.search);
        if (window.location.hash === "#trip-services" || params.has("trip"))
          setSection("services");
        else if (window.location.hash === "#contracts") setSection("contracts");
        const linkedTrip = tripRows.find(
          (trip) =>
            trip.id === params.get("trip") &&
            ["DRAFT", "IN_PROGRESS"].includes(trip.status),
        );
        if (linkedTrip) {
          setTripId(linkedTrip.id);
          const linkedOrder = linkedTrip.manifest_items.find(
            (item) => item.order_id === params.get("order"),
          );
          setOrderId(linkedOrder?.order_id ?? "");
        }
      })
      .catch((reason) => {
        if (!cancelled) setError(reason.message);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    let cancelled = false;
    setServices([]);
    setServicesLoading(Boolean(tripId));
    if (tripId)
      request<Service[]>("/fleet/ar/trips/" + tripId + "/services")
        .then((rows) => {
          if (!cancelled) setServices(rows);
        })
        .catch((reason) => {
          if (!cancelled) setError(reason.message);
        })
        .finally(() => {
          if (!cancelled) setServicesLoading(false);
        });
    return () => {
      cancelled = true;
    };
  }, [tripId]);

  const selectedTrip = trips.find((trip) => trip.id === tripId);
  const tripOrders = orders.filter((order) =>
    selectedTrip?.manifest_items?.some((item) => item.order_id === order.id),
  );
  const order = tripOrders.find((item) => item.id === orderId);
  const today = new Date().toLocaleDateString("en-CA", {
    timeZone: "Asia/Kolkata",
  });
  const currentContract = contracts.find(
    (contract) =>
      contract.customer === order?.customer.id &&
      contract.starts_on <= today &&
      (!contract.ends_on || contract.ends_on >= today),
  );

  async function submit(
    event: FormEvent<HTMLFormElement>,
    path: string,
    method: "POST" | "PUT",
    success: string,
    refresh: () => Promise<void>,
    closeEditor = false,
  ) {
    event.preventDefault();
    if (busy) return;
    const form = event.currentTarget;
    const payload = Object.fromEntries(new FormData(form));
    if (payload.ends_on === "") delete payload.ends_on;
    setBusy(true);
    setWriteError("");
    setMessage("");
    try {
      await request(path, { method, body: JSON.stringify(payload) });
      setMessage(success);
      form.reset();
      if (closeEditor) setEditor(null);
      await refresh();
    } catch (reason) {
      setWriteError(
        reason instanceof Error
          ? reason.message
          : "Could not complete the request.",
      );
    } finally {
      setBusy(false);
    }
  }

  const refreshContracts = async () => {
    setContracts(await request<Contract[]>("/fleet/ar/contracts"));
    setBillingRevision((value) => value + 1);
  };
  function openEditor(next: Editor) {
    setWriteError("");
    setRateContractId("");
    setEditor(next);
  }

  function closeEditor() {
    if (busy) return;
    setEditor(null);
    setWriteError("");
  }

  const serviceEndpoint = `/fleet/ar/trips/${tripId}/services`;
  const editorTitle =
    editor === "contract" ? "Add contract" : "Add service rate";
  const customerNames = new Map(
    customers.map((customer) => [customer.id, customer.name]),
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
        containerName: "ar-automation",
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
            {t("AR Automation")}
          </Typography>
          <Typography sx={{ mt: 0.5, fontSize: ".875rem", color: "#D7E9DC" }}>
            {t(
              "Set contract rates, record trip services, and review delivered trips for billing.",
            )}
          </Typography>
        </Box>
        <Button
          component={Link}
          href="/fleet/customer-invoices"
          variant="contained"
          disableElevation
          endIcon={<ArrowRight size={16} aria-hidden />}
          sx={{
            bgcolor: "#ECF4E9",
            color: "#193B2B",
            "&:hover": { bgcolor: "#FFFFFF" },
          }}
        >
          {t("Customer invoices")}
        </Button>
      </Box>

      <Box
        component="nav"
        aria-label={t("AR Automation sections")}
        sx={{
          ...panel,
          display: "grid",
          gap: 0.5,
          p: 0.5,
          "@container ar-automation (min-width: 460px)": {
            gridTemplateColumns: "repeat(3, minmax(0, 1fr))",
          },
        }}
      >
        {tabs.map(({ id, label, icon: Icon }) => (
          <ButtonBase
            key={id}
            type="button"
            aria-pressed={section === id}
            aria-controls={`ar-section-${id}`}
            onClick={() => {
              setSection(id);
              setWriteError("");
            }}
            sx={{
              minHeight: 42,
              px: 1.25,
              py: 0.75,
              gap: 0.75,
              borderRadius: 1.5,
              color: "#53685C",
              fontSize: ".875rem",
              fontWeight: 700,
              justifyContent: "flex-start",
              textAlign: "left",
              "&:hover": { bgcolor: "#F4F7F1" },
              "&[aria-pressed=true]": {
                bgcolor: "#E5EFE6",
                color: "#174C35",
                boxShadow: "inset 0 -2px #16734A",
              },
              "&.Mui-focusVisible": {
                outline: "2px solid #16734A",
                outlineOffset: -2,
              },
            }}
          >
            <Icon size={17} aria-hidden />
            {label}
          </ButtonBase>
        ))}
      </Box>

      {message && (
        <Alert severity="success" onClose={() => setMessage("")}>
          <ProviderMessage message={message} />
        </Alert>
      )}
      {error && (
        <Alert severity="error" onClose={() => setError("")}>
          <ProviderMessage message={error} />
        </Alert>
      )}
      {writeError && !editor && (
        <Alert severity="error" onClose={() => setWriteError("")}>
          <ProviderMessage message={writeError} />
        </Alert>
      )}
      {loading && section !== "billing" && (
        <Box sx={panel}>
          <ContentSkeleton
            variant="table"
            rows={4}
            label={t("Loading billing records")}
          />
        </Box>
      )}

      <Box id="ar-section-billing" hidden={section !== "billing"}>
        {section === "billing" && (
          <ReadyToBillQueue revision={billingRevision} />
        )}
      </Box>

      <Box
        id="ar-section-contracts"
        hidden={section !== "contracts" || loading}
      >
        <Box
          component="section"
          id="contracts"
          aria-labelledby="ar-contracts-heading"
          sx={{ ...panel, overflow: "hidden" }}
        >
          <PanelHeader
            id="ar-contracts-heading"
            title={t("Customer contracts")}
            icon={<FileText size={18} aria-hidden />}
            description={t(
              "Review freight prices, payment terms, and service rates by contract.",
            )}
          >
            {canManageContracts && (
              <Box sx={{ display: "flex", flexWrap: "wrap", gap: 0.75 }}>
                <Button
                  size="small"
                  variant="outlined"
                  aria-haspopup="dialog"
                  disabled={busy || !contracts.length}
                  onClick={() => openEditor("rate")}
                >
                  {t("Add service rate")}
                </Button>
                <Button
                  size="small"
                  variant="contained"
                  disableElevation
                  aria-haspopup="dialog"
                  disabled={busy}
                  onClick={() => openEditor("contract")}
                  startIcon={<Plus size={16} aria-hidden />}
                >
                  {t("Add contract")}
                </Button>
              </Box>
            )}
          </PanelHeader>
          {contracts.length ? (
            contracts.map((contract) => (
              <ContractRow
                key={contract.id}
                contract={contract}
                customer={customerNames.get(contract.customer) ?? "Customer"}
                today={today}
              />
            ))
          ) : (
            <Box sx={{ borderTop: "1px solid", borderColor: "divider" }}>
              <EmptyState
                title={t("No customer contracts yet")}
                description={t(
                  "Contracts set the freight rate, payment term, and service rates for a customer.",
                )}
              />
            </Box>
          )}
        </Box>
      </Box>

      <Box id="ar-section-services" hidden={section !== "services" || loading}>
        <Box
          id="trip-services"
          sx={{
            display: "grid",
            alignItems: "start",
            gap: 1.5,
            [wide]: { gridTemplateColumns: "minmax(0, 1.2fr) minmax(0, 1fr)" },
          }}
        >
          <Box
            component="section"
            aria-labelledby="ar-service-form-heading"
            sx={panel}
          >
            <PanelHeader
              id="ar-service-form-heading"
              title={t("Record trip services")}
              icon={<Route size={18} aria-hidden />}
              description={t(
                "Record the total quantity before delivery. Saving the same service updates its quantity.",
              )}
            />
            <UiForm
              onSubmit={(event) =>
                void submit(
                  event,
                  serviceEndpoint,
                  "PUT",
                  "Trip service saved.",
                  async () =>
                    setServices(await request<Service[]>(serviceEndpoint)),
                )
              }
            >
              <Box
                component="fieldset"
                disabled={busy || servicesLoading}
                sx={{
                  minWidth: 0,
                  m: 0,
                  border: 0,
                  borderTop: "1px solid",
                  borderColor: "divider",
                  p: { xs: 1.5, sm: 2 },
                }}
              >
                <Box sx={fields}>
                  <SelectField
                    id="ar-service-trip"
                    label={t("Trip")}
                    required
                    value={tripId}
                    onChange={(event) => {
                      setTripId(event.target.value);
                      setOrderId("");
                      setWriteError("");
                    }}
                  >
                    <option value="">{t("Choose trip")}</option>
                    {trips
                      .filter((trip) =>
                        ["DRAFT", "IN_PROGRESS"].includes(trip.status),
                      )
                      .map((trip) => (
                        <option key={trip.id} value={trip.id}>
                          {trip.trip_number}
                        </option>
                      ))}
                  </SelectField>
                  <SelectField
                    id="ar-service-order"
                    label={t("Order")}
                    name="order_id"
                    required
                    disabled={!tripId}
                    value={orderId}
                    onChange={(event) => setOrderId(event.target.value)}
                  >
                    <option value="">{t("Choose order")}</option>
                    {tripOrders.map((item) => (
                      <option key={item.id} value={item.id}>
                        {item.order_number} · {item.customer.name}
                      </option>
                    ))}
                  </SelectField>
                  <SelectField
                    key={orderId}
                    id="ar-service-rate"
                    label={t("Service")}
                    name="rate_id"
                    required
                    disabled={!currentContract?.rates.length}
                    defaultValue=""
                  >
                    <option value="">{t("Choose service")}</option>
                    {currentContract?.rates.map((rate) => (
                      <option key={rate.id} value={rate.id}>
                        {rate.name} · {currency(rate.unit_rate)}
                        {t(" per ")}
                        {rate.unit}
                      </option>
                    ))}
                  </SelectField>
                  <Box
                    sx={{
                      display: "flex",
                      alignItems: "end",
                      "& > *": { width: "100%" },
                    }}
                  >
                    <Field
                      name="quantity"
                      label={t("Quantity")}
                      type="number"
                      min="0.001"
                      step="0.001"
                    />
                  </Box>
                  <TextField
                    size="small"
                    name="note"
                    label={t("Service note (optional)")}
                    multiline
                    minRows={2}
                    slotProps={{ htmlInput: { maxLength: 240 } }}
                    sx={{ gridColumn: "1 / -1" }}
                  />
                </Box>
                {order && !currentContract?.rates.length && (
                  <Alert severity="warning" sx={{ mt: 1.25 }}>
                    {t("No active service rates for this customer.")}
                  </Alert>
                )}
                {currentContract && (
                  <Typography sx={{ ...muted, mt: 1.25 }}>
                    {t("Rates from contract ")}
                    {currentContract.reference}
                  </Typography>
                )}
              </Box>
              <Box
                sx={{
                  display: "flex",
                  justifyContent: "flex-end",
                  bgcolor: "#FAFBF8",
                  borderTop: "1px solid",
                  borderColor: "divider",
                  px: 2,
                  py: 1,
                }}
              >
                <Button
                  type="submit"
                  size="small"
                  variant="contained"
                  disableElevation
                  disabled={
                    busy || servicesLoading || !currentContract?.rates.length
                  }
                >
                  {busy ? t("Saving…") : t("Save service")}
                </Button>
              </Box>
            </UiForm>
          </Box>

          <Box
            component="section"
            aria-labelledby="ar-recorded-services"
            aria-busy={servicesLoading}
            sx={{ ...panel, overflow: "hidden" }}
          >
            <PanelHeader
              id="ar-recorded-services"
              title={t("Recorded services")}
              icon={<ClipboardCheck size={18} aria-hidden />}
              description={
                selectedTrip?.trip_number ??
                t("Select a trip to review its services.")
              }
            />
            <Box sx={{ borderTop: "1px solid", borderColor: "divider" }}>
              {servicesLoading ? (
                <ContentSkeleton
                  variant="table"
                  rows={3}
                  label={t("Loading recorded services")}
                />
              ) : services.length ? (
                <Box component="ul" sx={{ m: 0, p: 0, listStyle: "none" }}>
                  {services.map((service) => (
                    <Box
                      component="li"
                      key={service.id}
                      sx={{
                        display: "flex",
                        flexWrap: "wrap",
                        alignItems: "start",
                        justifyContent: "space-between",
                        gap: 1,
                        overflowWrap: "anywhere",
                        px: { xs: 1.5, sm: 2 },
                        py: 1.25,
                        "& + &": {
                          borderTop: "1px solid",
                          borderColor: "divider",
                        },
                      }}
                    >
                      <Box sx={{ minWidth: 0 }}>
                        <Typography
                          sx={{ fontSize: ".875rem", fontWeight: 750 }}
                        >
                          {service.service}
                        </Typography>
                        {service.note && (
                          <Typography sx={muted}>{service.note}</Typography>
                        )}
                      </Box>
                      <Typography
                        sx={{
                          fontSize: ".875rem",
                          fontWeight: 750,
                          fontVariantNumeric: "tabular-nums",
                        }}
                      >
                        {service.quantity} {service.unit}
                      </Typography>
                    </Box>
                  ))}
                </Box>
              ) : (
                <EmptyState
                  title={
                    selectedTrip
                      ? t("No services recorded for this trip")
                      : t("No trip selected")
                  }
                />
              )}
            </Box>
          </Box>
        </Box>
      </Box>

      <Dialog
        open={Boolean(editor) && canManageContracts}
        onClose={closeEditor}
        fullWidth
        maxWidth="sm"
        aria-labelledby="ar-contract-editor-title"
      >
        <DialogTitle
          id="ar-contract-editor-title"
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
            <FileText size={18} aria-hidden />
          </Box>
          {editorTitle}
        </DialogTitle>
        <DialogContent dividers>
          {writeError && (
            <Alert severity="error" sx={{ mb: 1.25 }}>
              <ProviderMessage message={writeError} />
            </Alert>
          )}
          {editor === "contract" && (
            <UiForm
              id="ar-contract-editor"
              onSubmit={(event) =>
                void submit(
                  event,
                  "/fleet/ar/contracts",
                  "POST",
                  "Contract added.",
                  refreshContracts,
                  true,
                )
              }
            >
              <Box sx={{ ...fields, pt: 0.5 }}>
                <SelectField
                  id="ar-contract-customer"
                  label={t("Customer")}
                  name="customer"
                  aria-label={t("Customer")}
                  required
                  defaultValue=""
                >
                  <option value="">{t("Choose customer")}</option>
                  {customers.map((customer) => (
                    <option key={customer.id} value={customer.id}>
                      {customer.name}
                    </option>
                  ))}
                </SelectField>
                <Box sx={{ alignSelf: "end" }}>
                  <Field
                    name="reference"
                    label={t("Contract reference")}
                    maxLength={80}
                  />
                </Box>
                <Field
                  name="freight_rate"
                  label={t("Freight per shipment (₹)")}
                  type="number"
                  min="0.01"
                  step="0.01"
                />
                <Field
                  name="payment_days"
                  label={t("Days to pay")}
                  type="number"
                  min="0"
                  step="1"
                />
                <Field name="starts_on" label={t("Starts on")} type="date" />
                <Field
                  name="ends_on"
                  label={t("Ends on (optional)")}
                  type="date"
                  required={false}
                />
                <TextField
                  size="small"
                  label={t("Contract terms (optional)")}
                  name="terms"
                  multiline
                  minRows={2}
                  sx={{ gridColumn: "1 / -1" }}
                />
              </Box>
            </UiForm>
          )}
          {editor === "rate" && (
            <UiForm
              id="ar-contract-editor"
              onSubmit={(event) =>
                void submit(
                  event,
                  `/fleet/ar/contracts/${rateContractId}/rates`,
                  "POST",
                  "Service rate added.",
                  refreshContracts,
                  true,
                )
              }
            >
              <Box sx={{ ...fields, pt: 0.5 }}>
                <Box sx={{ gridColumn: "1 / -1" }}>
                  <SelectField
                    id="ar-rate-contract"
                    label={t("Contract")}
                    required
                    value={rateContractId}
                    onChange={(event) => setRateContractId(event.target.value)}
                  >
                    <option value="">{t("Choose contract")}</option>
                    {contracts.map((contract) => (
                      <option key={contract.id} value={contract.id}>
                        {contract.reference}
                      </option>
                    ))}
                  </SelectField>
                </Box>
                <Field name="code" label={t("Service code")} maxLength={40} />
                <Field name="name" label={t("Service name")} maxLength={120} />
                <Field
                  name="unit"
                  label={t("Unit (e.g. pallet)")}
                  maxLength={32}
                />
                <Field
                  name="unit_rate"
                  label={t("Price per unit (₹)")}
                  type="number"
                  min="0.01"
                  step="0.01"
                />
              </Box>
            </UiForm>
          )}
        </DialogContent>
        <DialogActions sx={{ px: 3, py: 1.5 }}>
          <Button disabled={busy} onClick={closeEditor}>
            {t("Cancel")}
          </Button>
          <Button
            type="submit"
            form="ar-contract-editor"
            variant="contained"
            disableElevation
            disabled={busy || (editor === "rate" && !rateContractId)}
          >
            {busy
              ? t("Saving…")
              : editor === "contract"
                ? t("Save contract")
                : t("Save rate")}
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
}

function PanelHeader({
  id,
  title,
  description,
  icon,
  children,
}: {
  id: string;
  title: string;
  description: string;
  icon: ReactNode;
  children?: ReactNode;
}) {
  return (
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
      <Box sx={{ display: "flex", alignItems: "center", gap: 1, minWidth: 0 }}>
        <Box sx={iconTile}>{icon}</Box>
        <Box>
          <Typography
            id={id}
            component="h2"
            sx={{ fontSize: "1.0625rem", fontWeight: 750 }}
          >
            {title}
          </Typography>
          <Typography sx={muted}>{description}</Typography>
        </Box>
      </Box>
      {children}
    </Box>
  );
}

function ContractRow({
  contract,
  customer,
  today,
}: {
  contract: Contract;
  customer: string;
  today: string;
}) {
  const { t } = useLanguage();
  const state =
    contract.starts_on > today
      ? { label: "Upcoming", bgcolor: "#E9F0F4", color: "#31586A" }
      : contract.ends_on && contract.ends_on < today
        ? { label: "Ended", bgcolor: "#EEF0ED", color: "#48564D" }
        : { label: "Active", bgcolor: "#E2F0E5", color: "#174C35" };
  return (
    <Box
      component="details"
      sx={{
        overflowWrap: "anywhere",
        borderTop: "1px solid",
        borderColor: "divider",
        "&[open] summary .contract-chevron": { transform: "rotate(180deg)" },
      }}
    >
      <Box
        component="summary"
        sx={{
          display: "grid",
          gridTemplateColumns: "minmax(0, 1fr) auto",
          alignItems: "center",
          gap: 0.75,
          [wide]: {
            gridTemplateColumns:
              "minmax(0, 1.3fr) minmax(0, 1.3fr) minmax(0, .75fr) minmax(0, .6fr) 120px",
          },
          px: { xs: 1.5, sm: 2 },
          py: 1.25,
          cursor: "pointer",
          listStyle: "none",
          "&::-webkit-details-marker": { display: "none" },
          "&:hover": { bgcolor: "#F4F7F1" },
          "&:focus-visible": {
            outline: "2px solid #16734A",
            outlineOffset: -2,
          },
        }}
      >
        <Box
          component="span"
          sx={{ display: "flex", alignItems: "center", gap: 0.75 }}
        >
          <Box component="span" sx={iconTile}>
            <FileText size={16} aria-hidden />
          </Box>
          <Box component="span">
            <Typography
              component="span"
              sx={{ display: "block", fontSize: ".9375rem", fontWeight: 750 }}
            >
              {customer}
            </Typography>
            <Typography component="span" sx={muted}>
              {contract.reference}
            </Typography>
          </Box>
        </Box>
        <Box
          component="span"
          sx={{ gridColumn: 1, [wide]: { gridColumn: "auto" } }}
        >
          <Typography component="span" sx={{ display: "block", ...muted }}>
            {t("Effective dates")}
          </Typography>
          <Typography
            component="span"
            sx={{ fontSize: ".875rem", fontWeight: 650 }}
          >
            {displayDate(contract.starts_on)} –{" "}
            {contract.ends_on ? displayDate(contract.ends_on) : t("Open ended")}
          </Typography>
        </Box>
        <Box component="span">
          <Typography component="span" sx={{ display: "block", ...muted }}>
            {t("Freight per shipment")}
          </Typography>
          <Typography
            component="span"
            sx={{
              fontSize: ".875rem",
              fontWeight: 750,
              fontVariantNumeric: "tabular-nums",
            }}
          >
            {currency(contract.freight_rate)}
          </Typography>
        </Box>
        <Box component="span">
          <Typography component="span" sx={{ display: "block", ...muted }}>
            {t("Days to pay")}
          </Typography>
          <Typography
            component="span"
            sx={{ fontSize: ".875rem", fontWeight: 650 }}
          >
            {contract.payment_days}
          </Typography>
        </Box>
        <Box
          component="span"
          sx={{
            display: "flex",
            alignItems: "center",
            justifyContent: "flex-end",
            gap: 0.75,
            gridArea: "1 / 2",
            [wide]: { gridArea: "auto" },
          }}
        >
          <Chip
            component="span"
            size="small"
            label={state.label}
            sx={{ bgcolor: state.bgcolor, color: state.color, fontWeight: 700 }}
          />
          <ChevronDown className="contract-chevron" size={16} aria-hidden />
        </Box>
      </Box>
      <Box
        sx={{
          bgcolor: "#F6F8F3",
          borderTop: "1px solid",
          borderColor: "divider",
          px: { xs: 1.5, sm: 2 },
          py: 1.25,
        }}
      >
        {contract.terms && (
          <Typography sx={{ ...muted, whiteSpace: "pre-wrap", mb: 1 }}>
            {contract.terms}
          </Typography>
        )}
        <Typography sx={{ fontSize: ".875rem", fontWeight: 750 }}>
          {t("Service rates")}
        </Typography>
        {contract.rates.length ? (
          <Box component="ul" sx={{ p: 0, m: 0, listStyle: "none" }}>
            {contract.rates.map((rate) => (
              <Box
                component="li"
                key={rate.id}
                sx={{
                  display: "flex",
                  flexWrap: "wrap",
                  justifyContent: "space-between",
                  gap: 0.5,
                  py: 0.8,
                  borderBottom: "1px solid",
                  borderColor: "divider",
                }}
              >
                <Typography sx={muted}>
                  {rate.name} · {rate.code}
                </Typography>
                <Typography
                  sx={{
                    fontSize: ".8125rem",
                    fontWeight: 750,
                    fontVariantNumeric: "tabular-nums",
                  }}
                >
                  {currency(rate.unit_rate)}
                  {t(" per ")}
                  {rate.unit}
                </Typography>
              </Box>
            ))}
          </Box>
        ) : (
          <Typography sx={muted}>
            {t("No service rates configured.")}
          </Typography>
        )}
      </Box>
    </Box>
  );
}
