"use client";
import { useLanguage } from "@/components/language-provider";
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
} from "@/components/product-ui";
import { Badge as UiBadge } from "@/components/ui/badge";
import { showNotice } from "@/components/product-dialogs";
import { useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";
import {
  Truck,
  FileText,
  ShieldCheck,
  AlertTriangle,
  Clock,
  Eye,
  Download,
  RefreshCw,
  CheckCircle,
  XCircle,
  Loader2,
  Car,
  IdCard,
  Search,
  Filter,
} from "lucide-react";

type EWayBillRow = {
  eway_bill_number: string;
  lr_number: string;
  vehicle_number: string;
  from_place: string;
  to_place: string;
  valid_until: string;
  hours_remaining: number;
  status: "VALID" | "EXPIRING" | "EXPIRED";
};

type EinvoiceRow = {
  invoice_number: string;
  irn: string;
  ack_no: string;
  ack_dt: string;
  status: "GENERATED" | "CANCELLED" | "PENDING";
  qr_code: string;
};

type GSTR2BMismatchRow = {
  supplier_gstin: string;
  supplier_name: string;
  invoice_number: string;
  invoice_date: string;
  invoice_value: number;
  itc_at_risk: number;
  reason: string;
};

type VehicleDocRow = {
  vehicle_id: string;
  registration_number: string;
  vehicle_type: string;
  rc_status: "VALID" | "EXPIRING" | "EXPIRED";
  tax_status: "VALID" | "EXPIRING" | "EXPIRED";
  permit_status: "VALID" | "EXPIRING" | "EXPIRED";
  fitness_status: "VALID" | "EXPIRING" | "EXPIRED";
  insurance_expiry: string;
  puc_expiry: string;
  issues: string[];
};

type DriverLicenseRow = {
  driver_id: string;
  driver_name: string;
  license_number: string;
  license_status: "VALID" | "EXPIRING" | "EXPIRED";
  badge_status: "VALID" | "EXPIRING" | "EXPIRED" | "N/A";
  expiry_date: string;
  badge_expiry: string;
  vehicle_classes: string[];
};

export default function ComplianceDashboard() {
  const { t } = useLanguage();
  const [activeTab, setActiveTab] = useState<
    "eway" | "einvoice" | "gstr2b" | "vehicle" | "driver"
  >("eway");

  // E-Way Bill state
  const [ewayBills, setEwayBills] = useState<EWayBillRow[]>([]);
  const [ewayLoading, setEwayLoading] = useState(false);

  // E-Invoice state
  const [einvoices, setEinvoices] = useState<EinvoiceRow[]>([]);
  const [einvoiceLoading, setEinvoiceLoading] = useState(false);

  // GSTR-2B state
  const [gstr2bMismatches, setGstr2bMismatches] = useState<GSTR2BMismatchRow[]>(
    [],
  );
  const [gstr2bLoading, setGstr2bLoading] = useState(false);
  const [gstr2bPeriod, setGstr2bPeriod] = useState(
    new Date().toISOString().slice(0, 7).replace("-", ""),
  );

  // Vehicle state
  const [vehicles, setVehicles] = useState<VehicleDocRow[]>([]);
  const [vehicleLoading, setVehicleLoading] = useState(false);

  // Driver state
  const [drivers, setDrivers] = useState<DriverLicenseRow[]>([]);
  const [driverLoading, setDriverLoading] = useState(false);

  useEffect(() => {
    loadTabData(activeTab);
  }, [activeTab, gstr2bPeriod]);

  async function loadTabData(tab: string) {
    switch (tab) {
      case "eway":
        await loadEwayBills();
        break;
      case "einvoice":
        await loadEinvoices();
        break;
      case "gstr2b":
        await loadGSTR2B();
        break;
      case "vehicle":
        await loadVehicles();
        break;
      case "driver":
        await loadDrivers();
        break;
    }
  }

  async function loadEwayBills() {
    setEwayLoading(true);
    try {
      const res = await apiFetch("/compliance/eway-bills");
      if (res.ok) {
        const data = await res.json();
        setEwayBills(data.results || []);
      }
    } catch (e) {
      console.error("Failed to load E-Way Bills:", e);
    } finally {
      setEwayLoading(false);
    }
  }

  async function loadEinvoices() {
    setEinvoiceLoading(true);
    try {
      const res = await apiFetch("/compliance/einvoices");
      if (res.ok) {
        const data = await res.json();
        setEinvoices(data.results || []);
      }
    } catch (e) {
      console.error("Failed to load E-Invoices:", e);
    } finally {
      setEinvoiceLoading(false);
    }
  }

  async function loadGSTR2B() {
    setGstr2bLoading(true);
    try {
      const res = await apiFetch(`/compliance/gstr2b?period=${gstr2bPeriod}`);
      if (res.ok) {
        const data = await res.json();
        setGstr2bMismatches(data.missing_in_gstr2b || []);
      }
    } catch (e) {
      console.error("Failed to load GSTR-2B:", e);
    } finally {
      setGstr2bLoading(false);
    }
  }

  async function loadVehicles() {
    setVehicleLoading(true);
    try {
      const res = await apiFetch("/compliance/vehicles");
      if (res.ok) {
        const data = await res.json();
        setVehicles(data.results || []);
      }
    } catch (e) {
      console.error("Failed to load vehicles:", e);
    } finally {
      setVehicleLoading(false);
    }
  }

  async function loadDrivers() {
    setDriverLoading(true);
    try {
      const res = await apiFetch("/compliance/drivers");
      if (res.ok) {
        const data = await res.json();
        setDrivers(data.results || []);
      }
    } catch (e) {
      console.error("Failed to load drivers:", e);
    } finally {
      setDriverLoading(false);
    }
  }

  async function verifyVehicle(registrationNumber: string) {
    try {
      const res = await apiFetch("/compliance/verify-vehicle", {
        method: "POST",
        body: JSON.stringify({ registration_number: registrationNumber }),
      });
      if (res.ok) {
        const data = await res.json();
        showNotice(
          data.status === "ok"
            ? "Vehicle verification complete"
            : "Verification failed",
        );
        await loadVehicles();
      }
    } catch (e) {
      showNotice("Verification failed");
    }
  }

  async function verifyDriver(licenseNumber: string) {
    try {
      const res = await apiFetch("/compliance/verify-driver", {
        method: "POST",
        body: JSON.stringify({ license_number: licenseNumber }),
      });
      if (res.ok) {
        const data = await res.json();
        showNotice(
          data.status === "ok"
            ? "Driver verification complete"
            : "Verification failed",
        );
        await loadDrivers();
      }
    } catch (e) {
      showNotice("Verification failed");
    }
  }

  function getStatusBadge(status: string) {
    const variants: Record<
      string,
      "default" | "destructive" | "secondary" | "outline"
    > = {
      VALID: "default",
      EXPIRING: "secondary",
      EXPIRED: "destructive",
      GENERATED: "default",
      CANCELLED: "destructive",
      PENDING: "secondary",
      "N/A": "outline",
    };
    return (
      <UiBadge variant={variants[status] || "default"}>{t(status)}</UiBadge>
    );
  }

  function formatHours(hours: number) {
    if (hours < 1) return `${Math.round(hours * 60)} min`;
    return `${hours.toFixed(1)} hrs`;
  }

  const tabs = [
    {
      value: "eway",
      label: t("E-Way Bill"),
      icon: Truck,
      badge: ewayBills.filter((b) => b.status !== "VALID").length,
    },
    {
      value: "einvoice",
      label: t("E-Invoice"),
      icon: FileText,
      badge: einvoices.filter((i) => i.status === "PENDING").length,
    },
    {
      value: "gstr2b",
      label: t("GSTR-2B ITC"),
      icon: ShieldCheck,
      badge: gstr2bMismatches.length,
    },
    {
      value: "vehicle",
      label: t("Vehicles"),
      icon: Car,
      badge: vehicles.filter(
        (v) =>
          v.rc_status !== "VALID" ||
          v.tax_status !== "VALID" ||
          v.permit_status !== "VALID" ||
          v.fitness_status !== "VALID",
      ).length,
    },
    {
      value: "driver",
      label: t("Drivers"),
      icon: IdCard,
      badge: drivers.filter(
        (d) =>
          d.license_status !== "VALID" ||
          d.badge_status === "EXPIRING" ||
          d.badge_status === "EXPIRED",
      ).length,
    },
  ];

  return (
    <UiMain className="w-full min-w-0 space-y-6 px-5 py-8">
      <UiHeader>
        <UiText className="text-xs font-bold uppercase tracking-[.14em] text-forest">
          {t("Compliance Automation")}
        </UiText>
        <UiH1 className="mt-2 text-2xl font-bold">
          {t("Statutory & Compliance Dashboard")}
        </UiH1>
        <UiText className="mt-1 text-sm text-slate-500">
          {t(
            "Monitor E-Way Bills, E-Invoices, GSTR-2B, Vehicle & Driver compliance",
          )}
        </UiText>
      </UiHeader>

      <UiTabs
        value={activeTab}
        onValueChange={(v: string) =>
          setActiveTab(
            v as "eway" | "einvoice" | "gstr2b" | "vehicle" | "driver",
          )
        }
        className="w-full"
      >
        <UiTabList aria-label="Compliance Tabs" className="mb-6">
          {tabs.map((tab) => (
            <UiTab
              key={tab.value}
              value={tab.value}
              className="flex items-center gap-2"
            >
              <tab.icon size={16} />
              <span>{tab.label}</span>
              {tab.badge > 0 && (
                <UiBadge variant="destructive" className="ml-1">
                  {tab.badge}
                </UiBadge>
              )}
            </UiTab>
          ))}
        </UiTabList>

        {/* E-Way Bill Tab */}
        <UiTabPanel value="eway">
          <UiSection className="rounded-xl border border-line bg-white p-5">
            <div className="flex items-center justify-between">
              <UiH2 className="text-sm font-bold">
                {t("Active E-Way Bills")}
              </UiH2>
              <div className="flex items-center gap-2">
                <UiButton
                  onClick={loadEwayBills}
                  disabled={ewayLoading}
                  className="text-xs"
                >
                  <RefreshCw
                    size={14}
                    className={ewayLoading ? "animate-spin mr-1" : "mr-1"}
                  />{" "}
                  {t("Refresh")}
                </UiButton>
              </div>
            </div>
            <UiText className="mt-1 text-xs text-slate-500">
              {t(
                "Auto-calculated distance from pincodes. Alerts 4 hours before expiry.",
              )}
            </UiText>

            <div className="mt-4 overflow-x-auto">
              <UiTable className="w-full min-w-[900px] text-left text-sm">
                <UiTableHead className="bg-slate-50 text-xs text-slate-500">
                  <UiTableRow>
                    {[
                      "E-Way Bill No",
                      "LR Number",
                      "Vehicle",
                      "From → To",
                      "Valid Until",
                      "Hours Left",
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
                  {ewayLoading ? (
                    <UiTableRow>
                      <UiTd
                        colSpan={8}
                        className="px-4 py-8 text-center text-slate-400"
                      >
                        <Loader2 size={20} className="animate-spin mx-auto" />
                      </UiTd>
                    </UiTableRow>
                  ) : ewayBills.length === 0 ? (
                    <UiTableRow>
                      <UiTd
                        colSpan={8}
                        className="px-4 py-8 text-center text-slate-400"
                      >
                        {t("No active E-Way Bills")}
                      </UiTd>
                    </UiTableRow>
                  ) : (
                    ewayBills.map((row) => (
                      <UiTableRow
                        key={row.eway_bill_number}
                        className="border-t border-line"
                      >
                        <UiTd className="px-4 py-3 font-mono text-xs">
                          {row.eway_bill_number}
                        </UiTd>
                        <UiTd className="px-4 py-3 font-medium">
                          {row.lr_number}
                        </UiTd>
                        <UiTd className="px-4 py-3 font-mono">
                          {row.vehicle_number || "-"}
                        </UiTd>
                        <UiTd className="px-4 py-3 text-sm">
                          {row.from_place} → {row.to_place}
                        </UiTd>
                        <UiTd className="px-4 py-3 text-sm">
                          {new Date(row.valid_until).toLocaleString()}
                        </UiTd>
                        <UiTd className="px-4 py-3">
                          <UiSpan
                            className={
                              row.status === "EXPIRING"
                                ? "text-amber-600 font-semibold"
                                : row.status === "EXPIRED"
                                  ? "text-rose-600 font-semibold"
                                  : "text-emerald-600"
                            }
                          >
                            {formatHours(row.hours_remaining)}
                          </UiSpan>
                        </UiTd>
                        <UiTd className="px-4 py-3">
                          {getStatusBadge(row.status)}
                        </UiTd>
                        <UiTd className="px-4 py-3">
                          <UiButton
                            className="p-1 text-slate-400 hover:text-forest"
                            title={t("View details")}
                          >
                            <Eye size={16} />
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

        {/* E-Invoice Tab */}
        <UiTabPanel value="einvoice">
          <UiSection className="rounded-xl border border-line bg-white p-5">
            <div className="flex items-center justify-between">
              <UiH2 className="text-sm font-bold">
                {t("E-Invoice (IRN) Status")}
              </UiH2>
              <UiButton
                onClick={loadEinvoices}
                disabled={einvoiceLoading}
                className="text-xs"
              >
                <RefreshCw
                  size={14}
                  className={einvoiceLoading ? "animate-spin mr-1" : "mr-1"}
                />{" "}
                {t("Refresh")}
              </UiButton>
            </div>
            <UiText className="mt-1 text-xs text-slate-500">
              {t(
                "IRN & QR Code generated via IRP. QR contains signed invoice data.",
              )}
            </UiText>

            <div className="mt-4 overflow-x-auto">
              <UiTable className="w-full min-w-[900px] text-left text-sm">
                <UiTableHead className="bg-slate-50 text-xs text-slate-500">
                  <UiTableRow>
                    {[
                      "Invoice No",
                      "IRN",
                      "Ack No",
                      "Ack Date",
                      "Status",
                      "QR Code",
                      "Actions",
                    ].map((x) => (
                      <UiTh key={x} className="px-4 py-3 font-semibold">
                        {x}
                      </UiTh>
                    ))}
                  </UiTableRow>
                </UiTableHead>
                <UiTableBody>
                  {einvoiceLoading ? (
                    <UiTableRow>
                      <UiTd
                        colSpan={7}
                        className="px-4 py-8 text-center text-slate-400"
                      >
                        <Loader2 size={20} className="animate-spin mx-auto" />
                      </UiTd>
                    </UiTableRow>
                  ) : einvoices.length === 0 ? (
                    <UiTableRow>
                      <UiTd
                        colSpan={7}
                        className="px-4 py-8 text-center text-slate-400"
                      >
                        {t("No E-Invoices generated yet")}
                      </UiTd>
                    </UiTableRow>
                  ) : (
                    einvoices.map((row) => (
                      <UiTableRow
                        key={row.invoice_number}
                        className="border-t border-line"
                      >
                        <UiTd className="px-4 py-3 font-medium">
                          {row.invoice_number}
                        </UiTd>
                        <UiTd className="px-4 py-3 font-mono text-xs">
                          {row.irn}
                        </UiTd>
                        <UiTd className="px-4 py-3 text-sm">{row.ack_no}</UiTd>
                        <UiTd className="px-4 py-3 text-sm">
                          {new Date(row.ack_dt).toLocaleString()}
                        </UiTd>
                        <UiTd className="px-4 py-3">
                          {getStatusBadge(row.status)}
                        </UiTd>
                        <UiTd className="px-4 py-3">
                          {row.qr_code && (
                            <UiButton
                              className="p-1 text-forest"
                              title={t("View QR Code")}
                            >
                              <Eye size={16} />
                            </UiButton>
                          )}
                        </UiTd>
                        <UiTd className="px-4 py-3">
                          <UiButton
                            className="p-1 text-slate-400 hover:text-forest"
                            title={t("View details")}
                          >
                            <Eye size={16} />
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

        {/* GSTR-2B Tab */}
        <UiTabPanel value="gstr2b">
          <UiSection className="rounded-xl border border-line bg-white p-5">
            <div className="flex items-center justify-between flex-wrap gap-3">
              <UiH2 className="text-sm font-bold">
                {t("GSTR-2B ITC Matcher")}
              </UiH2>
              <div className="flex items-center gap-2">
                <UiLabel className="text-xs font-semibold">
                  {t("Return Period")}
                  <UiSelect
                    value={gstr2bPeriod}
                    onChange={(e) => setGstr2bPeriod(e.target.value)}
                    className="mt-1.5 min-w-[140px] rounded-lg border border-line bg-white px-3 text-sm"
                  >
                    {Array.from({ length: 24 }, (_, i) => {
                      const d = new Date();
                      d.setMonth(d.getMonth() - i - 1);
                      return d.toISOString().slice(0, 7).replace("-", "");
                    }).map((p) => (
                      <option key={p} value={p}>
                        {p.slice(2)}/{p.slice(0, 2)}
                      </option>
                    ))}
                  </UiSelect>
                </UiLabel>
                <UiButton
                  onClick={loadGSTR2B}
                  disabled={gstr2bLoading}
                  className="text-xs"
                >
                  <RefreshCw
                    size={14}
                    className={gstr2bLoading ? "animate-spin mr-1" : "mr-1"}
                  />{" "}
                  {t("Fetch & Match")}
                </UiButton>
              </div>
            </div>
            <UiText className="mt-1 text-xs text-slate-500">
              {t(
                "Compares booked supplier invoices against GSTR-2B. Flags missing invoices before payment release.",
              )}
            </UiText>

            {gstr2bMismatches.length > 0 && (
              <UiAlert
                role="alert"
                className="mt-4 text-sm text-amber-800 bg-amber-50 border-amber-200 p-3"
              >
                <AlertTriangle size={16} className="inline-block mr-1" />
                {t(
                  "Found {count} invoices missing in GSTR-2B. ITC at risk: ₹{amount}",
                  {
                    count: gstr2bMismatches.length,
                    amount: gstr2bMismatches
                      .reduce((sum, m) => sum + m.itc_at_risk, 0)
                      .toLocaleString("en-IN"),
                  },
                )}
              </UiAlert>
            )}

            <div className="mt-4 overflow-x-auto">
              <UiTable className="w-full min-w-[900px] text-left text-sm">
                <UiTableHead className="bg-slate-50 text-xs text-slate-500">
                  <UiTableRow>
                    {[
                      "Supplier GSTIN",
                      "Supplier Name",
                      "Invoice No",
                      "Invoice Date",
                      "Value",
                      "ITC at Risk",
                      "Reason",
                    ].map((x) => (
                      <UiTh key={x} className="px-4 py-3 font-semibold">
                        {x}
                      </UiTh>
                    ))}
                  </UiTableRow>
                </UiTableHead>
                <UiTableBody>
                  {gstr2bLoading ? (
                    <UiTableRow>
                      <UiTd
                        colSpan={7}
                        className="px-4 py-8 text-center text-slate-400"
                      >
                        <Loader2 size={20} className="animate-spin mx-auto" />
                      </UiTd>
                    </UiTableRow>
                  ) : gstr2bMismatches.length === 0 ? (
                    <UiTableRow>
                      <UiTd
                        colSpan={7}
                        className="px-4 py-8 text-center text-emerald-600"
                      >
                        <CheckCircle size={20} className="mx-auto mb-1" />{" "}
                        {t("All invoices matched - No ITC risk")}
                      </UiTd>
                    </UiTableRow>
                  ) : (
                    gstr2bMismatches.map((row, i) => (
                      <UiTableRow key={i} className="border-t border-line">
                        <UiTd className="px-4 py-3 font-mono text-xs">
                          {row.supplier_gstin}
                        </UiTd>
                        <UiTd className="px-4 py-3">{row.supplier_name}</UiTd>
                        <UiTd className="px-4 py-3 font-medium">
                          {row.invoice_number}
                        </UiTd>
                        <UiTd className="px-4 py-3 text-sm">
                          {new Date(row.invoice_date).toLocaleDateString()}
                        </UiTd>
                        <UiTd className="px-4 py-3 text-sm">
                          ₹{row.invoice_value.toLocaleString("en-IN")}
                        </UiTd>
                        <UiTd className="px-4 py-3 text-rose-600 font-semibold">
                          ₹{row.itc_at_risk.toLocaleString("en-IN")}
                        </UiTd>
                        <UiTd className="px-4 py-3 text-xs text-slate-600">
                          {row.reason}
                        </UiTd>
                      </UiTableRow>
                    ))
                  )}
                </UiTableBody>
              </UiTable>
            </div>
          </UiSection>
        </UiTabPanel>

        {/* Vehicle Tab */}
        <UiTabPanel value="vehicle">
          <UiSection className="rounded-xl border border-line bg-white p-5">
            <div className="flex items-center justify-between">
              <UiH2 className="text-sm font-bold">
                {t("Vehicle Document Compliance")}
              </UiH2>
              <UiButton
                onClick={loadVehicles}
                disabled={vehicleLoading}
                className="text-xs"
              >
                <RefreshCw
                  size={14}
                  className={vehicleLoading ? "animate-spin mr-1" : "mr-1"}
                />{" "}
                {t("Verify All")}
              </UiButton>
            </div>
            <UiText className="mt-1 text-xs text-slate-500">
              {t(
                "VAHAN integration: RC, Road Tax, Permit, Fitness, Insurance, PUC status.",
              )}
            </UiText>

            <div className="mt-4 overflow-x-auto">
              <UiTable className="w-full min-w-[1100px] text-left text-sm">
                <UiTableHead className="bg-slate-50 text-xs text-slate-500">
                  <UiTableRow>
                    {[
                      "Reg Number",
                      "Type",
                      "RC",
                      "Road Tax",
                      "Permit",
                      "Fitness",
                      "Insurance",
                      "PUC",
                      "Issues",
                      "Actions",
                    ].map((x) => (
                      <UiTh key={x} className="px-4 py-3 font-semibold">
                        {x}
                      </UiTh>
                    ))}
                  </UiTableRow>
                </UiTableHead>
                <UiTableBody>
                  {vehicleLoading ? (
                    <UiTableRow>
                      <UiTd
                        colSpan={10}
                        className="px-4 py-8 text-center text-slate-400"
                      >
                        <Loader2 size={20} className="animate-spin mx-auto" />
                      </UiTd>
                    </UiTableRow>
                  ) : vehicles.length === 0 ? (
                    <UiTableRow>
                      <UiTd
                        colSpan={10}
                        className="px-4 py-8 text-center text-slate-400"
                      >
                        {t("No vehicles found")}
                      </UiTd>
                    </UiTableRow>
                  ) : (
                    vehicles.map((row) => (
                      <UiTableRow
                        key={row.vehicle_id}
                        className="border-t border-line"
                      >
                        <UiTd className="px-4 py-3 font-mono text-sm">
                          {row.registration_number}
                        </UiTd>
                        <UiTd className="px-4 py-3 text-xs">
                          {row.vehicle_type}
                        </UiTd>
                        <UiTd className="px-4 py-3">
                          {getStatusBadge(row.rc_status)}
                        </UiTd>
                        <UiTd className="px-4 py-3">
                          {getStatusBadge(row.tax_status)}
                        </UiTd>
                        <UiTd className="px-4 py-3">
                          {getStatusBadge(row.permit_status)}
                        </UiTd>
                        <UiTd className="px-4 py-3">
                          {getStatusBadge(row.fitness_status)}
                        </UiTd>
                        <UiTd className="px-4 py-3 text-xs">
                          {row.insurance_expiry
                            ? new Date(
                                row.insurance_expiry,
                              ).toLocaleDateString()
                            : "-"}
                        </UiTd>
                        <UiTd className="px-4 py-3 text-xs">
                          {row.puc_expiry
                            ? new Date(row.puc_expiry).toLocaleDateString()
                            : "-"}
                        </UiTd>
                        <UiTd className="px-4 py-3">
                          {row.issues.length > 0 ? (
                            <UiBadge variant="destructive" className="text-xs">
                              {row.issues.length} issue(s)
                            </UiBadge>
                          ) : (
                            <UiBadge variant="default" className="text-xs">
                              {t("OK")}
                            </UiBadge>
                          )}
                        </UiTd>
                        <UiTd className="px-4 py-3">
                          <UiButton
                            className="p-1 text-slate-400 hover:text-forest"
                            onClick={() =>
                              verifyVehicle(row.registration_number)
                            }
                            title={t("Re-verify")}
                          >
                            <RefreshCw size={14} />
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

        {/* Driver Tab */}
        <UiTabPanel value="driver">
          <UiSection className="rounded-xl border border-line bg-white p-5">
            <div className="flex items-center justify-between">
              <UiH2 className="text-sm font-bold">
                {t("Driver License Compliance")}
              </UiH2>
              <UiButton
                onClick={loadDrivers}
                disabled={driverLoading}
                className="text-xs"
              >
                <RefreshCw
                  size={14}
                  className={driverLoading ? "animate-spin mr-1" : "mr-1"}
                />{" "}
                {t("Verify All")}
              </UiButton>
            </div>
            <UiText className="mt-1 text-xs text-slate-500">
              {t(
                "SARATHI integration: License validity, badge expiry, vehicle class endorsements.",
              )}
            </UiText>

            <div className="mt-4 overflow-x-auto">
              <UiTable className="w-full min-w-[900px] text-left text-sm">
                <UiTableHead className="bg-slate-50 text-xs text-slate-500">
                  <UiTableRow>
                    {[
                      "Driver",
                      "License No",
                      "License Status",
                      "Badge Status",
                      "Expiry Date",
                      "Badge Expiry",
                      "Classes",
                      "Actions",
                    ].map((x) => (
                      <UiTh key={x} className="px-4 py-3 font-semibold">
                        {x}
                      </UiTh>
                    ))}
                  </UiTableRow>
                </UiTableHead>
                <UiTableBody>
                  {driverLoading ? (
                    <UiTableRow>
                      <UiTd
                        colSpan={8}
                        className="px-4 py-8 text-center text-slate-400"
                      >
                        <Loader2 size={20} className="animate-spin mx-auto" />
                      </UiTd>
                    </UiTableRow>
                  ) : drivers.length === 0 ? (
                    <UiTableRow>
                      <UiTd
                        colSpan={8}
                        className="px-4 py-8 text-center text-slate-400"
                      >
                        {t("No drivers found")}
                      </UiTd>
                    </UiTableRow>
                  ) : (
                    drivers.map((row) => (
                      <UiTableRow
                        key={row.driver_id}
                        className="border-t border-line"
                      >
                        <UiTd className="px-4 py-3 font-medium">
                          {row.driver_name}
                        </UiTd>
                        <UiTd className="px-4 py-3 font-mono text-xs">
                          {row.license_number}
                        </UiTd>
                        <UiTd className="px-4 py-3">
                          {getStatusBadge(row.license_status)}
                        </UiTd>
                        <UiTd className="px-4 py-3">
                          {getStatusBadge(row.badge_status)}
                        </UiTd>
                        <UiTd className="px-4 py-3 text-sm">
                          {new Date(row.expiry_date).toLocaleDateString()}
                        </UiTd>
                        <UiTd className="px-4 py-3 text-sm">
                          {row.badge_expiry
                            ? new Date(row.badge_expiry).toLocaleDateString()
                            : "N/A"}
                        </UiTd>
                        <UiTd className="px-4 py-3 text-xs">
                          {row.vehicle_classes.join(", ")}
                        </UiTd>
                        <UiTd className="px-4 py-3">
                          <UiButton
                            className="p-1 text-slate-400 hover:text-forest"
                            onClick={() => verifyDriver(row.license_number)}
                            title={t("Re-verify")}
                          >
                            <RefreshCw size={14} />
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
      </UiTabs>
    </UiMain>
  );
}
