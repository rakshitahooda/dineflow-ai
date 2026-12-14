import React, { useCallback, useEffect, useRef, useState } from 'react';
import { AlertTriangle, ChefHat, Clock3, RefreshCw } from 'lucide-react';
import { apiClient } from '../../services/apiClient';
import { Button } from '../../components/ui/Button';
import type { Order, OrderStatus } from '../../types/order';

const COLUMNS: { status: OrderStatus; label: string; next: OrderStatus; action: string; accent: string }[] = [
  { status: 'Pending', label: 'New orders', next: 'Preparing', action: 'Start preparing', accent: 'border-amber-400' },
  { status: 'Preparing', label: 'Preparing', next: 'Ready', action: 'Mark ready', accent: 'border-orange-400' },
  { status: 'Ready', label: 'Ready to serve', next: 'Served', action: 'Mark served', accent: 'border-emerald-500' },
];

function ageLabel(date: string, now: number): string {
  const time = Date.parse(date);
  if (!Number.isFinite(time)) return 'Time unavailable';
  const minutes = Math.max(0, Math.floor((now - time) / 60000));
  return minutes < 1 ? 'Just now' : `${minutes} min ago`;
}

export const KitchenDisplayPlaceholder: React.FC = () => {
  const [orders, setOrders] = useState<Order[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [actionError, setActionError] = useState('');
  const [busyId, setBusyId] = useState<number | null>(null);
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null);
  const [now, setNow] = useState(Date.now());
  const [attentionMinutes, setAttentionMinutes] = useState(15);
  const sequence = useRef(0);
  const mounted = useRef(true);

  const refresh = useCallback(async () => {
    const request = ++sequence.current;
    try {
      const result = await apiClient.getOrders();
      if (!mounted.current || request !== sequence.current) return;
      setOrders(result);
      setError('');
      setLastUpdated(new Date());
    } catch (err) {
      if (!mounted.current || request !== sequence.current) return;
      setError(err instanceof Error ? err.message : 'Could not load orders.');
    } finally {
      if (mounted.current && request === sequence.current) setLoading(false);
    }
  }, []);

  useEffect(() => {
    mounted.current = true;
    void refresh();
    const timer = window.setInterval(() => { setNow(Date.now()); void refresh(); }, 10000);
    return () => { mounted.current = false; window.clearInterval(timer); };
  }, [refresh]);

  const advance = async (order: Order, next: OrderStatus) => {
    setBusyId(order.id);
    setActionError('');
    try {
      await apiClient.updateOrderStatus(order.id, next);
    } catch (err) {
      setActionError(err instanceof Error ? `${order.order_number}: ${err.message}` : `Could not update ${order.order_number}.`);
    } finally {
      await refresh();
      if (mounted.current) setBusyId(null);
    }
  };

  return (
    <section className="space-y-7" aria-label="Kitchen display">
      <div className="flex flex-col gap-5 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <div className="flex items-center gap-2 text-xs font-semibold tracking-widest uppercase text-brand-muted"><ChefHat className="w-4 h-4" /> Kitchen display</div>
          <h1 className="mt-2 text-3xl sm:text-4xl font-bold tracking-tight text-brand-plum">Orders at a glance</h1>
          <p className="mt-2 text-sm text-brand-muted">New orders appear here. Move each ticket along as it’s prepared and served.</p>
        </div>
        <div className="flex items-center gap-3">
          <span className="text-xs text-brand-muted">{lastUpdated ? `Updated ${lastUpdated.toLocaleTimeString()}` : 'Waiting for orders'}</span>
          <Button variant="outline" size="sm" onClick={() => void refresh()}><RefreshCw className="w-4 h-4" /> Refresh</Button>
        </div>
      </div>
      <div className="flex flex-wrap items-center gap-3 rounded-xl border border-brand-border bg-white p-4 text-sm">
        <Clock3 className="w-4 h-4 text-brand-plum" />
        <label htmlFor="attention-threshold" className="text-brand-plum font-medium">Flag tickets waiting longer than</label>
        <select id="attention-threshold" value={attentionMinutes} onChange={e => setAttentionMinutes(Number(e.target.value))} className="rounded-md border border-brand-border bg-white px-2 py-1">
          {[5, 10, 15, 20, 30].map(minutes => <option key={minutes} value={minutes}>{minutes} minutes</option>)}
        </select>
        <span className="text-xs text-brand-muted">Time since order was placed; this setting lasts while the page is open.</span>
      </div>
      {error && <div role="alert" className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800 flex gap-2"><AlertTriangle className="h-4 w-4 shrink-0" /> <span>Couldn’t refresh orders: {error}. {lastUpdated ? 'Showing the last successful update; tickets may be out of date.' : 'Check the backend and try again.'}</span></div>}
      {actionError && <div role="alert" className="rounded-xl border border-amber-300 bg-amber-50 p-4 text-sm text-amber-900">{actionError}. Check the current status before trying again.</div>}
      {loading ? <p className="text-sm text-brand-muted" role="status">Loading orders…</p> : (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 items-start">
          {COLUMNS.map(column => {
            const tickets = orders.filter(o => o.status === column.status).sort((a, b) => Date.parse(a.created_at) - Date.parse(b.created_at));
            return <div key={column.status} className="rounded-2xl bg-brand-plum/5 border border-brand-border p-4 min-h-48">
              <div className="flex items-center justify-between mb-4"><h2 className="font-semibold text-brand-plum">{column.label}</h2><span className="rounded-full bg-white px-2.5 py-1 text-xs font-semibold text-brand-muted">{tickets.length}</span></div>
              <div className="space-y-3">
                {tickets.length === 0 && <p className="text-sm text-brand-muted py-6 text-center">No orders here</p>}
                {tickets.map(order => <article key={order.id} className={`rounded-xl bg-white border border-brand-border border-t-4 ${column.accent} p-4 shadow-sm`}>
                  {column.status !== 'Ready' && Number.isFinite(Date.parse(order.created_at)) && now - Date.parse(order.created_at) >= attentionMinutes * 60000 && <div className="mb-3 rounded-md bg-amber-100 px-2 py-1 text-xs font-semibold text-amber-900">Waiting {attentionMinutes}+ minutes</div>}
                  <div className="flex justify-between items-start gap-2"><div><h3 className="font-bold text-brand-plum">{order.order_number}</h3><p className="text-sm text-brand-muted mt-1">{order.table_number ? `Table ${order.table_number}` : 'No table specified'}{order.customer_name ? ` · ${order.customer_name}` : ''}</p></div><span className="text-xs whitespace-nowrap text-brand-muted flex gap-1 items-center"><Clock3 className="h-3.5 w-3.5" />{ageLabel(order.created_at, now)}</span></div>
                  <ul className="mt-4 space-y-3 border-t border-brand-border pt-3">{order.items.map(item => <li key={item.id}><div className="text-sm text-brand-plum"><span className="font-bold mr-2">{item.quantity}×</span>{item.item_name_snapshot}</div>{item.special_instructions && <p className="mt-1 ml-6 text-xs text-amber-800 bg-amber-50 rounded px-2 py-1">{item.special_instructions}</p>}</li>)}</ul>
                  <Button className="mt-4" size="sm" fullWidth disabled={busyId !== null || !!error} onClick={() => void advance(order, column.next)}>{busyId === order.id ? 'Updating…' : column.action}</Button>
                </article>)}
              </div>
            </div>;
          })}
        </div>
      )}
      <p className="text-xs text-brand-muted">Updates every 10 seconds while this page is open. Served and paid orders leave this board.</p>
    </section>
  );
};
