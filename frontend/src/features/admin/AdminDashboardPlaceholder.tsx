import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { AlertTriangle, LayoutDashboard, Plus, RefreshCw, UtensilsCrossed } from 'lucide-react';
import { apiClient } from '../../services/apiClient';
import type { MenuItem, Order } from '../../types';

type Form = { name: string; category: string; description: string; price: string; is_available: boolean };
const emptyForm = (): Form => ({ name: '', category: '', description: '', price: '', is_available: true });
const money = (paise: number) => `₹${(paise / 100).toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
const dateLabel = (value: string) => {
  const date = new Date(value);
  return Number.isNaN(date.valueOf()) ? 'Date unavailable' : date.toLocaleString();
};
function parsePrice(value: string): number | null {
  const match = /^(\d{1,9})(?:\.(\d{1,2}))?$/.exec(value.trim());
  if (!match) return null;
  const paise = Number(match[1]) * 100 + Number((match[2] || '').padEnd(2, '0'));
  return paise > 0 && Number.isSafeInteger(paise) ? paise : null;
}
const input = 'w-full rounded-lg border border-brand-border bg-white px-3 py-2 text-sm text-brand-plum focus:outline-none focus:ring-2 focus:ring-amber-300';
const button = 'inline-flex items-center justify-center gap-2 rounded-lg bg-brand-plum px-4 py-2 text-sm font-semibold text-white hover:bg-brand-plum-light disabled:opacity-50';
const outline = 'inline-flex items-center justify-center gap-2 rounded-lg border border-brand-border bg-white px-3 py-2 text-sm font-medium text-brand-plum hover:bg-brand-cream disabled:opacity-50';

export const AdminDashboardPlaceholder: React.FC = () => {
  const [orders, setOrders] = useState<Order[] | null>(null);
  const [menu, setMenu] = useState<MenuItem[] | null>(null);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [busy, setBusy] = useState(false);
  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState<number | null>(null);
  const [form, setForm] = useState<Form>(emptyForm);
  const [filter, setFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('All');
  const [updated, setUpdated] = useState<Date | null>(null);
  const [pendingDelete, setPendingDelete] = useState<MenuItem | null>(null);
  const mounted = useRef(true);
  const sequence = useRef(0);

  const refresh = useCallback(async () => {
    const current = ++sequence.current;
    const results = await Promise.allSettled([apiClient.getOrders(), apiClient.getMenuItems()]);
    if (!mounted.current || current !== sequence.current) return;
    const failures: string[] = [];
    if (results[0].status === 'fulfilled') setOrders(results[0].value); else failures.push('orders');
    if (results[1].status === 'fulfilled') setMenu(results[1].value); else failures.push('menu');
    setError(failures.length ? `Could not refresh ${failures.join(' and ')}. Previous information may be out of date.` : '');
    if (!failures.length) setUpdated(new Date());
  }, []);

  useEffect(() => {
    mounted.current = true; void refresh();
    const timer = window.setInterval(() => void refresh(), 30000);
    return () => { mounted.current = false; sequence.current++; window.clearInterval(timer); };
  }, [refresh]);

  const visibleMenu = useMemo(() => (menu || []).filter(item => `${item.name} ${item.category}`.toLowerCase().includes(filter.toLowerCase().trim())), [menu, filter]);
  const visibleOrders = useMemo(() => [...(orders || [])].filter(o => statusFilter === 'All' || o.status === statusFilter).sort((a, b) => b.id - a.id), [orders, statusFilter]);
  const paid = (orders || []).filter(order => order.status === 'Paid');
  const openOrders = (orders || []).filter(order => ['Pending', 'Preparing', 'Ready'].includes(order.status)).length;
  const stat = (label: string, value: string, note: string) => <div className="rounded-2xl border border-brand-border bg-white p-5 shadow-sm"><p className="text-xs font-semibold uppercase tracking-wider text-brand-muted">{label}</p><p className="mt-2 text-3xl font-bold text-brand-plum">{value}</p><p className="mt-1 text-xs text-brand-muted">{note}</p></div>;
  const beginAdd = () => { setEditing(null); setForm(emptyForm()); setNotice(''); setFormOpen(true); };
  const beginEdit = (item: MenuItem) => { setEditing(item.id); setForm({name: item.name, category: item.category, description: item.description || '', price: (item.price_paise / 100).toFixed(2), is_available: item.is_available}); setNotice(''); setFormOpen(true); };
  const save = async (event: React.FormEvent) => {
    event.preventDefault();
    const price = parsePrice(form.price);
    if (!form.name.trim() || !form.category.trim() || price === null) { setNotice('Enter a name, category and positive price with at most two decimal places.'); return; }
    const data = { name: form.name.trim(), category: form.category.trim(), description: form.description.trim() || null, price_paise: price, is_available: form.is_available };
    setBusy(true); setNotice(''); sequence.current++;
    try {
      if (editing === null) await apiClient.createMenuItem(data); else await apiClient.updateMenuItem(editing, data);
      setFormOpen(false); setNotice(editing === null ? 'Dish added.' : 'Dish updated.'); await refresh();
    } catch (err) { setNotice(`Could not save: ${err instanceof Error ? err.message : 'connection error'}. Refresh the menu before trying again.`); }
    finally { setBusy(false); }
  };
  const toggle = async (item: MenuItem) => {
    setBusy(true); setNotice(''); sequence.current++;
    try { await apiClient.updateMenuItem(item.id, {is_available: !item.is_available}); setNotice(`${item.name} is now ${item.is_available ? 'unavailable' : 'available'}.`); await refresh(); }
    catch (err) { setNotice(`Could not update: ${err instanceof Error ? err.message : 'connection error'}. Refresh the menu before trying again.`); }
    finally { setBusy(false); }
  };
  const remove = async (item: MenuItem) => {
    setBusy(true); setNotice(''); sequence.current++;
    try { await apiClient.deleteMenuItem(item.id); setPendingDelete(null); setNotice(`${item.name} deleted.`); if (editing === item.id) setFormOpen(false); await refresh(); }
    catch (err) { setNotice(`Could not delete: ${err instanceof Error ? err.message : 'connection error'}. Refresh the menu before trying again.`); }
    finally { setBusy(false); }
  };

  return <div className="mx-auto max-w-7xl space-y-7 pb-12">
    <header className="rounded-3xl bg-brand-plum px-6 py-7 text-white sm:px-8">
      <div className="flex flex-wrap items-start justify-between gap-5"><div><p className="text-xs font-bold uppercase tracking-[0.2em] text-brand-gold">DineFlow / Operations</p><h1 className="mt-2 flex items-center gap-3 text-3xl font-bold"><LayoutDashboard aria-hidden="true" /> Restaurant dashboard</h1><p className="mt-2 text-sm text-white/75">A clear view of orders and your menu.</p></div><button type="button" onClick={() => void refresh()} className="inline-flex items-center gap-2 rounded-lg border border-white/30 px-3 py-2 text-sm hover:bg-white/10"><RefreshCw size={16}/> Refresh</button></div>
      <p className="mt-5 text-xs text-white/70">{updated ? `Last refreshed ${updated.toLocaleTimeString()} · auto-refresh every 30 seconds` : 'Connecting to the restaurant data…'}</p>
    </header>
    <div className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900"><AlertTriangle className="mr-2 inline h-4 w-4"/>Local staff access is protected by an eight-hour session. Keep both servers on localhost; this is not a public deployment.</div>
    {error && <div role="alert" className="rounded-xl border border-rose-300 bg-rose-50 px-4 py-3 text-sm text-rose-800">{error} <button className="underline" onClick={() => void refresh()}>Try again</button></div>}
    {notice && <div role="status" className="rounded-xl border border-brand-border bg-white px-4 py-3 text-sm">{notice}</div>}
    <section aria-label="Overview" className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
      {stat('Active kitchen', orders === null ? '-' : String(openOrders), 'Pending, preparing or ready')}
      {stat('All orders', orders === null ? '-' : String(orders.length), 'All time')}
      {stat('Paid order total', orders === null ? '-' : money(paid.reduce((sum, o) => sum + o.total_paise, 0)), 'All time · includes tax')}
      {stat('Available dishes', menu === null ? '-' : `${menu.filter(i => i.is_available).length} / ${menu.length}`, 'Currently on the menu')}
    </section>
    <p className="text-xs text-brand-muted">Paid totals use order status, not payment verification. Figures reflect data currently returned by the API.</p>
    <section className="rounded-2xl border border-brand-border bg-white p-5 shadow-sm sm:p-6">
      <div className="flex flex-wrap items-end justify-between gap-4"><div><p className="text-xs font-bold uppercase tracking-wider text-brand-muted">Service overview</p><h2 className="mt-1 text-xl font-bold text-brand-plum">Recent orders</h2></div><label className="text-sm text-brand-muted">Status <select aria-label="Filter order status" className={`${input} ml-1 w-auto`} value={statusFilter} onChange={e => setStatusFilter(e.target.value)}>{['All','Pending','Preparing','Ready','Served','Paid'].map(s => <option key={s}>{s}</option>)}</select></label></div>
      {orders === null ? <p className="mt-5 text-sm text-brand-muted">Order data is unavailable.</p> : visibleOrders.length === 0 ? <p className="mt-5 text-sm text-brand-muted">No orders match this view.</p> : <div className="mt-5 overflow-x-auto"><table className="w-full min-w-[570px] text-left text-sm"><thead className="border-b border-brand-border text-xs uppercase tracking-wider text-brand-muted"><tr><th className="pb-3">Order</th><th className="pb-3">Placed</th><th className="pb-3">Table</th><th className="pb-3">Status</th><th className="pb-3 text-right">Total</th></tr></thead><tbody>{visibleOrders.slice(0,20).map(o => <tr key={o.id} className="border-b border-brand-border/50 last:border-0"><td className="py-3 font-semibold">{o.order_number}</td><td>{dateLabel(o.created_at)}</td><td>{o.table_number || '-'}</td><td><span className="rounded-full bg-brand-cream px-2 py-1 text-xs font-semibold">{o.status}</span></td><td className="text-right">{money(o.total_paise)}</td></tr>)}</tbody></table>{visibleOrders.length > 20 && <p className="mt-3 text-xs text-brand-muted">Showing the most recent 20 of {visibleOrders.length} matching orders.</p>}</div>}
    </section>
    <section className="rounded-2xl border border-brand-border bg-white p-5 shadow-sm sm:p-6">
      <div className="flex flex-wrap items-end justify-between gap-4"><div><p className="text-xs font-bold uppercase tracking-wider text-brand-muted">Your catalog</p><h2 className="mt-1 flex items-center gap-2 text-xl font-bold text-brand-plum"><UtensilsCrossed size={20}/> Menu management</h2></div><button onClick={beginAdd} className={button}><Plus size={16}/> Add dish</button></div>
      {formOpen && <form onSubmit={save} className="mt-5 grid gap-4 rounded-xl border border-brand-border bg-brand-cream p-4 sm:grid-cols-2"><h3 className="font-bold sm:col-span-2">{editing === null ? 'Add a dish' : 'Edit dish'}</h3><label className="space-y-1 text-sm">Dish name<input className={input} required maxLength={120} value={form.name} onChange={e => setForm({...form, name:e.target.value})}/></label><label className="space-y-1 text-sm">Category<input className={input} required maxLength={60} value={form.category} onChange={e => setForm({...form, category:e.target.value})}/></label><label className="space-y-1 text-sm">Price in ₹<input className={input} required inputMode="decimal" placeholder="e.g. 250.00" value={form.price} onChange={e => setForm({...form, price:e.target.value})}/></label><label className="flex items-center gap-2 self-end pb-3 text-sm"><input type="checkbox" checked={form.is_available} onChange={e => setForm({...form, is_available:e.target.checked})}/> Available for ordering</label><label className="space-y-1 text-sm sm:col-span-2">Description <span className="text-brand-muted">(optional)</span><textarea className={input} rows={2} maxLength={500} value={form.description} onChange={e => setForm({...form, description:e.target.value})}/></label><div className="flex gap-2 sm:col-span-2"><button disabled={busy} className={button} type="submit">{busy ? 'Saving…' : 'Save dish'}</button><button disabled={busy} className={outline} type="button" onClick={() => setFormOpen(false)}>Cancel</button></div></form>}
      <label className="mt-5 block max-w-sm text-sm text-brand-muted">Search dishes or categories<input className={`${input} mt-1`} value={filter} onChange={e => setFilter(e.target.value)} placeholder="Search menu"/></label>
      {menu === null ? <p className="mt-5 text-sm text-brand-muted">Menu data is unavailable.</p> : visibleMenu.length === 0 ? <p className="mt-5 text-sm text-brand-muted">No dishes match this view.</p> : <div className="mt-4 divide-y divide-brand-border">{visibleMenu.map(item => <div key={item.id} className="flex flex-wrap items-center justify-between gap-3 py-4"><div><p className="font-semibold text-brand-plum">{item.name} <span className="ml-1 text-xs font-medium text-brand-muted">{item.is_available ? 'Available' : 'Unavailable'}</span></p><p className="mt-1 text-sm text-brand-muted">{item.category} · {money(item.price_paise)}</p>{item.description && <p className="mt-1 max-w-2xl text-xs text-brand-muted">{item.description}</p>}</div><div className="flex flex-wrap gap-2"><button disabled={busy} className={outline} onClick={() => void toggle(item)}>{item.is_available ? 'Make unavailable' : 'Make available'}</button><button disabled={busy} className={outline} onClick={() => beginEdit(item)}>Edit</button>{pendingDelete?.id === item.id ? (<><span className="text-xs text-rose-700">Delete this dish? Past orders keep their snapshot.</span><button disabled={busy} className="inline-flex items-center justify-center gap-2 rounded-lg bg-rose-600 px-3 py-2 text-sm font-semibold text-white hover:bg-rose-700 disabled:opacity-50" onClick={() => void remove(item)}>Yes, delete</button><button disabled={busy} className={outline} onClick={() => setPendingDelete(null)}>Cancel</button></>) : (<button disabled={busy} className={outline} onClick={() => { setPendingDelete(item); setNotice(''); }}>Delete</button>)}</div></div>)}</div>}
    </section>
  </div>;
};
