"use client";
import { ProviderMessage } from "@/components/provider-message";
import { useLanguage, translateLabel } from "@/components/language-provider";

import { useState } from "react";
import { apiFetch } from "@/lib/api";
import { useAdminIdentity } from "@/components/admin/admin-context";
import { Switch } from "@/components/ui/switch";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { CircleDollarSign } from "lucide-react";

export const solutionNames = ["InvoiceFlow", "Procure", "Reconcile", "SettleView", "Transport", "DriverFinance"];
export type CatalogFeature = { key:string; name:string; description:string; solution_name?:string; monthly_price?:number|null; price_basis?:string };
export const featurePrice = (price?:number|null) => price == null ? "Not priced" : new Intl.NumberFormat("en-IN", {style:"currency",currency:"INR",maximumFractionDigits:2}).format(price/100);
export function groupFeatures<T extends {solution_name?:string}>(features:T[]) {
  return [...solutionNames, "Other"].map(name=>({name,features:features.filter(feature=>(feature.solution_name||"Other")===name)}));
}

export function GroupedFeatureAccess({features,busy,onToggle}:{features:(CatalogFeature&{enabled:boolean;source?:string})[];busy:boolean;onToggle:(key:string,enabled:boolean)=>void}){
  const { t } = useLanguage();
  return <div className="mt-5 space-y-4">{groupFeatures(features).filter(group=>group.features.length).map(group=>{
    const enabled=group.features.filter(f=>f.enabled);
    const total=enabled.reduce((sum,f)=>sum+(f.monthly_price||0),0);
    const unpriced=enabled.filter(f=>f.monthly_price==null).length;
    return <details key={group.name} open={group.name==="Transport"||group.name==="DriverFinance"} className="overflow-hidden rounded-xl border border-line"><summary className="flex cursor-pointer flex-wrap items-center justify-between gap-2 bg-slate-50 px-4 py-3 focus-visible:outline focus-visible:outline-2 focus-visible:outline-forest"><div><h3 className="text-sm font-semibold">{group.name}</h3><p className="text-[11px] text-slate-500">{enabled.length}{t(" of ")}{group.features.length}{t(" enabled")}</p></div><p className="text-right text-xs font-medium">{featurePrice(total)} / month<span className="mt-0.5 block text-[10px] font-normal text-slate-500">{t("Catalog estimate")}{unpriced?t(" · {value1} unpriced", { value1: String(unpriced) }):""}</span></p></summary><div className="divide-y divide-line">{group.features.map(feature=><div key={feature.key} className="flex items-center gap-3 px-4 py-3"><Switch aria-label={t("{value1} access", { value1: String(feature.name) })} checked={feature.enabled} disabled={busy} onCheckedChange={enabled=>onToggle(feature.key,enabled)}/><div className="min-w-0 flex-1"><p className="text-sm font-medium">{feature.name}</p><p className="mt-0.5 text-[10px] text-slate-500">{feature.key==="fleet_management"?t("Master access for Transport and DriverFinance"):feature.source||feature.description||feature.key}</p></div><p className="shrink-0 text-xs tabular-nums text-slate-600">{featurePrice(feature.monthly_price)}</p></div>)}</div></details>;
  })}</div>;
}

export function FeatureCatalogPricing({features,onSaved}:{features:CatalogFeature[];onSaved:()=>Promise<void>}) {
  const { t } = useLanguage();
  const identity=useAdminIdentity();
  const [editing,setEditing]=useState<CatalogFeature|null>(null);
  const [price,setPrice]=useState("");const [solution,setSolution]=useState("");
  const [reason,setReason]=useState("");const [busy,setBusy]=useState(false);const [message,setMessage]=useState("");
  const [active,setActive]=useState("Transport");
  const [open,setOpen]=useState(false);
  async function save(event:React.FormEvent){
    event.preventDefault();if(!editing)return;
    const raw=price.trim();
    if(raw&&!/^\d{1,9}(\.\d{1,2})?$/.test(raw)){setMessage("Enter a non-negative rupee amount with at most two decimal places.");return;}
    const [whole,fraction=""]=raw.split(".");
    const paise=raw?Number(whole)*100+Number(fraction.padEnd(2,"0")):null;
    setBusy(true);setMessage("");
    try{const response=await apiFetch(`/admin/features/${editing.key}/pricing`,{method:"PATCH",body:JSON.stringify({solution_name:solution,monthly_price:paise,price_basis:"COMPANY",reason})});const body=await response.json();if(!response.ok)throw new Error(body.error||JSON.stringify(body));await onSaved();setEditing(null);setMessage("Catalog price saved. Existing invoices and checkout amounts are unchanged.");}catch(error){setMessage(error instanceof Error?error.message:"Could not save price.");}finally{setBusy(false);}
  }
  return <>
    <button type="button" onClick={()=>setOpen(true)} className="inline-flex items-center gap-2 rounded-lg border border-line bg-white px-3 py-2 text-xs font-semibold text-forest shadow-sm transition hover:bg-mint focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-forest"><CircleDollarSign size={15}/>{t("Solution & feature pricing")}</button>
    <Dialog open={open} onOpenChange={next => { setOpen(next); if (!next) setEditing(null); }}>
      <DialogContent className="flex max-h-[90dvh] w-[calc(100%-2rem)] max-w-5xl flex-col gap-0 overflow-hidden p-0">
        <DialogHeader className="shrink-0 border-b border-line px-5 py-4 pr-12 text-left">
          <DialogTitle>{t("Solution & feature pricing")}</DialogTitle>
          <DialogDescription className="mt-1 text-xs leading-5">{t("Monthly catalog estimates per company. Configure access separately; customer checkout uses the subscription plan price.")}</DialogDescription>
        </DialogHeader>
        <div className="min-h-0 flex-1 overflow-y-auto p-5">
    <section>
    <div className="flex flex-wrap items-start justify-between gap-3"><div><h2 className="text-lg font-semibold">{t("Monthly catalog prices")}</h2><p className="mt-1 text-xs leading-5 text-slate-500">{t("Choose a solution to view and manage its feature prices.")}</p></div><span className="rounded-full bg-mint px-3 py-1 text-xs font-medium text-forest">{t("6 solutions · INR / company / month")}</span></div>
    {message&&<p role="status" className="mt-3 rounded-lg border border-line p-3 text-sm"><ProviderMessage message={message} /></p>}
    <div role="tablist" aria-label={t("Solution pricing")} className="my-4 flex flex-wrap gap-2">{solutionNames.map(name=><button key={name} type="button" role="tab" aria-selected={active===name} onClick={()=>setActive(name)} className={`rounded-lg border px-3 py-2 text-xs font-semibold ${active===name?"border-forest bg-forest text-white":"border-line text-slate-600"}`}>{name}<span className="ml-2 opacity-70">{features.filter(f=>f.solution_name===name).length}</span></button>)}</div>
    <div className="divide-y divide-line">{features.filter(f=>f.solution_name===active).map(feature=><div key={feature.key} className="flex flex-wrap items-center gap-3 py-3"><div className="min-w-0 flex-1"><p className="text-sm font-semibold">{feature.name}</p><p className="mt-0.5 text-xs text-slate-500">{translateLabel(feature.description, t)||feature.key}</p></div><div className="text-right"><p className="text-sm font-semibold tabular-nums">{featurePrice(feature.monthly_price)}</p><p className="text-[10px] text-slate-500">{t("per company / month")}</p></div>{identity?.role==="SUPER_ADMIN"&&<button type="button" disabled={busy} onClick={()=>{setEditing(feature);setPrice(feature.monthly_price==null?"":(feature.monthly_price/100).toFixed(2));setSolution(feature.solution_name||active);setReason("");}} className="rounded-lg border border-line px-3 py-2 text-xs font-semibold text-forest">{t("Edit price")}</button>}</div>)}</div>
    {!features.some(f=>f.solution_name===active)&&<p className="py-6 text-center text-sm text-slate-500">{t("No features assigned to this solution.")}</p>}
    </section>
        </div>
      </DialogContent>
    </Dialog>
    <Dialog open={Boolean(editing)} onOpenChange={next => { if (!next && !busy) setEditing(null); }}>
      <DialogContent className="max-h-[90dvh] w-[calc(100%-2rem)] overflow-y-auto sm:max-w-lg">
        <DialogHeader className="pr-8 text-left">
          <DialogTitle>{t("Update feature pricing")}</DialogTitle>
          <DialogDescription>{t("Review the feature, choose its solution, and enter the new catalog price.")}</DialogDescription>
        </DialogHeader>
        {editing && <form onSubmit={event=>void save(event)} className="space-y-4">
          <div className="rounded-lg border border-line bg-slate-50 p-3">
            <p className="text-[10px] font-semibold uppercase tracking-wide text-slate-500">{t("Feature being updated")}</p>
            <p className="mt-1 text-sm font-semibold text-slate-900">{editing.name}</p>
            <p className="mt-0.5 font-mono text-[11px] text-slate-500">{editing.key}</p>
            {editing.description && <p className="mt-2 text-xs leading-5 text-slate-600">{editing.description}</p>}
            <p className="mt-2 border-t border-line pt-2 text-xs text-slate-600">{t("Current price: ")}<span className="font-semibold tabular-nums">{featurePrice(editing.monthly_price)}</span>{t(" per company / month")}</p>
          </div>
          <label className="block text-xs font-medium">{t("Solution")}<select value={solution} onChange={e=>setSolution(e.target.value)} className="mt-1.5 w-full rounded-lg border border-line bg-white p-2.5 text-sm">{solutionNames.map(name=><option key={name}>{name}</option>)}</select></label>
          <label className="block text-xs font-medium">{t("Pricing basis")}<select value="COMPANY" disabled className="mt-1.5 w-full rounded-lg border border-line bg-slate-100 p-2.5 text-sm text-slate-600"><option value="COMPANY">{t("Per company / month")}</option></select><span className="mt-1 block text-[10px] font-normal text-slate-500">{t("This catalog currently supports company-based pricing.")}</span></label>
          <label className="block text-xs font-medium">{t("New monthly price (₹ / company)")}<input inputMode="decimal" value={price} onChange={e=>setPrice(e.target.value)} placeholder={t("Leave blank for not priced")} className="mt-1.5 w-full rounded-lg border border-line bg-white p-2.5 text-sm"/><span className="mt-1 block text-[10px] font-normal text-slate-500">{t("Enter a rupee amount with up to two decimal places, or leave blank to remove pricing.")}</span></label>
          <label className="block text-xs font-medium">{t("Price change reason")}<input required minLength={8} maxLength={500} value={reason} onChange={e=>setReason(e.target.value)} placeholder={t("Explain why this catalog price is changing")} className="mt-1.5 w-full rounded-lg border border-line bg-white p-2.5 text-sm"/><span className="mt-1 block text-[10px] font-normal text-slate-500">{t("Required for the pricing audit log (8–500 characters).")}</span></label>
          {message && <p role="alert" className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800"><ProviderMessage message={message} /></p>}
          <div className="flex justify-end gap-2 border-t border-line pt-4"><button type="button" disabled={busy} onClick={()=>setEditing(null)} className="rounded-lg border border-line px-3 py-2 text-xs font-semibold">{t("Cancel")}</button><button disabled={busy} className="rounded-lg bg-forest px-3 py-2 text-xs font-semibold text-white disabled:opacity-60">{busy?t("Saving…"):t("Save price")}</button></div>
        </form>}
      </DialogContent>
    </Dialog>
  </>;
}
