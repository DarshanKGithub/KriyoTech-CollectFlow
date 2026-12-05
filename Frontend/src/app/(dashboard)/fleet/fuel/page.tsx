"use client";
import { ProviderMessage } from "@/components/provider-message";
import { useLanguage } from "@/components/language-provider";

import {
  FormEvent,
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import Link from "next/link";
import {
  Button,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
} from "@mui/material";
import {
  Download,
  Fuel,
  RefreshCw,
  Upload,
  CreditCard,
  ShieldCheck,
} from "lucide-react";
import { apiFetch } from "@/lib/api";
import { WorkflowFeedback } from "@/components/workflow-feedback";
import { PageSkeleton } from "@/components/content-skeleton";
import { useListPagination } from "@/components/list-pagination";
import {
  UiBox,
  UiButton,
  UiH1,
  UiHeader,
  UiInput,
  UiLabel,
  UiMain,
  UiSection,
  UiSelect,
  UiText,
} from "@/components/product-ui";

type FuelEntry = {
  id: string;
  trip_id: string;
  trip_number: string;
  vehicle_id: string;
  vehicle: string;
  driver: string;
  date: string | null;
  station: string;
  amount: string;
  litres: string | null;
  unit_price: string | null;
  fill_type: string;
  odometer_km: string | null;
  reference: string;
  status: string;
  is_refund: boolean;
};
type Trip = {
  id: string;
  trip_number: string;
  vehicle_id: string;
  vehicle: string;
  driver: string;
  status: string;
  load_state: "UNKNOWN" | "LOADED" | "EMPTY";
};
type LoadTrip = {
  id: string;
  trip_number: string;
  vehicle_id: string;
  vehicle: string;
  status: string;
  load_state: "UNKNOWN" | "LOADED" | "EMPTY";
  odometer_start: string;
  odometer_end: string;
};
type Vehicle = { id: string; registration_number: string };
type Budget = {
  vehicle_id: string;
  registration_number: string;
  monthly_budget: string;
  trip_budget: string;
  expected_efficiency_km_per_litre: string;
};
type LoadMetric = {
  intervals: number;
  distance_km: string;
  fuel_litres: string;
  fuel_cost: string;
  efficiency_km_per_litre: string | null;
  cost_per_km: string | null;
  trip_count: number;
  evidence: Array<{
    from_date: string;
    to_date: string;
    trip_numbers: string[];
    distance_km: string;
    fuel_litres: string;
    fuel_cost: string;
  }>;
};
type Report = {
  from: string;
  to: string;
  totals: {
    spend: string;
    litres: string;
    entries: number;
    pending_review: number;
  };
  spend_trend: {
    direction: string;
    daily_change_percent: string | null;
    current_month_daily_spend: string;
    previous_month_daily_spend: string;
  };
  monthly_trends: Array<{
    month: string;
    spend: string;
    litres: string;
    average_price_per_litre: string | null;
    days_counted: number;
    is_partial: boolean;
  }>;
  load_state_consumption: {
    empty: LoadMetric;
    loaded: LoadMetric;
    unclassified_interval_count: number;
    basis: string;
  };
  load_state_trips: LoadTrip[];
  by_vehicle: Array<{
    vehicle_id: string;
    registration_number: string;
    spend: string;
    litres: string;
    entries: number;
    monthly_budget: string | null;
    trip_budget: string | null;
    monthly_spend: string;
    monthly_budget_exceeded: boolean;
    expected_efficiency_km_per_litre: string | null;
    spend_trend: string;
    daily_spend_change_percent: string | null;
    current_month_daily_spend: string;
    previous_month_daily_spend: string;
  }>;
  entries: FuelEntry[];
  vehicles: Vehicle[];
  trips: Trip[];
  budgets: Budget[];
};
const money = (value: string | number) =>
  `₹${Number(value || 0).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
const localDate = (date: Date) =>
  `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}-${String(date.getDate()).padStart(2, "0")}`;
const fuelStatus: Record<string, string> = {
  DRAFT: "Draft",
  SUBMITTED: "Awaiting approval",
  APPROVED: "Approved",
  REJECTED: "Needs changes",
};
const pendingReview = (entry: FuelEntry) =>
  entry.status === "DRAFT" || entry.status === "SUBMITTED";

export default function FuelManagementPage() {
  const { t } = useLanguage();
  const [report, setReport] = useState<Report | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [from, setFrom] = useState(() => {
    const date = new Date();
    date.setDate(1);
    return localDate(date);
  });
  const [to, setTo] = useState(() => localDate(new Date()));
  const [budgetVehicle, setBudgetVehicle] = useState("");
  const [fillOpen, setFillOpen] = useState(false);
  const [reportDialog, setReportDialog] = useState<
    "trends" | "settings" | null
  >(null);
  const [recordError, setRecordError] = useState("");
  const [fastagOpen, setFastagOpen] = useState(false);
  const [fastagCsv, setFastagCsv] = useState("");
  const [fastagResult, setFastagResult] = useState<string | null>(null);
  const [fuelCardOpen, setFuelCardOpen] = useState(false);
  const [fuelCardCsv, setFuelCardCsv] = useState("");
  const [fuelCardResult, setFuelCardResult] = useState<string | null>(null);
  const [syncingFastag, setSyncingFastag] = useState(false);
  const [search, setSearch] = useState("");
  const [entryFilter, setEntryFilter] = useState("");
  const requestVersion = useRef(0);
  const [fillLitres, setFillLitres] = useState("");
  const [unitPrice, setUnitPrice] = useState("");
  const [loadTripId, setLoadTripId] = useState("");
  const [loadState, setLoadState] = useState<"UNKNOWN" | "LOADED" | "EMPTY">(
    "UNKNOWN",
  );
  const [loadReason, setLoadReason] = useState("");
  const load = useCallback(async () => {
    const version = ++requestVersion.current;
    if (!from || !to || from > to) {
      setLoading(false);
      setError("Choose a valid report date range.");
      return;
    }
    setLoading(true);
    try {
      const query = new URLSearchParams({ from, to });
      const response = await apiFetch(`/fleet/fuel?${query}`);
      const data = await response.json();
      if (!response.ok)
        throw new Error(data.error || "Could not load fuel report.");
      if (version === requestVersion.current) {
        setReport(data);
        setError("");
      }
    } catch (cause) {
      if (version === requestVersion.current)
        setError(
          cause instanceof Error
            ? cause.message
            : "Could not load fuel management.",
        );
    } finally {
      if (version === requestVersion.current) setLoading(false);
    }
  }, [from, to]);
  useEffect(() => {
    void load();
  }, [load]);
  const selectedBudget = useMemo(
    () => report?.budgets.find((x) => x.vehicle_id === budgetVehicle),
    [report, budgetVehicle],
  );
  const selectedLoadTrip = useMemo(
    () => report?.load_state_trips.find((x) => x.id === loadTripId),
    [report, loadTripId],
  );
  async function record(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const values = new FormData(form);
    const litres = Number(values.get("quantity_litres"));
    const rate = Number(values.get("unit_price"));
    const amount = Number((litres * rate).toFixed(2));
    if (
      !Number.isFinite(amount) ||
      amount <= 0 ||
      !Number.isFinite(litres) ||
      litres <= 0 ||
      !Number.isFinite(rate) ||
      rate <= 0
    ) {
      setRecordError("Enter positive fuel litres and price per litre.");
      return;
    }
    setBusy(true);
    setRecordError("");
    try {
      const r = await apiFetch("/fleet/fuel", {
        method: "POST",
        body: JSON.stringify({
          trip_id: values.get("trip_id"),
          description: `Fuel fill · ${values.get("station") || "Station not recorded"}`,
          amount: amount.toFixed(2),
          quantity_litres: litres.toFixed(2),
          fuel_fill_type: values.get("fuel_fill_type"),
          odometer_km: values.get("odometer_km"),
          incurred_at: values.get("incurred_at"),
          payee: values.get("station"),
          payment_reference: values.get("payment_reference"),
        }),
      });
      const d = await r.json();
      if (!r.ok) throw new Error(d.error || "Fuel entry could not be saved.");
      form.reset();
      setFillLitres("");
      setUnitPrice("");
      setFillOpen(false);
      setMessage(
        `Fuel entry created as a draft for review · ${money(d.amount)}${d.unit_price ? ` · ₹${d.unit_price}/L` : ""}.`,
      );
      await load();
    } catch (e) {
      setRecordError(
        e instanceof Error ? e.message : "Fuel entry could not be saved.",
      );
    } finally {
      setBusy(false);
    }
  }
  async function saveBudget(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true);
    setError("");
    try {
      const r = await apiFetch("/fleet/fuel", {
        method: "PUT",
        body: JSON.stringify({
          vehicle_id: form.get("vehicle_id"),
          monthly_budget: form.get("monthly_budget"),
          trip_budget: form.get("trip_budget"),
          expected_efficiency_km_per_litre: form.get(
            "expected_efficiency_km_per_litre",
          ),
        }),
      });
      const d = await r.json();
      if (!r.ok) throw new Error(d.error || "Budget could not be saved.");
      setMessage(
        d.removed
          ? "Fuel budget removed."
          : "Fuel budget and efficiency benchmark saved.",
      );
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Budget could not be saved.");
    } finally {
      setBusy(false);
    }
  }
  async function saveLoadState(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!loadTripId) return;
    setBusy(true);
    setError("");
    try {
      const r = await apiFetch("/fleet/fuel", {
        method: "PATCH",
        body: JSON.stringify({
          trip_id: loadTripId,
          load_state: loadState,
          reason: loadReason,
        }),
      });
      const d = await r.json();
      if (!r.ok)
        throw new Error(d.error || "Trip load state could not be saved.");
      setMessage(
        `Trip ${selectedLoadTrip?.trip_number || ""} classified as ${loadState.toLowerCase()}. Fuel analysis will refresh with the updated state.`,
      );
      setLoadReason("");
      await load();
    } catch (e) {
      setError(
        e instanceof Error ? e.message : "Trip load state could not be saved.",
      );
    } finally {
      setBusy(false);
    }
  }
  async function syncFastag() {
    setSyncingFastag(true);
    try {
      const res = await apiFetch("/fleet/fastag/sync", { method: "POST" });
      const data = await res.json();
      setMessage(
        `FASTag sync completed: ${data.rechecked_and_matched ?? 0} unmatched toll(s) linked to trips.`,
      );
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "FASTag sync failed.");
    } finally {
      setSyncingFastag(false);
    }
  }
  async function uploadFastagStatement(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setFastagResult(null);
    try {
      const res = await apiFetch("/fleet/fastag/import-statement", {
        method: "POST",
        body: JSON.stringify({ csv_content: fastagCsv }),
      });
      const data = await res.json();
      if (!res.ok)
        throw new Error(data.error || data.errors?.[0] || "Import failed.");
      setFastagResult(
        `Imported ${data.imported} toll transactions (${data.matched} matched directly to active trips).`,
      );
      setFastagCsv("");
      await load();
    } catch (err) {
      setFastagResult(
        err instanceof Error ? err.message : "Failed to import statement.",
      );
    } finally {
      setBusy(false);
    }
  }
  async function uploadFuelStatement(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setFuelCardResult(null);
    try {
      const res = await apiFetch("/fleet/fuel/import-statement", {
        method: "POST",
        body: JSON.stringify({ csv_content: fuelCardCsv }),
      });
      const data = await res.json();
      if (!res.ok)
        throw new Error(data.error || data.errors?.[0] || "Import failed.");
      setFuelCardResult(
        `Imported ${data.imported} fuel expense records attributed to active trips.`,
      );
      setFuelCardCsv("");
      await load();
    } catch (err) {
      setFuelCardResult(
        err instanceof Error ? err.message : "Failed to import fuel statement.",
      );
    } finally {
      setBusy(false);
    }
  }
  async function download() {
    try {
      const r = await apiFetch(
        `/fleet/fuel?from=${encodeURIComponent(from)}&to=${encodeURIComponent(to)}&export=csv`,
      );
      if (!r.ok) throw new Error("Fuel report export failed.");
      const url = URL.createObjectURL(await r.blob());
      const a = document.createElement("a");
      a.href = url;
      a.download = `fuel-report-${from}-${to}.csv`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Fuel report export failed.");
    }
  }
  function downloadTemplate() {
    const content =
      "trip_number,vehicle_registration,transaction_type,amount,station,transaction_date,litres,fill_type,odometer,transaction_reference\n";
    const url = URL.createObjectURL(
      new Blob([content], { type: "text/csv;charset=utf-8" }),
    );
    const a = document.createElement("a");
    a.href = url;
    a.download = "kriyopay-fuel-card-import-template.csv";
    a.click();
    URL.revokeObjectURL(url);
  }
  const query = search.trim().toLowerCase();
  const filteredEntries = (report?.entries ?? []).filter((entry) => {
    const matchesFilter =
      !entryFilter ||
      (entryFilter === "REVIEW"
        ? pendingReview(entry)
        : entryFilter === "REFUND"
          ? entry.is_refund
          : entry.status === entryFilter);
    return (
      matchesFilter &&
      [
        entry.vehicle,
        entry.trip_number,
        entry.station,
        entry.reference,
        entry.driver,
      ]
        .join(" ")
        .toLowerCase()
        .includes(query)
    );
  });
  const entriesPage = useListPagination(
    filteredEntries,
    `${report?.from}:${report?.to}:${search}:${entryFilter}`,
    "Fuel entries",
  );
  if (loading && !report)
    return (
      <PageSkeleton variant="table" label={t("Loading fuel management")} />
    );
  const total = report?.totals;
  const maxMonthlySpend = Math.max(
    1,
    ...(report?.monthly_trends || []).map((x) => Number(x.spend)),
  );
  const emptyFuel = report?.load_state_consumption.empty;
  const loadedFuel = report?.load_state_consumption.loaded;
  const loadCards: Array<[string, LoadMetric | undefined]> = [
    ["EMPTY · running without cargo", emptyFuel],
    ["LOADED · carrying cargo", loadedFuel],
  ];
  return (
    <UiMain className="w-full min-w-0 space-y-5 px-5 py-8">
      <UiHeader className="flex flex-wrap items-end justify-between gap-3">
        <UiBox>
          <UiText className="text-xs font-bold uppercase tracking-widest text-forest">
            {t("Fleet · Finance")}
          </UiText>
          <UiH1 className="mt-1 text-2xl font-bold">
            {t("Fuel management")}
          </UiH1>
          <UiText className="mt-1 max-w-3xl text-sm text-slate-500">
            {t(
              "Record fills, monitor spend and efficiency, and review imported transactions with a clear audit trail.",
            )}
          </UiText>
        </UiBox>
        <UiBox className="flex flex-wrap gap-2">
          <Button
            variant="contained"
            startIcon={<Fuel size={16} />}
            disabled={busy || !report}
            onClick={() => {
              setRecordError("");
              setFillLitres("");
              setUnitPrice("");
              setFillOpen(true);
            }}
          >
            {t("Record fuel fill")}
          </Button>
          <Button
            variant="outlined"
            startIcon={<ShieldCheck size={15} />}
            disabled={busy || syncingFastag}
            onClick={syncFastag}
          >
            {syncingFastag ? t("Syncing…") : t("Sync FASTag")}
          </Button>
          <Button
            variant="outlined"
            startIcon={<Upload size={15} />}
            disabled={busy}
            onClick={() => {
              setFastagResult(null);
              setFastagOpen(true);
            }}
          >
            FASTag CSV
          </Button>
          <Button
            variant="outlined"
            startIcon={<CreditCard size={15} />}
            disabled={busy}
            onClick={() => {
              setFuelCardResult(null);
              setFuelCardOpen(true);
            }}
          >
            {t("Fuel Card CSV")}
          </Button>
          <button
            type="button"
            onClick={downloadTemplate}
            className="inline-flex items-center gap-2 rounded-lg border border-line px-3 py-2 text-sm font-semibold"
          >
            <Download size={15} />
            {t("Template")}
          </button>
          <Link
            href="/fleet/freight-reconciliation"
            className="inline-flex items-center gap-2 rounded-lg border border-line px-3 py-2 text-sm font-semibold"
          >
            <Upload size={15} />
            {t("Import provider CSV")}
          </Link>
          <Link
            href="/fleet/exception-center"
            className="rounded-lg border border-line px-3 py-2 text-sm font-semibold"
          >
            {t("Review fuel signals")}
          </Link>
          <UiButton
            type="button"
            onClick={() => void load()}
            disabled={loading || busy}
            className="inline-flex items-center gap-2 rounded-lg border border-line px-3 py-2 text-sm font-semibold"
          >
            <RefreshCw size={15} />
            {t("Refresh")}
          </UiButton>
        </UiBox>
      </UiHeader>
      {error && (
        <WorkflowFeedback message={error} onRefresh={() => void load()} />
      )}
      {message && (
        <WorkflowFeedback message={message} onRefresh={() => void load()} />
      )}
      <UiSection className="rounded-xl border border-line bg-white p-4">
        <UiBox className="flex flex-wrap items-end justify-between gap-3">
          <UiBox>
            <UiText className="font-semibold">{t("Fuel report")}</UiText>
            <UiText className="mt-1 text-xs text-slate-500">
              {t(
                "Spend and litres include approved entries. Use Pending review to find drafts and entries awaiting approval.",
              )}
            </UiText>
          </UiBox>
          <UiBox className="flex flex-wrap items-end gap-2">
            <UiLabel className="text-xs">
              {t("From")}
              <UiInput
                type="date"
                disabled={busy}
                value={from}
                onChange={(e) => setFrom(e.target.value)}
                className="mt-1"
              />
            </UiLabel>
            <UiLabel className="text-xs">
              {t("To")}
              <UiInput
                type="date"
                disabled={busy}
                value={to}
                onChange={(e) => setTo(e.target.value)}
                className="mt-1"
              />
            </UiLabel>
            <UiButton
              type="button"
              onClick={() => void download()}
              disabled={loading || !from || !to || from > to}
              className="inline-flex items-center gap-2 rounded-lg border border-line px-3 py-2 text-xs font-semibold"
            >
              <Download size={14} />
              {t("Export CSV")}
            </UiButton>
          </UiBox>
        </UiBox>
        <UiBox className="mt-4 grid grid-cols-2 gap-3 lg:grid-cols-4">
          {[
            ["Net approved spend", total ? money(total.spend) : "—"],
            [
              "Approved litres",
              total ? `${Number(total.litres).toLocaleString("en-IN")} L` : "—",
            ],
            ["Fuel records", total?.entries ?? "—"],
            ["Pending review", total?.pending_review ?? "—"],
          ].map(([label, value]) => (
            <UiBox key={String(label)} className="rounded-xl bg-canvas p-3">
              <UiText className="text-xs text-slate-500">{label}</UiText>
              <UiText className="mt-1 text-lg font-bold tabular-nums">
                {value}
              </UiText>
            </UiBox>
          ))}
        </UiBox>
        <UiBox className="mt-4 flex flex-wrap gap-2 border-t border-line pt-3">
          {from && to && from <= to && (
            <Link
              href={`/fleet/fuel/explanations?${new URLSearchParams({ from, to })}`}
              className="inline-flex min-h-8 items-center rounded-lg border border-line px-3 text-sm font-semibold text-forest hover:bg-muted"
            >
              {t("Explain fuel cost changes")}
            </Link>
          )}
          <Button
            variant="outlined"
            size="small"
            disabled={!report}
            onClick={() => setReportDialog("trends")}
          >
            {t("Fuel trends and consumption")}
          </Button>
          <Button
            variant="outlined"
            size="small"
            disabled={!report || busy}
            onClick={() => {
              setMessage("");
              setReportDialog("settings");
            }}
          >
            {t("Truck budgets and trip load settings")}
          </Button>
        </UiBox>
      </UiSection>
      <UiSection
        aria-label={t("Fuel entries")}
        className="overflow-hidden rounded-xl border border-line bg-white"
      >
        <div className="flex flex-wrap items-start justify-between gap-3 border-b border-line p-4">
          <div>
            <h2 className="text-base font-bold">{t("Fuel entries")}</h2>
            <p className="mt-1 text-xs text-slate-600">
              {filteredEntries.length}
              {t(" matching records")}
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <input
              aria-label={t("Search fuel entries")}
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder={t("Truck, trip, station, or reference")}
              className="rounded-lg border border-line px-3 py-2 text-sm"
            />
            <select
              aria-label={t("Filter fuel entries")}
              value={entryFilter}
              onChange={(event) => setEntryFilter(event.target.value)}
              className="rounded-lg border border-line bg-white px-3 py-2 text-sm"
            >
              <option value="">{t("All entries")}</option>
              <option value="REVIEW">{t("Pending review")}</option>
              <option value="APPROVED">{t("Approved")}</option>
              <option value="REJECTED">{t("Needs changes")}</option>
              <option value="REFUND">{t("Refund credits")}</option>
            </select>
          </div>
        </div>
        {loading && (
          <p role="status" className="px-4 py-2 text-xs text-slate-600">
            {t("Updating report. Showing the last loaded date range.")}
          </p>
        )}
        <div className="divide-y divide-line">
          {entriesPage.rows.map((row) => (
            <article
              key={row.id}
              className="grid gap-3 p-4 sm:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_auto]"
            >
              <div className="min-w-0 break-words">
                <h3 className="text-sm font-bold">
                  {row.vehicle}{" "}
                  <span className="font-normal text-slate-600">
                    · {row.trip_number}
                  </span>
                </h3>
                <p className="mt-1 text-xs text-slate-600">
                  {[row.date, row.driver].filter(Boolean).join(" · ")}
                </p>
                <p className="mt-1 text-sm">
                  {row.station || t("Station not recorded")}
                </p>
              </div>
              <div className="min-w-0 break-words text-sm text-slate-700">
                <p>
                  {row.is_refund
                    ? t("Refund credit")
                    : [
                        row.litres ? `${row.litres} L` : "Litres not recorded",
                        row.fill_type === "FULL"
                          ? "Full tank"
                          : row.fill_type === "PARTIAL"
                            ? "Partial fill"
                            : null,
                      ]
                        .filter(Boolean)
                        .join(" · ")}
                </p>
                {row.odometer_km && (
                  <p className="mt-1 text-xs">
                    {t("Truck reading · ")}
                    {row.odometer_km}
                    {t(" km")}
                  </p>
                )}
                {row.reference && (
                  <p className="mt-1 text-xs">
                    {t("Ref ")}
                    {row.reference}
                  </p>
                )}
              </div>
              <div className="sm:text-right">
                <p className="text-sm font-bold tabular-nums">
                  {money(row.amount)}
                </p>
                {row.unit_price && !row.is_refund && (
                  <p className="text-xs text-slate-600">
                    {money(row.unit_price)}/L
                  </p>
                )}
                <span
                  className={`mt-1 inline-flex rounded-full px-2 py-1 text-xs font-semibold ${row.status === "APPROVED" ? "bg-emerald-50 text-emerald-800" : pendingReview(row) ? "bg-amber-50 text-amber-900" : "bg-slate-100 text-slate-700"}`}
                >
                  {fuelStatus[row.status] || row.status}
                </span>
              </div>
            </article>
          ))}
          {!filteredEntries.length && (
            <p className="p-6 text-center text-sm text-slate-600">
              {search || entryFilter
                ? t("No fuel entries match these filters.")
                : t("No fuel records in this date range.")}
            </p>
          )}
        </div>
        {filteredEntries.length > 10 && entriesPage.controls}
        <p className="border-t border-line px-4 py-2 text-xs text-slate-600">
          {t(
            "Refund credits reduce net spend and are excluded from litres and consumption totals.",
          )}
        </p>
      </UiSection>
      <Dialog
        open={reportDialog === "trends"}
        onClose={() => setReportDialog(null)}
        fullWidth
        maxWidth="lg"
        aria-labelledby="fuel-trends-title"
      >
        <DialogTitle id="fuel-trends-title">
          {t("Fuel trends and consumption")}
        </DialogTitle>
        <DialogContent dividers>
          <UiBox className="grid gap-4 xl:grid-cols-2">
            <UiSection className="rounded-xl border border-line bg-white p-4">
              <UiBox className="flex flex-wrap items-start justify-between gap-2">
                <UiBox>
                  <UiText className="font-semibold">
                    {t("Is fuel spend rising or falling?")}
                  </UiText>
                  <UiText className="mt-1 text-xs text-slate-500">
                    {t(
                      "Current month daily spend rate compared with the previous full month.",
                    )}
                  </UiText>
                </UiBox>
                <UiText
                  className={`rounded-full px-3 py-1 text-xs font-bold ${report?.spend_trend.direction === "RISING" ? "bg-rose-50 text-rose-700" : report?.spend_trend.direction === "FALLING" ? "bg-emerald-50 text-emerald-700" : "bg-canvas text-slate-600"}`}
                >
                  {report?.spend_trend.direction?.replaceAll("_", " ") || "—"}
                  {report?.spend_trend.daily_change_percent
                    ? t(" · {value1}{value2}%/day", {
                        value1: String(
                          Number(report.spend_trend.daily_change_percent) > 0
                            ? "+"
                            : "",
                        ),
                        value2: String(report.spend_trend.daily_change_percent),
                      })
                    : ""}
                </UiText>
              </UiBox>
              <UiBox className="mt-4 flex h-28 items-end gap-2 border-b border-line pb-1">
                {report?.monthly_trends.map((point) => (
                  <UiBox
                    key={point.month}
                    className="flex min-w-0 flex-1 flex-col items-center justify-end gap-1"
                  >
                    <UiText className="truncate text-[10px] text-slate-500">
                      {money(point.spend)}
                    </UiText>
                    <UiBox
                      className="w-full rounded-t bg-forest/80"
                      style={{
                        height: `${Math.max(5, (Number(point.spend) / maxMonthlySpend) * 58)}px`,
                      }}
                    />
                    <UiText className="text-[10px] text-slate-500">
                      {new Date(`${point.month}-02`).toLocaleDateString(
                        "en-IN",
                        { month: "short", year: "2-digit" },
                      )}
                      {point.is_partial ? "*" : ""}
                    </UiText>
                  </UiBox>
                ))}
              </UiBox>
              <UiBox className="mt-2 grid grid-cols-3 gap-1 sm:grid-cols-6">
                {report?.monthly_trends.map((point) => (
                  <UiText
                    key={`${point.month}-volume`}
                    className="text-center text-[9px] text-slate-500"
                  >
                    {point.litres} L<br />
                    {point.average_price_per_litre
                      ? `${money(point.average_price_per_litre)}/L`
                      : t("price —")}
                  </UiText>
                ))}
              </UiBox>
              <UiText className="mt-2 text-xs text-slate-500">
                {t("Current run rate ")}
                {money(report?.spend_trend.current_month_daily_spend || 0)}/day
                · previous month{" "}
                {money(report?.spend_trend.previous_month_daily_spend || 0)}
                /day. *Month to date.
              </UiText>
              <UiBox className="mt-3 space-y-2">
                {report?.by_vehicle
                  .filter((v) => v.spend_trend !== "INSUFFICIENT_DATA")
                  .map((v) => (
                    <UiText
                      key={v.vehicle_id}
                      className="flex flex-wrap justify-between gap-2 text-xs"
                    >
                      <strong>{v.registration_number}</strong>
                      <span>
                        {v.spend_trend.replaceAll("_", " ")}
                        {v.daily_spend_change_percent
                          ? t(" · {value1}{value2}% daily rate", {
                              value1: String(
                                Number(v.daily_spend_change_percent) > 0
                                  ? "+"
                                  : "",
                              ),
                              value2: String(v.daily_spend_change_percent),
                            })
                          : ""}
                      </span>
                    </UiText>
                  ))}
              </UiBox>
            </UiSection>
            <UiSection className="rounded-xl border border-line bg-white p-4">
              <UiText className="font-semibold">
                {t("Empty truck vs loaded fuel consumption")}
              </UiText>
              <UiText className="mt-1 text-xs text-slate-500">
                {t(
                  "Recent verified intervals from the last six months. Efficiency and cost/km are measured only when full-to-full readings are covered by trips with one known load state.",
                )}
              </UiText>
              <UiBox className="mt-4 grid gap-3 sm:grid-cols-2">
                {loadCards.map(([label, metric]) => (
                  <UiBox key={label} className="rounded-xl bg-canvas p-3">
                    <UiText className="text-xs font-semibold text-slate-600">
                      {label}
                    </UiText>
                    <UiText className="mt-2 text-xl font-bold">
                      {metric?.efficiency_km_per_litre
                        ? t("{value1} km/L", {
                            value1: String(metric.efficiency_km_per_litre),
                          })
                        : t("Not enough matched intervals")}
                    </UiText>
                    <UiText className="mt-1 text-xs text-slate-500">
                      {metric?.distance_km || "0"}
                      {t(" km · ")}
                      {metric?.fuel_litres || "0"}
                      {t(" L · ")}
                      {money(metric?.fuel_cost || 0)} ·{" "}
                      {metric?.cost_per_km
                        ? `${money(metric.cost_per_km)}/km`
                        : t("cost/km —")}
                    </UiText>
                    <UiText className="mt-1 text-[11px] text-slate-500">
                      {metric?.intervals || 0}
                      {t(" verified interval(s) across ")}
                      {metric?.trip_count || 0}
                      {t(" trip(s)")}
                    </UiText>
                  </UiBox>
                ))}
              </UiBox>
              <UiText className="mt-3 text-xs text-amber-800">
                {t("Unclassified full-fill intervals: ")}
                {report?.load_state_consumption.unclassified_interval_count ||
                  0}
                {t(
                  ". Mark trip load states and record start/end odometers to improve coverage.",
                )}
              </UiText>
            </UiSection>
          </UiBox>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setReportDialog(null)}>{t("Close")}</Button>
        </DialogActions>
      </Dialog>
      <Dialog
        open={reportDialog === "settings"}
        onClose={() => {
          if (!busy) setReportDialog(null);
        }}
        fullWidth
        maxWidth="md"
        aria-labelledby="fuel-settings-title"
      >
        <DialogTitle id="fuel-settings-title">
          {t("Truck budgets and trip load settings")}
        </DialogTitle>
        <DialogContent dividers>
          <div className="space-y-4">
            {error && (
              <p
                role="alert"
                className="rounded-lg bg-rose-50 p-3 text-sm text-rose-800"
              >
                <ProviderMessage message={error} />
              </p>
            )}
            {message && (
              <p
                role="status"
                className="rounded-lg bg-emerald-50 p-3 text-sm text-emerald-900"
              >
                <ProviderMessage message={message} />
              </p>
            )}
            <UiSection className="rounded-xl border border-line bg-white p-4">
              <UiText className="font-semibold">
                {t("Vehicle budgets & efficiency benchmarks")}
              </UiText>
              <UiText className="mt-1 text-xs text-slate-500">
                {t(
                  "Set monthly and per-trip spend limits plus an expected km/L benchmark for each vehicle. Values are operator targets, not provider-certified facts.",
                )}
              </UiText>
              <form className="mt-4 grid gap-3" onSubmit={saveBudget}>
                <UiLabel className="text-xs">
                  {t("Vehicle")}
                  <UiSelect
                    name="vehicle_id"
                    required
                    value={budgetVehicle}
                    onChange={(e) => setBudgetVehicle(e.target.value)}
                    className="mt-1 w-full"
                  >
                    <option value="">{t("Choose vehicle")}</option>
                    {report?.vehicles.map((v) => (
                      <option key={v.id} value={v.id}>
                        {v.registration_number}
                      </option>
                    ))}
                  </UiSelect>
                </UiLabel>
                <UiLabel className="text-xs">
                  {t("Monthly fuel budget (₹)")}
                  <UiInput
                    key={`budget-${budgetVehicle}-${selectedBudget?.monthly_budget}`}
                    name="monthly_budget"
                    type="number"
                    min="0.01"
                    step="0.01"
                    defaultValue={selectedBudget?.monthly_budget || ""}
                    placeholder={t("Optional monthly target")}
                    className="mt-1 w-full"
                  />
                </UiLabel>
                <UiLabel className="text-xs">
                  {t("Per-trip fuel budget (₹)")}
                  <UiInput
                    key={`trip-budget-${budgetVehicle}-${selectedBudget?.trip_budget}`}
                    name="trip_budget"
                    type="number"
                    min="0.01"
                    step="0.01"
                    defaultValue={selectedBudget?.trip_budget || ""}
                    placeholder={t("Optional trip target")}
                    className="mt-1 w-full"
                  />
                </UiLabel>
                <UiLabel className="text-xs">
                  {t("Expected efficiency (km/L)")}
                  <UiInput
                    key={`efficiency-${budgetVehicle}-${selectedBudget?.expected_efficiency_km_per_litre}`}
                    name="expected_efficiency_km_per_litre"
                    type="number"
                    min="0.01"
                    step="0.01"
                    defaultValue={
                      selectedBudget?.expected_efficiency_km_per_litre || ""
                    }
                    placeholder={t("Optional truck benchmark")}
                    className="mt-1 w-full"
                  />
                </UiLabel>
                <UiButton
                  disabled={busy || !budgetVehicle}
                  className="rounded-lg border border-line px-4 py-2 text-sm font-semibold"
                >
                  {busy ? t("Saving…") : t("Save vehicle targets")}
                </UiButton>
              </form>
              <UiBox className="mt-4 space-y-2">
                {report?.by_vehicle.map((v) => (
                  <UiBox
                    key={v.vehicle_id}
                    className="flex flex-wrap justify-between gap-2 rounded-lg border border-line p-3 text-xs"
                  >
                    <strong>{v.registration_number}</strong>
                    <span>
                      {money(v.spend)} · {v.litres}
                      {t(" L · ")}
                      {v.entries}
                      {t(" records in range")}
                    </span>
                    <span>
                      {t("Month to date: ")}
                      {money(v.monthly_spend || 0)}
                      {v.monthly_budget
                        ? ` / ${money(v.monthly_budget)} monthly`
                        : t(" · no monthly budget")}
                      {t(" · Trip: ")}
                      {v.trip_budget ? money(v.trip_budget) : "—"}{" "}
                      {v.monthly_budget_exceeded && (
                        <strong className="text-rose-700">
                          {t("· Over budget")}
                        </strong>
                      )}
                      {t(" · Efficiency target: ")}
                      {v.expected_efficiency_km_per_litre
                        ? t("{value1} km/L", {
                            value1: String(v.expected_efficiency_km_per_litre),
                          })
                        : t("efficiency not set")}
                    </span>
                  </UiBox>
                ))}
              </UiBox>
            </UiSection>
            <UiSection className="rounded-xl border border-line bg-white p-4">
              <UiText className="font-semibold">
                {t("Classify trip load state")}
              </UiText>
              <UiText className="mt-1 text-xs text-slate-500">
                {t(
                  "Set whether each odometer-recorded trip carried cargo or ran empty. Changes are audited and update the empty vs loaded analysis.",
                )}
              </UiText>
              <form
                className="mt-4 grid gap-3 sm:grid-cols-4"
                onSubmit={saveLoadState}
              >
                <UiLabel className="text-xs sm:col-span-2">
                  {t("Trip · truck · odometer")}
                  <UiSelect
                    required
                    value={loadTripId}
                    onChange={(e) => {
                      const selected = report?.load_state_trips.find(
                        (t) => t.id === e.target.value,
                      );
                      setLoadTripId(e.target.value);
                      setLoadState(selected?.load_state || "UNKNOWN");
                    }}
                    className="mt-1 w-full"
                  >
                    <option value="">{t("Choose completed trip")}</option>
                    {report?.load_state_trips.map((trip) => (
                      <option key={trip.id} value={trip.id}>
                        {trip.trip_number} · {trip.vehicle} ·{" "}
                        {trip.odometer_start}–{trip.odometer_end} km ·{" "}
                        {trip.status}
                      </option>
                    ))}
                  </UiSelect>
                </UiLabel>
                <UiLabel className="text-xs">
                  {t("Load state")}
                  <UiSelect
                    value={loadState}
                    onChange={(e) =>
                      setLoadState(
                        e.target.value as "UNKNOWN" | "LOADED" | "EMPTY",
                      )
                    }
                    className="mt-1 w-full"
                  >
                    <option value="UNKNOWN">{t("Unknown / review")}</option>
                    <option value="LOADED">{t("Loaded")}</option>
                    <option value="EMPTY">{t("Running empty")}</option>
                  </UiSelect>
                </UiLabel>
                <UiLabel className="text-xs">
                  {t("Reason for audit history")}
                  <UiInput
                    required
                    minLength={8}
                    maxLength={500}
                    value={loadReason}
                    onChange={(e) => setLoadReason(e.target.value)}
                    placeholder={t("e.g. Return leg, no cargo")}
                    className="mt-1 w-full"
                  />
                </UiLabel>
                <UiButton
                  disabled={busy || !loadTripId}
                  className="rounded-lg bg-forest px-4 py-2.5 text-sm font-semibold text-white sm:col-span-4"
                >
                  {busy ? t("Saving…") : t("Save audited load state")}
                </UiButton>
              </form>
              <UiText className="mt-2 text-xs text-slate-500">
                {t(
                  "Trips linked to a shipment are marked loaded automatically. Empty running must be confirmed by the operator/driver to avoid treating missing shipment data as proof that a truck was empty.",
                )}
              </UiText>
            </UiSection>
          </div>
        </DialogContent>
        <DialogActions>
          <Button disabled={busy} onClick={() => setReportDialog(null)}>
            {t("Close")}
          </Button>
        </DialogActions>
      </Dialog>
      <Dialog
        open={fillOpen}
        onClose={() => {
          if (!busy) setFillOpen(false);
        }}
        fullWidth
        maxWidth="sm"
        aria-labelledby="record-fuel-title"
      >
        <DialogTitle id="record-fuel-title">
          {t("Record a fuel fill")}
        </DialogTitle>
        <DialogContent dividers>
          {recordError && (
            <p
              role="alert"
              className="mb-3 rounded-lg bg-rose-50 p-3 text-sm text-rose-800"
            >
              <ProviderMessage message={recordError} />
            </p>
          )}
          <UiText className="mt-1 text-xs text-slate-500">
            {t(
              "New records are saved as drafts. A fleet or finance reviewer must approve them before they affect official reports.",
            )}
          </UiText>
          <form className="mt-4 grid gap-3 sm:grid-cols-2" onSubmit={record}>
            <UiLabel className="text-xs sm:col-span-2">
              {t("Trip and vehicle")}
              <UiSelect
                name="trip_id"
                required
                defaultValue=""
                className="mt-1 w-full"
              >
                <option value="">{t("Choose an editable trip")}</option>
                {report?.trips.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.trip_number} · {t.vehicle} · {t.driver} · {t.status}
                  </option>
                ))}
              </UiSelect>
            </UiLabel>
            <UiLabel className="text-xs">
              {t("Fill date")}
              <UiInput
                name="incurred_at"
                type="date"
                required
                defaultValue={localDate(new Date())}
                className="mt-1 w-full"
              />
            </UiLabel>
            <UiLabel className="text-xs">
              {t("Station / vendor")}
              <UiInput
                name="station"
                maxLength={160}
                placeholder={t("Fuel station name")}
                className="mt-1 w-full"
              />
            </UiLabel>
            <UiLabel className="text-xs">
              {t("Fuel quantity (L)")}
              <UiInput
                name="quantity_litres"
                type="number"
                min="0.01"
                step="0.01"
                required
                value={fillLitres}
                onChange={(e) => setFillLitres(e.target.value)}
                placeholder={t("e.g. 120")}
                className="mt-1 w-full"
              />
            </UiLabel>
            <UiLabel className="text-xs">
              {t("Price per litre (₹)")}
              <UiInput
                name="unit_price"
                type="number"
                min="0.01"
                step="0.01"
                required
                value={unitPrice}
                onChange={(e) => setUnitPrice(e.target.value)}
                placeholder={t("e.g. 90.00")}
                className="mt-1 w-full"
              />
            </UiLabel>
            <UiLabel className="text-xs">
              {t("Calculated total (₹)")}
              <UiInput
                type="number"
                value={
                  fillLitres && unitPrice
                    ? (Number(fillLitres) * Number(unitPrice)).toFixed(2)
                    : ""
                }
                readOnly
                placeholder={t("Litres × price per litre")}
                className="mt-1 w-full"
              />
            </UiLabel>
            <UiLabel className="text-xs">
              {t("Fill type")}
              <UiSelect
                name="fuel_fill_type"
                defaultValue="FULL"
                className="mt-1 w-full"
              >
                <option value="FULL">{t("Full tank")}</option>
                <option value="PARTIAL">{t("Partial fill")}</option>
                <option value="UNKNOWN">{t("Not recorded")}</option>
              </UiSelect>
            </UiLabel>
            <UiLabel className="text-xs sm:col-span-2">
              {t("Odometer (km)")}
              <UiInput
                name="odometer_km"
                type="number"
                min="0"
                step="0.1"
                required
                placeholder={t("Reading at fill")}
                className="mt-1 w-full"
              />
            </UiLabel>
            <UiLabel className="text-xs sm:col-span-2">
              {t("Receipt / transaction reference")}
              <UiInput
                name="payment_reference"
                maxLength={120}
                placeholder={t("Receipt number or card transaction ID")}
                className="mt-1 w-full"
              />
            </UiLabel>
            <UiButton
              disabled={busy || !report?.trips.length}
              className="rounded-lg bg-forest px-4 py-2.5 text-sm font-semibold text-white sm:col-span-2"
            >
              {busy ? t("Saving…") : t("Save fuel fill for review")}
            </UiButton>
          </form>
          {report?.trips.length === 0 && (
            <UiText className="mt-3 text-xs text-amber-800">
              {t(
                "There are no editable trips. Submitted or approved trips require the reviewed adjustment workflow.",
              )}
            </UiText>
          )}
        </DialogContent>
        <DialogActions>
          <Button disabled={busy} onClick={() => setFillOpen(false)}>
            {t("Close")}
          </Button>
        </DialogActions>
      </Dialog>
      <Dialog
        open={fastagOpen}
        onClose={() => {
          if (!busy) setFastagOpen(false);
        }}
        fullWidth
        maxWidth="sm"
      >
        <DialogTitle>{t("Import FASTag Statement CSV")}</DialogTitle>
        <DialogContent dividers>
          <p className="text-xs text-slate-500 mb-3">
            {t(
              "Paste your bank or NETC FASTag statement CSV. Recognized headers: Vehicle Number, Toll Plaza, Date Time, Amount, Reference ID.",
            )}
          </p>
          {fastagResult && (
            <p className="mb-3 rounded-lg bg-emerald-50 p-2.5 text-xs text-emerald-900 font-semibold">
              {fastagResult}
            </p>
          )}
          <form onSubmit={uploadFastagStatement} className="grid gap-3">
            <textarea
              required
              rows={7}
              value={fastagCsv}
              onChange={(e) => setFastagCsv(e.target.value)}
              placeholder={t(
                "Vehicle Number,Toll Plaza,Date Time,Amount,Reference ID\nMH12AB1234,Khed Shivapur Plaza,2026-11-23 10:15:00,110.00,NETC123...",
              )}
              className="w-full rounded-lg border border-line p-2 text-xs font-mono"
            />
            <div className="flex justify-end gap-2">
              <Button
                size="small"
                onClick={() => setFastagOpen(false)}
                disabled={busy}
              >
                {t("Cancel")}
              </Button>
              <Button
                size="small"
                type="submit"
                variant="contained"
                disabled={busy || !fastagCsv.trim()}
              >
                {busy ? t("Importing…") : t("Import & Match Trips")}
              </Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>

      <Dialog
        open={fuelCardOpen}
        onClose={() => {
          if (!busy) setFuelCardOpen(false);
        }}
        fullWidth
        maxWidth="sm"
      >
        <DialogTitle>{t("Import Fuel Card Statement CSV")}</DialogTitle>
        <DialogContent dividers>
          <p className="text-xs text-slate-500 mb-3">
            {t(
              "Paste fuel card statements (IOCL XTRAPOWER, BPCL SmartFleet, HPCL DriveTrack). Recognized headers: Vehicle, Date, Station, Litres, Amount, Odometer.",
            )}
          </p>
          {fuelCardResult && (
            <p className="mb-3 rounded-lg bg-emerald-50 p-2.5 text-xs text-emerald-900 font-semibold">
              {fuelCardResult}
            </p>
          )}
          <form onSubmit={uploadFuelStatement} className="grid gap-3">
            <textarea
              required
              rows={7}
              value={fuelCardCsv}
              onChange={(e) => setFuelCardCsv(e.target.value)}
              placeholder={t(
                "Vehicle,Date,Station,Litres,Amount,Odometer\nMH12AB1234,2026-11-23,IOCL Highway Express,60,5400,45120...",
              )}
              className="w-full rounded-lg border border-line p-2 text-xs font-mono"
            />
            <div className="flex justify-end gap-2">
              <Button
                size="small"
                onClick={() => setFuelCardOpen(false)}
                disabled={busy}
              >
                {t("Cancel")}
              </Button>
              <Button
                size="small"
                type="submit"
                variant="contained"
                disabled={busy || !fuelCardCsv.trim()}
              >
                {busy ? t("Importing…") : t("Import Fuel Expenses")}
              </Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>

      <UiSection className="rounded-xl border border-amber-200 bg-amber-50 p-4">
        <UiBox className="flex items-start gap-3">
          <Fuel size={18} className="mt-0.5 text-amber-800" />
          <UiBox>
            <UiText className="font-semibold text-amber-950">
              {t("Consumption alerts are review signals")}
            </UiText>
            <UiText className="mt-1 text-sm text-amber-900">
              {t(
                "Compare receipts, odometer readings, route, load and vehicle condition. An abnormal consumption signal is not proof of fuel loss or theft. Demo card transactions are synthetic; live provider setup remains for the pilot.",
              )}
            </UiText>
          </UiBox>
        </UiBox>
      </UiSection>
    </UiMain>
  );
}
