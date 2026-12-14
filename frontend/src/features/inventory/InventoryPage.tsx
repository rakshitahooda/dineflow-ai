import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Package, Plus, RefreshCw, AlertTriangle, ArrowDownUp, History, X } from 'lucide-react';
import { apiClient } from '../../services/apiClient';

type Item = { id: number; name: string; unit: string; quantity: string; reorder_level: string; status: 'healthy'|'low'|'out'; version: number };
type Movement = { id: number; kind: string; delta: string; balance: string; reason: string; created_at: string };
type Mode = 'add'|'adjust'|'threshold'|'history';
const field = 'w-full rounded-lg border border-brand-border bg-white px-3 py-2 text-sm text-brand-plum focus:outline-none focus:ring-2 focus:ring-amber-300';
const primary = 'inline-flex items-center justify-center gap-2 rounded-lg bg-brand-plum px-4 py-2 text-sm font-semibold text-white hover:bg-brand-plum-light disabled:opacity-50';
const secondary = 'inline-flex items-center justify-center gap-2 rounded-lg border border-brand-border bg-white px-3 py-2 text-sm font-medium text-brand-plum hover:bg-brand-cream disabled:opacity-50';
const qty = (v: string) => Number(v).toLocaleString(undefined, { maximumFractionDigits: 3 });
function validQuantity(v: string) { return /^\d{1,9}(\.\d{1,3})?$/.test(v) && Number(v) <= 999999999; }
const labels: Record<string,string> = {opening:'Opening stock',receive:'Received',use:'Used',waste:'Waste',count:'Physical count'};

export const InventoryPage: React.FC = () => {
  const [items, setItems] = useState<Item[] | null>(null);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [updated, setUpdated] = useState<Date|null>(null);
  const [search, setSearch] = useState('');
  const [filter, setFilter] = useState('all');
  const [mode, setMode] = useState<Mode|null>(null);
  const [selected, setSelected] = useState<Item|null>(null);
  const [name, setName] = useState('');
  const [unit, setUnit] = useState('kg');
  const [quantity, setQuantity] = useState('0');
  const [threshold, setThreshold] = useState('0');
  const [kind, setKind] = useState('receive');
  const [reason, setReason] = useState('');
  const [requestId, setRequestId] = useState('');
  const [busy, setBusy] = useState(false);
  const [formError, setFormError] = useState('');
  const [movements, setMovements] = useState<Movement[]>([]);
  const [more, setMore] = useState(false);
  const mounted = useRef(true);
  const generation = useRef(0);
  const historyGeneration = useRef(0);
  const dialog = useRef<HTMLDialogElement>(null);
  const refresh = useCallback(async () => {
    const g = ++generation.current;
    try {
      const rows = await apiClient.get<Item[]>('/api/inventory');
      if (mounted.current && g === generation.current) { setItems(rows); setError(''); setUpdated(new Date()); }
    } catch { if (mounted.current && g === generation.current) setError('Inventory could not refresh. Any previous balances below may be out of date.'); }
  }, []);
  useEffect(() => { mounted.current=true; void refresh(); const t=window.setInterval(() => void refresh(),30000); return () => {mounted.current=false; generation.current++; historyGeneration.current++; window.clearInterval(t);}; },[refresh]);
  useEffect(() => { if (mode) dialog.current?.showModal(); else dialog.current?.close(); },[mode]);
  const close = () => { if (!busy) { historyGeneration.current++; setMode(null); } };
  const open = (next: Mode, item: Item|null = null) => {
    setSelected(item); setMode(next); setFormError(''); setNotice(''); setName(''); setUnit('kg'); setQuantity(next==='adjust'?'':'0'); setThreshold(item?.reorder_level || '0'); setKind('receive'); setReason(''); setRequestId(crypto.randomUUID()); setMovements([]); setMore(false);
    if(next==='history' && item) void loadHistory(item.id, undefined, false);
  };
  const loadHistory = async (id:number, before?:number, append=false) => {
    const g=++historyGeneration.current; setBusy(true); setFormError('');
    try { const rows=await apiClient.get<Movement[]>(`/api/inventory/${id}/movements?limit=50${before?`&before=${before}`:''}`); if(mounted.current && g===historyGeneration.current) {setMovements(old=>append?[...old,...rows]:rows); setMore(rows.length===50);} }
    catch { if(mounted.current && g===historyGeneration.current) setFormError('Could not load the stock log. Reopen it to retry.'); }
    finally { if(mounted.current && g===historyGeneration.current) setBusy(false); }
  };
  const save = async (event:React.FormEvent) => {
    event.preventDefault(); setFormError('');
    if((mode==='add' && (!name.trim() || !validQuantity(threshold))) || (mode==='threshold' && !validQuantity(threshold)) || ((mode==='add'||mode==='adjust') && !validQuantity(quantity))) { setFormError('Enter quantities from 0 to 999,999,999 with up to three decimal places. A name is required.'); return; }
    if(mode==='adjust' && ((kind!=='count' && Number(quantity)===0) || !reason.trim())) {setFormError('Enter a positive amount and a reason. A physical count may be zero.');return;}
    setBusy(true);
    try {
      if(mode==='add') await apiClient.post('/api/inventory',{name:name.trim(),unit,quantity,reorder_level:threshold});
      else if(selected && mode==='threshold') await apiClient.patch(`/api/inventory/${selected.id}`,{reorder_level:threshold,expected_version:selected.version});
      else if(selected && mode==='adjust') await apiClient.post(`/api/inventory/${selected.id}/adjustments`,{kind,quantity,reason:reason.trim(),expected_version:selected.version,request_id:requestId});
      if(mounted.current) {setMode(null); setNotice('Inventory saved.'); await refresh();}
    } catch(e) { if(mounted.current) setFormError(e instanceof Error?e.message:'Could not save. Check the connection and retry.'); }
    finally { if(mounted.current) setBusy(false); }
  };
  const visible=(items||[]).filter(i=>i.name.toLowerCase().includes(search.trim().toLowerCase()) && (filter==='all'||filter==='attention'&&i.status!=='healthy'||filter===i.status));
  const low=(items||[]).filter(i=>i.status==='low').length, out=(items||[]).filter(i=>i.status==='out').length;
  return <div className="space-y-6">
    <div className="flex flex-wrap items-end justify-between gap-4"><div><p className="flex items-center gap-2 text-xs font-bold uppercase tracking-widest text-brand-muted"><Package className="h-4 w-4"/>Stock room</p><h1 className="mt-2 text-3xl sm:text-4xl font-bold text-brand-plum">Every ingredient accounted for.</h1><p className="mt-2 text-sm text-brand-muted">Record what comes in, what gets used and what needs replenishing.</p></div><button className={primary} onClick={()=>open('add')} disabled={items===null}><Plus className="h-4 w-4"/>Add ingredient</button></div>
    <div className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-950">Manual stock ledger · Orders do not deduct ingredients automatically. Stock does not change menu availability. No inventory is prefilled.</div>
    <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">{[['Ingredients',items===null?'-':String(items.length),'Tracked individually, in their own units'],['Running low',items===null?'-':String(low),'At or below your reorder level'],['Out of stock',items===null?'-':String(out),'Zero recorded balance']].map(([label,value,note])=><div key={label} className="rounded-2xl border border-brand-border bg-white p-5"><p className="text-xs uppercase tracking-wider font-semibold text-brand-muted">{label}</p><p className="mt-2 text-3xl font-bold text-brand-plum">{value}</p><p className="mt-1 text-xs text-brand-muted">{note}</p></div>)}</div>
    {error&&<div role="alert" className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">{error} <button className="underline" onClick={()=>void refresh()}>Retry</button></div>}
    {notice&&<p role="status" className="text-sm text-emerald-800">{notice}</p>}
    <section className="rounded-2xl border border-brand-border bg-white overflow-hidden">
      <div className="flex flex-wrap gap-3 items-center justify-between p-4 border-b border-brand-border"><div className="flex flex-wrap gap-3"><input aria-label="Search ingredients" placeholder="Search ingredients…" value={search} onChange={e=>setSearch(e.target.value)} className={`${field} !w-56`}/><select aria-label="Stock filter" value={filter} onChange={e=>setFilter(e.target.value)} className={`${field} !w-auto`}><option value="all">All stock</option><option value="attention">Needs attention</option><option value="low">Running low</option><option value="out">Out of stock</option><option value="healthy">Healthy stock</option></select></div><button className={secondary} onClick={()=>void refresh()}><RefreshCw className="h-4 w-4"/>Refresh</button></div>
      {items===null?<p className="p-10 text-center text-brand-muted">{error?'Inventory unavailable. Restore the connection to load stock.':'Loading inventory…'}</p>:items.length===0?<div className="p-12 text-center"><Package className="mx-auto h-9 w-9 text-brand-muted"/><h2 className="mt-3 font-semibold text-brand-plum">Start with a physical stock count</h2><p className="mt-2 text-sm text-brand-muted">Add your first ingredient with its measured balance and reorder level.</p></div>:visible.length===0?<p className="p-10 text-center text-brand-muted">No ingredients match these filters.</p>:<div className="divide-y divide-brand-border">{visible.map(item=><article key={item.id} className="p-5 flex flex-wrap items-center justify-between gap-4"><div className="min-w-0"><div className="flex flex-wrap gap-2 items-center"><h2 className="font-semibold text-brand-plum break-all">{item.name}</h2><span className={`text-xs rounded-full px-2.5 py-1 font-medium ${item.status==='healthy'?'bg-emerald-50 text-emerald-800':item.status==='out'?'bg-rose-50 text-rose-800':'bg-amber-50 text-amber-900'}`}>{item.status==='healthy'?'Healthy':item.status==='out'?'Out of stock':'Running low'}</span></div><p className="mt-2 text-2xl font-bold text-brand-plum">{qty(item.quantity)} <span className="text-sm font-normal text-brand-muted">{item.unit} on hand</span></p><p className="mt-1 text-xs text-brand-muted">Reorder at {qty(item.reorder_level)} {item.unit}{item.status!=='healthy'&&<span className="inline-flex items-center gap-1 ml-2 text-amber-800"><AlertTriangle className="h-3 w-3"/>Check stock before service</span>}</p></div><div className="flex flex-wrap gap-2"><button className={primary} aria-label={`Adjust ${item.name}`} onClick={()=>open('adjust',item)}><ArrowDownUp className="h-4 w-4"/>Adjust stock</button><button className={secondary} aria-label={`Reorder level for ${item.name}`} onClick={()=>open('threshold',item)}>Reorder level</button><button className={secondary} aria-label={`History for ${item.name}`} onClick={()=>open('history',item)}><History className="h-4 w-4"/>Log</button></div></article>)}</div>}
    </section>
    <p className="text-xs text-brand-muted">{updated?`Last refreshed ${updated.toLocaleTimeString()}. `:''}Refreshes every 30 seconds. Quantities support three decimal places; units cannot be changed after creation.</p>
    <dialog ref={dialog} aria-labelledby="inventory-dialog-title" onCancel={e=>{if(busy)e.preventDefault();else close();}} className="w-[calc(100%-2rem)] max-w-lg rounded-2xl border border-brand-border p-0 text-brand-plum shadow-xl backdrop:bg-brand-plum/40">
      <div className="p-5 flex items-center justify-between gap-3 border-b border-brand-border"><h2 id="inventory-dialog-title" className="text-xl font-bold">{mode==='add'?'Add ingredient':mode==='adjust'?`Adjust ${selected?.name}`:mode==='threshold'?`Reorder level · ${selected?.name}`:`Stock log · ${selected?.name}`}</h2><button aria-label="Close dialog" disabled={busy} onClick={close}><X className="h-5 w-5"/></button></div>
      {mode==='history'?<div className="p-5 space-y-4"><p className="text-xs text-brand-muted">Newest first · quantities in {selected?.unit}. Entries are append-only; no staff identity is recorded yet.</p>{formError&&<p role="alert" className="text-rose-800">{formError}</p>}{movements.map(m=><div key={m.id} className="border-b border-brand-border pb-3"><div className="flex justify-between gap-2 font-semibold text-sm"><span>{labels[m.kind]||m.kind}</span><span>{Number(m.delta)>0?'+':''}{qty(m.delta)} {selected?.unit}</span></div><p className="text-sm mt-1 break-words">{m.reason}</p><p className="text-xs text-brand-muted mt-1">{new Date(m.created_at).toLocaleString()} · balance {qty(m.balance)} {selected?.unit}</p></div>)}{busy&&<p role="status">Loading log…</p>}{more&&<button className={secondary} disabled={busy} onClick={()=>selected&&void loadHistory(selected.id,movements[movements.length-1]?.id,true)}>Load older entries</button>}</div>:<form onSubmit={save} className="p-5 space-y-4">
        {mode==='add'&&<><label className="block text-sm font-medium">Ingredient name<input autoFocus required maxLength={100} value={name} onChange={e=>setName(e.target.value)} className={`${field} mt-1`} /></label><label className="block text-sm font-medium">Unit<select value={unit} onChange={e=>setUnit(e.target.value)} className={`${field} mt-1`}><option value="kg">Kilograms (kg)</option><option value="g">Grams (g)</option><option value="L">Litres (L)</option><option value="ml">Millilitres (ml)</option><option value="pcs">Pieces (pcs)</option></select></label></>}
        {mode==='adjust'&&<><p className="text-sm text-brand-muted">Recorded balance: {selected&&qty(selected.quantity)} {selected?.unit}. Changes are logged with your reason.</p><label className="block text-sm font-medium">Movement type<select value={kind} onChange={e=>{setKind(e.target.value);setRequestId(crypto.randomUUID());}} className={`${field} mt-1`}><option value="receive">Receive stock (+)</option><option value="use">Record usage (−)</option><option value="waste">Record waste (−)</option><option value="count">Set physical count</option></select></label>{kind==='count'&&<p className="rounded-lg bg-amber-50 p-3 text-sm text-amber-900">Enter the total physically counted, not the amount to add. This replaces the recorded balance and logs the difference.</p>}</>}
        {(mode==='add'||mode==='adjust')&&<label className="block text-sm font-medium">{mode==='add'?'Opening stock':kind==='count'?'Physical count':'Amount'} {selected?`(${selected.unit})`:`(${unit})`}<input required inputMode="decimal" value={quantity} onChange={e=>{setQuantity(e.target.value);setRequestId(crypto.randomUUID());}} className={`${field} mt-1`}/></label>}
        {(mode==='add'||mode==='threshold')&&<label className="block text-sm font-medium">Reorder level {selected?`(${selected.unit})`:`(${unit})`}<input required inputMode="decimal" value={threshold} onChange={e=>setThreshold(e.target.value)} className={`${field} mt-1`}/><span className="block mt-1 text-xs text-brand-muted">A positive balance at or below this level is flagged as low.</span></label>}
        {mode==='adjust'&&<label className="block text-sm font-medium">Reason<textarea required maxLength={300} placeholder="Delivery, prep usage, spoilage or count correction…" value={reason} onChange={e=>{setReason(e.target.value);setRequestId(crypto.randomUUID());}} className={`${field} mt-1`}/></label>}
        {formError&&<p role="alert" className="rounded-lg bg-rose-50 p-3 text-sm text-rose-800">{formError}</p>}
        <div className="flex justify-end gap-2"><button type="button" className={secondary} disabled={busy} onClick={close}>Cancel</button><button className={primary} disabled={busy}>{busy?'Saving…':'Save inventory'}</button></div>
      </form>}
    </dialog>
  </div>;
};
