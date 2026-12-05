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
  AlertTriangle,
  Truck,
  User,
  Wrench,
  MapPin,
  Clock,
  Eye,
  Plus,
  Search,
  Filter,
  RefreshCw,
  Download,
  Shield,
  AlertCircle,
  CheckCircle,
  Settings,
  XCircle,
} from "lucide-react";

type Incident = {
  id: string;
  incident_number: string;
  incident_type: string;
  severity: string;
  status: string;
  vehicle: { id: string; registration_number: string } | null;
  driver: { id: string; name: string } | null;
  trip: { id: string; trip_number: string } | null;
  reported_by: { id: string; name: string } | null;
  assigned_mechanic_vendor: { id: string; name: string } | null;
  reported_at: string;
  occurred_at: string;
  latitude: string | null;
  longitude: string | null;
  address: string;
  description: string;
  damage_description: string;
  third_party_involved: boolean;
  police_report_filed: boolean;
  police_report_number: string;
  insurance_claim_initiated: boolean;
  insurance_claim_number: string;
  assigned_at: string | null;
  mechanic_arrived_at: string | null;
  resolved_at: string | null;
  resolution_notes: string;
  towing_cost: string;
  repair_cost_estimate: string;
  repair_cost_actual: string;
  downtime_hours: string;
  created_at: string;
};

type RoadsideVendor = {
  id: string;
  vendor: { id: string; name: string; phone: string; email: string };
  service_radius_km: number;
  services_offered: string[];
  available_24x7: boolean;
  response_time_sla_minutes: number;
};

export default function IncidentsPage() {
  const { t } = useLanguage();
  const [activeTab, setActiveTab] = useState("incidents");
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [vendors, setVendors] = useState<RoadsideVendor[]>([]);
  const [loading, setLoading] = useState<Record<string, boolean>>({});
  const [saving, setSaving] = useState(false);
  const [filters, setFilters] = useState({
    status: "",
    severity: "",
    type: "",
    vehicle: "",
    days: "30",
  });

  useEffect(() => {
    loadTabData(activeTab);
  }, [activeTab, filters]);

  async function loadTabData(tab: string) {
    setLoading((prev) => ({ ...prev, [tab]: true }));
    try {
      if (tab === "incidents") {
        const params = new URLSearchParams();
        if (filters.status) params.append("status", filters.status);
        if (filters.severity) params.append("severity", filters.severity);
        if (filters.type) params.append("type", filters.type);
        if (filters.vehicle) params.append("vehicle", filters.vehicle);
        if (filters.days) params.append("days", filters.days);
        const res = await apiFetch(`/fleet/incidents?${params.toString()}`);
        if (res.ok) setIncidents((await res.json()).results || []);
      } else if (tab === "vendors") {
        const res = await apiFetch("/fleet/roadside-vendors");
        if (res.ok) setVendors(await res.json());
      }
    } catch (e) {
      console.error("Failed to load:", e);
    } finally {
      setLoading((prev) => ({ ...prev, [tab]: false }));
    }
  }

  async function updateIncidentStatus(
    incidentId: string,
    status: string,
    resolutionNotes?: string,
  ) {
    setSaving(true);
    try {
      const body: any = { status };
      if (resolutionNotes) body.resolution_notes = resolutionNotes;
      const res = await apiFetch(`/fleet/incidents/${incidentId}`, {
        method: "PATCH",
        body: JSON.stringify(body),
      });
      if (res.ok) {
        showNotice(t("Incident updated"));
        loadTabData("incidents");
      }
    } catch (e) {
      showNotice(t("Failed to update incident"));
    } finally {
      setSaving(false);
    }
  }

  async function uploadAttachment(incidentId: string, file: File) {
    setSaving(true);
    try {
      const formData = new FormData();
      formData.append("files", file);
      const res = await apiFetch(`/fleet/incidents/${incidentId}/attachments`, {
        method: "POST",
        body: formData,
      });
      if (res.ok) {
        showNotice(t("Attachment uploaded"));
        loadTabData("incidents");
      }
    } catch (e) {
      showNotice(t("Upload failed"));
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

  function getStatusBadge(status: string) {
    const variants: Record<
      string,
      "default" | "success" | "warning" | "destructive" | "secondary"
    > = {
      REPORTED: "default",
      ASSIGNED: "secondary",
      EN_ROUTE: "warning",
      ON_SITE: "warning",
      RESOLVED: "success",
      CLOSED: "success",
      CANCELLED: "destructive",
    };
    return (
      <UiBadge variant={variants[status] || "default"}>{t(status)}</UiBadge>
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

  function getTypeBadge(type: string) {
    const variants: Record<
      string,
      "default" | "secondary" | "destructive" | "warning"
    > = {
      ACCIDENT: "destructive",
      BREAKDOWN: "secondary",
      FLAT_TYRE: "warning",
      FUEL_EMPTY: "warning",
      MECHANICAL: "secondary",
      ELECTRICAL: "secondary",
      OTHER: "default",
    };
    return <UiBadge variant={variants[type] || "default"}>{t(type)}</UiBadge>;
  }

  function formatDate(dateStr: string) {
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
      value: "incidents",
      label: t("Incidents & SOS"),
      icon: AlertTriangle,
      badge: incidents.filter(
        (i) =>
          i.status === "REPORTED" ||
          i.status === "ASSIGNED" ||
          i.status === "EN_ROUTE",
      ).length,
    },
    { value: "vendors", label: t("Roadside Vendors"), icon: Wrench },
  ];

  return (
    <UiMain className="w-full min-w-0 space-y-6 px-5 py-8">
      <UiHeader>
        <UiText className="text-xs font-bold uppercase tracking-[.14em] text-forest">
          {t("Fleet · Safety")}
        </UiText>
        <UiH1 className="mt-2 text-2xl font-bold">
          {t("Accident, Breakdown & SOS Management")}
        </UiH1>
        <UiText className="mt-1 text-sm text-slate-500">
          {t(
            "Emergency logging, roadside assistance dispatch, insurance tracking",
          )}
        </UiText>
      </UiHeader>

      <UiTabs value={activeTab} onValueChange={setActiveTab} className="w-full">
        <UiTabList aria-label="Incident Tabs" className="mb-6">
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

        {/* Incidents Tab */}
        <UiTabPanel value="incidents">
          <UiSection className="rounded-xl border border-line bg-white p-5">
            <div className="flex items-center justify-between flex-wrap gap-3">
              <UiH2 className="text-sm font-bold">{t("Incidents")}</UiH2>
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
                    <option value="REPORTED">{t("Reported")}</option>
                    <option value="ASSIGNED">{t("Assigned")}</option>
                    <option value="EN_ROUTE">{t("En Route")}</option>
                    <option value="ON_SITE">{t("On Site")}</option>
                    <option value="RESOLVED">{t("Resolved")}</option>
                    <option value="CLOSED">{t("Closed")}</option>
                  </UiSelect>
                </UiLabel>
                <UiLabel className="text-xs font-semibold">
                  {t("Severity")}
                  <UiSelect
                    value={filters.severity}
                    onChange={(e) =>
                      setFilters((prev) => ({
                        ...prev,
                        severity: e.target.value,
                      }))
                    }
                    className="mt-1.5 min-w-[140px] rounded-lg border border-line bg-white px-3 text-sm"
                  >
                    <option value="">{t("All")}</option>
                    <option value="LOW">{t("Low")}</option>
                    <option value="MEDIUM">{t("Medium")}</option>
                    <option value="HIGH">{t("High")}</option>
                    <option value="CRITICAL">{t("Critical")}</option>
                  </UiSelect>
                </UiLabel>
                <UiLabel className="text-xs font-semibold">
                  {t("Type")}
                  <UiSelect
                    value={filters.type}
                    onChange={(e) =>
                      setFilters((prev) => ({ ...prev, type: e.target.value }))
                    }
                    className="mt-1.5 min-w-[140px] rounded-lg border border-line bg-white px-3 text-sm"
                  >
                    <option value="">{t("All")}</option>
                    <option value="ACCIDENT">{t("Accident")}</option>
                    <option value="BREAKDOWN">{t("Breakdown")}</option>
                    <option value="FLAT_TYRE">{t("Flat Tyre")}</option>
                    <option value="FUEL_EMPTY">{t("Fuel Empty")}</option>
                    <option value="MECHANICAL">{t("Mechanical")}</option>
                    <option value="ELECTRICAL">{t("Electrical")}</option>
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
                  onClick={() => loadTabData("incidents")}
                  disabled={loading.incidents}
                  className="text-xs"
                >
                  <RefreshCw
                    size={14}
                    className={loading.incidents ? "animate-spin mr-1" : "mr-1"}
                  />{" "}
                  {t("Refresh")}
                </UiButton>
              </div>
            </div>

            {incidents.filter(
              (i) => i.severity === "CRITICAL" || i.severity === "HIGH",
            ).length > 0 && (
              <UiAlert
                role="alert"
                className="mt-4 text-sm text-rose-800 bg-rose-50 border-rose-200 p-3"
              >
                <AlertCircle size={16} className="inline-block mr-1" />
                {t("{count} high/critical severity incidents", {
                  count: incidents.filter(
                    (i) => i.severity === "CRITICAL" || i.severity === "HIGH",
                  ).length,
                })}
              </UiAlert>
            )}

            <div className="mt-4 overflow-x-auto">
              <UiTable className="w-full min-w-[1200px] text-left text-sm">
                <UiTableHead className="bg-slate-50 text-xs text-slate-500">
                  <UiTableRow>
                    {[
                      "Incident #",
                      "Type",
                      "Severity",
                      "Status",
                      "Vehicle",
                      "Driver",
                      "Occurred",
                      "Location",
                      "Assigned",
                      "Costs",
                      "Actions",
                    ].map((x) => (
                      <UiTh key={x} className="px-4 py-3 font-semibold">
                        {x}
                      </UiTh>
                    ))}
                  </UiTableRow>
                </UiTableHead>
                <UiTableBody>
                  {loading.incidents ? (
                    <UiTableRow>
                      <UiTd
                        colSpan={11}
                        className="px-4 py-8 text-center text-slate-400"
                      >
                        <RefreshCw size={20} className="animate-spin mx-auto" />
                      </UiTd>
                    </UiTableRow>
                  ) : incidents.length === 0 ? (
                    <UiTableRow>
                      <UiTd
                        colSpan={11}
                        className="px-4 py-8 text-center text-slate-400"
                      >
                        {t("No incidents found")}
                      </UiTd>
                    </UiTableRow>
                  ) : (
                    incidents.map((incident) => (
                      <UiTableRow
                        key={incident.id}
                        className="border-t border-line"
                      >
                        <UiTd className="px-4 py-3 font-mono text-xs">
                          {incident.incident_number}
                        </UiTd>
                        <UiTd className="px-4 py-3">
                          {getTypeBadge(incident.incident_type)}
                        </UiTd>
                        <UiTd className="px-4 py-3">
                          {getSeverityBadge(incident.severity)}
                        </UiTd>
                        <UiTd className="px-4 py-3">
                          {getStatusBadge(incident.status)}
                        </UiTd>
                        <UiTd className="px-4 py-3">
                          {incident.vehicle ? (
                            <span className="font-mono text-sm">
                              {incident.vehicle.registration_number}
                            </span>
                          ) : (
                            <span className="text-slate-400">-</span>
                          )}
                        </UiTd>
                        <UiTd className="px-4 py-3 text-sm">
                          {incident.driver?.name || "-"}
                        </UiTd>
                        <UiTd className="px-4 py-3 text-sm">
                          {formatDate(incident.occurred_at)}
                        </UiTd>
                        <UiTd className="px-4 py-3 text-xs">
                          {incident.address ? (
                            <span className="truncate block max-w-[150px]">
                              {incident.address}
                            </span>
                          ) : incident.latitude && incident.longitude ? (
                            <span>
                              {incident.latitude}, {incident.longitude}
                            </span>
                          ) : (
                            <span className="text-slate-400">-</span>
                          )}
                        </UiTd>
                        <UiTd className="px-4 py-3 text-sm">
                          {incident.assigned_mechanic_vendor ? (
                            <span className="text-emerald-600">
                              {incident.assigned_mechanic_vendor.name}
                            </span>
                          ) : incident.status === "REPORTED" ? (
                            <span className="text-amber-600">
                              {t("Unassigned")}
                            </span>
                          ) : (
                            <span className="text-slate-400">-</span>
                          )}
                        </UiTd>
                        <UiTd className="px-4 py-3 text-sm">
                          <div>Tow: {formatAmount(incident.towing_cost)}</div>
                          <div>
                            Est: {formatAmount(incident.repair_cost_estimate)}
                          </div>
                          <div>
                            Act: {formatAmount(incident.repair_cost_actual)}
                          </div>
                        </UiTd>
                        <UiTd className="px-4 py-3">
                          <UiIconButton
                            onClick={() => console.log("View", incident.id)}
                            aria-label={t("View")}
                            className="text-slate-400 hover:text-forest"
                          >
                            <Eye size={16} />
                          </UiIconButton>
                          {incident.status === "REPORTED" && (
                            <UiButton
                              onClick={() =>
                                updateIncidentStatus(incident.id, "ASSIGNED")
                              }
                              className="ml-1"
                            >
                              {t("Assign")}
                            </UiButton>
                          )}
                          {incident.status === "ASSIGNED" && (
                            <UiButton
                              onClick={() =>
                                updateIncidentStatus(incident.id, "EN_ROUTE")
                              }
                              className="ml-1"
                            >
                              {t("En Route")}
                            </UiButton>
                          )}
                          {incident.status === "EN_ROUTE" && (
                            <UiButton
                              onClick={() =>
                                updateIncidentStatus(incident.id, "ON_SITE")
                              }
                              className="ml-1"
                            >
                              {t("On Site")}
                            </UiButton>
                          )}
                          {(incident.status === "ON_SITE" ||
                            incident.status === "ASSIGNED") && (
                            <UiButton
                              onClick={() =>
                                updateIncidentStatus(incident.id, "RESOLVED")
                              }
                              className="ml-1"
                            >
                              {t("Resolve")}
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

        {/* Vendors Tab */}
        <UiTabPanel value="vendors">
          <UiSection className="rounded-xl border border-line bg-white p-5">
            <div className="flex items-center justify-between">
              <UiH2 className="text-sm font-bold">
                {t("Roadside Assistance Vendors")}
              </UiH2>
              <UiButton type="button" disabled className="text-xs">
                <Plus size={14} className="mr-1" /> {t("Add Vendor")}
              </UiButton>
            </div>

            <div className="mt-4 overflow-x-auto">
              <UiTable className="w-full min-w-[900px] text-left text-sm">
                <UiTableHead className="bg-slate-50 text-xs text-slate-500">
                  <UiTableRow>
                    {[
                      "Vendor",
                      "Phone",
                      "Email",
                      "Radius (km)",
                      "Services",
                      "24x7",
                      "SLA (min)",
                      "Status",
                      "Actions",
                    ].map((x) => (
                      <UiTh key={x} className="px-4 py-3 font-semibold">
                        {x}
                      </UiTh>
                    ))}
                  </UiTableRow>
                </UiTableHead>
                <UiTableBody>
                  {vendors.map((vendor) => (
                    <UiTableRow
                      key={vendor.id}
                      className="border-t border-line"
                    >
                      <UiTd className="px-4 py-3">
                        <div className="font-medium">{vendor.vendor.name}</div>
                      </UiTd>
                      <UiTd className="px-4 py-3">{vendor.vendor.phone}</UiTd>
                      <UiTd className="px-4 py-3">{vendor.vendor.email}</UiTd>
                      <UiTd className="px-4 py-3 text-sm">
                        {vendor.service_radius_km} km
                      </UiTd>
                      <UiTd className="px-4 py-3 text-xs">
                        {vendor.services_offered.map((s) => (
                          <UiBadge
                            key={s}
                            variant="secondary"
                            className="mr-1 text-xs"
                          >
                            {s}
                          </UiBadge>
                        ))}
                      </UiTd>
                      <UiTd className="px-4 py-3 text-center">
                        {vendor.available_24x7 ? (
                          <CheckCircle
                            size={16}
                            className="text-emerald-600 mx-auto"
                          />
                        ) : (
                          <XCircle
                            size={16}
                            className="text-rose-600 mx-auto"
                          />
                        )}
                      </UiTd>
                      <UiTd className="px-4 py-3 text-sm">
                        {vendor.response_time_sla_minutes} min
                      </UiTd>
                      <UiTd className="px-4 py-3">
                        <UiBadge variant="success">{t("Active")}</UiBadge>
                      </UiTd>
                      <UiTd className="px-4 py-3">
                        <UiIconButton
                          aria-label={t("Edit")}
                          className="text-slate-400 hover:text-forest"
                        >
                          <Settings size={16} />
                        </UiIconButton>
                      </UiTd>
                    </UiTableRow>
                  ))}
                </UiTableBody>
              </UiTable>
            </div>
          </UiSection>
        </UiTabPanel>
      </UiTabs>
    </UiMain>
  );
}
