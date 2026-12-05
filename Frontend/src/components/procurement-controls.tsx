"use client";
import { ProviderMessage } from "@/components/provider-message";
import { useLanguage } from "@/components/language-provider";
import {
  UiAlert,
  UiBox,
  UiButton,
  UiDetails,
  UiForm,
  UiH2,
  UiH3,
  UiInput,
  UiLabel,
  UiModal,
  UiSection,
  UiSelect,
  UiSmall,
  UiSpan,
  UiStrong,
  UiSummary,
  UiText,
} from "@/components/product-ui";
import { FormEvent, useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";
import {
  Building2,
  Eye,
  Printer,
  X,
  FileText,
  CheckCircle2,
} from "lucide-react";

type Vendor = {
  id: string;
  name: string;
};

type Branch = {
  id: string;
  name: string;
  code: string;
  active?: boolean;
  is_default?: boolean;
};

type POLine = {
  id: string;
  line_no: number;
  description: string;
  item_code: string;
  hsn_sac: string;
  quantity: string;
  received_quantity: string;
  remaining_quantity: string;
  maximum_receivable_quantity: string;
  uom: string;
  rate: string;
  taxable_value: string;
  gst_rate: string;
};

type PO = {
  id: string;
  number: string;
  vendor: string;
  vendor_id: string;
  order_date: string | null;
  status: string;
  revision: number;
  branch_id?: string | null;
  branch_name?: string | null;
  branch_code?: string | null;
  lines: POLine[];
};

type PODetailData = {
  id: string;
  number: string;
  status: string;
  order_date: string | null;
  created_at: string;
  created_by: string | null;
  approved_by: string | null;
  branch: {
    id: string;
    name: string;
    code: string;
  } | null;
  vendor: {
    id: string;
    name: string;
    gstin: string;
    pan: string;
    state_code: string;
    msme_type: string;
  };
  lines: Array<{
    id: string;
    line_no: number;
    description: string;
    item_code: string;
    hsn_sac: string;
    quantity: string;
    uom: string;
    rate: string;
    taxable_value: string;
    gst_rate: string;
    cgst_amount: string;
    sgst_amount: string;
    igst_amount: string;
    total_amount: string;
  }>;
  totals: {
    total_taxable_value: string;
    total_cgst: string;
    total_sgst: string;
    total_igst: string;
    total_tax: string;
    grand_total: string;
  };
  grns: Array<{
    id: string;
    number: string;
    received_at: string | null;
    quality_status: string;
  }>;
  revisions: Array<{
    revision: number;
    action: string;
    change_note: string;
    created_at: string;
    changed_by: string | null;
  }>;
};

type GRN = {
  id: string;
  number: string;
  vendor: string;
  vendor_id: string;
  purchase_order_id?: string | null;
  purchase_order_number?: string | null;
  branch_id?: string | null;
  branch_name?: string | null;
  branch_code?: string | null;
  received_at: string | null;
  quality_status: string;
  quality_note: string;
  service_accepted?: boolean;
  service_acceptance_reference?: string;
  lines: Array<{
    id: string;
    purchase_order_line_id?: string | null;
    description: string;
    quantity_received: string;
    item_code: string;
    uom?: string;
  }>;
};

type GRNDetailData = {
  id: string;
  number: string;
  received_at: string | null;
  quality_status: string;
  quality_note: string;
  service_accepted: boolean;
  service_acceptance_reference: string;
  branch: {
    id: string;
    name: string;
    code: string;
  } | null;
  vendor: {
    id: string;
    name: string;
    gstin: string;
    pan: string;
    state_code: string;
  };
  purchase_order: {
    id: string;
    number: string;
    order_date: string | null;
    status: string;
    revision: number;
  } | null;
  lines: Array<{
    id: string;
    purchase_order_line_id: string | null;
    description: string;
    item_code: string;
    hsn_sac: string;
    uom: string;
    quantity_received: string;
    po_quantity: string;
    po_rate: string;
    gst_rate: string;
    taxable_value: string;
    total_amount: string;
  }>;
  totals: {
    total_lines: number;
    total_quantity_received: string;
    total_taxable_value: string;
    total_estimated_value: string;
  };
};

type POLineDraft = {
  key: string;
  description: string;
  item_code: string;
  hsn_sac: string;
  quantity: string;
  uom: string;
  rate: string;
  gst_rate: string;
};

type PORevision = {
  revision: number;
  action: string;
  change_note: string;
  snapshot: {
    status: string;
    vendor_name: string;
    order_date: string | null;
    branch_name?: string;
    branch_code?: string;
    lines: Array<{
      description: string;
      quantity: string;
      rate: string;
      gst_rate: string;
    }>;
  };
  changed_by: string | null;
  created_at: string;
};

const newLine = (): POLineDraft => ({
  key: `${Date.now()}-${Math.random()}`,
  description: "",
  item_code: "",
  hsn_sac: "",
  quantity: "1",
  uom: "",
  rate: "0",
  gst_rate: "0",
});
const messageOf = (data: {
  error?:
    | string
    | {
        message?: string;
      };
}) =>
  typeof data.error === "string"
    ? data.error
    : data.error?.message || "The request could not be completed.";

export function ProcurementControls({ kind }: { kind: "po" | "grn" }) {
  const { t } = useLanguage();
  const [vendors, setVendors] = useState<Vendor[]>([]);
  const [branches, setBranches] = useState<Branch[]>([]);
  const [selectedBranchFilter, setSelectedBranchFilter] = useState("");
  const [branchId, setBranchId] = useState("");
  const [pos, setPos] = useState<PO[]>([]);
  const [grns, setGrns] = useState<GRN[]>([]);
  const [poNumber, setPoNumber] = useState("");
  const [vendorId, setVendorId] = useState("");
  const [orderDate, setOrderDate] = useState(
    new Date().toISOString().slice(0, 10),
  );
  const [lines, setLines] = useState<POLineDraft[]>([newLine()]);
  const [changeNote, setChangeNote] = useState("");
  const [editingPO, setEditingPO] = useState<PO | null>(null);
  const [history, setHistory] = useState<Record<string, PORevision[]>>({});
  const [historyOpen, setHistoryOpen] = useState("");
  const [poId, setPoId] = useState("");
  const [grnNumber, setGrnNumber] = useState("");
  const [receipts, setReceipts] = useState<Record<string, string>>({});
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [viewingPODetail, setViewingPODetail] = useState<PODetailData | null>(
    null,
  );
  const [viewingGRNDetail, setViewingGRNDetail] =
    useState<GRNDetailData | null>(null);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [printingPOId, setPrintingPOId] = useState<string | null>(null);
  const [printingGRNId, setPrintingGRNId] = useState<string | null>(null);

  async function load(filterBranch?: string) {
    const branchParam =
      filterBranch !== undefined ? filterBranch : selectedBranchFilter;
    const branchQuery = branchParam ? `?branch_id=${branchParam}` : "";
    const [v, p, g, b] = await Promise.all([
      apiFetch("/vendors"),
      apiFetch(`/purchase-orders${branchQuery}`),
      apiFetch(`/grns${branchQuery}`),
      apiFetch("/branches"),
    ]);
    if (v.ok) setVendors(await v.json());
    if (p.ok) setPos(await p.json());
    if (g.ok) setGrns(await g.json());
    if (b.ok) {
      const bData = await b.json();
      setBranches(Array.isArray(bData) ? bData : bData.branches || []);
    }
  }

  useEffect(() => {
    void load();
  }, []);

  function handleBranchFilterChange(val: string) {
    setSelectedBranchFilter(val);
    void load(val);
  }

  function changed() {
    window.dispatchEvent(new Event("kriyopay:data-changed"));
    void load();
  }

  function editPO(po: PO) {
    setEditingPO(po);
    setPoNumber(po.number);
    setVendorId(po.vendor_id);
    setBranchId(po.branch_id || "");
    setOrderDate(po.order_date || "");
    setLines(
      po.lines.map((line) => ({
        key: line.id,
        description: line.description,
        item_code: line.item_code || "",
        hsn_sac: line.hsn_sac || "",
        quantity: line.quantity,
        uom: line.uom || "",
        rate: line.rate,
        gst_rate: line.gst_rate || "0",
      })),
    );
    setChangeNote("");
    setNotice(`Editing draft ${po.number} · revision ${po.revision}.`);
    document
      .getElementById("po-editor")
      ?.scrollIntoView({ behavior: "smooth", block: "center" });
  }

  function cancelEdit() {
    setEditingPO(null);
    setPoNumber("");
    setVendorId("");
    setBranchId("");
    setOrderDate(new Date().toISOString().slice(0, 10));
    setLines([newLine()]);
    setChangeNote("");
  }

  async function savePO(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setNotice("");
    const payloadLines = lines.map(({ key: _key, ...line }) => line);
    const response = editingPO
      ? await apiFetch("/purchase-orders", {
          method: "PATCH",
          body: JSON.stringify({
            purchase_order_id: editingPO.id,
            action: "edit",
            vendor_id: vendorId,
            branch_id: branchId || undefined,
            order_date: orderDate || null,
            lines: payloadLines,
            change_note: changeNote,
          }),
        })
      : await apiFetch("/purchase-orders", {
          method: "POST",
          body: JSON.stringify({
            vendor_id: vendorId,
            number: poNumber,
            branch_id: branchId || undefined,
            order_date: orderDate || null,
            lines: payloadLines,
          }),
        });
    const data = await response.json();
    setNotice(
      response.ok
        ? editingPO
          ? `Saved revision ${data.revision} of ${editingPO.number}.`
          : "Purchase order saved as a draft."
        : messageOf(data),
    );
    setBusy(false);
    if (response.ok) {
      cancelEdit();
      changed();
    }
  }

  async function poAction(id: string, action: string) {
    const response = await apiFetch("/purchase-orders", {
      method: "PATCH",
      body: JSON.stringify({ purchase_order_id: id, action }),
    });
    const data = await response.json();
    setNotice(
      response.ok
        ? `Purchase order ${data.status.toLowerCase().replaceAll("_", " ")}.`
        : messageOf(data),
    );
    if (response.ok) changed();
  }

  async function viewDetail(po: PO) {
    setLoadingDetail(true);
    setNotice("");
    try {
      const res = await apiFetch(`/purchase-orders/${po.id}`);
      if (!res.ok) {
        const err = await res.json();
        setNotice(messageOf(err));
        return;
      }
      const data = await res.json();
      setViewingPODetail(data);
    } catch {
      setNotice("Unable to load purchase order details.");
    } finally {
      setLoadingDetail(false);
    }
  }

  async function printPO(poIdToPrint: string) {
    setPrintingPOId(poIdToPrint);
    const tab = window.open("about:blank", "_blank");
    if (tab) tab.opener = null;
    try {
      const response = await apiFetch(`/purchase-orders/${poIdToPrint}/print`);
      if (!response.ok) throw new Error("Print generation failed");
      const blob = await response.blob();
      const htmlBlob = new Blob([blob], { type: "text/html" });
      const url = URL.createObjectURL(htmlBlob);
      if (tab) tab.location.href = url;
      else {
        const link = document.createElement("a");
        link.href = url;
        link.target = "_blank";
        link.rel = "noopener";
        link.click();
      }
    } catch {
      if (tab) tab.close();
      setNotice("Could not open print preview.");
    } finally {
      setPrintingPOId(null);
    }
  }

  async function viewGRNDetail(grn: GRN) {
    setLoadingDetail(true);
    setNotice("");
    try {
      const res = await apiFetch(`/grns/${grn.id}`);
      if (!res.ok) {
        const err = await res.json();
        setNotice(messageOf(err));
        return;
      }
      const data = await res.json();
      setViewingGRNDetail(data);
    } catch {
      setNotice("Unable to load goods receipt details.");
    } finally {
      setLoadingDetail(false);
    }
  }

  async function printGRN(grnIdToPrint: string) {
    setPrintingGRNId(grnIdToPrint);
    const tab = window.open("about:blank", "_blank");
    if (tab) tab.opener = null;
    try {
      const response = await apiFetch(`/grns/${grnIdToPrint}/print`);
      if (!response.ok) throw new Error("Print generation failed");
      const blob = await response.blob();
      const htmlBlob = new Blob([blob], { type: "text/html" });
      const url = URL.createObjectURL(htmlBlob);
      if (tab) tab.location.href = url;
      else {
        const link = document.createElement("a");
        link.href = url;
        link.target = "_blank";
        link.rel = "noopener";
        link.click();
      }
    } catch {
      if (tab) tab.close();
      setNotice("Could not open GRN print preview.");
    } finally {
      setPrintingGRNId(null);
    }
  }

  async function toggleHistory(po: PO) {
    if (historyOpen === po.id) {
      setHistoryOpen("");
      return;
    }
    setHistoryOpen(po.id);
    if (history[po.id]) return;
    const response = await apiFetch(`/purchase-orders/${po.id}/revisions`);
    if (!response.ok) {
      setNotice("Could not load purchase order history.");
      return;
    }
    const revisions = await response.json();
    setHistory((old) => ({ ...old, [po.id]: revisions }));
  }

  async function createGRN(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const po = pos.find((item) => item.id === poId);
    if (!po) return;
    const receiptLines = po.lines
      .map((line) => ({
        purchase_order_line_id: line.id,
        quantity_received: receipts[line.id] || "0",
      }))
      .filter((line) => Number(line.quantity_received) > 0);
    if (!receiptLines.length) {
      setNotice("Enter a received quantity for at least one PO line.");
      return;
    }
    setBusy(true);
    const response = await apiFetch("/grns", {
      method: "POST",
      body: JSON.stringify({
        purchase_order_id: poId,
        number: grnNumber,
        received_at: new Date().toISOString().slice(0, 10),
        lines: receiptLines,
      }),
    });
    const data = await response.json();
    setNotice(
      response.ok
        ? "Goods receipt saved. Quality status is pending."
        : messageOf(data),
    );
    setBusy(false);
    if (response.ok) {
      setGrnNumber("");
      setReceipts({});
      changed();
    }
  }

  async function quality(grn: GRN, value: string) {
    const response = await apiFetch("/grns", {
      method: "PATCH",
      body: JSON.stringify({
        grn_id: grn.id,
        quality_status: value,
        quality_note: grn.quality_note || "",
      }),
    });
    const data = await response.json();
    setNotice(
      response.ok ? "Receipt quality status updated." : messageOf(data),
    );
    if (response.ok) changed();
  }

  return (
    <UiSection className="mt-6 w-full min-w-0 space-y-5 px-5">
      <UiBox
        id="po-editor"
        className="rounded-xl border border-line bg-white p-5"
      >
        <UiH2 className="text-sm font-bold">
          {kind === "po"
            ? editingPO
              ? t("Edit draft {value1}", { value1: String(editingPO.number) })
              : t("Create a purchase order")
            : t("Record a goods receipt")}
        </UiH2>
        <UiText className="mt-1 text-xs text-slate-500">
          {kind === "po"
            ? t(
                "Create multi-line drafts with branch assignment, then submit for separate finance approval. Every saved edit records a numbered snapshot and reason.",
              )
            : t(
                "Only approved purchase orders can be received into warehouse stock. Prior receipts reduce each line balance.",
              )}
        </UiText>
        {kind === "po" ? (
          <UiForm onSubmit={savePO} className="mt-4 space-y-4">
            <UiBox className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <UiSelect
                required
                value={vendorId}
                onChange={(event) => setVendorId(event.target.value)}
                className="rounded-lg border border-line px-3 py-2 text-sm"
              >
                <option value="">{t("Select vendor")}</option>
                {vendors.map((vendor) => (
                  <option key={vendor.id} value={vendor.id}>
                    {vendor.name}
                  </option>
                ))}
              </UiSelect>
              <UiInput
                required
                disabled={!!editingPO}
                placeholder={t("PO number")}
                value={poNumber}
                onChange={(event) => setPoNumber(event.target.value)}
                className="rounded-lg border border-line px-3 py-2 text-sm disabled:bg-slate-50"
              />
              <UiInput
                type="date"
                aria-label={t("PO order date")}
                value={orderDate}
                onChange={(event) => setOrderDate(event.target.value)}
                className="rounded-lg border border-line px-3 py-2 text-sm"
              />
              <UiSelect
                aria-label="Delivery branch"
                value={branchId}
                onChange={(event) => setBranchId(event.target.value)}
                className="rounded-lg border border-line px-3 py-2 text-sm"
              >
                <option value="">{t("Default branch")}</option>
                {branches.map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.name} ({b.code})
                  </option>
                ))}
              </UiSelect>
            </UiBox>
            <UiBox className="space-y-2">
              {lines.map((line, index) => (
                <UiBox
                  key={line.key}
                  className="grid gap-2 rounded-lg border border-line bg-slate-50 p-3 sm:grid-cols-2 lg:grid-cols-[2fr_1fr_1fr_1fr_1fr_1fr_1fr_auto]"
                >
                  <UiInput
                    required
                    aria-label={t("Description for PO line {value1}", {
                      value1: String(index + 1),
                    })}
                    placeholder={t("Item or service description")}
                    value={line.description}
                    onChange={(event) =>
                      setLines((old) =>
                        old.map((item, i) =>
                          i === index
                            ? { ...item, description: event.target.value }
                            : item,
                        ),
                      )
                    }
                    className="rounded border border-line bg-white px-2.5 py-2 text-sm"
                  />
                  <UiInput
                    aria-label={t("Item code for PO line {value1}", {
                      value1: String(index + 1),
                    })}
                    placeholder={t("Item code")}
                    value={line.item_code}
                    onChange={(event) =>
                      setLines((old) =>
                        old.map((item, i) =>
                          i === index
                            ? { ...item, item_code: event.target.value }
                            : item,
                        ),
                      )
                    }
                    className="rounded border border-line bg-white px-2.5 py-2 text-sm"
                  />
                  <UiInput
                    aria-label={t("HSN or SAC for PO line {value1}", {
                      value1: String(index + 1),
                    })}
                    placeholder="HSN / SAC"
                    value={line.hsn_sac}
                    onChange={(event) =>
                      setLines((old) =>
                        old.map((item, i) =>
                          i === index
                            ? { ...item, hsn_sac: event.target.value }
                            : item,
                        ),
                      )
                    }
                    className="rounded border border-line bg-white px-2.5 py-2 text-sm"
                  />
                  <UiInput
                    required
                    type="number"
                    min="0.000001"
                    step="any"
                    aria-label={t("Quantity for PO line {value1}", {
                      value1: String(index + 1),
                    })}
                    placeholder={t("Qty")}
                    value={line.quantity}
                    onChange={(event) =>
                      setLines((old) =>
                        old.map((item, i) =>
                          i === index
                            ? { ...item, quantity: event.target.value }
                            : item,
                        ),
                      )
                    }
                    className="rounded border border-line bg-white px-2.5 py-2 text-sm"
                  />
                  <UiInput
                    required
                    type="number"
                    min="0"
                    step="any"
                    aria-label={t("Rate for PO line {value1}", {
                      value1: String(index + 1),
                    })}
                    placeholder={t("Rate")}
                    value={line.rate}
                    onChange={(event) =>
                      setLines((old) =>
                        old.map((item, i) =>
                          i === index
                            ? { ...item, rate: event.target.value }
                            : item,
                        ),
                      )
                    }
                    className="rounded border border-line bg-white px-2.5 py-2 text-sm"
                  />
                  <UiInput
                    type="number"
                    min="0"
                    max="100"
                    step="any"
                    aria-label={t("GST percent for PO line {value1}", {
                      value1: String(index + 1),
                    })}
                    placeholder="GST %"
                    value={line.gst_rate}
                    onChange={(event) =>
                      setLines((old) =>
                        old.map((item, i) =>
                          i === index
                            ? { ...item, gst_rate: event.target.value }
                            : item,
                        ),
                      )
                    }
                    className="rounded border border-line bg-white px-2.5 py-2 text-sm"
                  />
                  <UiInput
                    aria-label={t("Unit of measure for PO line {value1}", {
                      value1: String(index + 1),
                    })}
                    placeholder="UOM"
                    value={line.uom}
                    onChange={(event) =>
                      setLines((old) =>
                        old.map((item, i) =>
                          i === index
                            ? { ...item, uom: event.target.value }
                            : item,
                        ),
                      )
                    }
                    className="rounded border border-line bg-white px-2.5 py-2 text-sm"
                  />
                  <UiButton
                    type="button"
                    disabled={lines.length === 1}
                    onClick={() =>
                      setLines((old) => old.filter((_, i) => i !== index))
                    }
                    aria-label={t("Remove PO line {value1}", {
                      value1: String(index + 1),
                    })}
                    className="rounded border border-line bg-white px-3 py-2 text-xs disabled:opacity-40"
                  >
                    {t("Remove")}
                  </UiButton>
                </UiBox>
              ))}
            </UiBox>
            <UiButton
              type="button"
              disabled={lines.length >= 50}
              onClick={() => setLines((old) => [...old, newLine()])}
              className="rounded-lg border border-line px-3 py-2 text-xs font-semibold disabled:opacity-50"
            >
              {t("Add line")}
            </UiButton>
            {editingPO && (
              <UiLabel className="block text-xs font-semibold">
                {t("Change reason")}
                <UiInput
                  required
                  minLength={8}
                  maxLength={500}
                  value={changeNote}
                  onChange={(event) => setChangeNote(event.target.value)}
                  placeholder={t("Explain what changed and why")}
                  className="mt-1.5 min-h-10 w-full rounded-lg border border-line px-3 text-sm font-normal"
                />
              </UiLabel>
            )}
            <UiBox className="flex flex-wrap gap-2">
              <UiButton
                disabled={busy}
                className="rounded-lg bg-forest px-4 py-2 text-xs font-semibold text-white disabled:opacity-50"
              >
                {busy
                  ? t("Saving…")
                  : editingPO
                    ? t("Save revision {value1}", {
                        value1: String(editingPO.revision + 1),
                      })
                    : t("Save draft")}
              </UiButton>
              {editingPO && (
                <UiButton
                  type="button"
                  onClick={cancelEdit}
                  className="rounded-lg border border-line px-4 py-2 text-xs font-semibold"
                >
                  {t("Cancel edit")}
                </UiButton>
              )}
            </UiBox>
          </UiForm>
        ) : (
          <UiForm onSubmit={createGRN} className="mt-4 space-y-3">
            <UiBox className="grid gap-3 md:grid-cols-3">
              <UiSelect
                required
                value={poId}
                onChange={(event) => {
                  setPoId(event.target.value);
                  setReceipts({});
                }}
                className="rounded-lg border border-line px-3 py-2 text-sm"
              >
                <option value="">{t("Select approved PO")}</option>
                {pos
                  .filter((po) => po.status === "APPROVED")
                  .map((po) => (
                    <option key={po.id} value={po.id}>
                      {po.number} · {po.vendor}{" "}
                      {po.branch_name ? `(${po.branch_name})` : ""}
                    </option>
                  ))}
              </UiSelect>
              <UiInput
                required
                placeholder={t("GRN number")}
                value={grnNumber}
                onChange={(event) => setGrnNumber(event.target.value)}
                className="rounded-lg border border-line px-3 py-2 text-sm"
              />
              <UiButton
                disabled={busy || !poId}
                className="rounded-lg bg-forest px-4 py-2 text-sm font-semibold text-white disabled:opacity-50"
              >
                {t("Record receipt")}
              </UiButton>
            </UiBox>
            {pos
              .find((po) => po.id === poId)
              ?.lines.map((line) => (
                <UiLabel
                  key={line.id}
                  className="flex items-center justify-between gap-3 rounded-lg bg-slate-50 px-3 py-2 text-sm"
                >
                  <UiSpan>
                    {line.description}{" "}
                    <UiSmall className="text-slate-400">
                      {t("Ordered ")}
                      {line.quantity}
                      {t(" · received ")}
                      {line.received_quantity}
                      {t(" · remaining ")}
                      {line.remaining_quantity}
                    </UiSmall>
                  </UiSpan>
                  <UiInput
                    type="number"
                    min="0"
                    max={Math.max(
                      0,
                      Number(line.maximum_receivable_quantity) -
                        Number(line.received_quantity),
                    )}
                    step="any"
                    placeholder={t("Qty received")}
                    aria-label={t("Received quantity for {value1}", {
                      value1: String(line.description),
                    })}
                    value={receipts[line.id] || ""}
                    onChange={(event) =>
                      setReceipts((old) => ({
                        ...old,
                        [line.id]: event.target.value,
                      }))
                    }
                    className="w-36 rounded border border-line px-2 py-1.5"
                  />
                </UiLabel>
              ))}
          </UiForm>
        )}
        {notice && (
          <UiAlert role="status" className="mt-3 text-xs text-slate-600">
            <ProviderMessage message={notice} />
          </UiAlert>
        )}
      </UiBox>

      {kind === "po" && (
        <UiBox className="rounded-xl border border-line bg-white p-5">
          <UiBox className="flex flex-wrap items-center justify-between gap-3 border-b border-line pb-3">
            <UiH2 className="text-sm font-bold">{t("Approval queue")}</UiH2>
            <UiBox className="flex items-center gap-2">
              <UiSmall className="text-slate-500 font-medium">
                {t("Branch filter:")}
              </UiSmall>
              <UiSelect
                aria-label="Filter POs by branch"
                value={selectedBranchFilter}
                onChange={(event) =>
                  handleBranchFilterChange(event.target.value)
                }
                className="rounded-lg border border-line px-2.5 py-1 text-xs"
              >
                <option value="">{t("All branches")}</option>
                {branches.map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.name}
                  </option>
                ))}
              </UiSelect>
            </UiBox>
          </UiBox>

          <UiBox className="mt-3 divide-y divide-line">
            {pos.map((po) => (
              <UiBox key={po.id} className="py-3 text-sm">
                <UiBox className="flex flex-wrap items-center justify-between gap-3">
                  <UiSpan className="flex flex-wrap items-center gap-2">
                    <UiStrong>{po.number}</UiStrong> · {po.vendor}
                    <UiSmall className="text-slate-500">
                      {po.status.replaceAll("_", " ")}
                      {t(" · rev ")}
                      {po.revision}
                    </UiSmall>
                    {po.branch_name && (
                      <UiSpan className="inline-flex items-center gap-1 rounded bg-sky-50 px-2 py-0.5 text-[11px] font-medium text-sky-700">
                        <Building2 size={12} className="inline shrink-0" />
                        {po.branch_name}
                      </UiSpan>
                    )}
                  </UiSpan>
                  <UiSpan className="flex flex-wrap items-center gap-2">
                    <UiButton
                      type="button"
                      onClick={() => void viewDetail(po)}
                      disabled={loadingDetail}
                      className="rounded border px-2.5 py-1.5 text-xs inline-flex items-center gap-1"
                    >
                      <Eye size={13} />
                      {t("View & Print")}
                    </UiButton>
                    {po.status === "DRAFT" && (
                      <>
                        <UiButton
                          onClick={() => editPO(po)}
                          className="rounded border px-3 py-1.5 text-xs"
                        >
                          {t("Edit draft")}
                        </UiButton>
                        <UiButton
                          onClick={() => void poAction(po.id, "submit")}
                          className="rounded border px-3 py-1.5 text-xs"
                        >
                          {t("Submit")}
                        </UiButton>
                      </>
                    )}
                    {po.status === "PENDING_APPROVAL" && (
                      <>
                        <UiButton
                          onClick={() => void poAction(po.id, "approve")}
                          className="rounded bg-forest px-3 py-1.5 text-xs text-white"
                        >
                          {t("Approve")}
                        </UiButton>
                        <UiButton
                          onClick={() => void poAction(po.id, "reject")}
                          className="rounded border px-3 py-1.5 text-xs"
                        >
                          {t("Reject")}
                        </UiButton>
                      </>
                    )}
                    <UiButton
                      onClick={() => void toggleHistory(po)}
                      className="rounded border px-3 py-1.5 text-xs"
                    >
                      {historyOpen === po.id
                        ? t("Hide history")
                        : t("Version history")}
                    </UiButton>
                  </UiSpan>
                </UiBox>
                {historyOpen === po.id && (
                  <UiBox className="mt-3 space-y-2 rounded-lg bg-slate-50 p-3">
                    {(history[po.id] || []).map((revision) => (
                      <UiDetails
                        key={revision.revision}
                        className="rounded border border-line bg-white p-3"
                      >
                        <UiSummary className="cursor-pointer text-xs font-semibold">
                          {t("Revision ")}
                          {revision.revision} · {revision.action.toLowerCase()}{" "}
                          · {new Date(revision.created_at).toLocaleString()}
                        </UiSummary>
                        <UiText className="mt-2 text-[11px] text-slate-500">
                          {revision.change_note || t("No change note")} ·{" "}
                          {revision.changed_by || t("System import")} ·{" "}
                          {revision.snapshot.vendor_name} ·{" "}
                          {revision.snapshot.lines.length}
                          {t(" line(s)")}
                          {revision.snapshot.branch_name
                            ? t(" · Branch: {value1}", {
                                value1: String(revision.snapshot.branch_name),
                              })
                            : ""}
                        </UiText>
                        <ul className="mt-2 space-y-1 text-[11px] text-slate-600">
                          {revision.snapshot.lines.map((line, index) => (
                            <li key={`${revision.revision}-${index}`}>
                              {line.description} · qty {line.quantity}
                              {t(" · rate ₹")}
                              {line.rate} · GST {line.gst_rate}%
                            </li>
                          ))}
                        </ul>
                      </UiDetails>
                    ))}
                    {!history[po.id]?.length && (
                      <UiText className="text-xs text-slate-500">
                        {t("No version snapshots available.")}
                      </UiText>
                    )}
                  </UiBox>
                )}
              </UiBox>
            ))}
            {!pos.length && (
              <UiText className="py-5 text-xs text-slate-500">
                {t("No purchase orders found for the selected view.")}
              </UiText>
            )}
          </UiBox>
        </UiBox>
      )}

      {kind === "grn" && (
        <UiBox className="rounded-xl border border-line bg-white p-5">
          <UiBox className="flex flex-wrap items-center justify-between gap-3 border-b border-line pb-3">
            <UiH2 className="text-sm font-bold">
              {t("Receipts & Quality Inspection")}
            </UiH2>
            <UiBox className="flex items-center gap-2">
              <UiSmall className="text-slate-500 font-medium">
                {t("Branch filter:")}
              </UiSmall>
              <UiSelect
                aria-label="Filter GRNs by branch"
                value={selectedBranchFilter}
                onChange={(event) =>
                  handleBranchFilterChange(event.target.value)
                }
                className="rounded-lg border border-line px-2.5 py-1 text-xs"
              >
                <option value="">{t("All branches")}</option>
                {branches.map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.name}
                  </option>
                ))}
              </UiSelect>
            </UiBox>
          </UiBox>

          <UiBox className="mt-3 divide-y divide-line">
            {grns.map((grn) => (
              <UiBox key={grn.id} className="py-3 text-sm">
                <UiBox className="flex flex-wrap items-center justify-between gap-3">
                  <UiSpan className="flex flex-wrap items-center gap-2">
                    <UiStrong>{grn.number}</UiStrong> · {grn.vendor}
                    {grn.purchase_order_number && (
                      <UiSpan className="rounded bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-700">
                        {t("PO: ")}
                        {grn.purchase_order_number}
                      </UiSpan>
                    )}
                    {grn.branch_name && (
                      <UiSpan className="inline-flex items-center gap-1 rounded bg-sky-50 px-2 py-0.5 text-[11px] font-medium text-sky-700">
                        <Building2 size={12} className="inline shrink-0" />
                        {grn.branch_name}
                      </UiSpan>
                    )}
                    <UiSmall className="text-slate-500">
                      {grn.received_at
                        ? t("Inward: {value1}", {
                            value1: String(grn.received_at),
                          })
                        : t("Pending inward")}
                    </UiSmall>
                  </UiSpan>

                  <UiSpan className="flex flex-wrap items-center gap-2">
                    <UiButton
                      type="button"
                      onClick={() => void viewGRNDetail(grn)}
                      disabled={loadingDetail}
                      className="rounded border px-2.5 py-1.5 text-xs inline-flex items-center gap-1"
                    >
                      <Eye size={13} />
                      {t("View & Inward Slip")}
                    </UiButton>
                    <UiSelect
                      aria-label={`Quality status for ${grn.number}`}
                      value={grn.quality_status}
                      onChange={(event) =>
                        void quality(grn, event.target.value)
                      }
                      className="rounded border border-line px-2 py-1.5 text-xs"
                    >
                      {["PENDING", "ACCEPTED", "PARTIAL", "REJECTED"].map(
                        (value) => (
                          <option key={value} value={value}>
                            {value}
                          </option>
                        ),
                      )}
                    </UiSelect>
                  </UiSpan>
                </UiBox>
                {grn.quality_note && (
                  <UiText className="mt-1.5 text-xs text-slate-500 italic pl-1">
                    {t("Inspection note: “")}
                    {grn.quality_note}&rdquo;
                  </UiText>
                )}
              </UiBox>
            ))}
            {!grns.length && (
              <UiText className="py-5 text-xs text-slate-500">
                {t("No goods receipts found for the selected view.")}
              </UiText>
            )}
          </UiBox>
        </UiBox>
      )}

      {/* PO Detail & Print Modal Dialog */}
      {viewingPODetail && (
        <UiModal onClose={() => setViewingPODetail(null)}>
          <UiBox className="space-y-5 p-6">
            <UiBox className="flex flex-wrap items-center justify-between gap-4 border-b border-line pb-4">
              <UiBox>
                <UiBox className="flex items-center gap-2">
                  <UiH2 className="text-xl font-bold">
                    {viewingPODetail.number}
                  </UiH2>
                  <UiSpan
                    className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                      viewingPODetail.status === "APPROVED"
                        ? "bg-emerald-100 text-emerald-800"
                        : viewingPODetail.status === "PENDING_APPROVAL"
                          ? "bg-amber-100 text-amber-800"
                          : viewingPODetail.status === "REJECTED"
                            ? "bg-rose-100 text-rose-800"
                            : "bg-slate-100 text-slate-700"
                    }`}
                  >
                    {viewingPODetail.status.replaceAll("_", " ")}
                  </UiSpan>
                </UiBox>
                <UiText className="mt-1 text-xs text-slate-500">
                  {t("Order Date: ")}
                  {viewingPODetail.order_date || t("Not specified")}
                  {t(" · Created: ")}
                  {new Date(viewingPODetail.created_at).toLocaleDateString()}
                </UiText>
              </UiBox>
              <UiBox className="flex items-center gap-2">
                <UiButton
                  type="button"
                  onClick={() => void printPO(viewingPODetail.id)}
                  disabled={printingPOId === viewingPODetail.id}
                  className="rounded-lg bg-forest px-3.5 py-1.5 text-xs font-semibold text-white inline-flex items-center gap-1.5"
                >
                  <Printer size={14} />
                  {printingPOId === viewingPODetail.id
                    ? t("Opening…")
                    : t("Print / PDF")}
                </UiButton>
                <UiButton
                  type="button"
                  onClick={() => setViewingPODetail(null)}
                  className="rounded-lg border border-line px-3 py-1.5 text-xs font-medium inline-flex items-center gap-1"
                >
                  <X size={14} />
                  {t("Close")}
                </UiButton>
              </UiBox>
            </UiBox>

            <UiBox className="grid gap-4 sm:grid-cols-2">
              <UiBox className="rounded-lg border border-line bg-slate-50 p-3.5 text-xs space-y-1">
                <UiText className="font-bold uppercase tracking-wider text-[10px] text-slate-500">
                  {t("Vendor / Supplier")}
                </UiText>
                <UiText className="font-semibold text-sm text-slate-900">
                  {viewingPODetail.vendor.name}
                </UiText>
                <UiText className="text-slate-600">
                  GSTIN: {viewingPODetail.vendor.gstin || t("Unregistered")}
                </UiText>
                {viewingPODetail.vendor.pan && (
                  <UiText className="text-slate-600">
                    PAN: {viewingPODetail.vendor.pan}
                  </UiText>
                )}
                {viewingPODetail.vendor.state_code && (
                  <UiText className="text-slate-600">
                    {t("State Code: ")}
                    {viewingPODetail.vendor.state_code}
                  </UiText>
                )}
                {viewingPODetail.vendor.msme_type && (
                  <UiText className="text-slate-600">
                    {t("MSME: ")}
                    {viewingPODetail.vendor.msme_type}
                  </UiText>
                )}
              </UiBox>

              <UiBox className="rounded-lg border border-line bg-slate-50 p-3.5 text-xs space-y-1">
                <UiText className="font-bold uppercase tracking-wider text-[10px] text-slate-500">
                  {t("Delivery Branch / Location")}
                </UiText>
                <UiText className="font-semibold text-sm text-slate-900 flex items-center gap-1.5">
                  <Building2 size={15} className="text-forest" />
                  {viewingPODetail.branch
                    ? viewingPODetail.branch.name
                    : t("Corporate / Main Branch")}
                </UiText>
                <UiText className="text-slate-600">
                  {t("Branch Code: ")}
                  {viewingPODetail.branch
                    ? viewingPODetail.branch.code
                    : t("main")}
                </UiText>
                <UiText className="text-slate-600">
                  {viewingPODetail.approved_by
                    ? t("Approved by: {value1}", {
                        value1: String(viewingPODetail.approved_by),
                      })
                    : viewingPODetail.created_by
                      ? t("Created by: {value1}", {
                          value1: String(viewingPODetail.created_by),
                        })
                      : t("System registered")}
                </UiText>
              </UiBox>
            </UiBox>

            <UiBox className="overflow-x-auto rounded-lg border border-line">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-100 text-slate-700 uppercase font-semibold text-[10px]">
                  <tr>
                    <th className="p-2.5">#</th>
                    <th className="p-2.5">{t("Description")}</th>
                    <th className="p-2.5">{t("Item / HSN")}</th>
                    <th className="p-2.5 text-right">{t("Qty")}</th>
                    <th className="p-2.5 text-right">{t("Rate")}</th>
                    <th className="p-2.5 text-right">{t("Taxable")}</th>
                    <th className="p-2.5 text-right">GST %</th>
                    <th className="p-2.5 text-right">{t("Total")}</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line bg-white">
                  {viewingPODetail.lines.map((line) => (
                    <tr key={line.id} className="hover:bg-slate-50/50">
                      <td className="p-2.5 text-slate-500 font-medium">
                        {line.line_no}
                      </td>
                      <td className="p-2.5 font-medium text-slate-900">
                        {line.description}
                      </td>
                      <td className="p-2.5 text-slate-500">
                        {[line.item_code, line.hsn_sac]
                          .filter(Boolean)
                          .join(" · ") || "-"}
                      </td>
                      <td className="p-2.5 text-right font-medium">
                        {line.quantity} {line.uom}
                      </td>
                      <td className="p-2.5 text-right text-slate-600">
                        ₹
                        {Number(line.rate).toLocaleString("en-IN", {
                          minimumFractionDigits: 2,
                        })}
                      </td>
                      <td className="p-2.5 text-right font-medium">
                        ₹
                        {Number(line.taxable_value).toLocaleString("en-IN", {
                          minimumFractionDigits: 2,
                        })}
                      </td>
                      <td className="p-2.5 text-right text-slate-600">
                        {line.gst_rate}%
                      </td>
                      <td className="p-2.5 text-right font-semibold text-slate-900">
                        ₹
                        {Number(line.total_amount).toLocaleString("en-IN", {
                          minimumFractionDigits: 2,
                        })}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </UiBox>

            <UiBox className="flex justify-end">
              <UiBox className="w-full sm:w-72 rounded-lg border border-line bg-slate-50 p-3 space-y-1.5 text-xs">
                <UiBox className="flex justify-between text-slate-600">
                  <UiSpan>{t("Taxable Value")}</UiSpan>
                  <UiStrong>
                    ₹
                    {Number(
                      viewingPODetail.totals.total_taxable_value,
                    ).toLocaleString("en-IN", { minimumFractionDigits: 2 })}
                  </UiStrong>
                </UiBox>
                {Number(viewingPODetail.totals.total_cgst) > 0 && (
                  <UiBox className="flex justify-between text-slate-500">
                    <UiSpan>CGST</UiSpan>
                    <UiSpan>
                      ₹
                      {Number(viewingPODetail.totals.total_cgst).toLocaleString(
                        "en-IN",
                        { minimumFractionDigits: 2 },
                      )}
                    </UiSpan>
                  </UiBox>
                )}
                {Number(viewingPODetail.totals.total_sgst) > 0 && (
                  <UiBox className="flex justify-between text-slate-500">
                    <UiSpan>SGST</UiSpan>
                    <UiSpan>
                      ₹
                      {Number(viewingPODetail.totals.total_sgst).toLocaleString(
                        "en-IN",
                        { minimumFractionDigits: 2 },
                      )}
                    </UiSpan>
                  </UiBox>
                )}
                {Number(viewingPODetail.totals.total_igst) > 0 && (
                  <UiBox className="flex justify-between text-slate-500">
                    <UiSpan>IGST</UiSpan>
                    <UiSpan>
                      ₹
                      {Number(viewingPODetail.totals.total_igst).toLocaleString(
                        "en-IN",
                        { minimumFractionDigits: 2 },
                      )}
                    </UiSpan>
                  </UiBox>
                )}
                <UiBox className="flex justify-between text-slate-600 border-t border-line/60 pt-1">
                  <UiSpan>{t("Total Tax")}</UiSpan>
                  <UiSpan>
                    ₹
                    {Number(viewingPODetail.totals.total_tax).toLocaleString(
                      "en-IN",
                      { minimumFractionDigits: 2 },
                    )}
                  </UiSpan>
                </UiBox>
                <UiBox className="flex justify-between text-forest font-bold text-sm border-t border-line pt-1">
                  <UiSpan>{t("Grand Total")}</UiSpan>
                  <UiSpan>
                    ₹
                    {Number(viewingPODetail.totals.grand_total).toLocaleString(
                      "en-IN",
                      { minimumFractionDigits: 2 },
                    )}
                  </UiSpan>
                </UiBox>
              </UiBox>
            </UiBox>

            {viewingPODetail.grns.length > 0 && (
              <UiBox className="rounded-lg border border-line p-3">
                <UiH3 className="text-xs font-bold text-slate-700">
                  {t("Linked Goods Receipts (GRNs)")}
                </UiH3>
                <UiBox className="mt-2 space-y-1">
                  {viewingPODetail.grns.map((g) => (
                    <UiBox
                      key={g.id}
                      className="flex items-center justify-between text-xs text-slate-600"
                    >
                      <UiSpan className="font-semibold">{g.number}</UiSpan>
                      <UiSpan className="text-slate-500">
                        {g.received_at
                          ? new Date(g.received_at).toLocaleDateString()
                          : "-"}
                      </UiSpan>
                      <UiSpan className="rounded bg-slate-100 px-2 py-0.5 text-[10px] font-semibold">
                        {g.quality_status}
                      </UiSpan>
                    </UiBox>
                  ))}
                </UiBox>
              </UiBox>
            )}
          </UiBox>
        </UiModal>
      )}

      {/* GRN Detail & Inward Slip Modal Dialog */}
      {viewingGRNDetail && (
        <UiModal onClose={() => setViewingGRNDetail(null)}>
          <UiBox className="space-y-5 p-6">
            <UiBox className="flex flex-wrap items-center justify-between gap-4 border-b border-line pb-4">
              <UiBox>
                <UiBox className="flex items-center gap-2">
                  <UiH2 className="text-xl font-bold">
                    {viewingGRNDetail.number}
                  </UiH2>
                  <UiSpan
                    className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                      viewingGRNDetail.quality_status === "ACCEPTED"
                        ? "bg-emerald-100 text-emerald-800"
                        : viewingGRNDetail.quality_status === "PENDING"
                          ? "bg-amber-100 text-amber-800"
                          : viewingGRNDetail.quality_status === "PARTIAL"
                            ? "bg-blue-100 text-blue-800"
                            : "bg-rose-100 text-rose-800"
                    }`}
                  >
                    {viewingGRNDetail.quality_status}
                  </UiSpan>
                </UiBox>
                <UiText className="mt-1 text-xs text-slate-500">
                  {t("Inward Date: ")}
                  {viewingGRNDetail.received_at || t("Not specified")}
                  {t(" · PO: ")}
                  {viewingGRNDetail.purchase_order
                    ? viewingGRNDetail.purchase_order.number
                    : t("Direct")}
                </UiText>
              </UiBox>
              <UiBox className="flex items-center gap-2">
                <UiButton
                  type="button"
                  onClick={() => void printGRN(viewingGRNDetail.id)}
                  disabled={printingGRNId === viewingGRNDetail.id}
                  className="rounded-lg bg-forest px-3.5 py-1.5 text-xs font-semibold text-white inline-flex items-center gap-1.5"
                >
                  <Printer size={14} />
                  {printingGRNId === viewingGRNDetail.id
                    ? t("Opening…")
                    : t("Print Inward Slip")}
                </UiButton>
                <UiButton
                  type="button"
                  onClick={() => setViewingGRNDetail(null)}
                  className="rounded-lg border border-line px-3 py-1.5 text-xs font-medium inline-flex items-center gap-1"
                >
                  <X size={14} />
                  {t("Close")}
                </UiButton>
              </UiBox>
            </UiBox>

            <UiBox className="grid gap-4 sm:grid-cols-2">
              <UiBox className="rounded-lg border border-line bg-slate-50 p-3.5 text-xs space-y-1">
                <UiText className="font-bold uppercase tracking-wider text-[10px] text-slate-500">
                  {t("Vendor / Supplier")}
                </UiText>
                <UiText className="font-semibold text-sm text-slate-900">
                  {viewingGRNDetail.vendor.name}
                </UiText>
                <UiText className="text-slate-600">
                  GSTIN: {viewingGRNDetail.vendor.gstin || t("Unregistered")}
                </UiText>
                {viewingGRNDetail.vendor.pan && (
                  <UiText className="text-slate-600">
                    PAN: {viewingGRNDetail.vendor.pan}
                  </UiText>
                )}
                {viewingGRNDetail.vendor.state_code && (
                  <UiText className="text-slate-600">
                    {t("State Code: ")}
                    {viewingGRNDetail.vendor.state_code}
                  </UiText>
                )}
              </UiBox>

              <UiBox className="rounded-lg border border-line bg-slate-50 p-3.5 text-xs space-y-1">
                <UiText className="font-bold uppercase tracking-wider text-[10px] text-slate-500">
                  {t("Warehouse Location & Reference")}
                </UiText>
                <UiText className="font-semibold text-sm text-slate-900 flex items-center gap-1.5">
                  <Building2 size={15} className="text-forest" />
                  {viewingGRNDetail.branch
                    ? viewingGRNDetail.branch.name
                    : t("Corporate / Main Warehouse")}
                </UiText>
                <UiText className="text-slate-600">
                  {t("Branch Code: ")}
                  {viewingGRNDetail.branch
                    ? viewingGRNDetail.branch.code
                    : t("main")}
                </UiText>
                {viewingGRNDetail.purchase_order && (
                  <UiText className="text-slate-600">
                    {t("PO Number: ")}
                    <strong>{viewingGRNDetail.purchase_order.number}</strong> (
                    {viewingGRNDetail.purchase_order.order_date || t("No date")}
                    )
                  </UiText>
                )}
              </UiBox>
            </UiBox>

            <UiBox className="overflow-x-auto rounded-lg border border-line">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-100 text-slate-700 uppercase font-semibold text-[10px]">
                  <tr>
                    <th className="p-2.5">#</th>
                    <th className="p-2.5">{t("Item Description")}</th>
                    <th className="p-2.5">{t("Item Code")}</th>
                    <th className="p-2.5 text-right">{t("PO Ordered")}</th>
                    <th className="p-2.5 text-right">{t("Received Qty")}</th>
                    <th className="p-2.5 text-right">{t("Rate")}</th>
                    <th className="p-2.5 text-right">{t("Est. Value")}</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line bg-white">
                  {viewingGRNDetail.lines.map((line, idx) => (
                    <tr key={line.id} className="hover:bg-slate-50/50">
                      <td className="p-2.5 text-slate-500 font-medium">
                        {idx + 1}
                      </td>
                      <td className="p-2.5 font-medium text-slate-900">
                        {line.description}
                      </td>
                      <td className="p-2.5 text-slate-500">
                        {line.item_code || "-"}
                      </td>
                      <td className="p-2.5 text-right text-slate-600">
                        {line.po_quantity} {line.uom}
                      </td>
                      <td className="p-2.5 text-right font-bold text-forest">
                        {line.quantity_received} {line.uom}
                      </td>
                      <td className="p-2.5 text-right text-slate-600">
                        ₹
                        {Number(line.po_rate).toLocaleString("en-IN", {
                          minimumFractionDigits: 2,
                        })}
                      </td>
                      <td className="p-2.5 text-right font-semibold text-slate-900">
                        ₹
                        {Number(line.total_amount).toLocaleString("en-IN", {
                          minimumFractionDigits: 2,
                        })}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </UiBox>

            <UiBox className="grid gap-4 sm:grid-cols-2 items-start">
              <UiBox className="rounded-lg border border-line bg-slate-50 p-3 text-xs space-y-1">
                <UiText className="font-bold text-[10px] uppercase tracking-wider text-slate-500">
                  {t("Quality Inspection Remarks")}
                </UiText>
                <UiText className="text-slate-700 leading-relaxed">
                  {viewingGRNDetail.quality_note ||
                    t(
                      "No inspection remarks recorded. Goods verified for count and physical condition.",
                    )}
                </UiText>
                {viewingGRNDetail.service_accepted && (
                  <UiText className="text-emerald-700 font-semibold pt-1">
                    {t("✓ Service Accepted (Ref: ")}
                    {viewingGRNDetail.service_acceptance_reference || t("N/A")})
                  </UiText>
                )}
              </UiBox>

              <UiBox className="rounded-lg border border-line bg-slate-50 p-3 space-y-1.5 text-xs">
                <UiBox className="flex justify-between text-slate-600">
                  <UiSpan>{t("Total Line Items")}</UiSpan>
                  <UiStrong>{viewingGRNDetail.totals.total_lines}</UiStrong>
                </UiBox>
                <UiBox className="flex justify-between text-slate-600">
                  <UiSpan>{t("Total Quantity Inwarded")}</UiSpan>
                  <UiStrong>
                    {viewingGRNDetail.totals.total_quantity_received}
                  </UiStrong>
                </UiBox>
                <UiBox className="flex justify-between text-forest font-bold text-sm border-t border-line pt-1">
                  <UiSpan>{t("Est. Inward Valuation")}</UiSpan>
                  <UiSpan>
                    ₹
                    {Number(
                      viewingGRNDetail.totals.total_estimated_value,
                    ).toLocaleString("en-IN", { minimumFractionDigits: 2 })}
                  </UiSpan>
                </UiBox>
              </UiBox>
            </UiBox>
          </UiBox>
        </UiModal>
      )}
    </UiSection>
  );
}
