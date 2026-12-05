"use client";
import { ProviderMessage } from "@/components/provider-message";
import { useLanguage } from "@/components/language-provider";
import { applyFieldErrors } from "@/components/form-validation";
import { EmptyState } from "@/components/empty-state";
import { PageSkeleton } from "@/components/content-skeleton";
import {
  AppLink as Link,
  UiAlert,
  UiArticle,
  UiBox,
  UiButton,
  UiForm,
  UiH1,
  UiH2,
  UiH3,
  UiInput,
  UiLabel,
  UiMain,
  UiSection,
  UiSelect,
  UiSpan,
  UiStrong,
  UiTable,
  UiTableBody,
  UiTableHead,
  UiTableRow,
  UiTd,
  UiText,
  UiTh,
} from "@/components/product-ui";
import { requestInput } from "@/components/product-dialogs";
import { TripPodDialog } from "@/components/trip-pod-dialog";
import { useListPagination } from "@/components/list-pagination";
import { WorkspaceAccessContext } from "@/components/workspace-access-context";
import type { FleetMapVehicle } from "./live-tracking/fleet-live-map";
import {
  FleetControlCenter,
  type FleetControlSnapshot,
} from "./fleet-control-center";
import { alertTypeLabel, type FleetAlert } from "./fleet-alerts";
import { CreateTripWorkspace } from "./create-trip-workspace";
import {
  FleetAssetsWorkspace,
  type AssetView,
  type Driver,
  type Member,
  type Vehicle,
} from "./fleet-assets-workspace";
import {
  TripRegisterCard,
  TripRegisterWorkspace,
  tripStatusLabel,
} from "./trip-register-workspace";
import {
  FormEvent,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
} from "react";
import Dialog from "@mui/material/Dialog";
import DialogTitle from "@mui/material/DialogTitle";
import DialogContent from "@mui/material/DialogContent";
import DialogActions from "@mui/material/DialogActions";
import { usePathname } from "next/navigation";
import { apiFetch } from "@/lib/api";
import {
  canShowNavigation,
  type NavigationAccess,
} from "@/lib/navigation-access";
import { ArrowUpRight, RefreshCw } from "lucide-react";
import { useBranchFilter } from "@/hooks/use-branch-filter";
type TrackingTrip = FleetMapVehicle & {
  trip_number: string;
  driver: string;
  origin: string;
  destination: string;
  age_seconds: number | null;
};
type TransportOrder = {
  id: string;
  order_number: string;
  customer: {
    id: string;
    name: string;
  };
  origin: string;
  destination: string;
  agreed_amount: string | null;
  status: string;
};
type Line = {
  id: string;
  description: string;
  amount: string;
  budgeted_amount?: string | null;
  quantity_litres?: string | null;
  fuel_fill_type?: "UNKNOWN" | "FULL" | "PARTIAL";
  odometer_km?: string | null;
  incurred_at?: string | null;
  payment_reference?: string;
  category?: string;
  status: string;
  receipt_name?: string | null;
};
type Trip = {
  pod_available?: boolean;
  delivery_exception?: boolean;
  stops?: {
    id: string;
    sequence: number;
    kind: "PICKUP" | "DELIVERY";
    address: string;
    status: string;
  }[];
  id: string;
  trip_number: string;
  vehicle: {
    id: string;
    registration_number: string;
  };
  driver: {
    id: string;
    name: string;
  };
  transport_order: {
    id: string;
    order_number: string;
    customer_name: string;
  } | null;
  origin: string;
  destination: string;
  starts_at: string | null;
  ends_at: string | null;
  pickup_at: string | null;
  loaded_at: string | null;
  delivery_at: string | null;
  predicted_arrival_at: string | null;
  eta_error_minutes: number | null;
  odometer_start: string | null;
  odometer_end: string | null;
  status: string;
  revenue_total: string;
  expense_total: string;
  margin: string | null;
  revenue_lines: Line[];
  expense_lines: Line[];
  review_note: string;
};
const nextRouteStop = (trip: Trip) =>
  trip.stops?.find((stop) => !["COMPLETED", "SKIPPED"].includes(stop.status));
const tripNextStep = (trip: Trip) => {
  if (trip.status === "DRAFT")
    return "Next: confirm the truck has arrived at pickup.";
  if (trip.status === "IN_PROGRESS" && nextRouteStop(trip))
    return "Record arrival and completion for each route stop.";
  if (trip.status === "IN_PROGRESS" && !trip.loaded_at)
    return "Next: confirm the goods are loaded.";
  if (trip.status === "IN_PROGRESS") return "Next: mark the delivery finished.";
  if (trip.status === "COMPLETED" || trip.status === "REJECTED")
    return "Next: send this trip for approval.";
  if (trip.status === "SUBMITTED")
    return "A manager needs to approve this trip.";
  return "This trip is approved and finished.";
};
type SalaryRecord = {
  id: string;
  driver: {
    id: string;
    name: string;
  };
  period_start: string;
  salary_amount: string;
  paid_amount: string;
  remaining_amount: string;
  notes: string;
  payments: {
    id: string;
    amount: string;
    payment_date: string;
    payment_reference: string;
    notes: string;
  }[];
};
type TripFilters = {
  search: string;
  status: string;
  vehicle_id: string;
  driver_id: string;
  date_from: string;
  date_to: string;
};
type ReportGroup = {
  id: string;
  name: string;
  trips: number;
  income: string;
  costs: string;
  margin: string;
};
type CostCategoryReport = {
  id: string;
  name: string;
  trips: number;
  actual: string;
  budgeted: string;
  over_budget: string;
};
type TripReport = {
  trip_count: number;
  income: string;
  costs: string;
  margin: string;
  budget_overrun_total: string;
  by_driver: ReportGroup[];
  by_truck: ReportGroup[];
  by_month: ReportGroup[];
  by_cost_category: CostCategoryReport[];
};
const inputClass =
  "w-full rounded-lg border border-line bg-white px-3 py-2 text-sm outline-none focus:border-forest";
const cardClass = "rounded-xl border border-line bg-white p-5 shadow-sm";
const lineStatusLabel: Record<string, string> = {
  DRAFT: "Not checked yet",
  SUBMITTED: "Waiting for approval",
  APPROVED: "Approved",
  REJECTED: "Needs changes",
};
const localToday = () => {
  const date = new Date();
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}-${String(date.getDate()).padStart(2, "0")}`;
};
const emptyTripFilters: TripFilters = {
  search: "",
  status: "",
  vehicle_id: "",
  driver_id: "",
  date_from: "",
  date_to: "",
};
export default function FleetPage() {
  const { t } = useLanguage();
  const [initialLoading, setInitialLoading] = useState(true);
  const pathname = usePathname();
  const workspaceAccess = useContext(WorkspaceAccessContext);
  const featureSections: Record<string, string> = {
    trucks: "fleet-setup",
    drivers: "fleet-setup",
    "create-trip": "trip-create",
    "trip-reports": "trip-reports",
    "driver-salaries": "driver-salaries",
    trips: "trips",
  };
  // Fleet subpages should fetch only the data shown on that page. The root is a compact overview.
  const focusSection = featureSections[pathname.split("/")[2]] || "overview";

  // Branch filtering
  const {
    branches,
    selectedBranchId,
    loading: branchesLoading,
    selectBranch,
    buildUrlWithBranch,
  } = useBranchFilter();

  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [drivers, setDrivers] = useState<Driver[]>([]);
  const [assetForm, setAssetForm] = useState<AssetView | null>(null);
  const [trackingTrips, setTrackingTrips] = useState<TrackingTrip[]>([]);
  const [trackingMessage, setTrackingMessage] = useState("");
  const [selectedTrackingTrip, setSelectedTrackingTrip] = useState<
    string | null
  >(null);
  const [trackingAccess, setTrackingAccess] = useState(false);
  const [navigationAccess, setNavigationAccess] =
    useState<NavigationAccess | null>(null);
  const [orders, setOrders] = useState<TransportOrder[]>([]);
  const [members, setMembers] = useState<Member[]>([]);
  const [alerts, setAlerts] = useState<FleetAlert[]>([]);
  const [trips, setTrips] = useState<Trip[]>([]);
  const [dashboard, setDashboard] = useState<FleetControlSnapshot | null>(null);
  const [salaryRecords, setSalaryRecords] = useState<SalaryRecord[]>([]);
  const [filterInputs, setFilterInputs] =
    useState<TripFilters>(emptyTripFilters);
  const [filters, setFilters] = useState<TripFilters>(emptyTripFilters);
  const [tripSearch, setTripSearch] = useState("");
  useEffect(() => {
    if (focusSection === "trips")
      setTripSearch(new URLSearchParams(window.location.search).get("q") || "");
  }, [focusSection]);
  const [tripStatusFilter, setTripStatusFilter] = useState("");
  const [tripReport, setTripReport] = useState<TripReport | null>(null);
  const [reportError, setReportError] = useState("");
  const [message, setMessage] = useState("");
  const [alertsError, setAlertsError] = useState("");
  const [busy, setBusy] = useState(false);
  const [correctingFuel, setCorrectingFuel] = useState<string | null>(null);
  const [podTripId, setPodTripId] = useState<string | null>(null);
  const [moneyTripId, setMoneyTripId] = useState<string | null>(null);
  const idempotencyKeys = useRef(new WeakMap<HTMLFormElement, string>());

  const refresh = useCallback(async () => {
    const params = new URLSearchParams(
      Object.entries(filters).filter(([, value]) => value),
    );
    // Add branch filter to params
    if (selectedBranchId) {
      params.append("branch_id", selectedBranchId);
    }
    const overview = focusSection === "overview";
    const needVehicles = [
      "fleet-setup",
      "trip-create",
      "trip-reports",
      "trips",
    ].includes(focusSection);
    const needDrivers = needVehicles;
    const needTrips = focusSection === "trips";
    const needMembers = focusSection === "fleet-setup";
    const needDashboard = overview;
    const needSalaries = focusSection === "driver-salaries";
    const needAlerts = overview;
    const needOrders = focusSection === "trip-create";
    const needAccess = overview;
    const [
      v,
      d,
      t,
      membersResponse,
      summary,
      salariesResponse,
      alertsResponse,
      ordersResponse,
      accessResponse,
    ] = await Promise.all([
      needVehicles
        ? apiFetch(buildUrlWithBranch("/fleet/vehicles"))
        : Promise.resolve(null),
      needDrivers
        ? apiFetch(buildUrlWithBranch("/fleet/drivers"))
        : Promise.resolve(null),
      needTrips
        ? apiFetch(
            buildUrlWithBranch(
              `/fleet/trips${params.size ? `?${params}` : ""}`,
            ),
          )
        : Promise.resolve(null),
      needMembers ? apiFetch("/users") : Promise.resolve(null),
      needDashboard
        ? apiFetch(buildUrlWithBranch("/fleet/dashboard"))
        : Promise.resolve(null),
      needSalaries
        ? apiFetch(buildUrlWithBranch("/fleet/driver-salaries"))
        : Promise.resolve(null),
      needAlerts
        ? apiFetch(buildUrlWithBranch("/fleet/alerts"))
        : Promise.resolve(null),
      needOrders
        ? apiFetch(buildUrlWithBranch("/fleet/orders?status=OPEN"))
        : Promise.resolve(null),
      needAccess ? apiFetch("/auth/me") : Promise.resolve(null),
    ]);
    if (v?.ok) setVehicles(await v.json());
    if (d?.ok) setDrivers(await d.json());
    if (t?.ok) setTrips(await t.json());
    if (membersResponse?.ok) setMembers(await membersResponse.json());
    if (summary?.ok) setDashboard(await summary.json());
    if (salariesResponse?.ok) setSalaryRecords(await salariesResponse.json());
    if (alertsResponse?.ok) {
      setAlerts((await alertsResponse.json()).alerts || []);
      setAlertsError("");
    } else if (needAlerts) {
      setAlerts([]);
      setAlertsError(
        "Fleet alerts could not be loaded. Retry before relying on the alert count.",
      );
    }
    if (ordersResponse?.ok) setOrders(await ordersResponse.json());
    if (accessResponse?.ok) {
      const access = (await accessResponse.json()) as NavigationAccess;
      setNavigationAccess(access);
      if (canShowNavigation("/fleet/live-tracking", access)) {
        setTrackingAccess(true);
        const trackingResponse = await apiFetch("/fleet/live-locations");
        if (trackingResponse.ok) {
          const tracking = await trackingResponse.json();
          const liveTrips: TrackingTrip[] = tracking.trips || [];
          setTrackingTrips(liveTrips);
          setSelectedTrackingTrip((current) =>
            liveTrips.some((trip) => trip.trip_id === current)
              ? current
              : liveTrips[0]?.trip_id || null,
          );
          setTrackingMessage("");
        } else {
          setTrackingTrips([]);
          setTrackingMessage("Live location data is temporarily unavailable.");
        }
      } else {
        setTrackingAccess(false);
        setTrackingTrips([]);
        setTrackingMessage("Live tracking access is restricted for your role.");
      }
    } else if (needAccess) {
      setNavigationAccess(null);
      setTrackingAccess(false);
      setTrackingTrips([]);
      setTrackingMessage("Could not verify live tracking access.");
    }
    if (
      [v, d, t, summary, salariesResponse, alertsResponse, ordersResponse].some(
        (response) => response !== null && !response.ok,
      )
    )
      throw new Error("Some fleet data could not refresh.");
  }, [filters, focusSection]);
  useEffect(() => {
    void refresh()
      .catch(() =>
        setMessage(
          "Could not load fleet data. Check the API connection and workspace.",
        ),
      )
      .finally(() => setInitialLoading(false));
  }, [refresh]);
  async function send(path: string, method: string, data: unknown) {
    const response = await apiFetch(path, {
      method,
      body: JSON.stringify(data),
    });
    const payload =
      response.status === 204 ? null : await response.json().catch(() => null);
    if (!response.ok)
      throw Object.assign(
        new Error(
          payload?.error?.message ||
            (typeof payload?.error === "string"
              ? payload.error
              : "Request failed"),
        ),
        { payload },
      );
    return payload;
  }
  async function submitForm(event: FormEvent<HTMLFormElement>, path: string) {
    event.preventDefault();
    setMessage("");
    setBusy(true);
    const formElement = event.currentTarget;
    const data = Object.fromEntries(new FormData(formElement).entries());
    if (data.user_id === "") delete data.user_id;
    if (data.transport_order_id === "") delete data.transport_order_id;
    if (path === "/fleet/trips") {
      for (const field of [
        "customer_reference",
        "origin",
        "destination",
        "starts_at",
        "odometer_start",
      ])
        if (data[field] === "") delete data[field];
    }
    try {
      await send(path, "POST", data);
      formElement.reset();
      if (path === "/fleet/vehicles" || path === "/fleet/drivers")
        setAssetForm(null);
      try {
        await refresh();
        setMessage(
          path === "/fleet/trips"
            ? "Trip created and ready for dispatch."
            : "Saved successfully.",
        );
      } catch {
        setMessage(
          path === "/fleet/trips"
            ? "Trip created, but the page could not refresh. Refresh before continuing."
            : "Saved successfully, but the page could not refresh. Refresh before continuing.",
        );
      }
    } catch (error) {
      if (error && typeof error === "object" && "payload" in error)
        applyFieldErrors(formElement, error.payload);
      setMessage(
        error instanceof Error ? error.message : "Could not save this record.",
      );
    } finally {
      setBusy(false);
    }
  }
  async function updateRouteStop(
    trip: Trip,
    stopId: string,
    action: "arrive" | "complete",
  ) {
    setBusy(true);
    try {
      await send(
        `/fleet/trips/${trip.id}/stops/${stopId}/${action}`,
        "POST",
        {},
      );
      await refresh();
      setMessage(
        action === "arrive"
          ? "Stop arrival recorded."
          : "Route stop completed.",
      );
    } catch (error) {
      setMessage(
        error instanceof Error
          ? error.message
          : "Could not update the route stop.",
      );
    } finally {
      setBusy(false);
    }
  }
  async function downloadTripPod(trip: Trip) {
    try {
      const response = await apiFetch(`/fleet/trips/${trip.id}/pod`, {
        cache: "no-store",
      });
      if (!response.ok) throw new Error("Could not download the POD PDF.");
      const url = URL.createObjectURL(await response.blob());
      const download = document.createElement("a");
      download.href = url;
      download.download =
        "POD-" + trip.trip_number.replace(/[^a-zA-Z0-9_-]/g, "-") + ".pdf";
      download.click();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (error) {
      setMessage(
        error instanceof Error
          ? error.message
          : "Could not download the POD PDF.",
      );
    }
  }
  async function tripAction(
    trip: Trip,
    action: "start" | "load" | "submit" | "approve" | "reject",
  ) {
    const needsNote =
      action === "reject" || (action === "approve" && trip.delivery_exception);
    const note = needsNote
      ? await requestInput(
          action === "reject"
            ? "What changes are needed for this trip?"
            : "How was the delivery shortage or damage reviewed?",
        )
      : "";
    if (needsNote && !note?.trim()) return;
    const labels = {
      start: "Truck arrival recorded.",
      load: "Goods marked as loaded.",
      submit: "Trip sent for approval.",
      approve: "Trip approved.",
      reject: "Changes requested.",
    };
    try {
      const result = await send(`/fleet/trips/${trip.id}/${action}`, "POST", {
        note,
      });
      await refresh();
      const drafts = Array.isArray(result?.ar_drafts)
        ? result.ar_drafts.filter(
            (draft: { created?: boolean }) => draft.created,
          ).length
        : 0;
      const billingMessage = drafts
        ? `${drafts} invoice draft${drafts === 1 ? "" : "s"} prepared in Ready to Bill.`
        : result?.billing_warning;
      setMessage(
        [labels[action], billingMessage, result?.driver_earning_warning]
          .filter(Boolean)
          .join(" "),
      );
    } catch (error) {
      setMessage(
        error instanceof Error ? error.message : "Could not update this trip.",
      );
    }
  }
  async function addLine(
    event: FormEvent<HTMLFormElement>,
    trip: Trip,
    kind: "revenue" | "expenses",
  ) {
    event.preventDefault();
    setMessage("");
    setBusy(true);
    const formElement = event.currentTarget;
    const form = new FormData(formElement);
    const data: Record<string, FormDataEntryValue> = Object.fromEntries(
      form.entries(),
    );
    if (data.quantity_litres === "") delete data.quantity_litres;
    if (data.odometer_km === "") delete data.odometer_km;
    if (data.incurred_at === "") delete data.incurred_at;
    if (kind === "expenses") {
      const key =
        idempotencyKeys.current.get(formElement) || crypto.randomUUID();
      idempotencyKeys.current.set(formElement, key);
      data.idempotency_key = key;
      data.paid_by_driver =
        form.get("paid_by_driver") === "on" ? "true" : "false";
    }
    try {
      const receipt = form.get("receipt_file");
      delete data.receipt_file;
      if (kind === "expenses" && receipt instanceof File && receipt.size > 0) {
        const upload = new FormData();
        upload.set("file", receipt);
        const uploaded = await apiFetch("/fleet/documents", {
          method: "POST",
          body: upload,
        });
        const uploadedData = await uploaded.json().catch(() => null);
        if (!uploaded.ok)
          throw new Error(uploadedData?.error || "Receipt upload failed.");
        data.receipt_id = uploadedData.id;
      }
      await send(`/fleet/trips/${trip.id}/${kind}`, "POST", data);
      idempotencyKeys.current.delete(formElement);
      formElement.reset();
      await refresh();
      setMessage(
        "Trip amount saved. It will count in the approved totals after review.",
      );
    } catch (error) {
      setMessage(
        error instanceof Error
          ? error.message
          : "Could not save this trip amount.",
      );
    } finally {
      setBusy(false);
    }
  }
  async function correctFuelLine(
    event: FormEvent<HTMLFormElement>,
    trip: Trip,
    line: Line,
  ) {
    event.preventDefault();
    setBusy(true);
    const formElement = event.currentTarget;
    const data: Record<string, FormDataEntryValue> = Object.fromEntries(
      new FormData(formElement).entries(),
    );
    for (const field of [
      "quantity_litres",
      "odometer_km",
      "incurred_at",
      "budgeted_amount",
    ])
      if (data[field] === "") delete data[field];
    try {
      await send(`/fleet/trips/${trip.id}/expenses/${line.id}`, "PATCH", data);
      setCorrectingFuel(null);
      await refresh();
      setMessage(
        "Fuel entry corrected and returned to draft review. Its correction is recorded in the audit history.",
      );
    } catch (error) {
      setMessage(
        error instanceof Error
          ? error.message
          : "Could not correct this fuel entry.",
      );
    } finally {
      setBusy(false);
    }
  }
  async function createSalaryRecord(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setMessage("");
    setBusy(true);
    const formElement = event.currentTarget;
    const data = Object.fromEntries(new FormData(formElement).entries());
    data.period_start = `${data.period_start}-01`;
    try {
      await send("/fleet/driver-salaries", "POST", data);
      formElement.reset();
      await refresh();
      setMessage("Monthly salary recorded.");
    } catch (error) {
      setMessage(
        error instanceof Error
          ? error.message
          : "Could not record this salary.",
      );
    } finally {
      setBusy(false);
    }
  }
  async function paySalary(
    event: FormEvent<HTMLFormElement>,
    record: SalaryRecord,
  ) {
    event.preventDefault();
    setMessage("");
    setBusy(true);
    const formElement = event.currentTarget;
    const data = Object.fromEntries(new FormData(formElement).entries());
    const key = idempotencyKeys.current.get(formElement) || crypto.randomUUID();
    idempotencyKeys.current.set(formElement, key);
    data.idempotency_key = key;
    try {
      await send(`/fleet/driver-salaries/${record.id}/payments`, "POST", data);
      idempotencyKeys.current.delete(formElement);
      formElement.reset();
      await refresh();
      setMessage("Salary payment recorded.");
    } catch (error) {
      setMessage(
        error instanceof Error
          ? error.message
          : "Could not record this payment.",
      );
    } finally {
      setBusy(false);
    }
  }
  async function loadTripReport(activeFilters: TripFilters) {
    setReportError("");
    const params = new URLSearchParams(
      Object.entries(activeFilters).filter(([, value]) => value),
    );
    try {
      const response = await apiFetch(
        `/fleet/trips/report${params.size ? `?${params}` : ""}`,
      );
      const payload = await response.json().catch(() => null);
      if (!response.ok)
        throw new Error(
          payload?.detail ||
            payload?.error ||
            "Could not load the trip report.",
        );
      setTripReport(payload);
    } catch (error) {
      setReportError(
        error instanceof Error
          ? error.message
          : "Could not load the trip report.",
      );
    }
  }
  function updateTripFilter(field: keyof TripFilters, value: string) {
    setFilterInputs((current) => ({ ...current, [field]: value }));
  }
  function applyTripFilters(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFilters(filterInputs);
    void loadTripReport(filterInputs);
  }
  function clearTripFilters() {
    setFilterInputs(emptyTripFilters);
    setFilters(emptyTripFilters);
    void loadTripReport(emptyTripFilters);
  }
  function reportTable(title: string, groups: ReportGroup[]) {
    return (
      <UiBox className="overflow-hidden rounded-lg border border-line">
        <UiH3 className="border-b border-line bg-slate-50 px-3 py-2 text-sm font-semibold">
          {title}
        </UiH3>
        {groups.length === 0 ? (
          <EmptyState
            description={t("No approved trip data for this selection.")}
            onAction={() => void refresh()}
            actionLabel={t("Refresh data")}
          />
        ) : (
          <UiBox className="overflow-x-auto">
            <UiTable className="w-full min-w-[520px] text-left text-xs">
              <UiTableHead className="text-slate-500">
                <UiTableRow>
                  <UiTh className="px-3 py-2">
                    {title === "By month" ? t("Month") : t("Name")}
                  </UiTh>
                  <UiTh className="px-3 py-2">{t("Trips")}</UiTh>
                  <UiTh className="px-3 py-2">{t("Income")}</UiTh>
                  <UiTh className="px-3 py-2">{t("Costs")}</UiTh>
                  <UiTh className="px-3 py-2">{t("Margin")}</UiTh>
                </UiTableRow>
              </UiTableHead>
              <UiTableBody>
                {groups.map((group) => (
                  <UiTableRow className="border-t border-line" key={group.id}>
                    <UiTd className="px-3 py-2 font-medium">{group.name}</UiTd>
                    <UiTd className="px-3 py-2">{group.trips}</UiTd>
                    <UiTd className="px-3 py-2">₹{group.income}</UiTd>
                    <UiTd className="px-3 py-2">₹{group.costs}</UiTd>
                    <UiTd className="px-3 py-2">₹{group.margin}</UiTd>
                  </UiTableRow>
                ))}
              </UiTableBody>
            </UiTable>
          </UiBox>
        )}
      </UiBox>
    );
  }
  const pageMeta: Record<
    string,
    { eyebrow: string; title: string; description: string }
  > = {
    overview: {
      eyebrow: "Operations",
      title: "Fleet control center",
      description:
        "A live view of vehicles, trips, and the work that needs attention.",
    },
    "trip-reports": {
      eyebrow: "Insights",
      title: "Trip profitability",
      description:
        "Compare approved trip revenue, costs, and margin over time.",
    },
    "driver-salaries": {
      eyebrow: "Finance",
      title: "Driver settlements",
      description:
        "Review driver earnings, approved payments, and outstanding balances.",
    },
  };
  const currentPage = pageMeta[focusSection] || pageMeta.overview;
  const tripRegisterRows = trips.filter((trip) => {
    const search = tripSearch.trim().toLowerCase();
    const matchesSearch =
      !search ||
      [
        trip.trip_number,
        trip.vehicle.registration_number,
        trip.driver.name,
        trip.origin,
        trip.destination,
        trip.transport_order?.order_number,
        trip.transport_order?.customer_name,
      ].some((value) => value?.toLowerCase().includes(search));
    const matchesStatus =
      !tripStatusFilter ||
      (tripStatusFilter === "NEEDS_ACTION"
        ? ["COMPLETED", "REJECTED"].includes(trip.status)
        : trip.status === tripStatusFilter);
    return matchesSearch && matchesStatus;
  });
  const tripPage = useListPagination(
    tripRegisterRows,
    `${JSON.stringify(filters)}:${focusSection}:${tripSearch}:${tripStatusFilter}`,
  );
  const etaEvaluations = trips.filter(
    (trip) =>
      trip.eta_error_minutes !== null && trip.eta_error_minutes !== undefined,
  );
  const averageEtaError = etaEvaluations.length
    ? etaEvaluations.reduce(
        (total, trip) => total + Math.abs(trip.eta_error_minutes || 0),
        0,
      ) / etaEvaluations.length
    : null;
  const salaryPage = useListPagination(salaryRecords);
  if (focusSection === "fleet-setup") {
    return (
      <FleetAssetsWorkspace
        key={pathname}
        initialView={pathname === "/fleet/drivers" ? "drivers" : "vehicles"}
        vehicles={vehicles}
        drivers={drivers}
        members={members}
        loading={initialLoading}
        saving={busy}
        message={message}
        form={assetForm}
        onForm={(form) => {
          if (form) setMessage("");
          setAssetForm(form);
        }}
        onSubmit={(event, view) => void submitForm(event, `/fleet/${view}`)}
        onRefresh={async () => {
          try {
            await refresh();
            setMessage("");
          } catch {
            setMessage("Could not refresh the fleet directory. Try again.");
          }
        }}
      />
    );
  }
  if (focusSection === "trip-create") {
    return (
      <CreateTripWorkspace
        vehicles={vehicles}
        drivers={drivers}
        orders={orders}
        loading={initialLoading}
        saving={busy}
        message={message}
        onSubmit={(event) => void submitForm(event, "/fleet/trips")}
        onRefresh={async () => {
          await refresh();
          setMessage("");
        }}
      />
    );
  }
  if (focusSection === "trips") {
    const registerRows = tripRegisterRows.map((trip, index) => ({
      id: trip.id,
      number: index + 1,
      trip: trip.trip_number,
      truck: trip.vehicle.registration_number,
      driver: trip.driver.name,
      pickup: trip.origin,
      delivery: trip.destination,
      status: tripStatusLabel[trip.status] || trip.status,
      approved_earnings_INR: Number(trip.revenue_total),
      approved_costs_INR: Number(trip.expense_total),
      approved_balance_INR: trip.margin === null ? null : Number(trip.margin),
    }));
    return (
      <TripRegisterWorkspace
        statuses={trips.map((trip) => trip.status)}
        rows={registerRows}
        query={tripSearch}
        status={tripStatusFilter}
        filtered={Boolean(
          tripSearch.trim() ||
          tripStatusFilter ||
          Object.values(filters).some(Boolean),
        )}
        loading={initialLoading}
        busy={busy}
        message={message}
        etaDifference={averageEtaError}
        etaSamples={etaEvaluations.length}
        onQuery={setTripSearch}
        onStatus={setTripStatusFilter}
        onClear={() => {
          setTripSearch("");
          setTripStatusFilter("");
          setFilters(emptyTripFilters);
          setFilterInputs(emptyTripFilters);
        }}
        onRefresh={async () => {
          await refresh();
          setMessage("");
        }}
        onOpen={(id) => {
          const index = tripRegisterRows.findIndex((trip) => trip.id === id);
          if (index >= 0) tripPage.reveal(index);
        }}
      >
        {tripPage.rows.map((trip) => (
          <TripRegisterCard
            key={trip.id}
            trip={trip}
            nextStep={
              trip.status === "APPROVED" ? undefined : tripNextStep(trip)
            }
            actions={
              <>
                {trip.status === "DRAFT" && (
                  <UiButton
                    onClick={() => void tripAction(trip, "start")}
                    className="rounded-lg bg-forest px-3 py-2 text-xs font-semibold text-white"
                  >
                    {t("Truck arrived at pickup")}
                  </UiButton>
                )}
                {trip.status === "IN_PROGRESS" &&
                  (() => {
                    const stop = nextRouteStop(trip);
                    if (stop)
                      return (
                        <UiBox className="flex w-full flex-wrap items-center justify-between gap-2 rounded-lg border border-line bg-[#FAF9F5] p-3">
                          <UiText>
                            {t("Stop ")}
                            {stop.sequence} ·{" "}
                            {stop.kind === "PICKUP"
                              ? t("Pickup")
                              : t("Delivery")}{" "}
                            · {stop.address}
                          </UiText>
                          <UiButton
                            type="button"
                            disabled={busy}
                            onClick={() =>
                              void updateRouteStop(
                                trip,
                                stop.id,
                                stop.status === "ARRIVED"
                                  ? "complete"
                                  : "arrive",
                              )
                            }
                            className="rounded-lg bg-forest px-3 py-2 text-xs font-semibold text-white"
                          >
                            {stop.status === "ARRIVED"
                              ? t("Complete stop")
                              : t("Mark arrival at stop")}
                          </UiButton>
                        </UiBox>
                      );
                    return !trip.loaded_at && !trip.stops?.length ? (
                      <UiButton
                        onClick={() => void tripAction(trip, "load")}
                        className="rounded-lg bg-forest px-3 py-2 text-xs font-semibold text-white"
                      >
                        {t("Confirm goods loaded")}
                      </UiButton>
                    ) : (
                      <UiButton
                        onClick={() => setPodTripId(trip.id)}
                        className="rounded-lg bg-forest px-3 py-2 text-xs font-semibold text-white"
                      >
                        {t("Finish delivery & capture POD")}
                      </UiButton>
                    );
                  })()}
                {["COMPLETED", "REJECTED"].includes(trip.status) && (
                  <UiButton
                    onClick={() => void tripAction(trip, "submit")}
                    className="rounded-lg bg-forest px-3 py-2 text-xs font-semibold text-white"
                  >
                    {t("Send trip for approval")}
                  </UiButton>
                )}
                {trip.status === "SUBMITTED" && (
                  <>
                    <UiButton
                      onClick={() => void tripAction(trip, "approve")}
                      className="rounded-lg bg-forest px-3 py-2 text-xs font-semibold text-white"
                    >
                      {t("Approve trip")}
                    </UiButton>
                    <UiButton
                      onClick={() => void tripAction(trip, "reject")}
                      className="rounded-lg border border-rose-200 px-3 py-2 text-xs font-semibold text-rose-700"
                    >
                      {t("Ask for changes")}
                    </UiButton>
                  </>
                )}
                {["DRAFT", "IN_PROGRESS"].includes(trip.status) &&
                  trip.transport_order &&
                  canShowNavigation(
                    "/fleet/ar-automation",
                    workspaceAccess,
                  ) && (
                    <Link
                      href={`/fleet/ar-automation?trip=${trip.id}&order=${trip.transport_order.id}#trip-services`}
                      className="rounded-lg border border-line px-3 py-2 text-xs font-semibold"
                    >
                      {t("Record billable services")}
                    </Link>
                  )}
                {trip.delivery_at &&
                  canShowNavigation(
                    "/fleet/ready-to-bill",
                    workspaceAccess,
                  ) && (
                    <Link
                      href={`/fleet/ready-to-bill?billing_search=${encodeURIComponent(trip.trip_number)}`}
                      className="rounded-lg border border-line px-3 py-2 text-xs font-semibold"
                    >
                      {t("Check billing")}
                    </Link>
                  )}
                {trip.pod_available && (
                  <UiButton
                    type="button"
                    onClick={() => void downloadTripPod(trip)}
                    className="rounded-lg border border-line px-3 py-2 text-xs font-semibold"
                  >
                    {t("Download POD PDF")}
                  </UiButton>
                )}
                {podTripId === trip.id && (
                  <TripPodDialog
                    tripId={trip.id}
                    tripNumber={trip.trip_number}
                    onClose={() => setPodTripId(null)}
                    onSaved={(message) => {
                      setPodTripId(null);
                      setMessage(message);
                      void refresh().catch(() =>
                        setMessage(
                          message +
                            " Refresh the Trip Register to see the PDF.",
                        ),
                      );
                    }}
                  />
                )}
              </>
            }
          >
            {(["DRAFT", "IN_PROGRESS", "COMPLETED", "REJECTED"].includes(
              trip.status,
            ) ||
              trip.revenue_lines.length > 0 ||
              trip.expense_lines.length > 0) && (
              <UiBox className="grid gap-2 border-t border-line px-3 py-3 sm:px-4">
                {(trip.status === "DRAFT" ||
                  trip.status === "IN_PROGRESS" ||
                  trip.status === "COMPLETED" ||
                  trip.status === "REJECTED") && (
                  <details className="rounded-lg border border-line bg-[#FAF9F5] p-3">
                    <summary className="cursor-pointer py-2 text-sm font-semibold text-slate-700">
                      {t("Add trip earnings or costs")}
                    </summary>
                    <UiText className="mb-3 text-xs text-slate-500">
                      {t(
                        "These amounts will be checked before they count in the trip total.",
                      )}
                    </UiText>
                    <UiBox className="grid gap-3 lg:grid-cols-2">
                      <UiForm
                        className="flex flex-wrap gap-2"
                        onSubmit={(e) => void addLine(e, trip, "revenue")}
                      >
                        <UiText className="w-full text-xs text-slate-500">
                          {t("Money earned for this trip.")}
                        </UiText>
                        <UiInput
                          className={`${inputClass} min-w-24 flex-1`}
                          name="description"
                          placeholder={t(
                            "Earnings reason (e.g. delivery charge)",
                          )}
                          required
                        />
                        <UiInput
                          className="w-28 rounded-lg border border-line px-3 py-2 text-sm"
                          name="amount"
                          type="number"
                          min="0.01"
                          step="0.01"
                          placeholder={t("₹ amount")}
                          required
                        />
                        <UiButton
                          disabled={busy}
                          className="rounded-lg border border-line px-3 py-2 text-xs font-semibold disabled:opacity-50"
                        >
                          {t("Add earnings")}
                        </UiButton>
                      </UiForm>
                      <UiForm
                        className="grid gap-2 sm:grid-cols-2 xl:grid-cols-4"
                        onSubmit={(e) => void addLine(e, trip, "expenses")}
                      >
                        <UiText className="text-xs text-slate-500 sm:col-span-2 xl:col-span-4">
                          {t(
                            "Money paid for this trip. Add the amount and what it was for.",
                          )}
                        </UiText>
                        <UiInput
                          className={inputClass}
                          name="description"
                          placeholder={t("What was paid for? (e.g. diesel)")}
                          required
                        />
                        <UiInput
                          className={inputClass}
                          name="amount"
                          type="number"
                          min="0.01"
                          step="0.01"
                          placeholder={t("Amount ₹")}
                          required
                        />
                        <UiSelect
                          className={inputClass}
                          name="category"
                          aria-label="Cost category"
                        >
                          <option value="FUEL">{t("Fuel")}</option>
                          <option value="TOLL">{t("Toll")}</option>
                          <option value="LOADING">{t("Loading")}</option>
                          <option value="REPAIR">{t("Repair")}</option>
                          <option value="OTHER">{t("Other")}</option>
                        </UiSelect>
                        <details className="rounded-lg border border-line p-2 sm:col-span-2">
                          <summary className="cursor-pointer text-xs font-semibold text-slate-600">
                            {t("Optional details: budget, fuel, receipt")}
                          </summary>
                          <UiBox className="mt-3 grid gap-2 sm:grid-cols-2 xl:grid-cols-3">
                            <UiInput
                              className={inputClass}
                              name="budgeted_amount"
                              type="number"
                              min="0"
                              step="0.01"
                              placeholder={t("₹ budget (optional)")}
                              aria-label={t("Planned cost budget")}
                            />
                            <UiInput
                              className={inputClass}
                              name="quantity_litres"
                              type="number"
                              min="0.01"
                              step="0.01"
                              placeholder={t("Fuel litres")}
                              aria-label={t(
                                "Fuel litres for efficiency monitoring",
                              )}
                            />
                            <UiSelect
                              className={inputClass}
                              name="fuel_fill_type"
                              aria-label="Fuel fill type"
                            >
                              <option value="UNKNOWN">
                                {t("Fill type not recorded")}
                              </option>
                              <option value="FULL">{t("Full tank")}</option>
                              <option value="PARTIAL">
                                {t("Partial fill")}
                              </option>
                            </UiSelect>
                            <UiInput
                              className={inputClass}
                              name="odometer_km"
                              type="number"
                              min="0"
                              step="0.1"
                              placeholder={t("Fill odometer (km)")}
                              aria-label={t("Odometer at fuel fill")}
                            />
                            <UiInput
                              className={inputClass}
                              name="incurred_at"
                              type="date"
                              aria-label={t("Fuel fill date")}
                            />
                            <UiInput
                              className={inputClass}
                              name="payment_reference"
                              placeholder={t("Receipt / transaction ref")}
                              aria-label={t("Fuel transaction reference")}
                            />
                            <UiLabel className="flex items-center text-xs text-slate-500">
                              {t("Receipt")}
                              <UiInput
                                className="ml-2 w-32 text-xs"
                                name="receipt_file"
                                type="file"
                                accept="application/pdf,image/jpeg,image/png,image/heic"
                                aria-label={t("Attach cost receipt")}
                              />
                            </UiLabel>
                          </UiBox>
                        </details>
                        <UiButton
                          disabled={busy}
                          className="rounded-lg border border-line px-3 py-2 text-xs font-semibold disabled:opacity-50"
                        >
                          {t("Add cost")}
                        </UiButton>
                      </UiForm>
                    </UiBox>
                  </details>
                )}
                {(trip.revenue_lines.length > 0 ||
                  trip.expense_lines.length > 0) && (
                  <>
                    <UiButton
                      type="button"
                      onClick={() => setMoneyTripId(trip.id)}
                      className="rounded-lg border border-line px-3 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50"
                    >
                      {t("View trip money (")}
                      {trip.revenue_lines.length + trip.expense_lines.length})
                    </UiButton>
                    <Dialog
                      open={moneyTripId === trip.id}
                      onClose={() => setMoneyTripId(null)}
                      fullWidth
                      maxWidth="md"
                      aria-labelledby={`trip-money-title-${trip.id}`}
                    >
                      <DialogTitle
                        sx={{ bgcolor: "#F0F6ED" }}
                        id={`trip-money-title-${trip.id}`}
                      >
                        {t("Trip money details")}
                        <UiText className="mt-1 text-sm font-normal text-slate-500">
                          {trip.trip_number}
                        </UiText>
                      </DialogTitle>
                      <DialogContent dividers>
                        <UiBox
                          className={`grid gap-4 border-t border-line bg-slate-50/50 p-4 ${trip.revenue_lines.length > 0 && trip.expense_lines.length > 0 ? "md:grid-cols-2" : ""}`}
                        >
                          {trip.revenue_lines.length > 0 && (
                            <UiBox className="rounded-lg border border-line bg-white p-4">
                              <UiText className="mb-3 text-xs font-semibold uppercase tracking-wide text-slate-500">
                                {t("Money earned")}
                              </UiText>
                              <UiBox className="space-y-2">
                                {trip.revenue_lines.map((line) => (
                                  <UiBox
                                    key={line.id}
                                    className="flex items-center justify-between gap-3 rounded-lg bg-slate-50 px-3 py-2.5"
                                  >
                                    <UiBox>
                                      <UiText className="text-sm font-medium text-slate-800">
                                        {line.description}
                                      </UiText>
                                      <UiText className="mt-1 text-xs text-slate-500">
                                        {lineStatusLabel[line.status] ||
                                          line.status.toLowerCase()}
                                      </UiText>
                                    </UiBox>
                                    <UiStrong className="shrink-0 text-sm text-slate-900">
                                      ₹{line.amount}
                                    </UiStrong>
                                  </UiBox>
                                ))}
                              </UiBox>
                            </UiBox>
                          )}
                          {trip.expense_lines.length > 0 && (
                            <UiBox className="rounded-lg border border-line bg-white p-4">
                              <UiText className="mb-3 text-xs font-semibold uppercase tracking-wide text-slate-500">
                                {t("Money spent")}
                              </UiText>
                              <UiBox className="space-y-3">
                                {trip.expense_lines.map((line) => (
                                  <UiBox
                                    key={line.id}
                                    className="rounded-lg border border-line p-3"
                                  >
                                    <UiBox className="flex flex-wrap items-start justify-between gap-2">
                                      <UiBox className="min-w-0">
                                        <UiSpan className="text-[10px] font-bold uppercase tracking-wide text-slate-500">
                                          {line.category}
                                        </UiSpan>
                                        <UiText className="mt-1 break-words text-sm font-semibold text-slate-900">
                                          {line.description}
                                        </UiText>
                                      </UiBox>
                                      <UiStrong className="shrink-0 text-base text-slate-900">
                                        ₹{line.amount}
                                      </UiStrong>
                                    </UiBox>
                                    <UiBox className="mt-3 flex flex-wrap items-center gap-2">
                                      <UiSpan
                                        className={`rounded-full px-2 py-1 text-[11px] font-medium ${lineStatusLabel[line.status] === "Approved" ? "bg-emerald-50 text-emerald-700" : lineStatusLabel[line.status] === "Needs changes" ? "bg-rose-50 text-rose-700" : "bg-amber-50 text-amber-800"}`}
                                      >
                                        {lineStatusLabel[line.status] ||
                                          line.status.toLowerCase()}
                                      </UiSpan>
                                      <UiSpan
                                        className={`rounded-full px-2 py-1 text-[11px] font-medium ${line.receipt_name ? "bg-slate-100 text-slate-600" : "bg-amber-50 text-amber-800"}`}
                                      >
                                        {line.receipt_name
                                          ? t("Receipt added")
                                          : t("Receipt needed")}
                                      </UiSpan>
                                      {line.budgeted_amount !== null &&
                                        line.budgeted_amount !== undefined && (
                                          <UiSpan
                                            className={`rounded-full px-2 py-1 text-[11px] font-medium ${Number(line.amount) > Number(line.budgeted_amount) ? "bg-rose-50 text-rose-700" : "bg-slate-100 text-slate-600"}`}
                                          >
                                            {Number(line.amount) >
                                            Number(line.budgeted_amount)
                                              ? t("Over budget ₹{value1}", {
                                                  value1: String(
                                                    (
                                                      Number(line.amount) -
                                                      Number(
                                                        line.budgeted_amount,
                                                      )
                                                    ).toFixed(2),
                                                  ),
                                                })
                                              : t("Budget ₹{value1}", {
                                                  value1: String(
                                                    line.budgeted_amount,
                                                  ),
                                                })}
                                          </UiSpan>
                                        )}
                                    </UiBox>
                                    {line.category === "FUEL" && (
                                      <UiBox className="mt-3 grid grid-cols-2 gap-2 rounded-md bg-slate-50 p-2.5 text-xs sm:grid-cols-3">
                                        <UiText>
                                          <span className="block text-slate-500">
                                            {t("Fuel")}
                                          </span>
                                          <UiStrong>
                                            {line.quantity_litres || "—"}
                                            {t(" L · ")}
                                            {line.fuel_fill_type
                                              ? line.fuel_fill_type.toLowerCase()
                                              : t("type not set")}
                                          </UiStrong>
                                        </UiText>
                                        <UiText>
                                          <span className="block text-slate-500">
                                            {t("Truck reading")}
                                          </span>
                                          <UiStrong>
                                            {line.odometer_km || "—"}
                                            {t(" km")}
                                          </UiStrong>
                                        </UiText>
                                        {line.payment_reference && (
                                          <UiText className="col-span-2 sm:col-span-1">
                                            <span className="block text-slate-500">
                                              {t("Receipt reference")}
                                            </span>
                                            <UiStrong className="break-all">
                                              {line.payment_reference}
                                            </UiStrong>
                                          </UiText>
                                        )}
                                      </UiBox>
                                    )}
                                    {line.category === "FUEL" && (
                                      <UiButton
                                        type="button"
                                        onClick={() =>
                                          setCorrectingFuel(
                                            correctingFuel === line.id
                                              ? null
                                              : line.id,
                                          )
                                        }
                                        className="mt-3 rounded-lg border border-line px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                                      >
                                        {correctingFuel === line.id
                                          ? t("Close fuel update")
                                          : t("Update fuel details")}
                                      </UiButton>
                                    )}
                                    {correctingFuel === line.id && (
                                      <UiForm
                                        className="mt-3 grid gap-2 sm:grid-cols-2"
                                        onSubmit={(event) =>
                                          void correctFuelLine(
                                            event,
                                            trip,
                                            line,
                                          )
                                        }
                                      >
                                        <UiInput
                                          className={inputClass}
                                          name="description"
                                          defaultValue={line.description}
                                          aria-label={t("Fuel description")}
                                          required
                                        />
                                        <UiInput
                                          className={inputClass}
                                          name="amount"
                                          type="number"
                                          min="0.01"
                                          step="0.01"
                                          defaultValue={line.amount}
                                          aria-label={t("Fuel cost")}
                                          required
                                        />
                                        <UiInput
                                          className={inputClass}
                                          name="quantity_litres"
                                          type="number"
                                          min="0.01"
                                          step="0.01"
                                          defaultValue={
                                            line.quantity_litres || ""
                                          }
                                          aria-label={t("Fuel litres")}
                                          placeholder={t("Litres")}
                                        />
                                        <UiSelect
                                          className={inputClass}
                                          name="fuel_fill_type"
                                          defaultValue={
                                            line.fuel_fill_type || "UNKNOWN"
                                          }
                                          aria-label="Fuel fill type"
                                        >
                                          <option value="UNKNOWN">
                                            {t("Type unknown")}
                                          </option>
                                          <option value="FULL">
                                            {t("Full tank")}
                                          </option>
                                          <option value="PARTIAL">
                                            {t("Partial fill")}
                                          </option>
                                        </UiSelect>
                                        <UiInput
                                          className={inputClass}
                                          name="odometer_km"
                                          type="number"
                                          min="0"
                                          step="0.1"
                                          defaultValue={line.odometer_km || ""}
                                          aria-label={t("Odometer at fill")}
                                          placeholder={t("Fill odometer (km)")}
                                        />
                                        <UiInput
                                          className={inputClass}
                                          name="incurred_at"
                                          type="date"
                                          defaultValue={line.incurred_at || ""}
                                          aria-label={t("Fill date")}
                                        />
                                        <UiInput
                                          className={inputClass}
                                          name="payment_reference"
                                          defaultValue={
                                            line.payment_reference || ""
                                          }
                                          aria-label={t(
                                            "Receipt / transaction reference",
                                          )}
                                          placeholder={t(
                                            "Receipt / transaction ref",
                                          )}
                                        />
                                        <UiInput
                                          className="sm:col-span-2"
                                          name="reason"
                                          minLength={8}
                                          maxLength={500}
                                          placeholder={t(
                                            "Why are you changing this?",
                                          )}
                                          required
                                        />
                                        <UiButton
                                          disabled={busy}
                                          className="rounded-lg bg-slate-900 px-3 py-2 text-xs font-semibold text-white sm:col-span-2"
                                        >
                                          {busy
                                            ? t("Saving…")
                                            : t("Save fuel update")}
                                        </UiButton>
                                      </UiForm>
                                    )}
                                  </UiBox>
                                ))}
                              </UiBox>
                            </UiBox>
                          )}
                        </UiBox>
                      </DialogContent>
                      <DialogActions>
                        <UiButton
                          onClick={() => setMoneyTripId(null)}
                          className="mr-2 rounded-lg border border-line px-4 py-2 text-sm"
                        >
                          {t("Close")}
                        </UiButton>
                      </DialogActions>
                    </Dialog>
                  </>
                )}
              </UiBox>
            )}
          </TripRegisterCard>
        ))}
        {tripPage.controls}
      </TripRegisterWorkspace>
    );
  }
  if (initialLoading)
    return (
      <PageSkeleton variant="cards" label={t("Loading fleet operations")} />
    );
  if (focusSection === "overview") {
    return (
      <FleetControlCenter
        dashboard={dashboard}
        access={navigationAccess}
        alerts={alerts}
        alertLabels={alertTypeLabel}
        alertsError={alertsError}
        message={message}
        trackingAccess={trackingAccess}
        trackingMessage={trackingMessage}
        trackingTrips={trackingTrips}
        selectedTripId={selectedTrackingTrip}
        onSelectTrip={setSelectedTrackingTrip}
        onRefresh={refresh}
        refreshing={busy}
      />
    );
  }
  return (
    <UiMain className="w-full min-w-0 px-4 py-7 sm:px-6 lg:px-8">
      <UiBox className="mb-6 flex flex-wrap items-end justify-between gap-4">
        <UiBox>
          <UiText className="text-[10px] font-bold uppercase tracking-[.18em] text-slate-500">
            {currentPage.eyebrow}
          </UiText>
          <UiH1 className="mt-1 text-3xl font-semibold tracking-tight text-ink">
            {t(currentPage.title)}
          </UiH1>
          <UiText className="mt-1 max-w-2xl text-sm text-slate-500">
            {t(currentPage.description)}
          </UiText>
        </UiBox>
        <UiBox className="flex flex-wrap items-center gap-2">
          {/* Branch Selector */}
          {branches.length > 1 && (
            <UiSelect
              aria-label={t("Filter by branch")}
              value={selectedBranchId || ""}
              onChange={(event) => selectBranch(event.target.value)}
              className="min-w-[180px] rounded-lg border border-line px-3 py-2 text-sm"
            >
              <option value="">{t("All branches")}</option>
              {branches
                .filter((b) => b.active)
                .map((branch) => (
                  <option key={branch.id} value={branch.id}>
                    {branch.name} ({branch.code})
                    {branch.is_default && " (Default)"}
                  </option>
                ))}
            </UiSelect>
          )}

          <UiButton
            type="button"
            onClick={() => void refresh()}
            disabled={busy}
            className="inline-flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-3.5 py-2.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            <RefreshCw size={14} />
            {busy ? t("Refreshing") : t("Refresh data")}
          </UiButton>
        </UiBox>
      </UiBox>
      {message && (
        <UiBox
          role="status"
          className="mb-5 rounded-lg border border-line bg-white px-4 py-3 text-sm text-slate-700"
        >
          <ProviderMessage message={message} />
        </UiBox>
      )}

      {false && (
        <>
          <UiSection id="driver-salaries" className="mb-7">
            <UiBox className="mb-3">
              <UiH2 className="text-lg font-semibold">
                {t("Driver salary and payments")}
              </UiH2>
              <UiText className="mt-1 text-sm text-slate-500">
                {t(
                  "Record the salary owed for a month, then add one or more payments. The remaining balance updates automatically.",
                )}
              </UiText>
            </UiBox>
            <UiForm
              className={`${cardClass} mb-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-[1fr_1fr_1fr_2fr_auto] lg:items-end`}
              onSubmit={createSalaryRecord}
            >
              <UiLabel className="text-xs text-slate-500">
                {t("Driver")}
                <UiSelect
                  className={inputClass}
                  name="driver_id"
                  required
                  defaultValue=""
                >
                  <option value="" disabled>
                    {t("Select driver")}
                  </option>
                  {drivers
                    .filter((d) => d.status === "ACTIVE")
                    .map((d) => (
                      <option key={d.id} value={d.id}>
                        {d.name}
                      </option>
                    ))}
                </UiSelect>
              </UiLabel>
              <UiLabel className="text-xs text-slate-500">
                {t("Salary month")}
                <UiInput
                  className={inputClass}
                  name="period_start"
                  type="month"
                  required
                />
              </UiLabel>
              <UiLabel className="text-xs text-slate-500">
                {t("Salary owed")}
                <UiInput
                  className={inputClass}
                  name="salary_amount"
                  type="number"
                  min="0.01"
                  step="0.01"
                  placeholder={t("₹ amount")}
                  required
                />
              </UiLabel>
              <UiLabel className="text-xs text-slate-500">
                {t("Note ")}
                <UiSpan className="text-slate-400">{t("(optional)")}</UiSpan>
                <UiInput
                  className={inputClass}
                  name="notes"
                  placeholder={t("Monthly salary, trip allowance, etc.")}
                />
              </UiLabel>
              <UiButton
                disabled={busy || !drivers.some((d) => d.status === "ACTIVE")}
                className="rounded-lg bg-forest px-4 py-2 text-sm font-semibold text-white disabled:opacity-50"
              >
                {t("Record salary")}
              </UiButton>
            </UiForm>
            <UiBox className="space-y-3">
              {salaryPage.rows.map((record) => (
                <UiArticle key={record.id} className={cardClass}>
                  <UiBox className="flex flex-wrap items-start justify-between gap-3">
                    <UiBox>
                      <UiH3 className="font-semibold">
                        {record.driver.name} ·{" "}
                        {new Date(
                          `${record.period_start}T00:00:00`,
                        ).toLocaleDateString(undefined, {
                          month: "long",
                          year: "numeric",
                        })}
                      </UiH3>
                      <UiText className="mt-1 text-sm text-slate-500">
                        {t("Salary ₹")}
                        {record.salary_amount}
                        {t(" · Paid ₹")}
                        {record.paid_amount} ·{" "}
                        <UiSpan className="font-semibold text-ink">
                          {t("Remaining ₹")}
                          {record.remaining_amount}
                        </UiSpan>
                      </UiText>
                      {record.notes && (
                        <UiText className="mt-1 text-xs text-slate-500">
                          {record.notes}
                        </UiText>
                      )}
                    </UiBox>
                    {Number(record.remaining_amount) > 0 && (
                      <UiForm
                        className="flex flex-wrap gap-2"
                        onSubmit={(e) => void paySalary(e, record)}
                      >
                        <UiInput
                          className="w-28 rounded-lg border border-line px-3 py-2 text-sm"
                          name="amount"
                          type="number"
                          min="0.01"
                          max={record.remaining_amount}
                          step="0.01"
                          placeholder={t("₹ payment")}
                          required
                        />
                        <UiInput
                          className="w-36 rounded-lg border border-line px-3 py-2 text-sm"
                          name="payment_date"
                          type="date"
                          required
                          defaultValue={localToday()}
                          aria-label={t("Payment date")}
                        />
                        <UiInput
                          className="w-40 rounded-lg border border-line px-3 py-2 text-sm"
                          name="payment_reference"
                          placeholder={t("Reference (optional)")}
                        />
                        <UiButton
                          disabled={busy}
                          className="rounded-lg border border-line px-3 py-2 text-xs font-semibold disabled:opacity-50"
                        >
                          {t("Record payment")}
                        </UiButton>
                      </UiForm>
                    )}
                  </UiBox>
                  {record.payments.length > 0 && (
                    <UiBox className="mt-3 border-t border-line pt-3 text-xs text-slate-500">
                      {record.payments.map((payment) => (
                        <UiText
                          key={payment.id}
                          className="mt-1 flex justify-between gap-3"
                        >
                          <UiSpan>
                            {t("Payment · ")}
                            {payment.payment_date}
                            {payment.payment_reference
                              ? ` · ${payment.payment_reference}`
                              : ""}
                          </UiSpan>
                          <UiSpan>₹{payment.amount}</UiSpan>
                        </UiText>
                      ))}
                    </UiBox>
                  )}
                </UiArticle>
              ))}
              {salaryRecords.length === 0 && (
                <EmptyState
                  description={t(
                    "No salary records yet. Add a driver’s monthly salary above to start tracking payments.",
                  )}
                  onAction={() => void refresh()}
                  actionLabel={t("Refresh data")}
                />
              )}
            </UiBox>
            {salaryPage.controls}
          </UiSection>
        </>
      )}

      {(!focusSection || focusSection === "trip-reports") && (
        <>
          <UiSection id="trip-reports" className="mb-7">
            <UiBox className="mb-3">
              <UiH2 className="text-lg font-semibold">{t("Trip reports")}</UiH2>
              <UiText className="mt-1 text-sm text-slate-500">
                {t(
                  "Income, costs, and margin from approved actual amounts only.",
                )}
              </UiText>
            </UiBox>
            <UiForm
              className={`${cardClass} mb-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4`}
              onSubmit={applyTripFilters}
            >
              <UiLabel className="text-xs text-slate-500">
                {t("From date")}
                <UiInput
                  className={inputClass}
                  type="date"
                  value={filterInputs.date_from}
                  onChange={(e) =>
                    updateTripFilter("date_from", e.target.value)
                  }
                />
              </UiLabel>
              <UiLabel className="text-xs text-slate-500">
                {t("To date")}
                <UiInput
                  className={inputClass}
                  type="date"
                  value={filterInputs.date_to}
                  onChange={(e) => updateTripFilter("date_to", e.target.value)}
                />
              </UiLabel>
              <UiLabel className="text-xs text-slate-500">
                {t("Truck")}
                <UiSelect
                  aria-label="Filter truck"
                  className={inputClass}
                  value={filterInputs.vehicle_id}
                  onChange={(e) =>
                    updateTripFilter("vehicle_id", e.target.value)
                  }
                >
                  <option value="">{t("All trucks")}</option>
                  {vehicles.map((vehicle) => (
                    <option key={vehicle.id} value={vehicle.id}>
                      {vehicle.registration_number}
                    </option>
                  ))}
                </UiSelect>
              </UiLabel>
              <UiLabel className="text-xs text-slate-500">
                {t("Driver")}
                <UiSelect
                  aria-label="Filter driver"
                  className={inputClass}
                  value={filterInputs.driver_id}
                  onChange={(e) =>
                    updateTripFilter("driver_id", e.target.value)
                  }
                >
                  <option value="">{t("All drivers")}</option>
                  {drivers.map((driver) => (
                    <option key={driver.id} value={driver.id}>
                      {driver.name}
                    </option>
                  ))}
                </UiSelect>
              </UiLabel>
              <UiLabel className="text-xs text-slate-500">
                {t("Search trip, route, or customer")}
                <UiInput
                  className={inputClass}
                  value={filterInputs.search}
                  onChange={(e) => updateTripFilter("search", e.target.value)}
                  placeholder={t("Trip no., route, customer")}
                />
              </UiLabel>
              <UiLabel className="text-xs text-slate-500">
                {t("Trip status")}
                <UiSelect
                  className={inputClass}
                  value={filterInputs.status}
                  onChange={(e) => updateTripFilter("status", e.target.value)}
                >
                  <option value="">{t("All statuses")}</option>
                  <option value="DRAFT">{t("Draft")}</option>
                  <option value="IN_PROGRESS">{t("In progress")}</option>
                  <option value="COMPLETED">{t("Completed")}</option>
                  <option value="SUBMITTED">{t("Waiting for review")}</option>
                  <option value="APPROVED">{t("Approved")}</option>
                  <option value="REJECTED">{t("Changes requested")}</option>
                </UiSelect>
              </UiLabel>
              <UiBox className="flex items-end gap-2">
                <UiButton className="rounded-lg bg-forest px-4 py-2 text-sm font-semibold text-white">
                  {t("Apply filters")}
                </UiButton>
                <UiButton
                  className="rounded-lg border border-line px-4 py-2 text-sm"
                  type="button"
                  onClick={clearTripFilters}
                >
                  {t("Clear")}
                </UiButton>
              </UiBox>
            </UiForm>
            {reportError && (
              <UiAlert
                role="alert"
                className="mb-3 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-700"
              >
                <ProviderMessage message={reportError} />
              </UiAlert>
            )}
            {tripReport && (
              <>
                <UiBox className="mb-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-5">
                  {[
                    ["Approved trips", tripReport.trip_count],
                    ["Approved earnings", `₹${tripReport.income}`],
                    ["Approved costs", `₹${tripReport.costs}`],
                    ["Approved margin", `₹${tripReport.margin}`],
                    ["Budget overruns", `₹${tripReport.budget_overrun_total}`],
                  ].map(([label, value]) => (
                    <UiBox className={cardClass} key={label}>
                      <UiText className="text-xs text-slate-500">
                        {label}
                      </UiText>
                      <UiText className="mt-2 text-xl font-bold text-ink">
                        {value}
                      </UiText>
                      {label === "Budget overruns" && (
                        <UiText className="mt-1 text-[11px] text-slate-500">
                          {t("Budgeted lines only")}
                        </UiText>
                      )}
                    </UiBox>
                  ))}
                </UiBox>
                <UiBox className="grid gap-4 lg:grid-cols-3">
                  {reportTable("By driver", tripReport.by_driver)}
                  {reportTable("By truck", tripReport.by_truck)}
                  {reportTable("By month", tripReport.by_month)}
                </UiBox>
                <UiBox className="mt-4 overflow-hidden rounded-lg border border-line">
                  <UiBox className="border-b border-line bg-slate-50 px-3 py-2">
                    <UiH3 className="text-sm font-semibold">
                      {t("Approved costs by category")}
                    </UiH3>
                    <UiText className="mt-1 text-xs text-slate-500">
                      {t(
                        "Budgeted totals include only costs with a budget. Overrun is the positive difference on each budgeted cost line.",
                      )}
                    </UiText>
                  </UiBox>
                  {tripReport.by_cost_category.length === 0 ? (
                    <EmptyState
                      description={t(
                        "No approved cost lines for this selection.",
                      )}
                      onAction={() => void refresh()}
                      actionLabel={t("Refresh data")}
                    />
                  ) : (
                    <UiBox className="overflow-x-auto">
                      <UiTable className="w-full min-w-[650px] text-left text-xs">
                        <UiTableHead className="text-slate-500">
                          <UiTableRow>
                            <UiTh className="px-3 py-2">{t("Category")}</UiTh>
                            <UiTh className="px-3 py-2">{t("Trips")}</UiTh>
                            <UiTh className="px-3 py-2">
                              {t("Actual costs")}
                            </UiTh>
                            <UiTh className="px-3 py-2">
                              {t("Budgeted costs")}
                            </UiTh>
                            <UiTh className="px-3 py-2">
                              {t("Over budget")}
                            </UiTh>
                          </UiTableRow>
                        </UiTableHead>
                        <UiTableBody>
                          {tripReport.by_cost_category.map((row) => (
                            <UiTableRow
                              key={row.id}
                              className="border-t border-line"
                            >
                              <UiTd className="px-3 py-2 font-medium">
                                {row.name}
                              </UiTd>
                              <UiTd className="px-3 py-2">{row.trips}</UiTd>
                              <UiTd className="px-3 py-2">₹{row.actual}</UiTd>
                              <UiTd className="px-3 py-2">₹{row.budgeted}</UiTd>
                              <UiTd className="px-3 py-2">
                                ₹{row.over_budget}
                              </UiTd>
                            </UiTableRow>
                          ))}
                        </UiTableBody>
                      </UiTable>
                    </UiBox>
                  )}
                </UiBox>
              </>
            )}
          </UiSection>
        </>
      )}
    </UiMain>
  );
}
