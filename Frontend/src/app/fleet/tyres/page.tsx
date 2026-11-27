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
    UiBadge,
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
    Truck,
    RotateCcw,
    Settings,
    BarChart2,
    AlertTriangle,
    Eye,
    Plus,
    Search,
    Filter,
    Download,
    RefreshCw,
} from "lucide-react";

type Tyre = {
    id: string;
    serial_number: string;
    brand: { id: string; name: string };
    model: { id: string; name: string; size: string };
    vehicle: { id: string; registration_number: string } | null;
    position: string;
    status: string;
    manufacture_date: string;
    original_tread_depth_mm: string;
    current_tread_depth_mm: string;
    retread_count: number;
    total_km_run: string;
    cost_per_km: string;
    purchase_cost: string;
    total_retread_cost: string;
};

type TyreBrand = {
    id: string;
    name: string;
    manufacturer: string;
};

type TyreModel = {
    id: string;
    brand: { id: string; name: string };
    name: string;
    size: string;
    original_tread_depth_mm: string;
    cost_new: string;
    cost_retread: string;
};

type TyreRotation = {
    id: string;
    vehicle: { id: string; registration_number: string };
    rotation_date: string;
    odometer_km: string;
    rotation_pattern: Record<string, string>;
};

type TyreRetread = {
    id: string;
    tyre: { id: string; serial_number: string; brand: { name: string }; model: { name: string } };
    retread_date: string;
    retread_number: number;
    tread_depth_before_mm: string;
    tread_depth_after_mm: string;
    retread_cost: string;
    retreader_name: string;
};

type TyreAnalytics = {
    brand_costs: Array<{
        "brand__name": string;
        avg_cost_per_km: number;
        total_tyres: number;
        total_km: number;
    }>;
    model_costs: Array<{
        "model__name": string;
        "model__size": string;
        "brand__name": string;
        avg_cost_per_km: number;
        total_tyres: number;
        total_km: number;
    }>;
    retread_stats: {
        total_retreads: number;
        total_cost: number;
        avg_cost: number;
    };
    rotation_due: Array<{
        vehicle: string;
        vehicle_reg: string;
        km_since_rotation: number;
        interval_km: number;
    }>;
    low_tread_tyres: Tyre[];
};

type TyreRotationSchedule = {
    id: string;
    name: string;
    vehicle_type: string;
    rotation_interval_km: number;
    rotation_pattern: Record<string, string>;
};

export default function TyresPage() {
    const { t } = useLanguage();
    const [activeTab, setActiveTab] = useState<"tyres" | "brands" | "models" | "rotations" | "retreads" | "schedules" | "analytics">("tyres");
    const [tyres, setTyres] = useState<Tyre[]>([]);
    const [brands, setBrands] = useState<TyreBrand[]>([]);
    const [models, setModels] = useState<TyreModel[]>([]);
    const [rotations, setRotations] = useState<TyreRotation[]>([]);
    const [retreads, setRetreads] = useState<TyreRetread[]>([]);
    const [schedules, setSchedules] = useState<TyreRotationSchedule[]>([]);
    const [analytics, setAnalytics] = useState<TyreAnalytics | null>(null);
    const [loading, setLoading] = useState<Record<string, boolean>>({});
    const [saving, setSaving] = useState(false);
    const [filters, setFilters] = useState({ status: "", brand: "", vehicle: "" });

    useEffect(() => {
        loadTabData(activeTab);
    }, [activeTab, filters]);

    async function loadTabData(tab: string) {
        setLoading(prev => ({ ...prev, [tab]: true }));
        try {
            switch (tab) {
                case "tyres":
                    const tr = await apiFetch(`/fleet/tyres?status=${filters.status}&brand=${filters.brand}`);
                    if (tr.ok) setTyres((await tr.json()).results || []);
                    break;
                case "brands":
                    const br = await apiFetch("/fleet/tyre/brands");
                    if (br.ok) setBrands(await br.json());
                    break;
                case "models":
                    const mo = await apiFetch("/fleet/tyre/models");
                    if (mo.ok) setModels(await mo.json());
                    break;
                case "rotations":
                    const ro = await apiFetch("/fleet/tyre/rotations");
                    if (ro.ok) setRotations(await ro.json());
                    break;
                case "retreads":
                    const rt = await apiFetch("/fleet/tyre/retreads");
                    if (rt.ok) setRetreads(await rt.json());
                    break;
                case "schedules":
                    const sc = await apiFetch("/fleet/tyre/rotation-schedules");
                    if (sc.ok) setSchedules(await sc.json());
                    break;
                case "analytics":
                    const an = await apiFetch("/fleet/tyre/analytics");
                    if (an.ok) setAnalytics(await an.json());
                    break;
            }
        } catch (e) {
            console.error("Failed to load:", e);
        } finally {
            setLoading(prev => ({ ...prev, [tab]: false }));
        }
    }

    async function createBrand(name: string, manufacturer: string) {
        setSaving(true);
        try {
            const res = await apiFetch("/fleet/tyre/brands", {
                method: "POST",
                body: JSON.stringify({ name, manufacturer }),
            });
            if (res.ok) {
                showNotice(t("Brand created"));
                loadTabData("brands");
            }
        } catch (e) {
            showNotice(t("Failed to create brand"));
        } finally {
            setSaving(false);
        }
    }

    async function createModel(data: any) {
        setSaving(true);
        try {
            const res = await apiFetch("/fleet/tyre/models", {
                method: "POST",
                body: JSON.stringify(data),
            });
            if (res.ok) {
                showNotice(t("Model created"));
                loadTabData("models");
            }
        } catch (e) {
            showNotice(t("Failed to create model"));
        } finally {
            setSaving(false);
        }
    }

    async function assignTyre(tyreId: string, vehicleId: string, position: string) {
        setSaving(true);
        try {
            const res = await apiFetch(`/fleet/tyres/${tyreId}/assign`, {
                method: "POST",
                body: JSON.stringify({ vehicle_id: vehicleId, position }),
            });
            if (res.ok) {
                showNotice(t("Tyre assigned"));
                loadTabData("tyres");
            }
        } catch (e) {
            showNotice(t("Failed to assign tyre"));
        } finally {
            setSaving(false);
        }
    }

    async function recordRotation(data: any) {
        setSaving(true);
        try {
            const res = await apiFetch("/fleet/tyre/rotations", {
                method: "POST",
                body: JSON.stringify(data),
            });
            if (res.ok) {
                showNotice(t("Rotation recorded"));
                loadTabData("rotations");
            }
        } catch (e) {
            showNotice(t("Failed to record rotation"));
        } finally {
            setSaving(false);
        }
    }

    async function recordRetread(data: any) {
        setSaving(true);
        try {
            const res = await apiFetch("/fleet/tyre/retreads", {
                method: "POST",
                body: JSON.stringify(data),
            });
            if (res.ok) {
                showNotice(t("Retread recorded"));
                loadTabData("retreads");
            }
        } catch (e) {
            showNotice(t("Failed to record retread"));
        } finally {
            setSaving(false);
        }
    }

    async function createSchedule(data: any) {
        setSaving(true);
        try {
            const res = await apiFetch("/fleet/tyre/rotation-schedules", {
                method: "POST",
                body: JSON.stringify(data),
            });
            if (res.ok) {
                showNotice(t("Schedule created"));
                loadTabData("schedules");
            }
        } catch (e) {
            showNotice(t("Failed to create schedule"));
        } finally {
            setSaving(false);
        }
    }

    function formatAmount(amount: string | number, currency = "INR") {
        return new Intl.NumberFormat("en-IN", { style: "currency", currency, minimumFractionDigits: 2 }).format(Number(amount));
    }

    function getStatusBadge(status: string) {
        const variants: Record<string, "default" | "success" | "warning" | "destructive" | "secondary"> = {
            NEW: "default",
            IN_USE: "success",
            RETREADED: "warning",
            DAMAGED: "destructive",
            SCRAPPED: "destructive",
            SPARE: "secondary",
        };
        return <UiBadge variant={variants[status] || "default"}>{t(status)}</UiBadge>;
    }

    function formatDate(dateStr: string) {
        return new Date(dateStr).toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" });
    }

    const tabs = [
        { value: "tyres", label: t("Tyres"), icon: Truck, badge: tyres.filter(t => t.status === "DAMAGED" || t.status === "SCRAPPED").length },
        { value: "brands", label: t("Brands"), icon: Settings },
        { value: "models", label: t("Models"), icon: Settings },
        { value: "rotations", label: t("Rotations"), icon: RotateCcw },
        { value: "retreads", label: t("Retreads"), icon: RotateCcw },
        { value: "schedules", label: t("Schedules"), icon: Settings },
        { value: "analytics", label: t("Analytics"), icon: BarChart2, badge: (analytics?.brand_costs?.filter(b => b.avg_cost_per_km > 5).length || 0) + (analytics?.low_tread_tyres?.length || 0) },
    ];

    return (
        <UiMain className="w-full min-w-0 space-y-6 px-5 py-8">
            <UiHeader>
                <UiText className="text-xs font-bold uppercase tracking-[.14em] text-forest">{t("Fleet · Assets")}</UiText>
                <UiH1 className="mt-2 text-2xl font-bold">{t("Tyre Lifecycle & Retreading")}</UiH1>
                <UiText className="mt-1 text-sm text-slate-500">{t("Track tyres by serial, position, rotations, retreads, and cost per km")}</UiText>
            </UiHeader>

            <UiTabs value={activeTab} onValueChange={setActiveTab} className="w-full">
                <UiTabList aria-label="Tyre Tabs" className="mb-6">
                    {tabs.map(tab => (
                        <UiTab key={tab.value} value={tab.value} className="flex items-center gap-2">
                            <tab.icon size={16} />
                            <span>{tab.label}</span>
                            {tab.badge > 0 && <UiBadge variant="destructive" className="ml-1">{tab.badge}</UiBadge>}
                        </UiTab>
                    ))}
                </UiTabList>

                {/* Tyres Tab */}
                <UiTabPanel value="tyres">
                    <UiSection className="rounded-xl border border-line bg-white p-5">
                        <div className="flex items-center justify-between flex-wrap gap-3">
                            <UiH2 className="text-sm font-bold">{t("Tyre Registry")}</UiH2>
                            <div className="flex items-center gap-2">
                                <UiLabel className="text-xs font-semibold">{t("Status")}
                                    <UiSelect value={filters.status} onChange={e => setFilters(prev => ({ ...prev, status: e.target.value }))} className="mt-1.5 min-w-[160px] rounded-lg border border-line bg-white px-3 text-sm">
                                        <option value="">{t("All")}</option>
                                        <option value="NEW">{t("New")}</option>
                                        <option value="IN_USE">{t("In Use")}</option>
                                        <option value="RETREADED">{t("Retreaded")}</option>
                                        <option value="DAMAGED">{t("Damaged")}</option>
                                        <option value="SCRAPPED">{t("Scrapped")}</option>
                                        <option value="SPARE">{t("Spare")}</option>
                                    </UiSelect>
                                </UiLabel>
                                <UiButton onClick={() => loadTabData("tyres")} disabled={loading.tyres} className="text-xs">
                                    <RefreshCw size={14} className={loading.tyres ? "animate-spin mr-1" : "mr-1"} /> {t("Refresh")}
                                </UiButton>
                            </div>
                        </div>

                        <div className="mt-4 overflow-x-auto">
                            <UiTable className="w-full min-w-[1100px] text-left text-sm">
                                <UiTableHead className="bg-slate-50 text-xs text-slate-500">
                                    <UiTableRow>
                                        {["Serial", "Brand/Model", "Vehicle", "Position", "Status", "Tread (mm)", "Retreads", "KM Run", "Cost/km", "Actions"].map(x => (
                                            <UiTh key={x} className="px-4 py-3 font-semibold">{x}</UiTh>
                                        ))}
                                    </UiTableRow>
                                </UiTableHead>
                                <UiTableBody>
                                    {loading.tyres ? (
                                        <UiTableRow>
                                            <UiTd colSpan={10} className="px-4 py-8 text-center text-slate-400">
                                                <RefreshCw size={20} className="animate-spin mx-auto" />
                                            </UiTd>
                                        </UiTableRow>
                                    ) : tyres.length === 0 ? (
                                        <UiTableRow>
                                            <UiTd colSpan={10} className="px-4 py-8 text-center text-slate-400">{t("No tyres found")}</UiTd>
                                        </UiTableRow>
                                    ) : (
                                        tyres.map(tyre => (
                                            <UiTableRow key={tyre.id} className="border-t border-line">
                                                <UiTd className="px-4 py-3 font-mono text-xs">{tyre.serial_number}</UiTd>
                                                <UiTd className="px-4 py-3">
                                                    <div className="font-medium">{tyre.brand.name} {tyre.model.name}</div>
                                                    <div className="text-xs text-slate-500">{tyre.model.size}</div>
                                                </UiTd>
                                                <UiTd className="px-4 py-3">
                                                    {tyre.vehicle ? (
                                                        <span className="font-mono text-sm">{tyre.vehicle.registration_number}</span>
                                                    ) : (
                                                        <span className="text-slate-400">{t("Unassigned")}</span>
                                                    )}
                                                </UiTd>
                                                <UiTd className="px-4 py-3 text-sm">{tyre.position || "-"}</UiTd>
                                                <UiTd className="px-4 py-3">{getStatusBadge(tyre.status)}</UiTd>
                                                <UiTd className="px-4 py-3 text-sm">
                                                    <span className={Number(tyre.current_tread_depth_mm) < 4 ? "text-rose-600 font-semibold" : ""}>
                                                        {tyre.current_tread_depth_mm} / {tyre.original_tread_depth_mm}
                                                    </span>
                                                </UiTd>
                                                <UiTd className="px-4 py-3 text-sm">{tyre.retread_count}</UiTd>
                                                <UiTd className="px-4 py-3 text-sm">{Number(tyre.total_km_run).toLocaleString()}</UiTd>
                                                <UiTd className="px-4 py-3 font-semibold">{formatAmount(tyre.cost_per_km)}/km</UiTd>
                                                <UiTd className="px-4 py-3">
                                                    <UiIconButton onClick={() => console.log("View", tyre.id)} aria-label={t("View")} className="text-slate-400 hover:text-forest">
                                                        <Eye size={16} />
                                                    </UiIconButton>
                                                    {tyre.status !== "IN_USE" && (
                                                        <UiIconButton onClick={() => console.log("Assign", tyre.id)} aria-label={t("Assign")} className="text-slate-400 hover:text-forest">
                                                            <Truck size={16} />
                                                        </UiIconButton>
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

                {/* Brands Tab */}
                <UiTabPanel value="brands">
                    <UiSection className="rounded-xl border border-line bg-white p-5">
                        <div className="flex items-center justify-between">
                            <UiH2 className="text-sm font-bold">{t("Tyre Brands")}</UiH2>
                            <UiButton onClick={() => setShowBrandForm(true)} className="text-xs">
                                <Plus size={14} className="mr-1" /> {t("Add Brand")}
                            </UiButton>
                        </div>

                        <div className="mt-4 overflow-x-auto">
                            <UiTable className="w-full min-w-[600px] text-left text-sm">
                                <UiTableHead className="bg-slate-50 text-xs text-slate-500">
                                    <UiTableRow>
                                        {["Name", "Manufacturer", "Created", "Actions"].map(x => (
                                            <UiTh key={x} className="px-4 py-3 font-semibold">{x}</UiTh>
                                        ))}
                                    </UiTableRow>
                                </UiTableHead>
                                <UiTableBody>
                                    {brands.map(brand => (
                                        <UiTableRow key={brand.id} className="border-t border-line">
                                            <UiTd className="px-4 py-3 font-medium">{brand.name}</UiTd>
                                            <UiTd className="px-4 py-3">{brand.manufacturer || "-"}</UiTd>
                                            <UiTd className="px-4 py-3 text-sm">{formatDate(brand.created_at)}</UiTd>
                                            <UiTd className="px-4 py-3">
                                                <UiIconButton aria-label={t("Edit")} className="text-slate-400 hover:text-forest"><Settings size={16} /></UiIconButton>
                                            </UiTd>
                                        </UiTableRow>
                                    ))}
                                </UiTableBody>
                            </UiTable>
                        </div>
                    </UiSection>
                </UiTabPanel>

                {/* Models Tab */}
                <UiTabPanel value="models">
                    <UiSection className="rounded-xl border border-line bg-white p-5">
                        <div className="flex items-center justify-between">
                            <UiH2 className="text-sm font-bold">{t("Tyre Models")}</UiH2>
                            <UiButton onClick={() => setShowModelForm(true)} className="text-xs">
                                <Plus size={14} className="mr-1" /> {t("Add Model")}
                            </UiButton>
                        </div>

                        <div className="mt-4 overflow-x-auto">
                            <UiTable className="w-full min-w-[800px] text-left text-sm">
                                <UiTableHead className="bg-slate-50 text-xs text-slate-500">
                                    <UiTableRow>
                                        {["Brand", "Model", "Size", "Tread (mm)", "Cost New", "Cost Retread", "Max Retreads", "Created"].map(x => (
                                            <UiTh key={x} className="px-4 py-3 font-semibold">{x}</UiTh>
                                        ))}
                                    </UiTableRow>
                                </UiTableHead>
                                <UiTableBody>
                                    {models.map(model => (
                                        <UiTableRow key={model.id} className="border-t border-line">
                                            <UiTd className="px-4 py-3">{model.brand.name}</UiTd>
                                            <UiTd className="px-4 py-3 font-medium">{model.name}</UiTd>
                                            <UiTd className="px-4 py-3 font-mono text-sm">{model.size}</UiTd>
                                            <UiTd className="px-4 py-3 text-sm">{model.original_tread_depth_mm} mm</UiTd>
                                            <UiTd className="px-4 py-3">{formatAmount(model.cost_new)}</UiTd>
                                            <UiTd className="px-4 py-3">{formatAmount(model.cost_retread)}</UiTd>
                                            <UiTd className="px-4 py-3 text-sm">{model.max_retreads_allowed}</UiTd>
                                            <UiTd className="px-4 py-3 text-sm">{formatDate(model.created_at)}</UiTd>
                                        </UiTableRow>
                                    ))}
                                </UiTableBody>
                            </UiTable>
                        </div>
                    </UiSection>
                </UiTabPanel>

                {/* Rotations Tab */}
                <UiTabPanel value="rotations">
                    <UiSection className="rounded-xl border border-line bg-white p-5">
                        <div className="flex items-center justify-between">
                            <UiH2 className="text-sm font-bold">{t("Tyre Rotations")}</UiH2>
                            <UiButton onClick={() => setShowRotationForm(true)} className="text-xs">
                                <Plus size={14} className="mr-1" /> {t("Record Rotation")}
                            </UiButton>
                        </div>

                        <div className="mt-4 overflow-x-auto">
                            <UiTable className="w-full min-w-[800px] text-left text-sm">
                                <UiTableHead className="bg-slate-50 text-xs text-slate-500">
                                    <UiTableRow>
                                        {["Vehicle", "Date", "Odometer", "Pattern", "Actions"].map(x => (
                                            <UiTh key={x} className="px-4 py-3 font-semibold">{x}</UiTh>
                                        ))}
                                    </UiTableRow>
                                </UiTableHead>
                                <UiTableBody>
                                    {rotations.map(rotation => (
                                        <UiTableRow key={rotation.id} className="border-t border-line">
                                            <UiTd className="px-4 py-3 font-mono text-sm">{rotation.vehicle.registration_number}</UiTd>
                                            <UiTd className="px-4 py-3 text-sm">{formatDate(rotation.rotation_date)}</UiTd>
                                            <UiTd className="px-4 py-3 font-mono text-sm">{Number(rotation.odometer_km).toLocaleString()} km</UiTd>
                                            <UiTd className="px-4 py-3 text-xs font-mono">
                                                {JSON.stringify(rotation.rotation_pattern)}
                                            </UiTd>
                                            <UiTd className="px-4 py-3">
                                                <UiIconButton aria-label={t("View")} className="text-slate-400 hover:text-forest"><Eye size={16} /></UiIconButton>
                                            </UiTd>
                                        </UiTableRow>
                                    ))}
                                </UiTableBody>
                            </UiTable>
                        </div>
                    </UiSection>
                </UiTabPanel>

                {/* Retreads Tab */}
                <UiTabPanel value="retreads">
                    <UiSection className="rounded-xl border border-line bg-white p-5">
                        <div className="flex items-center justify-between">
                            <UiH2 className="text-sm font-bold">{t("Tyre Retreads")}</UiH2>
                            <UiButton onClick={() => setShowRetreadForm(true)} className="text-xs">
                                <Plus size={14} className="mr-1" /> {t("Record Retread")}
                            </UiButton>
                        </div>

                        <div className="mt-4 overflow-x-auto">
                            <UiTable className="w-full min-w-[900px] text-left text-sm">
                                <UiTableHead className="bg-slate-50 text-xs text-slate-500">
                                    <UiTableRow>
                                        {["Tyre", "Date", "#", "Before (mm)", "After (mm)", "Cost", "Retreader", "Actions"].map(x => (
                                            <UiTh key={x} className="px-4 py-3 font-semibold">{x}</UiTh>
                                        ))}
                                    </UiTableRow>
                                </UiTableHead>
                                <UiTableBody>
                                    {retreads.map(retread => (
                                        <UiTableRow key={retread.id} className="border-t border-line">
                                            <UiTd className="px-4 py-3">
                                                <div className="font-medium">{retread.tyre.serial_number}</div>
                                                <div className="text-xs text-slate-500">{retread.tyre.brand.name} {retread.tyre.model.name}</div>
                                            </UiTd>
                                            <UiTd className="px-4 py-3 text-sm">{formatDate(retread.retread_date)}</UiTd>
                                            <UiTd className="px-4 py-3 text-sm">{retread.retread_number}</UiTd>
                                            <UiTd className="px-4 py-3 text-sm">{retread.tread_depth_before_mm} mm</UiTd>
                                            <UiTd className="px-4 py-3 text-sm">{retread.tread_depth_after_mm} mm</UiTd>
                                            <UiTd className="px-4 py-3">{formatAmount(retread.retread_cost)}</UiTd>
                                            <UiTd className="px-4 py-3 text-sm">{retread.retreader_name}</UiTd>
                                            <UiTd className="px-4 py-3">
                                                <UiIconButton aria-label={t("View")} className="text-slate-400 hover:text-forest"><Eye size={16} /></UiIconButton>
                                            </UiTd>
                                        </UiTableRow>
                                    ))}
                                </UiTableBody>
                            </UiTable>
                        </div>
                    </UiSection>
                </UiTabPanel>

                {/* Schedules Tab */}
                <UiTabPanel value="schedules">
                    <UiSection className="rounded-xl border border-line bg-white p-5">
                        <div className="flex items-center justify-between">
                            <UiH2 className="text-sm font-bold">{t("Rotation Schedules")}</UiH2>
                            <UiButton onClick={() => setShowScheduleForm(true)} className="text-xs">
                                <Plus size={14} className="mr-1" /> {t("Add Schedule")}
                            </UiButton>
                        </div>

                        <div className="mt-4 overflow-x-auto">
                            <UiTable className="w-full min-w-[700px] text-left text-sm">
                                <UiTableHead className="bg-slate-50 text-xs text-slate-500">
                                    <UiTableRow>
                                        {["Name", "Vehicle Type", "Interval (km)", "Pattern", "Status"].map(x => (
                                            <UiTh key={x} className="px-4 py-3 font-semibold">{x}</UiTh>
                                        ))}
                                    </UiTableRow>
                                </UiTableHead>
                                <UiTableBody>
                                    {schedules.map(schedule => (
                                        <UiTableRow key={schedule.id} className="border-t border-line">
                                            <UiTd className="px-4 py-3 font-medium">{schedule.name}</UiTd>
                                            <UiTd className="px-4 py-3">{schedule.vehicle_type}</UiTd>
                                            <UiTd className="px-4 py-3 font-mono text-sm">{schedule.rotation_interval_km.toLocaleString()} km</UiTd>
                                            <UiTd className="px-4 py-3 text-xs font-mono">
                                                {JSON.stringify(schedule.rotation_pattern)}
                                            </UiTd>
                                            <UiTd className="px-4 py-3">
                                                <UiBadge variant={schedule.is_active ? "success" : "secondary"}>{schedule.is_active ? t("Active") : t("Inactive")}</UiBadge>
                                            </UiTd>
                                        </UiTableRow>
                                    ))}
                                </UiTableBody>
                            </UiTable>
                        </div>
                    </UiSection>
                </UiTabPanel>

                {/* Analytics Tab */}
                <UiTabPanel value="analytics">
                    <UiSection className="rounded-xl border border-line bg-white p-5">
                        <div className="flex items-center justify-between">
                            <UiH2 className="text-sm font-bold">{t("Cost Analytics")}</UiH2>
                            <UiButton onClick={() => loadTabData("analytics")} disabled={loading.analytics} className="text-xs">
                                <RefreshCw size={14} className={loading.analytics ? "animate-spin mr-1" : "mr-1"} /> {t("Refresh")}
                            </UiButton>
                        </div>

                        {analytics && (
                            <>
                                <UiAlert role="info" className="mt-4 text-sm text-blue-700 bg-blue-50 border-blue-200 p-3">
                                    <AlertTriangle size={16} className="inline-block mr-1" />
                                    {t("Cost per km by brand. Lower is better. Highlighted brands need review.")}
                                </UiAlert>

                                <UiH2 className="mt-6 text-sm font-bold">{t("Cost per km by Brand")}</UiH2>
                                <div className="mt-4 overflow-x-auto">
                                    <UiTable className="w-full min-w-[700px] text-left text-sm">
                                        <UiTableHead className="bg-slate-50 text-xs text-slate-500">
                                            <UiTableRow>
                                                {["Brand", "Avg Cost/km", "Total Tyres", "Total KM", "Status"].map(x => (
                                                    <UiTh key={x} className="px-4 py-3 font-semibold">{x}</UiTh>
                                                ))}
                                            </UiTableRow>
                                            <UiTableBody>
                                                {analytics.brand_costs.map((b, i) => (
                                                    <UiTableRow key={i} className="border-t border-line">
                                                        <UiTd className="px-4 py-3 font-medium">{b["brand__name"]}</UiTd>
                                                        <UiTd className="px-4 py-3 font-semibold">{formatAmount(b.avg_cost_per_km)}/km</UiTd>
                                                        <UiTd className="px-4 py-3 text-sm">{b.total_tyres}</UiTd>
                                                        <UiTd className="px-4 py-3 text-sm">{b.total_km.toLocaleString()}</UiTd>
                                                        <UiTd className="px-4 py-3">
                                                            <UiBadge variant={b.avg_cost_per_km > 5 ? "destructive" : "success"}>
                                                                {b.avg_cost_per_km > 5 ? t("Review") : t("OK")}
                                                            </UiBadge>
                                                        </UiTd>
                                                    </UiTableRow>
                                                ))}
                                            </UiTableBody>
                                        </UiTable>
                                    </UiBox>
                                </div>

                                <UiH2 className="mt-6 text-sm font-bold">{t("Cost per km by Model")}</UiH2>
                                <div className="mt-4 overflow-x-auto">
                                    <UiTable className="w-full min-w-[800px] text-left text-sm">
                                        <UiTableHead className="bg-slate-50 text-xs text-slate-500">
                                            <UiTableRow>
                                                {["Brand", "Model", "Size", "Avg Cost/km", "Tyres", "Total KM"].map(x => (
                                                    <UiTh key={x} className="px-4 py-3 font-semibold">{x}</UiTh>
                                                ))}
                                            </UiTableRow>
                                            <UiTableBody>
                                                {analytics.model_costs.slice(0, 20).map((m, i) => (
                                                    <UiTableRow key={i} className="border-t border-line">
                                                        <UiTd className="px-4 py-3">{m["brand__name"]}</UiTd>
                                                        <UiTd className="px-4 py-3 font-medium">{m["model__name"]}</UiTd>
                                                        <UiTd className="px-4 py-3 font-mono text-sm">{m["model__size"]}</UiTd>
                                                        <UiTd className="px-4 py-3 font-semibold">{formatAmount(m.avg_cost_per_km)}/km</UiTd>
                                                        <UiTd className="px-4 py-3 text-sm">{m.total_tyres}</UiTd>
                                                        <UiTd className="px-4 py-3 text-sm">{m.total_km.toLocaleString()}</UiTd>
                                                    </UiTableRow>
                                                ))}
                                            </UiTableBody>
                                        </UiTable>
                                    </UiBox>
                                </div>

                                <UiH2 className="mt-6 text-sm font-bold">{t("Retread Statistics")}</UiH2>
                                <div className="mt-4 grid grid-cols-3 gap-4">
                                    <UiBox className="rounded-lg border border-line bg-slate-50 p-4">
                                        <UiText className="text-xs text-slate-500">{t("Total Retreads")}</UiText>
                                        <UiText className="mt-1 text-2xl font-bold">{analytics.retread_stats.total_retreads}</UiText>
                                    </UiBox>
                                    <UiBox className="rounded-lg border border-line bg-slate-50 p-4">
                                        <UiText className="text-xs text-slate-500">{t("Total Cost")}</UiText>
                                        <UiText className="mt-1 text-2xl font-bold">{formatAmount(analytics.retread_stats.total_cost)}</UiText>
                                    </UiBox>
                                    <UiBox className="rounded-lg border border-line bg-slate-50 p-4">
                                        <UiText className="text-xs text-slate-500">{t("Avg Cost/Retread")}</UiText>
                                        <UiText className="mt-1 text-2xl font-bold">{formatAmount(analytics.retread_stats.avg_cost)}</UiText>
                                    </UiBox>
                                </div>

                                {analytics.rotation_due.length > 0 && (
                                    <>
                                        <UiAlert role="alert" className="mt-6 text-sm text-amber-800 bg-amber-50 border-amber-200 p-3">
                                            <AlertTriangle size={16} className="inline-block mr-1" />
                                            {t("{count} vehicles due for rotation", { count: analytics.rotation_due.length })}
                                        </UiAlert>
                                        <UiH2 className="mt-4 text-sm font-bold">{t("Rotation Due")}</UiH2>
                                        <div className="mt-4 overflow-x-auto">
                                            <UiTable className="w-full min-w-[600px] text-left text-sm">
                                                <UiTableHead className="bg-slate-50 text-xs text-slate-500">
                                                    <UiTableRow>
                                                        {["Vehicle", "KM Since Rotation", "Interval"].map(x => (
                                                            <UiTh key={x} className="px-4 py-3 font-semibold">{x}</UiTh>
                                                        ))}
                                                    </UiTableRow>
                                                    <UiTableBody>
                                                        {analytics.rotation_due.map(r => (
                                                            <UiTableRow key={r.vehicle} className="border-t border-line">
                                                                <UiTd className="px-4 py-3 font-mono text-sm">{r.vehicle_reg}</UiTd>
                                                                <UiTd className="px-4 py-3 font-semibold text-amber-600">{r.km_since_rotation.toLocaleString()} km</UiTd>
                                                                <UiTd className="px-4 py-3 text-sm">{r.interval_km.toLocaleString()} km</UiTd>
                                                            </UiTableRow>
                                                        ))}
                                                    </UiTableBody>
                                            </UiTable>
                                        </UiBox>
                                    </div>
                                </>
                            }

                                {analytics.low_tread_tyres.length > 0 && (
                                    <>
                                        <UiAlert role="alert" className="mt-6 text-sm text-rose-800 bg-rose-50 border-rose-200 p-3">
                                            <AlertTriangle size={16} className="inline-block mr-1" />
                                            {t("{count} tyres have low tread (< 4mm)", { count: analytics.low_tread_tyres.length })}
                                        </UiAlert>
                                        <UiH2 className="mt-4 text-sm font-bold">{t("Low Tread Tyres")}</UiH2>
                                        <div className="mt-4 overflow-x-auto">
                                            <UiTable className="w-full min-w-[800px] text-left text-sm">
                                                <UiTableHead className="bg-slate-50 text-xs text-slate-500">
                                                    <UiTableRow>
                                                        {["Serial", "Brand/Model", "Vehicle", "Current Tread", "Retreads"].map(x => (
                                                            <UiTh key={x} className="px-4 py-3 font-semibold">{x}</UiTh>
                                                        ))}
                                                    </UiTableRow>
                                                    <UiTableBody>
                                                        {analytics.low_tread_tyres.map(tyre => (
                                                            <UiTableRow key={tyre.id} className="border-t border-line">
                                                                <UiTd className="px-4 py-3 font-mono text-xs">{tyre.serial_number}</UiTd>
                                                                <UiTd className="px-4 py-3">{tyre.brand.name} {tyre.model.name}</UiTd>
                                                                <UiTd className="px-4 py-3 font-mono text-sm">{tyre.vehicle?.registration_number || t("Unassigned")}</UiTd>
                                                                <UiTd className="px-4 py-3 font-semibold text-rose-600">{tyre.current_tread_depth_mm} mm</UiTd>
                                                                <UiTd className="px-4 py-3 text-sm">{tyre.retread_count}</UiTd>
                                                            </UiTableRow>
                                                        ))}
                                                    </UiTableBody>
                                            </UiTable>
                                        </UiBox>
                                    </div>
                                </>
                            )
                        </>
                    )}
                </UiSection>
                </UiTabPanel>
            </UiTabs>
        </UiMain>
    );
}

import { useState } from "react";
import { UiIconButton, UiBox } from "@/components/product-ui";