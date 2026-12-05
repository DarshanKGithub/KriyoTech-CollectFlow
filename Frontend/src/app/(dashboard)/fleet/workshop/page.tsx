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
  Box,
  Package,
  AlertTriangle,
  Eye,
  Plus,
  Search,
  Filter,
  Download,
  RefreshCw,
  Settings,
  Truck,
  Wrench,
  Package2,
  CheckCircle,
  RotateCcw,
} from "lucide-react";

type SparePart = {
  id: string;
  part_number: string;
  oem_part_number: string;
  name: string;
  category: { id: string; name: string };
  uom: string;
  brand: string;
  min_stock_level: string;
  max_stock_level: string;
  reorder_level: string;
  reorder_quantity: string;
  standard_cost: string;
  selling_price: string;
  is_critical: boolean;
  is_active: boolean;
};

type PartCategory = {
  id: string;
  name: string;
  parent: { id: string; name: string } | null;
  created_at: string;
};

type Workshop = {
  id: string;
  name: string;
  code: string;
  address: string;
  city: string;
  state: string;
  pincode: string;
  contact_person: string;
  contact_phone: string;
  contact_email: string;
  gstin: string;
};

type WorkshopStock = {
  id: string;
  workshop_name: string;
  part_number: string;
  part_name: string;
  part_category: string;
  part_uom: string;
  quantity_on_hand: string;
  quantity_reserved: string;
  quantity_on_order: string;
  available_quantity: string;
  part_min_level: string;
  part_reorder_level: string;
  part_standard_cost: string;
  is_below_reorder: boolean;
  is_below_min: boolean;
};

type StockMovement = {
  id: string;
  workshop: { id: string; name: string };
  part: { id: string; part_number: string; name: string };
  movement_type: string;
  source_type: string;
  source_reference: string;
  quantity: string;
  unit_cost: string;
  reference_number: string;
  performed_by: { id: string; name: string } | null;
  created_at: string;
};

type StockAlert = {
  id: string;
  workshop: { id: string; name: string };
  part: { id: string; part_number: string; name: string };
  alert_type: string;
  status: string;
  current_quantity: string;
  threshold_quantity: string;
  message: string;
  acknowledged_by: { id: string; name: string } | null;
  acknowledged_at: string | null;
  created_at: string;
};

export default function WorkshopPage() {
  const { t } = useLanguage();
  const [activeTab, setActiveTab] = useState("stock");
  const [stock, setStock] = useState<WorkshopStock[]>([]);
  const [parts, setParts] = useState<SparePart[]>([]);
  const [categories, setCategories] = useState<PartCategory[]>([]);
  const [workshops, setWorkshops] = useState<Workshop[]>([]);
  const [movements, setMovements] = useState<StockMovement[]>([]);
  const [alerts, setAlerts] = useState<StockAlert[]>([]);
  const [loading, setLoading] = useState<Record<string, boolean>>({});
  const [saving, setSaving] = useState(false);
  const [filters, setFilters] = useState({
    workshop: "",
    part: "",
    status: "",
    type: "",
  });

  useEffect(() => {
    loadTabData(activeTab);
  }, [activeTab, filters]);

  async function loadTabData(tab: string) {
    setLoading((prev) => ({ ...prev, [tab]: true }));
    try {
      switch (tab) {
        case "stock":
          const st = await apiFetch(
            `/fleet/inventory/stock?workshop=${filters.workshop}&part=${filters.part}&low_stock=${filters.status === "low"}&critical=${filters.status === "critical"}`,
          );
          if (st.ok) setStock((await st.json()).results || []);
          break;
        case "parts":
          const pa = await apiFetch(`/fleet/parts?category=${filters.part}`);
          if (pa.ok) setParts((await pa.json()).results || []);
          break;
        case "categories":
          const ca = await apiFetch("/fleet/parts/categories");
          if (ca.ok) setCategories(await ca.json());
          break;
        case "workshops":
          const wo = await apiFetch("/fleet/workshops");
          if (wo.ok) setWorkshops(await wo.json());
          break;
        case "movements":
          const mo = await apiFetch(
            `/fleet/inventory/movements?workshop=${filters.workshop}&part=${filters.part}&type=${filters.type}`,
          );
          if (mo.ok) setMovements((await mo.json()).results || []);
          break;
        case "alerts":
          const al = await apiFetch(
            `/fleet/inventory/alerts?workshop=${filters.workshop}&status=${filters.status}`,
          );
          if (al.ok) setAlerts((await al.json()).results || []);
          break;
      }
    } catch (e) {
      console.error("Failed to load:", e);
    } finally {
      setLoading((prev) => ({ ...prev, [tab]: false }));
    }
  }

  async function handleAlertAction(
    alertId: string,
    action: "acknowledge" | "resolve",
  ) {
    setSaving(true);
    try {
      const res = await apiFetch(`/fleet/inventory/alerts/${alertId}`, {
        method: "POST",
        body: JSON.stringify({ action }),
      });
      if (res.ok) {
        showNotice(t("Alert updated"));
        loadTabData("alerts");
      }
    } catch (e) {
      showNotice(t("Failed to update alert"));
    } finally {
      setSaving(false);
    }
  }

  async function exportInventory() {
    try {
      const res = await apiFetch("/fleet/inventory/export");
      if (res.ok) {
        const blob = await res.blob();
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = `inventory_${new Date().toISOString().split("T")[0]}.csv`;
        a.click();
        URL.revokeObjectURL(url);
        showNotice(t("Inventory exported"));
      }
    } catch (e) {
      showNotice(t("Export failed"));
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
      OPEN: "destructive",
      ACKNOWLEDGED: "warning",
      RESOLVED: "success",
      AUTO_RESOLVED: "success",
      BELOW_MIN: "destructive",
      BELOW_REORDER: "warning",
      CRITICAL_PART: "destructive",
      OUT_OF_STOCK: "destructive",
      RECEIPT: "success",
      ISSUE: "secondary",
      RETURN: "success",
      ADJUSTMENT_IN: "default",
      ADJUSTMENT_OUT: "warning",
      TRANSFER_IN: "default",
      TRANSFER_OUT: "secondary",
      PHYSICAL_COUNT: "default",
    };
    return (
      <UiBadge variant={variants[status] || "default"}>{t(status)}</UiBadge>
    );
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
      value: "stock",
      label: t("Stock Levels"),
      icon: Package2,
      badge: stock.filter((s) => s.is_below_reorder || s.is_below_min).length,
    },
    { value: "parts", label: t("Parts Master"), icon: Package },
    { value: "categories", label: t("Categories"), icon: Settings },
    { value: "workshops", label: t("Workshops"), icon: Wrench },
    { value: "movements", label: t("Movements"), icon: RotateCcw },
    {
      value: "alerts",
      label: t("Alerts"),
      icon: AlertTriangle,
      badge: alerts.filter((a) => a.status === "OPEN").length,
    },
  ];

  return (
    <UiMain className="w-full min-w-0 space-y-6 px-5 py-8">
      <UiHeader>
        <UiText className="text-xs font-bold uppercase tracking-[.14em] text-forest">
          {t("Fleet · Assets")}
        </UiText>
        <UiH1 className="mt-2 text-2xl font-bold">
          {t("Workshop & Inventory Ledger")}
        </UiH1>
        <UiText className="mt-1 text-sm text-slate-500">
          {t("Track stock, auto-deduct on work orders, alert on low stock")}
        </UiText>
      </UiHeader>

      <UiTabs value={activeTab} onValueChange={setActiveTab} className="w-full">
        <UiTabList aria-label="Workshop Tabs" className="mb-6">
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

        {/* Stock Tab */}
        <UiTabPanel value="stock">
          <UiSection className="rounded-xl border border-line bg-white p-5">
            <div className="flex items-center justify-between flex-wrap gap-3">
              <UiH2 className="text-sm font-bold">
                {t("Workshop Stock Levels")}
              </UiH2>
              <div className="flex items-center gap-2">
                <UiLabel className="text-xs font-semibold">
                  {t("Workshop")}
                  <UiSelect
                    value={filters.workshop}
                    onChange={(e) =>
                      setFilters((prev) => ({
                        ...prev,
                        workshop: e.target.value,
                      }))
                    }
                    className="mt-1.5 min-w-[180px] rounded-lg border border-line bg-white px-3 text-sm"
                  >
                    <option value="">{t("All")}</option>
                    {workshops.map((w) => (
                      <option key={w.id} value={w.id}>
                        {w.name}
                      </option>
                    ))}
                  </UiSelect>
                </UiLabel>
                <UiLabel className="text-xs font-semibold">
                  {t("Filter")}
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
                    <option value="low">{t("Low Stock")}</option>
                    <option value="critical">{t("Critical")}</option>
                  </UiSelect>
                </UiLabel>
                <UiButton onClick={exportInventory} className="text-xs">
                  <Download size={14} className="mr-1" /> {t("Export CSV")}
                </UiButton>
                <UiButton
                  onClick={() => loadTabData("stock")}
                  disabled={loading.stock}
                  className="text-xs"
                >
                  <RefreshCw
                    size={14}
                    className={loading.stock ? "animate-spin mr-1" : "mr-1"}
                  />{" "}
                  {t("Refresh")}
                </UiButton>
              </div>
            </div>

            {stock.filter((s) => s.is_below_reorder || s.is_below_min).length >
              0 && (
              <UiAlert
                role="alert"
                className="mt-4 text-sm text-amber-800 bg-amber-50 border-amber-200 p-3"
              >
                <AlertTriangle size={16} className="inline-block mr-1" />
                {t("{count} items below reorder/minimum level", {
                  count: stock.filter(
                    (s) => s.is_below_reorder || s.is_below_min,
                  ).length,
                })}
              </UiAlert>
            )}

            <div className="mt-4 overflow-x-auto">
              <UiTable className="w-full min-w-[1100px] text-left text-sm">
                <UiTableHead className="bg-slate-50 text-xs text-slate-500">
                  <UiTableRow>
                    {[
                      "Workshop",
                      "Part No.",
                      "Part Name",
                      "Category",
                      "UOM",
                      "On Hand",
                      "Reserved",
                      "Available",
                      "Min",
                      "Reorder",
                      "Cost/Unit",
                      "Total Value",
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
                  {loading.stock ? (
                    <UiTableRow>
                      <UiTd
                        colSpan={14}
                        className="px-4 py-8 text-center text-slate-400"
                      >
                        <RefreshCw size={20} className="animate-spin mx-auto" />
                      </UiTd>
                    </UiTableRow>
                  ) : stock.length === 0 ? (
                    <UiTableRow>
                      <UiTd
                        colSpan={14}
                        className="px-4 py-8 text-center text-slate-400"
                      >
                        {t("No stock records found")}
                      </UiTd>
                    </UiTableRow>
                  ) : (
                    stock.map((item) => (
                      <UiTableRow
                        key={item.id}
                        className="border-t border-line"
                      >
                        <UiTd className="px-4 py-3 font-medium">
                          {item.workshop_name}
                        </UiTd>
                        <UiTd className="px-4 py-3 font-mono text-xs">
                          {item.part_number}
                        </UiTd>
                        <UiTd className="px-4 py-3">{item.part_name}</UiTd>
                        <UiTd className="px-4 py-3 text-xs">
                          {item.part_category}
                        </UiTd>
                        <UiTd className="px-4 py-3 text-sm">
                          {item.part_uom}
                        </UiTd>
                        <UiTd className="px-4 py-3 text-sm">
                          {Number(item.quantity_on_hand).toLocaleString()}
                        </UiTd>
                        <UiTd className="px-4 py-3 text-sm">
                          {Number(item.quantity_reserved).toLocaleString()}
                        </UiTd>
                        <UiTd className="px-4 py-3 font-semibold">
                          {Number(item.available_quantity).toLocaleString()}
                        </UiTd>
                        <UiTd className="px-4 py-3 text-sm">
                          {item.part_min_level}
                        </UiTd>
                        <UiTd className="px-4 py-3 text-sm">
                          {item.part_reorder_level}
                        </UiTd>
                        <UiTd className="px-4 py-3">
                          {formatAmount(item.part_standard_cost)}
                        </UiTd>
                        <UiTd className="px-4 py-3 font-semibold">
                          {formatAmount(
                            Number(item.available_quantity) *
                              Number(item.part_standard_cost),
                          )}
                        </UiTd>
                        <UiTd className="px-4 py-3">
                          {item.is_below_min ? (
                            <UiBadge variant="destructive" className="text-xs">
                              {t("Below Min")}
                            </UiBadge>
                          ) : item.is_below_reorder ? (
                            <UiBadge variant="warning" className="text-xs">
                              {t("Below Reorder")}
                            </UiBadge>
                          ) : (
                            <UiBadge variant="success" className="text-xs">
                              {t("OK")}
                            </UiBadge>
                          )}
                        </UiTd>
                        <UiTd className="px-4 py-3">
                          <UiIconButton
                            aria-label={t("View")}
                            className="text-slate-400 hover:text-forest"
                          >
                            <Eye size={16} />
                          </UiIconButton>
                        </UiTd>
                      </UiTableRow>
                    ))
                  )}
                </UiTableBody>
              </UiTable>
            </div>
          </UiSection>
        </UiTabPanel>

        {/* Parts Tab */}
        <UiTabPanel value="parts">
          <UiSection className="rounded-xl border border-line bg-white p-5">
            <div className="flex items-center justify-between">
              <UiH2 className="text-sm font-bold">
                {t("Spare Parts Master")}
              </UiH2>
              <UiButton type="button" disabled className="text-xs">
                <Plus size={14} className="mr-1" /> {t("Add Part")}
              </UiButton>
            </div>

            <div className="mt-4 overflow-x-auto">
              <UiTable className="w-full min-w-[1000px] text-left text-sm">
                <UiTableHead className="bg-slate-50 text-xs text-slate-500">
                  <UiTableRow>
                    {[
                      "Part No.",
                      "OEM No.",
                      "Name",
                      "Category",
                      "UOM",
                      "Brand",
                      "Min/Max/Reorder",
                      "Cost/Price",
                      "Critical",
                      "Status",
                    ].map((x) => (
                      <UiTh key={x} className="px-4 py-3 font-semibold">
                        {x}
                      </UiTh>
                    ))}
                  </UiTableRow>
                </UiTableHead>
                <UiTableBody>
                  {parts.map((part) => (
                    <UiTableRow key={part.id} className="border-t border-line">
                      <UiTd className="px-4 py-3 font-mono text-xs">
                        {part.part_number}
                      </UiTd>
                      <UiTd className="px-4 py-3 font-mono text-xs">
                        {part.oem_part_number || "-"}
                      </UiTd>
                      <UiTd className="px-4 py-3 font-medium">{part.name}</UiTd>
                      <UiTd className="px-4 py-3 text-sm">
                        {part.category.name}
                      </UiTd>
                      <UiTd className="px-4 py-3 text-sm">{part.uom}</UiTd>
                      <UiTd className="px-4 py-3 text-sm">
                        {part.brand || "-"}
                      </UiTd>
                      <UiTd className="px-4 py-3 text-xs">
                        Min: {part.min_stock_level} / Max:{" "}
                        {part.max_stock_level} / Reorder: {part.reorder_level}
                      </UiTd>
                      <UiTd className="px-4 py-3 text-sm">
                        {formatAmount(part.standard_cost)} /{" "}
                        {formatAmount(part.selling_price)}
                      </UiTd>
                      <UiTd className="px-4 py-3">
                        {part.is_critical ? (
                          <UiBadge variant="destructive" className="text-xs">
                            {t("Critical")}
                          </UiBadge>
                        ) : (
                          <UiBadge variant="default" className="text-xs">
                            {t("Normal")}
                          </UiBadge>
                        )}
                      </UiTd>
                      <UiTd className="px-4 py-3">
                        <UiBadge
                          variant={part.is_active ? "success" : "secondary"}
                        >
                          {part.is_active ? t("Active") : t("Inactive")}
                        </UiBadge>
                      </UiTd>
                    </UiTableRow>
                  ))}
                </UiTableBody>
              </UiTable>
            </div>
          </UiSection>
        </UiTabPanel>

        {/* Categories Tab */}
        <UiTabPanel value="categories">
          <UiSection className="rounded-xl border border-line bg-white p-5">
            <div className="flex items-center justify-between">
              <UiH2 className="text-sm font-bold">{t("Part Categories")}</UiH2>
              <UiButton type="button" disabled className="text-xs">
                <Plus size={14} className="mr-1" /> {t("Add Category")}
              </UiButton>
            </div>

            <div className="mt-4 overflow-x-auto">
              <UiTable className="w-full min-w-[600px] text-left text-sm">
                <UiTableHead className="bg-slate-50 text-xs text-slate-500">
                  <UiTableRow>
                    {["Name", "Parent", "Created", "Actions"].map((x) => (
                      <UiTh key={x} className="px-4 py-3 font-semibold">
                        {x}
                      </UiTh>
                    ))}
                  </UiTableRow>
                </UiTableHead>
                <UiTableBody>
                  {categories.map((cat) => (
                    <UiTableRow key={cat.id} className="border-t border-line">
                      <UiTd className="px-4 py-3 font-medium">{cat.name}</UiTd>
                      <UiTd className="px-4 py-3">
                        {cat.parent?.name || "-"}
                      </UiTd>
                      <UiTd className="px-4 py-3 text-sm">
                        {new Date(cat.created_at).toLocaleDateString()}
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

        {/* Workshops Tab */}
        <UiTabPanel value="workshops">
          <UiSection className="rounded-xl border border-line bg-white p-5">
            <div className="flex items-center justify-between">
              <UiH2 className="text-sm font-bold">{t("Workshops")}</UiH2>
              <UiButton type="button" disabled className="text-xs">
                <Plus size={14} className="mr-1" /> {t("Add Workshop")}
              </UiButton>
            </div>

            <div className="mt-4 overflow-x-auto">
              <UiTable className="w-full min-w-[800px] text-left text-sm">
                <UiTableHead className="bg-slate-50 text-xs text-slate-500">
                  <UiTableRow>
                    {[
                      "Code",
                      "Name",
                      "City",
                      "State",
                      "Contact",
                      "Phone",
                      "GSTIN",
                      "Actions",
                    ].map((x) => (
                      <UiTh key={x} className="px-4 py-3 font-semibold">
                        {x}
                      </UiTh>
                    ))}
                  </UiTableRow>
                </UiTableHead>
                <UiTableBody>
                  {workshops.map((w) => (
                    <UiTableRow key={w.id} className="border-t border-line">
                      <UiTd className="px-4 py-3 font-mono text-sm">
                        {w.code}
                      </UiTd>
                      <UiTd className="px-4 py-3 font-medium">{w.name}</UiTd>
                      <UiTd className="px-4 py-3">{w.city}</UiTd>
                      <UiTd className="px-4 py-3">{w.state}</UiTd>
                      <UiTd className="px-4 py-3">
                        {w.contact_person || "-"}
                      </UiTd>
                      <UiTd className="px-4 py-3">
                        {w.contact_phone || "-"}
                      </UiTd>
                      <UiTd className="px-4 py-3 font-mono text-xs">
                        {w.gstin || "-"}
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

        {/* Movements Tab */}
        <UiTabPanel value="movements">
          <UiSection className="rounded-xl border border-line bg-white p-5">
            <div className="flex items-center justify-between flex-wrap gap-3">
              <UiH2 className="text-sm font-bold">{t("Stock Movements")}</UiH2>
              <div className="flex items-center gap-2">
                <UiLabel className="text-xs font-semibold">
                  {t("Workshop")}
                  <UiSelect
                    value={filters.workshop}
                    onChange={(e) =>
                      setFilters((prev) => ({
                        ...prev,
                        workshop: e.target.value,
                      }))
                    }
                    className="mt-1.5 min-w-[180px] rounded-lg border border-line bg-white px-3 text-sm"
                  >
                    <option value="">{t("All")}</option>
                    {workshops.map((w) => (
                      <option key={w.id} value={w.id}>
                        {w.name}
                      </option>
                    ))}
                  </UiSelect>
                </UiLabel>
                <UiLabel className="text-xs font-semibold">
                  {t("Type")}
                  <UiSelect
                    value={filters.type}
                    onChange={(e) =>
                      setFilters((prev) => ({ ...prev, type: e.target.value }))
                    }
                    className="mt-1.5 min-w-[160px] rounded-lg border border-line bg-white px-3 text-sm"
                  >
                    <option value="">{t("All")}</option>
                    <option value="RECEIPT">{t("Receipt")}</option>
                    <option value="ISSUE">{t("Issue")}</option>
                    <option value="RETURN">{t("Return")}</option>
                    <option value="ADJUSTMENT_IN">{t("Adjustment In")}</option>
                    <option value="ADJUSTMENT_OUT">
                      {t("Adjustment Out")}
                    </option>
                    <option value="TRANSFER_IN">{t("Transfer In")}</option>
                    <option value="TRANSFER_OUT">{t("Transfer Out")}</option>
                    <option value="PHYSICAL_COUNT">
                      {t("Physical Count")}
                    </option>
                  </UiSelect>
                </UiLabel>
                <UiButton
                  onClick={() => loadTabData("movements")}
                  disabled={loading.movements}
                  className="text-xs"
                >
                  <RefreshCw
                    size={14}
                    className={loading.movements ? "animate-spin mr-1" : "mr-1"}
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
                      "Workshop",
                      "Part",
                      "Type",
                      "Source",
                      "Ref",
                      "Qty",
                      "Unit Cost",
                      "Ref No.",
                      "By",
                      "Date",
                    ].map((x) => (
                      <UiTh key={x} className="px-4 py-3 font-semibold">
                        {x}
                      </UiTh>
                    ))}
                  </UiTableRow>
                </UiTableHead>
                <UiTableBody>
                  {loading.movements ? (
                    <UiTableRow>
                      <UiTd
                        colSpan={10}
                        className="px-4 py-8 text-center text-slate-400"
                      >
                        <RefreshCw size={20} className="animate-spin mx-auto" />
                      </UiTd>
                    </UiTableRow>
                  ) : movements.length === 0 ? (
                    <UiTableRow>
                      <UiTd
                        colSpan={10}
                        className="px-4 py-8 text-center text-slate-400"
                      >
                        {t("No movements found")}
                      </UiTd>
                    </UiTableRow>
                  ) : (
                    movements.map((m) => (
                      <UiTableRow key={m.id} className="border-t border-line">
                        <UiTd className="px-4 py-3 font-medium">
                          {m.workshop.name}
                        </UiTd>
                        <UiTd className="px-4 py-3">
                          <div className="font-mono text-xs">
                            {m.part.part_number}
                          </div>
                          <div className="text-xs text-slate-500">
                            {m.part.name}
                          </div>
                        </UiTd>
                        <UiTd className="px-4 py-3">
                          {getStatusBadge(m.movement_type)}
                        </UiTd>
                        <UiTd className="px-4 py-3">
                          <UiBadge variant="secondary" className="text-xs">
                            {m.source_type}
                          </UiBadge>
                        </UiTd>
                        <UiTd className="px-4 py-3 font-mono text-xs">
                          {m.source_reference || "-"}
                        </UiTd>
                        <UiTd className="px-4 py-3 text-sm">
                          {m.movement_type.startsWith("ADJUSTMENT") ||
                          m.movement_type === "ISSUE"
                            ? "-"
                            : "+"}
                          {Number(m.quantity).toLocaleString()}
                        </UiTd>
                        <UiTd className="px-4 py-3">
                          {formatAmount(m.unit_cost)}
                        </UiTd>
                        <UiTd className="px-4 py-3 font-mono text-xs">
                          {m.reference_number || "-"}
                        </UiTd>
                        <UiTd className="px-4 py-3 text-sm">
                          {m.performed_by?.name || "System"}
                        </UiTd>
                        <UiTd className="px-4 py-3 text-sm">
                          {new Date(m.created_at).toLocaleString("en-IN", {
                            day: "2-digit",
                            month: "short",
                            hour: "2-digit",
                            minute: "2-digit",
                          })}
                        </UiTd>
                      </UiTableRow>
                    ))
                  )}
                </UiTableBody>
              </UiTable>
            </div>
          </UiSection>
        </UiTabPanel>

        {/* Alerts Tab */}
        <UiTabPanel value="alerts">
          <UiSection className="rounded-xl border border-line bg-white p-5">
            <div className="flex items-center justify-between flex-wrap gap-3">
              <UiH2 className="text-sm font-bold">{t("Stock Alerts")}</UiH2>
              <div className="flex items-center gap-2">
                <UiLabel className="text-xs font-semibold">
                  {t("Workshop")}
                  <UiSelect
                    value={filters.workshop}
                    onChange={(e) =>
                      setFilters((prev) => ({
                        ...prev,
                        workshop: e.target.value,
                      }))
                    }
                    className="mt-1.5 min-w-[180px] rounded-lg border border-line bg-white px-3 text-sm"
                  >
                    <option value="">{t("All")}</option>
                    {workshops.map((w) => (
                      <option key={w.id} value={w.id}>
                        {w.name}
                      </option>
                    ))}
                  </UiSelect>
                </UiLabel>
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
                    <option value="OPEN">{t("Open")}</option>
                    <option value="ACKNOWLEDGED">{t("Acknowledged")}</option>
                    <option value="RESOLVED">{t("Resolved")}</option>
                  </UiSelect>
                </UiLabel>
                <UiButton
                  onClick={() => loadTabData("alerts")}
                  disabled={loading.alerts}
                  className="text-xs"
                >
                  <RefreshCw
                    size={14}
                    className={loading.alerts ? "animate-spin mr-1" : "mr-1"}
                  />{" "}
                  {t("Refresh")}
                </UiButton>
              </div>
            </div>

            {alerts.filter((a) => a.status === "OPEN").length > 0 && (
              <UiAlert
                role="alert"
                className="mt-4 text-sm text-rose-800 bg-rose-50 border-rose-200 p-3"
              >
                <AlertTriangle size={16} className="inline-block mr-1" />
                {t("{count} open alerts requiring attention", {
                  count: alerts.filter((a) => a.status === "OPEN").length,
                })}
              </UiAlert>
            )}

            <div className="mt-4 overflow-x-auto">
              <UiTable className="w-full min-w-[900px] text-left text-sm">
                <UiTableHead className="bg-slate-50 text-xs text-slate-500">
                  <UiTableRow>
                    {[
                      "Workshop",
                      "Part",
                      "Type",
                      "Status",
                      "Current Qty",
                      "Threshold",
                      "Message",
                      "Acknowledged",
                      "Actions",
                    ].map((x) => (
                      <UiTh key={x} className="px-4 py-3 font-semibold">
                        {x}
                      </UiTh>
                    ))}
                  </UiTableRow>
                </UiTableHead>
                <UiTableBody>
                  {loading.alerts ? (
                    <UiTableRow>
                      <UiTd
                        colSpan={9}
                        className="px-4 py-8 text-center text-slate-400"
                      >
                        <RefreshCw size={20} className="animate-spin mx-auto" />
                      </UiTd>
                    </UiTableRow>
                  ) : alerts.length === 0 ? (
                    <UiTableRow>
                      <UiTd
                        colSpan={9}
                        className="px-4 py-8 text-center text-emerald-600"
                      >
                        <CheckCircle size={20} className="mx-auto mb-1" />{" "}
                        {t("No active alerts")}
                      </UiTd>
                    </UiTableRow>
                  ) : (
                    alerts.map((alert) => (
                      <UiTableRow
                        key={alert.id}
                        className="border-t border-line"
                      >
                        <UiTd className="px-4 py-3 font-medium">
                          {alert.workshop.name}
                        </UiTd>
                        <UiTd className="px-4 py-3">
                          <div className="font-mono text-xs">
                            {alert.part.part_number}
                          </div>
                          <div className="text-xs text-slate-500">
                            {alert.part.name}
                          </div>
                        </UiTd>
                        <UiTd className="px-4 py-3">
                          {getStatusBadge(alert.alert_type)}
                        </UiTd>
                        <UiTd className="px-4 py-3">
                          {getStatusBadge(alert.status)}
                        </UiTd>
                        <UiTd className="px-4 py-3 font-semibold">
                          {Number(alert.current_quantity).toLocaleString()}
                        </UiTd>
                        <UiTd className="px-4 py-3 text-sm">
                          {Number(alert.threshold_quantity).toLocaleString()}
                        </UiTd>
                        <UiTd className="px-4 py-3 text-xs text-slate-600 max-w-[200px] truncate">
                          {alert.message}
                        </UiTd>
                        <UiTd className="px-4 py-3 text-sm">
                          {alert.acknowledged_by?.name || "-"}
                        </UiTd>
                        <UiTd className="px-4 py-3">
                          {alert.status === "OPEN" && (
                            <>
                              <UiButton
                                onClick={() =>
                                  handleAlertAction(alert.id, "acknowledge")
                                }
                                className="mr-1"
                              >
                                {t("Acknowledge")}
                              </UiButton>
                              <UiButton
                                onClick={() =>
                                  handleAlertAction(alert.id, "resolve")
                                }
                              >
                                {t("Resolve")}
                              </UiButton>
                            </>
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
      </UiTabs>
    </UiMain>
  );
}
