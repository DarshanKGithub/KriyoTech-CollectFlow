"use client";
import { useLanguage } from "@/components/language-provider";
import { Badge as UiBadge } from "@/components/ui/badge";
import {
  UiBox,
  UiButton,
  UiH1,
  UiH2,
  UiText,
  UiTabs,
  UiTabList,
  UiTab,
  UiTabPanel,
  UiAlert,
  UiInput,
  UiLabel,
  UiSelect,
  UiTable,
  UiTableBody,
  UiTableHead,
  UiTableRow,
  UiTd,
  UiTh,
  UiSpan,
  UiMain,
  UiHeader,
  UiSection,
  UiIconButton,
} from "@/components/product-ui";
import { showNotice } from "@/components/product-dialogs";
import { useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";
import {
  Award,
  Star,
  Shield,
  Fuel,
  Clock,
  TrendingUp,
  TrendingDown,
  Eye,
  Plus,
  Search,
  Filter,
  RefreshCw,
  Download,
  DollarSign,
  AlertTriangle,
  CheckCircle,
} from "lucide-react";

type DriverScoreCard = {
  id: string;
  driver: { id: string; name: string; contact_phone: string };
  period: string;
  period_start: string;
  period_end: string;
  total_trips: number;
  total_km: string;
  total_hours: string;
  harsh_braking_count: number;
  harsh_acceleration_count: number;
  over_speeding_count: number;
  sharp_turn_count: number;
  total_safety_events: number;
  safety_score: string;
  on_time_delivery_rate: string;
  fuel_efficiency_kmpl: string;
  fuel_efficiency_score: string;
  idle_time_percentage: string;
  overall_score: string;
  rating: string;
  bonus_eligible: boolean;
  bonus_amount: string;
  penalty_amount: string;
  calculated_at: string;
};

type DriverBonus = {
  id: string;
  driver: { id: string; name: string };
  scorecard: string;
  bonus_type: string;
  amount: string;
  status: string;
  approved_by: { id: string; name: string } | null;
  approved_at: string | null;
  paid_at: string | null;
  payment_reference: string;
};

type DriverAnalytics = {
  top_drivers: DriverScoreCard[];
  bottom_drivers: DriverScoreCard[];
  safety_leaders: DriverScoreCard[];
  fuel_leaders: DriverScoreCard[];
};

type SafetyEvent = {
  id: string;
  driver: { id: string; name: string };
  trip: { id: string; trip_number: string } | null;
  vehicle: { id: string; registration_number: string };
  event_type: string;
  severity: string;
  latitude: string | null;
  longitude: string | null;
  speed_kmph: string | null;
  threshold_value: string | null;
  actual_value: string | null;
  g_force: string | null;
  duration_seconds: number | null;
  occurred_at: string;
  source: string;
};

export default function DriverScorecardPage() {
  const { t } = useLanguage();
  const [activeTab, setActiveTab] = useState("scorecards");
  const [scorecards, setScorecards] = useState<DriverScoreCard[]>([]);
  const [events, setEvents] = useState<SafetyEvent[]>([]);
  const [bonuses, setBonuses] = useState<DriverBonus[]>([]);
  const [analytics, setAnalytics] = useState<DriverAnalytics | null>(null);
  const [loading, setLoading] = useState<Record<string, boolean>>({});
  const [saving, setSaving] = useState(false);
  const [filters, setFilters] = useState({
    period: "MONTHLY",
    rating: "",
    status: "",
    driver: "",
    eventType: "",
    days: "30",
  });

  useEffect(() => {
    loadTabData(activeTab);
  }, [activeTab, filters]);

  async function loadTabData(tab: string) {
    setLoading((prev) => ({ ...prev, [tab]: true }));
    try {
      if (tab === "scorecards") {
        const res = await apiFetch(
          `/fleet/driver/scorecards?period=${filters.period}&rating=${filters.rating}`,
        );
        if (res.ok) setScorecards((await res.json()).results || []);
      } else if (tab === "events") {
        const res = await apiFetch(
          `/fleet/driver/safety-events?type=${filters.eventType}&days=${filters.days}`,
        );
        if (res.ok) setEvents((await res.json()).results || []);
      } else if (tab === "bonuses") {
        const res = await apiFetch(
          `/fleet/driver/bonuses?status=${filters.status}`,
        );
        if (res.ok) setBonuses((await res.json()).results || []);
      } else if (tab === "analytics") {
        const res = await apiFetch(
          `/fleet/driver/analytics?period=${filters.period}`,
        );
        if (res.ok) setAnalytics(await res.json());
      }
    } catch (e) {
      console.error("Failed to load:", e);
    } finally {
      setLoading((prev) => ({ ...prev, [tab]: false }));
    }
  }

  async function calculateScorecard(driverId: string) {
    setSaving(true);
    try {
      const res = await apiFetch("/fleet/driver/scorecards/calculate", {
        method: "POST",
        body: JSON.stringify({
          driver_id: driverId,
          period: filters.period,
        }),
      });
      if (res.ok) {
        showNotice(t("Scorecard calculated"));
        loadTabData("scorecards");
      }
    } catch (e) {
      showNotice(t("Calculation failed"));
    } finally {
      setSaving(false);
    }
  }

  async function approveBonus(
    bonusId: string,
    action: "approve" | "reject" | "pay",
  ) {
    setSaving(true);
    try {
      const body: any = { action };
      if (action === "pay")
        body.reference = prompt(t("Enter payment reference"));
      const res = await apiFetch(`/fleet/driver/bonuses/${bonusId}`, {
        method: "POST",
        body: JSON.stringify(body),
      });
      if (res.ok) {
        showNotice(t("Bonus updated"));
        loadTabData("bonuses");
      }
    } catch (e) {
      showNotice(t("Failed to update bonus"));
    } finally {
      setSaving(false);
    }
  }

  function formatAmount(amount: string | number, currency = "INR") {
    return new Intl.NumberFormat("en-IN", {
      style: "currency",
      currency,
      minimumFractionDigits: 2,
    }).format(Number(amount));
  }

  function getRatingBadge(rating: string) {
    const variants: Record<
      string,
      "default" | "success" | "warning" | "destructive" | "secondary"
    > = {
      EXCELLENT: "success",
      GOOD: "success",
      AVERAGE: "warning",
      BELOW_AVERAGE: "destructive",
      POOR: "destructive",
    };
    return (
      <UiBadge variant={variants[rating] || "default"}>{t(rating)}</UiBadge>
    );
  }

  function getSeverityBadge(severity: string) {
    const variants: Record<
      string,
      "default" | "success" | "warning" | "destructive"
    > = {
      LOW: "success",
      MEDIUM: "warning",
      HIGH: "destructive",
      CRITICAL: "destructive",
    };
    return (
      <UiBadge variant={variants[severity] || "default"}>{t(severity)}</UiBadge>
    );
  }

  function getEventTypeBadge(type: string) {
    const variants: Record<
      string,
      "default" | "secondary" | "destructive" | "warning"
    > = {
      HARSH_BRAKING: "destructive",
      HARSH_ACCELERATION: "destructive",
      OVER_SPEEDING: "warning",
      SHARP_TURN: "warning",
      LANE_DEVIATION: "warning",
      DISTRACTED_DRIVING: "destructive",
      FATIGUE_ALERT: "destructive",
      SEATBELT_VIOLATION: "warning",
      PHONE_USAGE: "destructive",
    };
    return <UiBadge variant={variants[type] || "default"}>{t(type)}</UiBadge>;
  }

  function getBonusStatusBadge(status: string) {
    const variants: Record<
      string,
      "default" | "success" | "warning" | "destructive" | "secondary"
    > = {
      PENDING: "warning",
      APPROVED: "success",
      PAID: "success",
      REJECTED: "destructive",
    };
    return (
      <UiBadge variant={variants[status] || "default"}>{t(status)}</UiBadge>
    );
  }

  function formatDate(dateStr: string) {
    return new Date(dateStr).toLocaleDateString("en-IN", {
      day: "2-digit",
      month: "short",
      year: "numeric",
    });
  }

  function formatDateTime(dateStr: string) {
    return new Date(dateStr).toLocaleString("en-IN", {
      day: "2-digit",
      month: "short",
      year: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  }

  const tabs = [
    {
      value: "scorecards",
      label: t("Scorecards"),
      icon: Award,
      badge: scorecards.filter(
        (s) => s.rating === "POOR" || s.rating === "BELOW_AVERAGE",
      ).length,
    },
    {
      value: "events",
      label: t("Safety Events"),
      icon: Shield,
      badge: events.filter(
        (e) => e.severity === "HIGH" || e.severity === "CRITICAL",
      ).length,
    },
    {
      value: "bonuses",
      label: t("Bonuses"),
      icon: DollarSign,
      badge: bonuses.filter((b) => b.status === "PENDING").length,
    },
    { value: "analytics", label: t("Analytics"), icon: TrendingUp },
  ];

  return (
    <UiMain className="w-full min-w-0 space-y-6 px-5 py-8">
      <UiHeader>
        <UiText className="text-xs font-bold uppercase tracking-[.14em] text-forest">
          {t("Fleet · People")}
        </UiText>
        <UiH1 className="mt-2 text-2xl font-bold">
          {t("Driver Scorecard & Safety Analytics")}
        </UiH1>
        <UiText className="mt-1 text-sm text-slate-500">
          {t(
            "Safety ratings, fuel efficiency, on-time delivery, bonus tracking",
          )}
        </UiText>
      </UiHeader>

      <UiTabs value={activeTab} onValueChange={setActiveTab} className="w-full">
        <UiTabList aria-label="Driver Scorecard Tabs" className="mb-6">
          {tabs.map((tab) => (
            <UiTab
              key={tab.value}
              value={tab.value}
              className="flex items-center gap-2"
            >
              <tab.icon size={16} />
              <span>{tab.label}</span>
              {(tab.badge ?? 0) > 0 && (
                <UiBadge variant="destructive" className="ml-1">
                  {tab.badge}
                </UiBadge>
              )}
            </UiTab>
          ))}
        </UiTabList>

        {/* Scorecards Tab */}
        <UiTabPanel value="scorecards">
          <UiSection className="rounded-xl border border-line bg-white p-5">
            <div className="flex items-center justify-between flex-wrap gap-3">
              <UiH2 className="text-sm font-bold">
                {t("Driver Scorecards")}
              </UiH2>
              <div className="flex items-center gap-2">
                <UiLabel className="text-xs font-semibold">
                  {t("Period")}
                  <UiSelect
                    value={filters.period}
                    onChange={(e) =>
                      setFilters((prev) => ({
                        ...prev,
                        period: e.target.value,
                      }))
                    }
                    className="mt-1.5 min-w-[140px] rounded-lg border border-line bg-white px-3 text-sm"
                  >
                    <option value="WEEKLY">{t("Weekly")}</option>
                    <option value="MONTHLY">{t("Monthly")}</option>
                    <option value="QUARTERLY">{t("Quarterly")}</option>
                    <option value="YEARLY">{t("Yearly")}</option>
                  </UiSelect>
                </UiLabel>
                <UiLabel className="text-xs font-semibold">
                  {t("Rating")}
                  <UiSelect
                    value={filters.rating}
                    onChange={(e) =>
                      setFilters((prev) => ({
                        ...prev,
                        rating: e.target.value,
                      }))
                    }
                    className="mt-1.5 min-w-[140px] rounded-lg border border-line bg-white px-3 text-sm"
                  >
                    <option value="">{t("All")}</option>
                    <option value="EXCELLENT">{t("Excellent")}</option>
                    <option value="GOOD">{t("Good")}</option>
                    <option value="AVERAGE">{t("Average")}</option>
                    <option value="BELOW_AVERAGE">{t("Below Average")}</option>
                    <option value="POOR">{t("Poor")}</option>
                  </UiSelect>
                </UiLabel>
                <UiButton
                  onClick={() => loadTabData("scorecards")}
                  disabled={loading.scorecards}
                  className="text-xs"
                >
                  <RefreshCw
                    size={14}
                    className={
                      loading.scorecards ? "animate-spin mr-1" : "mr-1"
                    }
                  />{" "}
                  {t("Refresh")}
                </UiButton>
              </div>
            </div>

            {scorecards.filter(
              (s) => s.rating === "POOR" || s.rating === "BELOW_AVERAGE",
            ).length > 0 && (
              <UiAlert
                role="alert"
                className="mt-4 text-sm text-rose-800 bg-rose-50 border-rose-200 p-3"
              >
                <AlertTriangle size={16} className="inline-block mr-1" />
                {t("{count} drivers need attention (Poor/Below Average)", {
                  count: scorecards.filter(
                    (s) => s.rating === "POOR" || s.rating === "BELOW_AVERAGE",
                  ).length,
                })}
              </UiAlert>
            )}

            <div className="mt-4 overflow-x-auto">
              <UiTable className="w-full min-w-[1300px] text-left text-sm">
                <UiTableHead className="bg-slate-50 text-xs text-slate-500">
                  <UiTableRow>
                    {[
                      "Driver",
                      "Period",
                      "Score",
                      "Rating",
                      "Safety",
                      "Fuel Eff.",
                      "On-Time",
                      "Trips",
                      "KM",
                      "Hours",
                      "Bonus",
                      "Calculated",
                      "Actions",
                    ].map((x) => (
                      <UiTh key={x} className="px-4 py-3 font-semibold">
                        {x}
                      </UiTh>
                    ))}
                  </UiTableRow>
                </UiTableHead>
                <UiTableBody>
                  {loading.scorecards ? (
                    <UiTableRow>
                      <UiTd
                        colSpan={13}
                        className="px-4 py-8 text-center text-slate-400"
                      >
                        <RefreshCw size={20} className="animate-spin mx-auto" />
                      </UiTd>
                    </UiTableRow>
                  ) : scorecards.length === 0 ? (
                    <UiTableRow>
                      <UiTd
                        colSpan={13}
                        className="px-4 py-8 text-center text-slate-400"
                      >
                        {t("No scorecards found")}
                      </UiTd>
                    </UiTableRow>
                  ) : (
                    scorecards.map((scorecard) => (
                      <UiTableRow
                        key={scorecard.id}
                        className="border-t border-line"
                      >
                        <UiTd className="px-4 py-3">
                          <div className="font-medium">
                            {scorecard.driver.name}
                          </div>
                          <div className="text-xs text-slate-500">
                            {scorecard.driver.contact_phone}
                          </div>
                        </UiTd>
                        <UiTd className="px-4 py-3 text-sm">
                          {formatDate(scorecard.period_start)} -{" "}
                          {formatDate(scorecard.period_end)}
                        </UiTd>
                        <UiTd className="px-4 py-3 font-bold text-lg">
                          {Number(scorecard.overall_score).toFixed(1)}
                        </UiTd>
                        <UiTd className="px-4 py-3">
                          {getRatingBadge(scorecard.rating)}
                        </UiTd>
                        <UiTd className="px-4 py-3">
                          <div className="font-bold">
                            {Number(scorecard.safety_score).toFixed(1)}
                          </div>
                          <div className="text-xs text-slate-500">
                            {scorecard.total_safety_events} events
                          </div>
                        </UiTd>
                        <UiTd className="px-4 py-3">
                          <div className="font-bold">
                            {Number(scorecard.fuel_efficiency_kmpl).toFixed(1)}{" "}
                            km/l
                          </div>
                        </UiTd>
                        <UiTd className="px-4 py-3">
                          <div className="font-bold">
                            {Number(scorecard.on_time_delivery_rate).toFixed(1)}
                            %
                          </div>
                        </UiTd>
                        <UiTd className="px-4 py-3 text-sm">
                          {scorecard.total_trips}
                        </UiTd>
                        <UiTd className="px-4 py-3 text-sm">
                          {Number(scorecard.total_km).toLocaleString()}
                        </UiTd>
                        <UiTd className="px-4 py-3 text-sm">
                          {Number(scorecard.total_hours).toLocaleString()}
                        </UiTd>
                        <UiTd className="px-4 py-3">
                          {scorecard.bonus_eligible ? (
                            <UiBadge variant="success" className="text-xs">
                              {t("Eligible")}{" "}
                              {formatAmount(scorecard.bonus_amount)}
                            </UiBadge>
                          ) : (
                            <UiBadge variant="secondary" className="text-xs">
                              {t("Not Eligible")}
                            </UiBadge>
                          )}
                        </UiTd>
                        <UiTd className="px-4 py-3 text-sm">
                          {formatDate(scorecard.calculated_at)}
                        </UiTd>
                        <UiTd className="px-4 py-3">
                          <UiButton
                            onClick={() =>
                              calculateScorecard(scorecard.driver.id)
                            }
                            disabled={saving}
                            className="mr-1"
                          >
                            {t("Recalculate")}
                          </UiButton>
                        </UiTd>
                      </UiTableRow>
                    ))
                  )}
                </UiTableBody>
              </UiTable>
            </div>
          </UiSection>
        </UiTabPanel>

        {/* Safety Events Tab */}
        <UiTabPanel value="events">
          <UiSection className="rounded-xl border border-line bg-white p-5">
            <div className="flex items-center justify-between flex-wrap gap-3">
              <UiH2 className="text-sm font-bold">{t("Safety Events")}</UiH2>
              <div className="flex items-center gap-2">
                <UiLabel className="text-xs font-semibold">
                  {t("Type")}
                  <UiSelect
                    value={filters.eventType}
                    onChange={(e) =>
                      setFilters((prev) => ({
                        ...prev,
                        eventType: e.target.value,
                      }))
                    }
                    className="mt-1.5 min-w-[180px] rounded-lg border border-line bg-white px-3 text-sm"
                  >
                    <option value="">{t("All")}</option>
                    <option value="HARSH_BRAKING">{t("Harsh Braking")}</option>
                    <option value="HARSH_ACCELERATION">
                      {t("Harsh Acceleration")}
                    </option>
                    <option value="OVER_SPEEDING">{t("Over Speeding")}</option>
                    <option value="SHARP_TURN">{t("Sharp Turn")}</option>
                    <option value="LANE_DEVIATION">
                      {t("Lane Deviation")}
                    </option>
                    <option value="DISTRACTED_DRIVING">
                      {t("Distracted Driving")}
                    </option>
                    <option value="FATIGUE_ALERT">{t("Fatigue Alert")}</option>
                    <option value="SEATBELT_VIOLATION">
                      {t("Seatbelt Violation")}
                    </option>
                    <option value="PHONE_USAGE">{t("Phone Usage")}</option>
                  </UiSelect>
                </UiLabel>
                <UiLabel className="text-xs font-semibold">
                  {t("Period")}
                  <UiSelect
                    value={filters.days}
                    onChange={(e) =>
                      setFilters((prev) => ({ ...prev, days: e.target.value }))
                    }
                    className="mt-1.5 min-w-[120px] rounded-lg border border-line bg-white px-3 text-sm"
                  >
                    <option value="7">{t("7 days")}</option>
                    <option value="30">{t("30 days")}</option>
                    <option value="90">{t("90 days")}</option>
                  </UiSelect>
                </UiLabel>
                <UiButton
                  onClick={() => loadTabData("events")}
                  disabled={loading.events}
                  className="text-xs"
                >
                  <RefreshCw
                    size={14}
                    className={loading.events ? "animate-spin mr-1" : "mr-1"}
                  />{" "}
                  {t("Refresh")}
                </UiButton>
              </div>
            </div>

            <div className="mt-4 overflow-x-auto">
              <UiTable className="w-full min-w-[1100px] text-left text-sm">
                <UiTableHead className="bg-slate-50 text-xs text-slate-500">
                  <UiTableRow>
                    {[
                      "Driver",
                      "Vehicle",
                      "Type",
                      "Severity",
                      "Speed",
                      "G-Force",
                      "Duration",
                      "Time",
                      "Source",
                      "Location",
                    ].map((x) => (
                      <UiTh key={x} className="px-4 py-3 font-semibold">
                        {x}
                      </UiTh>
                    ))}
                  </UiTableRow>
                </UiTableHead>
                <UiTableBody>
                  {loading.events ? (
                    <UiTableRow>
                      <UiTd
                        colSpan={10}
                        className="px-4 py-8 text-center text-slate-400"
                      >
                        <RefreshCw size={20} className="animate-spin mx-auto" />
                      </UiTd>
                    </UiTableRow>
                  ) : events.length === 0 ? (
                    <UiTableRow>
                      <UiTd
                        colSpan={10}
                        className="px-4 py-8 text-center text-slate-400"
                      >
                        {t("No safety events found")}
                      </UiTd>
                    </UiTableRow>
                  ) : (
                    events.map((event) => (
                      <UiTableRow
                        key={event.id}
                        className="border-t border-line"
                      >
                        <UiTd className="px-4 py-3 font-medium">
                          {event.driver.name}
                        </UiTd>
                        <UiTd className="px-4 py-3 font-mono text-sm">
                          {event.vehicle.registration_number}
                        </UiTd>
                        <UiTd className="px-4 py-3">
                          {getEventTypeBadge(event.event_type)}
                        </UiTd>
                        <UiTd className="px-4 py-3">
                          {getSeverityBadge(event.severity)}
                        </UiTd>
                        <UiTd className="px-4 py-3 text-sm">
                          {event.speed_kmph ? `${event.speed_kmph} km/h` : "-"}
                        </UiTd>
                        <UiTd className="px-4 py-3 text-sm">
                          {event.g_force ? `${event.g_force}g` : "-"}
                        </UiTd>
                        <UiTd className="px-4 py-3 text-sm">
                          {event.duration_seconds
                            ? `${event.duration_seconds}s`
                            : "-"}
                        </UiTd>
                        <UiTd className="px-4 py-3 text-sm">
                          {formatDateTime(event.occurred_at)}
                        </UiTd>
                        <UiTd className="px-4 py-3">
                          <UiBadge variant="secondary" className="text-xs">
                            {event.source}
                          </UiBadge>
                        </UiTd>
                        <UiTd className="px-4 py-3 text-xs">
                          {event.latitude && event.longitude
                            ? `${event.latitude}, ${event.longitude}`
                            : "-"}
                        </UiTd>
                      </UiTableRow>
                    ))
                  )}
                </UiTableBody>
              </UiTable>
            </div>
          </UiSection>
        </UiTabPanel>

        {/* Bonuses Tab */}
        <UiTabPanel value="bonuses">
          <UiSection className="rounded-xl border border-line bg-white p-5">
            <div className="flex items-center justify-between flex-wrap gap-3">
              <UiH2 className="text-sm font-bold">{t("Driver Bonuses")}</UiH2>
              <div className="flex items-center gap-2">
                <UiLabel className="text-xs font-semibold">
                  {t("Status")}
                  <UiSelect
                    value={filters.status}
                    onChange={(e) =>
                      setFilters((prev) => ({
                        ...prev,
                        status: e.target.value,
                      }))
                    }
                    className="mt-1.5 min-w-[140px] rounded-lg border border-line bg-white px-3 text-sm"
                  >
                    <option value="">{t("All")}</option>
                    <option value="PENDING">{t("Pending")}</option>
                    <option value="APPROVED">{t("Approved")}</option>
                    <option value="PAID">{t("Paid")}</option>
                    <option value="REJECTED">{t("Rejected")}</option>
                  </UiSelect>
                </UiLabel>
                <UiButton
                  onClick={() => loadTabData("bonuses")}
                  disabled={loading.bonuses}
                  className="text-xs"
                >
                  <RefreshCw
                    size={14}
                    className={loading.bonuses ? "animate-spin mr-1" : "mr-1"}
                  />{" "}
                  {t("Refresh")}
                </UiButton>
              </div>
            </div>

            <div className="mt-4 overflow-x-auto">
              <UiTable className="w-full min-w-[1000px] text-left text-sm">
                <UiTableHead className="bg-slate-50 text-xs text-slate-500">
                  <UiTableRow>
                    {[
                      "Driver",
                      "Type",
                      "Amount",
                      "Status",
                      "Approved By",
                      "Approved At",
                      "Paid At",
                      "Ref",
                      "Actions",
                    ].map((x) => (
                      <UiTh key={x} className="px-4 py-3 font-semibold">
                        {x}
                      </UiTh>
                    ))}
                  </UiTableRow>
                </UiTableHead>
                <UiTableBody>
                  {loading.bonuses ? (
                    <UiTableRow>
                      <UiTd
                        colSpan={9}
                        className="px-4 py-8 text-center text-slate-400"
                      >
                        <RefreshCw size={20} className="animate-spin mx-auto" />
                      </UiTd>
                    </UiTableRow>
                  ) : bonuses.length === 0 ? (
                    <UiTableRow>
                      <UiTd
                        colSpan={9}
                        className="px-4 py-8 text-center text-slate-400"
                      >
                        {t("No bonuses found")}
                      </UiTd>
                    </UiTableRow>
                  ) : (
                    bonuses.map((bonus) => (
                      <UiTableRow
                        key={bonus.id}
                        className="border-t border-line"
                      >
                        <UiTd className="px-4 py-3 font-medium">
                          {bonus.driver.name}
                        </UiTd>
                        <UiTd className="px-4 py-3">
                          <UiBadge variant="secondary" className="text-xs">
                            {bonus.bonus_type}
                          </UiBadge>
                        </UiTd>
                        <UiTd className="px-4 py-3 font-semibold">
                          {formatAmount(bonus.amount)}
                        </UiTd>
                        <UiTd className="px-4 py-3">
                          {getBonusStatusBadge(bonus.status)}
                        </UiTd>
                        <UiTd className="px-4 py-3 text-sm">
                          {bonus.approved_by?.name || "-"}
                        </UiTd>
                        <UiTd className="px-4 py-3 text-sm">
                          {bonus.approved_at
                            ? formatDate(bonus.approved_at)
                            : "-"}
                        </UiTd>
                        <UiTd className="px-4 py-3 text-sm">
                          {bonus.paid_at ? formatDate(bonus.paid_at) : "-"}
                        </UiTd>
                        <UiTd className="px-4 py-3 font-mono text-xs">
                          {bonus.payment_reference || "-"}
                        </UiTd>
                        <UiTd className="px-4 py-3">
                          {bonus.status === "PENDING" && (
                            <>
                              <UiButton
                                onClick={() =>
                                  approveBonus(bonus.id, "approve")
                                }
                                className="mr-1"
                              >
                                {t("Approve")}
                              </UiButton>
                              <UiButton
                                onClick={() => approveBonus(bonus.id, "reject")}
                                className="ml-1"
                              >
                                {t("Reject")}
                              </UiButton>
                            </>
                          )}
                          {bonus.status === "APPROVED" && (
                            <UiButton
                              onClick={() => approveBonus(bonus.id, "pay")}
                              className="mr-1"
                            >
                              {t("Pay")}
                            </UiButton>
                          )}
                        </UiTd>
                      </UiTableRow>
                    ))
                  )}
                </UiTableBody>
              </UiTable>
            </div>
          </UiSection>
        </UiTabPanel>

        {/* Analytics Tab */}
        <UiTabPanel value="analytics">
          <UiSection className="rounded-xl border border-line bg-white p-5">
            <div className="flex items-center justify-between">
              <UiH2 className="text-sm font-bold">{t("Driver Analytics")}</UiH2>
              <div className="flex items-center gap-2">
                <UiLabel className="text-xs font-semibold">
                  {t("Period")}
                  <UiSelect
                    value={filters.period}
                    onChange={(e) =>
                      setFilters((prev) => ({
                        ...prev,
                        period: e.target.value,
                      }))
                    }
                    className="mt-1.5 min-w-[140px] rounded-lg border border-line bg-white px-3 text-sm"
                  >
                    <option value="WEEKLY">{t("Weekly")}</option>
                    <option value="MONTHLY">{t("Monthly")}</option>
                    <option value="QUARTERLY">{t("Quarterly")}</option>
                    <option value="YEARLY">{t("Yearly")}</option>
                  </UiSelect>
                </UiLabel>
                <UiButton
                  onClick={() => loadTabData("analytics")}
                  disabled={loading.analytics}
                  className="text-xs"
                >
                  <RefreshCw
                    size={14}
                    className={loading.analytics ? "animate-spin mr-1" : "mr-1"}
                  />{" "}
                  {t("Refresh")}
                </UiButton>
              </div>
            </div>

            {analytics && (
              <>
                <div className="mt-6 grid grid-cols-2 lg:grid-cols-4 gap-4">
                  <UiBox className="rounded-lg border border-line bg-slate-50 p-4">
                    <UiText className="text-xs text-slate-500">
                      {t("Top Driver")}
                    </UiText>
                    <UiText className="mt-1 text-2xl font-bold">
                      {analytics.top_drivers[0]?.driver?.name || "-"}
                    </UiText>
                    <UiText className="mt-1 text-sm text-slate-500">
                      Score:{" "}
                      {Number(
                        analytics.top_drivers[0]?.overall_score || 0,
                      ).toFixed(1)}
                    </UiText>
                  </UiBox>
                  <UiBox className="rounded-lg border border-line bg-slate-50 p-4">
                    <UiText className="text-xs text-slate-500">
                      {t("Best Safety")}
                    </UiText>
                    <UiText className="mt-1 text-2xl font-bold">
                      {analytics.safety_leaders[0]?.driver?.name || "-"}
                    </UiText>
                    <UiText className="mt-1 text-sm text-slate-500">
                      Safety:{" "}
                      {Number(
                        analytics.safety_leaders[0]?.safety_score || 0,
                      ).toFixed(1)}
                    </UiText>
                  </UiBox>
                  <UiBox className="rounded-lg border border-line bg-slate-50 p-4">
                    <UiText className="text-xs text-slate-500">
                      {t("Best Fuel Eff.")}
                    </UiText>
                    <UiText className="mt-1 text-2xl font-bold">
                      {analytics.fuel_leaders[0]?.driver?.name || "-"}
                    </UiText>
                    <UiText className="mt-1 text-sm text-slate-500">
                      {Number(
                        analytics.fuel_leaders[0]?.fuel_efficiency_kmpl || 0,
                      ).toFixed(1)}{" "}
                      km/l
                    </UiText>
                  </UiBox>
                  <UiBox className="rounded-lg border border-line bg-slate-50 p-4">
                    <UiText className="text-xs text-slate-500">
                      {t("Needs Attention")}
                    </UiText>
                    <UiText className="mt-1 text-2xl font-bold text-rose-600">
                      {analytics.bottom_drivers[0]?.driver?.name || "-"}
                    </UiText>
                    <UiText className="mt-1 text-sm text-slate-500">
                      Score:{" "}
                      {Number(
                        analytics.bottom_drivers[0]?.overall_score || 0,
                      ).toFixed(1)}
                    </UiText>
                  </UiBox>
                </div>

                <UiH2 className="mt-6 text-sm font-bold">
                  {t("Top Drivers")}
                </UiH2>
                <div className="mt-4 overflow-x-auto">
                  <UiTable className="w-full min-w-[1000px] text-left text-sm">
                    <UiTableHead className="bg-slate-50 text-xs text-slate-500">
                      <UiTableRow>
                        {[
                          "Rank",
                          "Driver",
                          "Overall",
                          "Rating",
                          "Safety",
                          "Fuel",
                          "On-Time",
                          "Trips",
                          "Bonus",
                        ].map((x) => (
                          <UiTh key={x} className="px-4 py-3 font-semibold">
                            {x}
                          </UiTh>
                        ))}
                      </UiTableRow>
                    </UiTableHead>
                    <UiTableBody>
                      {analytics.top_drivers.slice(0, 20).map((driver, i) => (
                        <UiTableRow
                          key={driver.id}
                          className="border-t border-line"
                        >
                          <UiTd className="px-4 py-3 font-bold">{i + 1}</UiTd>
                          <UiTd className="px-4 py-3 font-medium">
                            {driver.driver.name}
                          </UiTd>
                          <UiTd className="px-4 py-3 font-bold">
                            {Number(driver.overall_score).toFixed(1)}
                          </UiTd>
                          <UiTd className="px-4 py-3">
                            {getRatingBadge(driver.rating)}
                          </UiTd>
                          <UiTd className="px-4 py-3">
                            {Number(driver.safety_score).toFixed(1)}
                          </UiTd>
                          <UiTd className="px-4 py-3">
                            {Number(driver.fuel_efficiency_kmpl).toFixed(1)}{" "}
                            km/l
                          </UiTd>
                          <UiTd className="px-4 py-3">
                            {Number(driver.on_time_delivery_rate).toFixed(1)}%
                          </UiTd>
                          <UiTd className="px-4 py-3 text-sm">
                            {driver.total_trips}
                          </UiTd>
                          <UiTd className="px-4 py-3">
                            {driver.bonus_eligible ? (
                              <UiBadge variant="success" className="text-xs">
                                {formatAmount(driver.bonus_amount)}
                              </UiBadge>
                            ) : (
                              <UiBadge variant="secondary" className="text-xs">
                                {t("No")}
                              </UiBadge>
                            )}
                          </UiTd>
                        </UiTableRow>
                      ))}
                    </UiTableBody>
                  </UiTable>
                </div>

                <UiH2 className="mt-6 text-sm font-bold">
                  {t("Drivers Needing Attention")}
                </UiH2>
                <div className="mt-4 overflow-x-auto">
                  <UiTable className="w-full min-w-[1000px] text-left text-sm">
                    <UiTableHead className="bg-slate-50 text-xs text-slate-500">
                      <UiTableRow>
                        {[
                          "Rank",
                          "Driver",
                          "Overall",
                          "Rating",
                          "Safety",
                          "Fuel",
                          "On-Time",
                          "Trips",
                          "Issues",
                        ].map((x) => (
                          <UiTh key={x} className="px-4 py-3 font-semibold">
                            {x}
                          </UiTh>
                        ))}
                      </UiTableRow>
                    </UiTableHead>
                    <UiTableBody>
                      {analytics.bottom_drivers
                        .slice(0, 10)
                        .map((driver, i) => (
                          <UiTableRow
                            key={driver.id}
                            className="border-t border-line"
                          >
                            <UiTd className="px-4 py-3 font-bold text-rose-600">
                              {analytics.top_drivers.length + i + 1}
                            </UiTd>
                            <UiTd className="px-4 py-3 font-medium">
                              {driver.driver.name}
                            </UiTd>
                            <UiTd className="px-4 py-3 font-bold text-rose-600">
                              {Number(driver.overall_score).toFixed(1)}
                            </UiTd>
                            <UiTd className="px-4 py-3">
                              {getRatingBadge(driver.rating)}
                            </UiTd>
                            <UiTd className="px-4 py-3">
                              {Number(driver.safety_score).toFixed(1)}
                            </UiTd>
                            <UiTd className="px-4 py-3">
                              {Number(driver.fuel_efficiency_kmpl).toFixed(1)}{" "}
                              km/l
                            </UiTd>
                            <UiTd className="px-4 py-3">
                              {Number(driver.on_time_delivery_rate).toFixed(1)}%
                            </UiTd>
                            <UiTd className="px-4 py-3 text-sm">
                              {driver.total_trips}
                            </UiTd>
                            <UiTd className="px-4 py-3">
                              <UiBadge
                                variant="destructive"
                                className="text-xs"
                              >
                                {t("Review Required")}
                              </UiBadge>
                            </UiTd>
                          </UiTableRow>
                        ))}
                    </UiTableBody>
                  </UiTable>
                </div>
              </>
            )}
          </UiSection>
        </UiTabPanel>
      </UiTabs>
    </UiMain>
  );
}
