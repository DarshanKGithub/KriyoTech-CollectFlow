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
    CreditCard,
    Truck,
    Fuel,
    QrCode,
    Send,
    Eye,
    RefreshCw,
    CheckCircle,
    XCircle,
    AlertTriangle,
    Loader2,
    Banknote,
    Wallet,
    Zap,
    Clock,
    Download,
    Filter,
    Search,
} from "lucide-react";

type PayoutRow = {
    id: string;
    instruction_id: string;
    invoice_number: string;
    vendor: string;
    amount: number;
    currency: string;
    mode: string;
    status: "PENDING" | "PROCESSING" | "SUCCESS" | "FAILED" | "REJECTED";
    provider_ref: string;
    created_at: string;
    processed_at: string | null;
};

type FastagRow = {
    id: string;
    vehicle_number: string;
    tag_id: string;
    provider: string;
    balance: number;
    last_synced: string;
    unmatched_count: number;
    status: "ACTIVE" | "SYNCING" | "ERROR";
};

type FuelCardRow = {
    id: string;
    card_number: string;
    vehicle_number: string;
    provider: string;
    balance: number;
    last_synced: string;
    anomalies_count: number;
    status: "ACTIVE" | "SYNCING" | "ERROR";
};

type UPIRow = {
    id: string;
    invoice_number: string;
    customer: string;
    vpa: string;
    amount: number;
    currency: string;
    status: "ACTIVE" | "PAID" | "EXPIRED" | "PENDING";
    expires_at: string;
    paid_at: string | null;
    qr_code_url: string;
};

export default function BankingDashboard() {
    const { t } = useLanguage();
    const [activeTab, setActiveTab] = useState<"payouts" | "fastag" | "fuel" | "upi">("payouts");

    // Payouts state
    const [payouts, setPayouts] = useState<PayoutRow[]>([]);
    const [payoutsLoading, setPayoutsLoading] = useState(false);
    const [payoutsFilter, setPayoutsFilter] = useState<"all" | "pending" | "success" | "failed">("all");

    // FASTag state
    const [fastagAccounts, setFastagAccounts] = useState<FastagRow[]>([]);
    const [fastagLoading, setFastagLoading] = useState(false);

    // Fuel card state
    const [fuelCards, setFuelCards] = useState<FuelCardRow[]>([]);
    const [fuelLoading, setFuelLoading] = useState(false);

    // UPI state
    const [upiAccounts, setUpiAccounts] = useState<UPIRow[]>([]);
    const [upiLoading, setUpiLoading] = useState(false);

    useEffect(() => {
        loadTabData(activeTab);
    }, [activeTab, payoutsFilter]);

    async function loadTabData(tab: string) {
        switch (tab) {
            case "payouts":
                await loadPayouts();
                break;
            case "fastag":
                await loadFastagAccounts();
                break;
            case "fuel":
                await loadFuelCards();
                break;
            case "upi":
                await loadUpiAccounts();
                break;
        }
    }

    async function loadPayouts() {
        setPayoutsLoading(true);
        try {
            const res = await apiFetch(`/banking/payouts?status=${payoutsFilter}`);
            if (res.ok) {
                const data = await res.json();
                setPayouts(data.results || []);
            }
        } catch (e) {
            console.error("Failed to load payouts:", e);
        } finally {
            setPayoutsLoading(false);
        }
    }

    async function loadFastagAccounts() {
        setFastagLoading(true);
        try {
            const res = await apiFetch("/banking/fastag/accounts");
            if (res.ok) {
                const data = await res.json();
                setFastagAccounts(data.results || []);
            }
        } catch (e) {
            console.error("Failed to load FASTag accounts:", e);
        } finally {
            setFastagLoading(false);
        }
    }

    async function loadFuelCards() {
        setFuelLoading(true);
        try {
            const res = await apiFetch("/banking/fuel-cards");
            if (res.ok) {
                const data = await res.json();
                setFuelCards(data.results || []);
            }
        } catch (e) {
            console.error("Failed to load fuel cards:", e);
        } finally {
            setFuelLoading(false);
        }
    }

    async function loadUpiAccounts() {
        setUpiLoading(true);
        try {
            const res = await apiFetch("/banking/upi/accounts");
            if (res.ok) {
                const data = await res.json();
                setUpiAccounts(data.results || []);
            }
        } catch (e) {
            console.error("Failed to load UPI accounts:", e);
        } finally {
            setUpiLoading(false);
        }
    }

    async function triggerPayout(instructionId: string) {
        try {
            const res = await apiFetch(`/banking/payouts/${instructionId}/process`, { method: "POST" });
            if (res.ok) {
                showNotice("Payout processed successfully");
                await loadPayouts();
            } else {
                showNotice("Payout processing failed");
            }
        } catch (e) {
            showNotice("Payout processing failed");
        }
    }

    async function syncFastag(accountId: string) {
        try {
            const res = await apiFetch(`/banking/fastag/accounts/${accountId}/sync`, { method: "POST" });
            if (res.ok) {
                showNotice("FASTag sync completed");
                await loadFastagAccounts();
            } else {
                showNotice("FASTag sync failed");
            }
        } catch (e) {
            showNotice("FASTag sync failed");
        }
    }

    async function syncFuelCard(cardId: string) {
        try {
            const res = await apiFetch(`/banking/fuel-cards/${cardId}/sync`, { method: "POST" });
            if (res.ok) {
                showNotice("Fuel card sync completed");
                await loadFuelCards();
            } else {
                showNotice("Fuel card sync failed");
            }
        } catch (e) {
            showNotice("Fuel card sync failed");
        }
    }

    async function regenerateUpi(invoiceId: string) {
        try {
            const res = await apiFetch(`/banking/upi/accounts/regenerate`, {
                method: "POST",
                body: JSON.stringify({ invoice_id: invoiceId }),
            });
            if (res.ok) {
                showNotice("UPI account regenerated");
                await loadUpiAccounts();
            } else {
                showNotice("UPI regeneration failed");
            }
        } catch (e) {
            showNotice("UPI regeneration failed");
        }
    }

    function getStatusBadge(status: string) {
        const variants: Record<string, "default" | "destructive" | "secondary" | "outline"> = {
            PENDING: "secondary",
            PROCESSING: "secondary",
            SUCCESS: "default",
            FAILED: "destructive",
            REJECTED: "destructive",
            ACTIVE: "default",
            SYNCING: "secondary",
            ERROR: "destructive",
            PAID: "default",
            EXPIRED: "destructive",
        };
        return <UiBadge variant={variants[status] || "default"}>{t(status)}</UiBadge>;
    }

    function formatAmount(amount: number, currency: string = "INR") {
        return new Intl.NumberFormat("en-IN", { style: "currency", currency, minimumFractionDigits: 2 }).format(amount);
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
        { value: "payouts", label: t("Bank Payouts"), icon: Send, badge: payouts.filter(p => p.status === "PENDING" || p.status === "PROCESSING").length },
        { value: "fastag", label: t("FASTag Reconciliation"), icon: Truck, badge: fastagAccounts.filter(f => f.status === "ERROR" || f.unmatched_count > 0).length },
        { value: "fuel", label: t("Fuel Card Integration"), icon: Fuel, badge: fuelCards.filter(f => f.status === "ERROR" || f.anomalies_count > 0).length },
        { value: "upi", label: t("UPI Virtual Accounts"), icon: QrCode, badge: upiAccounts.filter(u => u.status === "EXPIRED" || u.status === "PENDING").length },
    ];

    return (
        <UiMain className="w-full min-w-0 space-y-6 px-5 py-8">
            <UiHeader>
                <UiText className="text-xs font-bold uppercase tracking-[.14em] text-forest">{t("Connected Banking & Expense Automation")}</UiText>
                <UiH1 className="mt-2 text-2xl font-bold">{t("Banking Automation Dashboard")}</UiH1>
                <UiText className="mt-1 text-sm text-slate-500">{t("Direct payouts, FASTag reconciliation, fuel cards, and UPI virtual accounts")}</UiText>
            </UiHeader>

            <UiTabs value={activeTab} onValueChange={(v: string) => setActiveTab(v as "payouts" | "fastag" | "fuel" | "upi")} className="w-full">
                <UiTabList aria-label="Banking Tabs" className="mb-6">
                    {tabs.map(tab => (
                        <UiTab key={tab.value} value={tab.value} className="flex items-center gap-2">
                            <tab.icon size={16} />
                            <span>{tab.label}</span>
                            {tab.badge > 0 && <UiBadge variant="destructive" className="ml-1">{tab.badge}</UiBadge>}
                        </UiTab>
                    ))}
                </UiTabList>

                {/* Bank Payouts Tab */}
                <UiTabPanel value="payouts">
                    <UiSection className="rounded-xl border border-line bg-white p-5">
                        <div className="flex items-center justify-between flex-wrap gap-3">
                            <UiH2 className="text-sm font-bold">{t("Payout Instructions")}</UiH2>
                            <div className="flex items-center gap-2">
                                <UiLabel className="text-xs font-semibold">{t("Status")}
                                    <UiSelect value={payoutsFilter} onChange={e => setPayoutsFilter(e.target.value as any)} className="mt-1.5 min-w-[140px] rounded-lg border border-line bg-white px-3 text-sm">
                                        <option value="all">{t("All")}</option>
                                        <option value="pending">{t("Pending")}</option>
                                        <option value="success">{t("Success")}</option>
                                        <option value="failed">{t("Failed")}</option>
                                    </UiSelect>
                                </UiLabel>
                                <UiButton onClick={loadPayouts} disabled={payoutsLoading} className="text-xs">
                                    <RefreshCw size={14} className={payoutsLoading ? "animate-spin mr-1" : "mr-1"} /> {t("Refresh")}
                                </UiButton>
                            </div>
                        </div>
                        <UiText className="mt-1 text-xs text-slate-500">{t("Direct NEFT/RTGS/IMPS/UPI payouts via RazorpayX or ICICI CIB. No manual CSV uploads.")}</UiText>

                        <div className="mt-4 overflow-x-auto">
                            <UiTable className="w-full min-w-[1000px] text-left text-sm">
                                <UiTableHead className="bg-slate-50 text-xs text-slate-500">
                                    <UiTableRow>
                                        {["Invoice", "Vendor", "Amount", "Mode", "Status", "Provider Ref", "Created", "Processed", "Actions"].map(x => (
                                            <UiTh key={x} className="px-4 py-3 font-semibold">{x}</UiTh>
                                        ))}
                                    </UiTableRow>
                                </UiTableHead>
                                <UiTableBody>
                                    {payoutsLoading ? (
                                        <UiTableRow>
                                            <UiTd colSpan={9} className="px-4 py-8 text-center text-slate-400">
                                                <Loader2 size={20} className="animate-spin mx-auto" />
                                            </UiTd>
                                        </UiTableRow>
                                    ) : payouts.length === 0 ? (
                                        <UiTableRow>
                                            <UiTd colSpan={9} className="px-4 py-8 text-center text-slate-400">{t("No payout instructions found")}</UiTd>
                                        </UiTableRow>
                                    ) : (
                                        payouts.map(row => (
                                            <UiTableRow key={row.id} className="border-t border-line">
                                                <UiTd className="px-4 py-3 font-medium">{row.invoice_number}</UiTd>
                                                <UiTd className="px-4 py-3">{row.vendor}</UiTd>
                                                <UiTd className="px-4 py-3 font-semibold">{formatAmount(row.amount, row.currency)}</UiTd>
                                                <UiTd className="px-4 py-3"><UiBadge variant="secondary" className="text-xs">{row.mode}</UiBadge></UiTd>
                                                <UiTd className="px-4 py-3">{getStatusBadge(row.status)}</UiTd>
                                                <UiTd className="px-4 py-3 font-mono text-xs">{row.provider_ref || "-"}</UiTd>
                                                <UiTd className="px-4 py-3 text-sm">{formatDate(row.created_at)}</UiTd>
                                                <UiTd className="px-4 py-3 text-sm">{row.processed_at ? formatDate(row.processed_at) : "-"}</UiTd>
                                                <UiTd className="px-4 py-3">
                                                    {row.status === "PENDING" && (
                                                        <UiButton onClick={() => triggerPayout(row.instruction_id)} className="px-2 py-1 text-xs">
                                                            <Send size={12} className="mr-1" /> {t("Process")}
                                                        </UiButton>
                                                    )}
                                                    {row.provider_ref && (
                                                        <UiButton className="px-2 py-1 text-xs ml-1" style={{background: 'transparent', border: 'none', color: 'inherit'}}>
                                                            <Eye size={12} />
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

                {/* FASTag Tab */}
                <UiTabPanel value="fastag">
                    <UiSection className="rounded-xl border border-line bg-white p-5">
                        <div className="flex items-center justify-between">
                            <UiH2 className="text-sm font-bold">{t("FASTag Accounts")}</UiH2>
                            <UiButton onClick={loadFastagAccounts} disabled={fastagLoading} className="text-xs">
                                <RefreshCw size={14} className={fastagLoading ? "animate-spin mr-1" : "mr-1"} /> {t("Refresh All")}
                            </UiButton>
                        </div>
                        <UiText className="mt-1 text-xs text-slate-500">{t("Auto-sync with ICICI, IDFC, Paytm FASTag. Route deviation detection and auto-reconciliation.")}</UiText>

                        <div className="mt-4 overflow-x-auto">
                            <UiTable className="w-full min-w-[900px] text-left text-sm">
                                <UiTableHead className="bg-slate-50 text-xs text-slate-500">
                                    <UiTableRow>
                                        {["Vehicle", "Tag ID", "Provider", "Balance", "Last Sync", "Unmatched", "Status", "Actions"].map(x => (
                                            <UiTh key={x} className="px-4 py-3 font-semibold">{x}</UiTh>
                                        ))}
                                    </UiTableRow>
                                </UiTableHead>
                                <UiTableBody>
                                    {fastagLoading ? (
                                        <UiTableRow>
                                            <UiTd colSpan={8} className="px-4 py-8 text-center text-slate-400">
                                                <Loader2 size={20} className="animate-spin mx-auto" />
                                            </UiTd>
                                        </UiTableRow>
                                    ) : fastagAccounts.length === 0 ? (
                                        <UiTableRow>
                                            <UiTd colSpan={8} className="px-4 py-8 text-center text-slate-400">{t("No FASTag accounts configured")}</UiTd>
                                        </UiTableRow>
                                    ) : (
                                        fastagAccounts.map(row => (
                                            <UiTableRow key={row.id} className="border-t border-line">
                                                <UiTd className="px-4 py-3 font-mono text-sm">{row.vehicle_number}</UiTd>
                                                <UiTd className="px-4 py-3 font-mono text-xs">{row.tag_id}</UiTd>
                                                <UiTd className="px-4 py-3"><UiBadge variant="secondary" className="text-xs">{row.provider}</UiBadge></UiTd>
                                                <UiTd className="px-4 py-3 font-semibold">{formatAmount(row.balance)}</UiTd>
                                                <UiTd className="px-4 py-3 text-sm">{formatDate(row.last_synced)}</UiTd>
                                                <UiTd className="px-4 py-3">
                                                    {row.unmatched_count > 0 ? (
                                                        <UiBadge variant="destructive" className="text-xs">{row.unmatched_count} unmatched</UiBadge>
                                                    ) : (
                                                        <UiBadge variant="default" className="text-xs">{t("All matched")}</UiBadge>
                                                    )}
                                                </UiTd>
                                                <UiTd className="px-4 py-3">{getStatusBadge(row.status)}</UiTd>
                                                <UiTd className="px-4 py-3">
                                                    <UiButton onClick={() => syncFastag(row.id)} disabled={fastagLoading} className="px-2 py-1 text-xs">
                                                        <RefreshCw size={12} className="mr-1" /> {t("Sync")}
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

                {/* Fuel Card Tab */}
                <UiTabPanel value="fuel">
                    <UiSection className="rounded-xl border border-line bg-white p-5">
                        <div className="flex items-center justify-between">
                            <UiH2 className="text-sm font-bold">{t("Fuel Cards")}</UiH2>
                            <UiButton onClick={loadFuelCards} disabled={fuelLoading} className="text-xs">
                                <RefreshCw size={14} className={fuelLoading ? "animate-spin mr-1" : "mr-1"} /> {t("Refresh All")}
                            </UiButton>
                        </div>
                        <UiText className="mt-1 text-xs text-slate-500">{t("Real-time HPCL DriveTrack, IOCL XTRAPOWER, BPCL SmartFleet integration. Fraud detection enabled.")}</UiText>

                        <div className="mt-4 overflow-x-auto">
                            <UiTable className="w-full min-w-[900px] text-left text-sm">
                                <UiTableHead className="bg-slate-50 text-xs text-slate-500">
                                    <UiTableRow>
                                        {["Card No", "Vehicle", "Provider", "Balance", "Last Sync", "Anomalies", "Status", "Actions"].map(x => (
                                            <UiTh key={x} className="px-4 py-3 font-semibold">{x}</UiTh>
                                        ))}
                                    </UiTableRow>
                                </UiTableHead>
                                <UiTableBody>
                                    {fuelLoading ? (
                                        <UiTableRow>
                                            <UiTd colSpan={8} className="px-4 py-8 text-center text-slate-400">
                                                <Loader2 size={20} className="animate-spin mx-auto" />
                                            </UiTd>
                                        </UiTableRow>
                                    ) : fuelCards.length === 0 ? (
                                        <UiTableRow>
                                            <UiTd colSpan={8} className="px-4 py-8 text-center text-slate-400">{t("No fuel cards configured")}</UiTd>
                                        </UiTableRow>
                                    ) : (
                                        fuelCards.map(row => (
                                            <UiTableRow key={row.id} className="border-t border-line">
                                                <UiTd className="px-4 py-3 font-mono text-xs">{row.card_number}</UiTd>
                                                <UiTd className="px-4 py-3 font-mono text-sm">{row.vehicle_number}</UiTd>
                                                <UiTd className="px-4 py-3"><UiBadge variant="secondary" className="text-xs">{row.provider}</UiBadge></UiTd>
                                                <UiTd className="px-4 py-3 font-semibold">{formatAmount(row.balance)}</UiTd>
                                                <UiTd className="px-4 py-3 text-sm">{formatDate(row.last_synced)}</UiTd>
                                                <UiTd className="px-4 py-3">
                                                    {row.anomalies_count > 0 ? (
                                                        <UiBadge variant="destructive" className="text-xs">{row.anomalies_count} anomaly</UiBadge>
                                                    ) : (
                                                        <UiBadge variant="default" className="text-xs">{t("Clean")}</UiBadge>
                                                    )}
                                                </UiTd>
                                                <UiTd className="px-4 py-3">{getStatusBadge(row.status)}</UiTd>
                                                <UiTd className="px-4 py-3">
                                                    <UiButton onClick={() => syncFuelCard(row.id)} disabled={fuelLoading} className="px-2 py-1 text-xs">
                                                        <RefreshCw size={12} className="mr-1" /> {t("Sync")}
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

                {/* UPI Virtual Accounts Tab */}
                <UiTabPanel value="upi">
                    <UiSection className="rounded-xl border border-line bg-white p-5">
                        <div className="flex items-center justify-between">
                            <UiH2 className="text-sm font-bold">{t("UPI Virtual Accounts")}</UiH2>
                            <UiButton onClick={loadUpiAccounts} disabled={upiLoading} className="text-xs">
                                <RefreshCw size={14} className={upiLoading ? "animate-spin mr-1" : "mr-1"} /> {t("Refresh")}
                            </UiButton>
                        </div>
                        <UiText className="mt-1 text-xs text-slate-500">{t("Dynamic UPI QR codes and Virtual Accounts per invoice. Instant settlement tracking.")}</UiText>

                        <div className="mt-4 overflow-x-auto">
                            <UiTable className="w-full min-w-[1000px] text-left text-sm">
                                <UiTableHead className="bg-slate-50 text-xs text-slate-500">
                                    <UiTableRow>
                                        {["Invoice", "Customer", "VPA", "Amount", "Status", "Expires", "Paid At", "QR Code", "Actions"].map(x => (
                                            <UiTh key={x} className="px-4 py-3 font-semibold">{x}</UiTh>
                                        ))}
                                    </UiTableRow>
                                </UiTableHead>
                                <UiTableBody>
                                    {upiLoading ? (
                                        <UiTableRow>
                                            <UiTd colSpan={9} className="px-4 py-8 text-center text-slate-400">
                                                <Loader2 size={20} className="animate-spin mx-auto" />
                                            </UiTd>
                                        </UiTableRow>
                                    ) : upiAccounts.length === 0 ? (
                                        <UiTableRow>
                                            <UiTd colSpan={9} className="px-4 py-8 text-center text-slate-400">{t("No UPI virtual accounts created yet")}</UiTd>
                                        </UiTableRow>
                                    ) : (
                                        upiAccounts.map(row => (
                                            <UiTableRow key={row.id} className="border-t border-line">
                                                <UiTd className="px-4 py-3 font-medium">{row.invoice_number}</UiTd>
                                                <UiTd className="px-4 py-3">{row.customer}</UiTd>
                                                <UiTd className="px-4 py-3 font-mono text-xs">{row.vpa}</UiTd>
                                                <UiTd className="px-4 py-3 font-semibold">{formatAmount(row.amount, row.currency)}</UiTd>
                                                <UiTd className="px-4 py-3">{getStatusBadge(row.status)}</UiTd>
                                                <UiTd className="px-4 py-3 text-sm">{formatDate(row.expires_at)}</UiTd>
                                                <UiTd className="px-4 py-3 text-sm">{row.paid_at ? formatDate(row.paid_at) : "-"}</UiTd>
                                                <UiTd className="px-4 py-3">
                                                    {row.qr_code_url && (
                                                        <UiButton className="p-1 text-forest" title={t("View QR Code")}>
                                                            <QrCode size={16} />
                                                        </UiButton>
                                                    )}
                                                </UiTd>
                                                <UiTd className="px-4 py-3">
                                                    {row.status === "EXPIRED" && (
                                                        <UiButton onClick={() => regenerateUpi(row.id)} className="px-2 py-1 text-xs">
                                                            <RefreshCw size={12} className="mr-1" /> {t("Regenerate")}
                                                        </UiButton>
                                                    )}
                                                    {row.qr_code_url && (
                                                        <UiButton className="p-1 text-slate-400 hover:text-forest ml-1" title={t("View QR Code")}>
                                                            <Eye size={12} />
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
            </UiTabs>
        </UiMain>
    );
}

