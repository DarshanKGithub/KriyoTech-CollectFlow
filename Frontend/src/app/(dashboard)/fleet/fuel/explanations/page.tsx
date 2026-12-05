"use client";
import { ProviderMessage } from "@/components/provider-message";
import { useLanguage } from "@/components/language-provider";

import Link from "next/link";
import { useEffect, useState } from "react";
import {
  ArrowDownRight,
  ArrowLeft,
  ArrowUpRight,
  Minus,
  Search,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { apiFetch } from "@/lib/api";

type DateRange = { from: string; to: string };
type Group = "truck" | "route" | "truck_route";
type Load = { km: string; litres: string; km_per_litre: string | null };
type Evidence = {
  from: string;
  to: string;
  truck: string;
  load_state: string;
  km: string;
  litres: string;
  from_odometer: string;
  to_odometer: string;
  trips: string[];
  trip_count: number;
};
type Period = {
  net_spend: string;
  average_price: string | null;
  purchased_litres_with_price: string;
  loaded_km: string;
  empty_km: string;
  unknown_load_km: string;
  recorded_km: string;
  measured_km: string;
  measured_km_per_litre: string | null;
  measured_intervals: number;
  trips_without_odometer: number;
  approved_purchases: number;
  pending_entries: number;
  by_load: { loaded: Load; empty: Load };
  evidence: Evidence[];
};
const factors = [
  ["loaded_distance", "Loaded kilometres"],
  ["empty_distance", "Empty kilometres"],
  ["price", "Recorded fuel price"],
  ["efficiency", "Measured efficiency"],
  ["refunds", "Refund credits"],
  ["without_unit_price", "Spend without a unit price"],
  ["unattributed", "Unattributed change"],
] as const;
type EffectKey = (typeof factors)[number][0];
type Row = {
  key: string[];
  label: string;
  previous: Period;
  current: Period;
  spend_change: string;
  change_percent: string | null;
  comparable_load_states: string[];
  effects: Record<EffectKey, string | null>;
};
type Report = {
  count: number;
  next: string | null;
  previous: string | null;
  results: Row[];
  periods: { days: number; previous: DateRange; current: DateRange };
  totals: { previous: string; current: string; change: string };
  undated_approved_entries: number;
};

const money = new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
});
const decimal = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 2 });
const amount = (value: string) => money.format(Number(value));
const signedAmount = (value: string) =>
  Number(value) > 0 ? `+${amount(value)}` : amount(value);
const units = (value: string | null, unit: string) =>
  value === null ? "—" : `${decimal.format(Number(value))} ${unit}`;
const groupChoices: { key: Group; label: string }[] = [
  { key: "truck", label: "By truck" },
  { key: "route", label: "By route" },
  { key: "truck_route", label: "Truck and route" },
];
const dateLabel = (range: DateRange) => `${range.from} to ${range.to}`;

function leadingDriver(row: Row) {
  const direction = Math.sign(Number(row.spend_change));
  const driver = factors
    .filter(
      ([key]) =>
        Math.sign(Number(row.effects[key])) === direction && direction !== 0,
    )
    .sort(
      ([a], [b]) =>
        Math.abs(Number(row.effects[b])) - Math.abs(Number(row.effects[a])),
    )[0];
  if (!driver) return null;
  const [key, label] = driver;
  if (key === "unattributed") return "The largest contribution is unattributed";
  return `${label} ${signedAmount(row.effects[key]!)}`;
}

function Change({ value }: { value: string }) {
  const change = Number(value);
  const Icon = change > 0 ? ArrowUpRight : change < 0 ? ArrowDownRight : Minus;
  const tone =
    change > 0
      ? "text-amber-800"
      : change < 0
        ? "text-emerald-800"
        : "text-muted-foreground";
  return (
    <span
      className={`inline-flex items-center gap-1 font-semibold tabular-nums ${tone}`}
    >
      <Icon size={15} aria-hidden="true" />
      {signedAmount(value)}
    </span>
  );
}

function DriverBreakdown({ row }: { row: Row }) {
  const { t } = useLanguage();
  const maxEffect = Math.max(
    1,
    ...Object.values(row.effects).map((value) => Math.abs(Number(value ?? 0))),
  );
  return (
    <section aria-label={t("Drivers of the spend change")}>
      <h3 className="text-sm font-semibold">{t("What moved spend")}</h3>
      <ul className="mt-2 divide-y divide-border">
        {factors.map(([key, label]) => {
          const effect = row.effects[key];
          const size = (Math.abs(Number(effect ?? 0)) / maxEffect) * 100;
          const positive = Number(effect) > 0;
          return (
            <li
              key={key}
              className="grid min-h-10 grid-cols-[minmax(0,1fr)_auto] items-center gap-2 py-2 text-sm sm:grid-cols-[minmax(0,1fr)_80px_110px]"
            >
              <span>{label}</span>
              <span
                className="relative hidden h-2 rounded bg-muted sm:block"
                aria-hidden="true"
              >
                {size > 0 && (
                  <span
                    className={`absolute inset-y-0 rounded ${key === "unattributed" ? "bg-slate-400" : positive ? "bg-amber-500" : "bg-emerald-500"}`}
                    style={{
                      width: `${size / 2}%`,
                      ...(positive ? { left: "50%" } : { right: "50%" }),
                    }}
                  />
                )}
              </span>
              <span className="text-right tabular-nums">
                {effect === null ? (
                  <span className="text-xs text-muted-foreground">
                    {t("Insufficient data")}
                  </span>
                ) : (
                  signedAmount(effect)
                )}
              </span>
            </li>
          );
        })}
      </ul>
      <p className="mt-3 text-xs leading-5 text-muted-foreground">
        {t(
          "Unattributed change can include fill timing, unmeasured driving, or fuel that cannot be assigned to a single route and load state.",
        )}
      </p>
    </section>
  );
}

function Comparison({ row }: { row: Row }) {
  const { t } = useLanguage();
  const measures: [string, string, string][] = [
    [
      "Approved net spend",
      amount(row.previous.net_spend),
      amount(row.current.net_spend),
    ],
    [
      "Average recorded fuel price",
      units(row.previous.average_price, "₹/L"),
      units(row.current.average_price, "₹/L"),
    ],
    [
      "Loaded odometer distance",
      units(row.previous.loaded_km, "km"),
      units(row.current.loaded_km, "km"),
    ],
    [
      "Empty odometer distance",
      units(row.previous.empty_km, "km"),
      units(row.current.empty_km, "km"),
    ],
    [
      "Distance with unknown load",
      units(row.previous.unknown_load_km, "km"),
      units(row.current.unknown_load_km, "km"),
    ],
    [
      "Measured loaded efficiency",
      units(row.previous.by_load.loaded.km_per_litre, "km/L"),
      units(row.current.by_load.loaded.km_per_litre, "km/L"),
    ],
    [
      "Measured empty efficiency",
      units(row.previous.by_load.empty.km_per_litre, "km/L"),
      units(row.current.by_load.empty.km_per_litre, "km/L"),
    ],
    [
      "Distance with full-to-full evidence",
      units(row.previous.measured_km, "km"),
      units(row.current.measured_km, "km"),
    ],
    [
      "Trips without usable odometer readings",
      String(row.previous.trips_without_odometer),
      String(row.current.trips_without_odometer),
    ],
    [
      "Fuel entries awaiting review",
      String(row.previous.pending_entries),
      String(row.current.pending_entries),
    ],
  ];
  return (
    <div className="space-y-4 border-t border-border bg-muted/20 p-4 sm:p-5">
      <div className="grid gap-6 lg:grid-cols-2">
        <DriverBreakdown row={row} />
        <section aria-label={t("Period comparison")} className="min-w-0">
          <h3 className="text-sm font-semibold">
            {t("Distance, price and consumption")}
          </h3>
          <table className="mt-2 w-full text-left text-sm">
            <thead>
              <tr className="border-b border-border text-xs text-muted-foreground">
                <th scope="col" className="py-2 font-medium">
                  {t("Measure")}
                </th>
                <th scope="col" className="px-2 py-2 text-right font-medium">
                  {t("Previous")}
                </th>
                <th scope="col" className="py-2 text-right font-medium">
                  {t("Selected")}
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {measures.map(([label, before, after]) => (
                <tr key={label}>
                  <th scope="row" className="py-2 pr-2 font-normal">
                    {label}
                  </th>
                  <td className="whitespace-nowrap px-2 py-2 text-right tabular-nums">
                    {before}
                  </td>
                  <td className="whitespace-nowrap py-2 text-right tabular-nums">
                    {after}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      </div>
      <details className="rounded-lg border border-border bg-card p-3">
        <summary className="cursor-pointer text-sm font-medium">
          {t("Full-to-full evidence")}
        </summary>
        <div className="mt-3 grid gap-4 md:grid-cols-2">
          {(
            [
              ["Previous period", row.previous],
              ["Selected period", row.current],
            ] as const
          ).map(([label, period]) => (
            <div key={label}>
              <h4 className="text-xs font-semibold">
                {label} · {period.measured_intervals}
                {t(" measured intervals")}
              </h4>
              {period.evidence.length > 0 ? (
                <ul className="mt-2 space-y-2">
                  {period.evidence.map((interval) => (
                    <li
                      key={`${interval.truck}-${interval.from}-${interval.from_odometer}-${interval.to_odometer}`}
                      className="rounded-md bg-muted/40 p-2 text-xs"
                    >
                      <p className="font-medium">
                        {interval.truck} ·{" "}
                        {interval.load_state === "empty"
                          ? t("Empty")
                          : t("Loaded")}{" "}
                        · {units(interval.km, "km")} /{" "}
                        {units(interval.litres, "L")}
                      </p>
                      <p className="mt-1 text-muted-foreground">
                        {interval.from} to {interval.to}
                        {t(" · odometer ")}
                        {interval.from_odometer} to {interval.to_odometer}
                        {t(" km")}
                      </p>
                      <div className="mt-1 flex flex-wrap gap-x-2 gap-y-1">
                        {interval.trips.map((trip) => (
                          <Link
                            key={trip}
                            href={`/fleet/trips?q=${encodeURIComponent(trip)}`}
                            className="font-medium text-forest underline"
                          >
                            {trip}
                          </Link>
                        ))}
                        {interval.trip_count > interval.trips.length && (
                          <span>
                            +{interval.trip_count - interval.trips.length}
                            {t(" trips")}
                          </span>
                        )}
                      </div>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="mt-2 text-xs text-muted-foreground">
                  {t(
                    "No complete, classifiable full-to-full intervals in this period.",
                  )}
                </p>
              )}
              {period.measured_intervals > period.evidence.length && (
                <p className="mt-2 text-xs text-muted-foreground">
                  {t("Showing ")}
                  {period.evidence.length}
                  {t(" supporting intervals.")}
                </p>
              )}
            </div>
          ))}
        </div>
      </details>
    </div>
  );
}

export default function FuelExplanationsPage() {
  const { t } = useLanguage();
  const [filters, setFilters] = useState<DateRange | null>(null);
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [search, setSearch] = useState("");
  const [query, setQuery] = useState("");
  const [group, setGroup] = useState<Group>("truck");
  const [page, setPage] = useState(1);
  const [reload, setReload] = useState(0);
  const [report, setReport] = useState<Report | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const dates = {
      from: params.get("from") || "",
      to: params.get("to") || "",
    };
    setFrom(dates.from);
    setTo(dates.to);
    setFilters(dates);
  }, []);

  useEffect(() => {
    if (!filters) return;
    let active = true;
    const controller = new AbortController();
    const params = new URLSearchParams({ group, q: query, page: String(page) });
    if (filters.from) params.set("from", filters.from);
    if (filters.to) params.set("to", filters.to);
    setLoading(true);
    setError("");
    apiFetch(`/fleet/fuel/explanations?${params}`, {
      cache: "no-store",
      signal: controller.signal,
    })
      .then(async (response) => {
        const body = await response.json();
        if (!response.ok)
          throw new Error(
            body.error ||
              body.detail ||
              "Could not load fuel cost explanations.",
          );
        if (active) {
          setReport(body as Report);
          if (!filters.from)
            setFrom((value) => value || body.periods.current.from);
          if (!filters.to) setTo((value) => value || body.periods.current.to);
        }
      })
      .catch((cause) => {
        if (active)
          setError(
            cause instanceof Error
              ? cause.message
              : "Could not load fuel cost explanations.",
          );
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
      controller.abort();
    };
  }, [filters, group, query, page, reload]);

  return (
    <main className="mx-auto max-w-7xl space-y-5 px-4 py-6 sm:px-6 lg:px-8">
      <header>
        <Link
          href="/fleet/fuel"
          className="inline-flex items-center gap-2 text-sm font-medium text-forest"
        >
          <ArrowLeft size={16} />
          {t("Fuel management")}
        </Link>
        <h1 className="mt-3 text-2xl font-semibold tracking-tight">
          {t("Fuel cost explanations")}
        </h1>
        <p className="mt-2 text-sm text-muted-foreground">
          {t(
            "Compare approved fuel spending with the preceding period of the same length.",
          )}
        </p>
      </header>
      <form
        className="flex flex-wrap items-end gap-3 rounded-xl border border-border bg-card p-4"
        onSubmit={(event) => {
          event.preventDefault();
          setPage(1);
          setQuery(search.trim());
          setFilters({ from, to });
        }}
      >
        <label className="text-sm font-medium">
          {t("From")}
          <Input
            type="date"
            value={from}
            onChange={(event) => setFrom(event.target.value)}
            required
            className="mt-1"
          />
        </label>
        <label className="text-sm font-medium">
          {t("To")}
          <Input
            type="date"
            value={to}
            min={from || undefined}
            onChange={(event) => setTo(event.target.value)}
            required
            className="mt-1"
          />
        </label>
        <label className="min-w-48 flex-1 text-sm font-medium">
          {t("Find a truck or route")}
          <Input
            type="search"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            maxLength={100}
            placeholder={t("Registration or location")}
            className="mt-1"
          />
        </label>
        <Button type="submit" disabled={loading}>
          <Search size={16} className="mr-2" />
          {t("Compare periods")}
        </Button>
      </form>
      <div
        role="group"
        aria-label={t("Group fuel spending")}
        className="flex flex-wrap gap-2"
      >
        {groupChoices.map((choice) => (
          <Button
            key={choice.key}
            type="button"
            size="sm"
            variant={choice.key === group ? "default" : "outline"}
            aria-pressed={choice.key === group}
            onClick={() => {
              setGroup(choice.key);
              setPage(1);
            }}
          >
            {choice.label}
          </Button>
        ))}
      </div>
      <section
        aria-label={t("Fuel comparison results")}
        aria-busy={loading}
        className="space-y-4"
      >
        {loading && (
          <p
            role="status"
            className="rounded-xl border border-border bg-card p-5 text-sm text-muted-foreground"
          >
            {t("Comparing fuel records…")}
          </p>
        )}
        {!loading && error && (
          <div
            role="alert"
            className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-destructive/30 bg-card p-4 text-sm"
          >
            <p className="text-destructive">
              <ProviderMessage message={error} />
            </p>
            <Button
              variant="outline"
              size="sm"
              onClick={() => setReload((value) => value + 1)}
            >
              {t("Retry")}
            </Button>
          </div>
        )}
        {!loading && !error && report && (
          <>
            <div className="grid gap-3 sm:grid-cols-3">
              <div className="rounded-xl border border-border bg-card p-4">
                <p className="text-sm text-muted-foreground">
                  {t("Previous net spend")}
                </p>
                <p className="mt-2 text-xl font-semibold tabular-nums">
                  {amount(report.totals.previous)}
                </p>
                <p className="mt-1 text-xs text-muted-foreground">
                  {dateLabel(report.periods.previous)}
                </p>
              </div>
              <div className="rounded-xl border border-border bg-card p-4">
                <p className="text-sm text-muted-foreground">
                  {t("Selected net spend")}
                </p>
                <p className="mt-2 text-xl font-semibold tabular-nums">
                  {amount(report.totals.current)}
                </p>
                <p className="mt-1 text-xs text-muted-foreground">
                  {dateLabel(report.periods.current)}
                </p>
              </div>
              <div className="rounded-xl border border-border bg-card p-4">
                <p className="text-sm text-muted-foreground">
                  {t("Spend change")}
                </p>
                <p className="mt-2 text-xl">
                  <Change value={report.totals.change} />
                </p>
                <p className="mt-1 text-xs text-muted-foreground">
                  {report.periods.days}
                  {t(" days in each period")}
                </p>
              </div>
            </div>
            {report.undated_approved_entries > 0 && (
              <p className="rounded-lg border border-amber-300 bg-amber-50 p-3 text-sm text-amber-950">
                {report.undated_approved_entries}
                {t(
                  " approved fuel entries have no purchase date and are excluded from period totals.",
                )}
              </p>
            )}
            {report.results.map((row) => (
              <details
                key={JSON.stringify(row.key)}
                className="overflow-hidden rounded-xl border border-border bg-card"
              >
                <summary className="cursor-pointer p-4 hover:bg-muted/40 sm:p-5">
                  <span className="ml-2 inline-flex max-w-[calc(100%-24px)] flex-wrap items-center gap-x-4 gap-y-1 align-middle">
                    <span className="font-semibold">{row.label}</span>
                    <Change value={row.spend_change} />
                    {row.change_percent !== null && (
                      <span className="text-xs text-muted-foreground">
                        {row.change_percent}%
                      </span>
                    )}
                    <span className="text-xs text-muted-foreground">
                      {t("Empty distance ")}
                      {units(row.previous.empty_km, "km")} →{" "}
                      {units(row.current.empty_km, "km")}
                    </span>
                    {leadingDriver(row) && (
                      <span className="text-xs text-muted-foreground">
                        {leadingDriver(row)}
                      </span>
                    )}
                  </span>
                </summary>
                <Comparison row={row} />
              </details>
            ))}
            {!report.results.length && (
              <p className="rounded-xl border border-border bg-card p-6 text-sm text-muted-foreground">
                {query
                  ? t("No trucks or routes match your search.")
                  : t(
                      "No dated fuel entries or completed trips in these periods.",
                    )}
              </p>
            )}
            {report.count > 0 && (
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="text-sm text-muted-foreground">
                  {t("Page ")}
                  {page} · {report.count}
                  {t(" results, largest spend changes first")}
                </p>
                <div className="flex gap-2">
                  <Button
                    size="sm"
                    variant="outline"
                    disabled={!report.previous}
                    onClick={() => setPage((value) => value - 1)}
                  >
                    {t("Previous")}
                  </Button>
                  <Button
                    size="sm"
                    variant="outline"
                    disabled={!report.next}
                    onClick={() => setPage((value) => value + 1)}
                  >
                    {t("Next")}
                  </Button>
                </div>
              </div>
            )}
            <details className="rounded-xl border border-border bg-card p-4 text-sm">
              <summary className="cursor-pointer font-medium">
                {t("How the comparison works")}
              </summary>
              <ul className="mt-3 list-disc space-y-2 pl-5 text-muted-foreground">
                <li>
                  {t(
                    "Net spend uses dated approved fuel purchases and refund credits. Route spend follows the route on the trip linked to each entry.",
                  )}
                </li>
                <li>
                  {t(
                    "Price compares the weighted price paid per litre. It uses the price recorded on the purchase, including diesel when the entry is for diesel.",
                  )}
                </li>
                <li>
                  {t(
                    "Distance and efficiency effects compare complete full-to-full intervals with continuous trip odometers and the same known load state. Route comparisons also require a single route across the interval.",
                  )}
                </li>
                <li>
                  {t(
                    "Distance and efficiency effects use the previous period’s recorded price. The remaining amount reconciles the measured effects to the actual change in spend.",
                  )}
                </li>
              </ul>
            </details>
          </>
        )}
      </section>
    </main>
  );
}
